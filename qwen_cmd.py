# qwen_cmd.py — CMD-чат: нативный поиск Qwen (без локального DuckDuckGo),
# интерпретатор со стримингом вывода + полный собранный вывод + история запусков,
# рассуждения блоками, чаты, медиа, капча, память.
# pip install requests
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser

import requests
import urllib3

# ===== КОНСОЛЬ: UTF-8 (эмодзи) + ANSI (цвета) =====
def setup_console():
    ok = False
    if os.name == "nt":
        os.system("chcp 65001 >nul")
        os.system("")
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)
                ok = True
        except Exception:
            ok = False
    else:
        ok = True
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    return ok

COLOR_OK = setup_console()
GRAY = "\033[90m" if COLOR_OK else ""
RED = "\033[31m" if COLOR_OK else ""
RESET = "\033[0m" if COLOR_OK else ""
# ==================================================

# ===== SSL (антивирус/прокси) =====
try:
    import truststore
    truststore.inject_into_ssl()
    VERIFY = True
except ImportError:
    urllib3.disable_warnings()
    VERIFY = False
# ==================================

BASE = "https://chat.qwen.ai"
API = BASE + "/api/v2"
ENV_FILE = ".env"
CFG_FILE = "config.json"
UA_WEB = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")
THINK_PHASES = ("think", "thinking", "thinking_summary", "reasoning",
                "cot", "chain_of_thought", "analysis", "plan", "thought", "reason")
SEARCH_PHASES = ("search", "web_search", "research", "retrieval", "browse", "fetch", "tool")
URL_RE = re.compile(r'https?://[^\s<>"\'\\)]+')
CODE_RE = re.compile(r'```([\w+#.-]*)\r?\n(.*?)```', re.S)
STEP_RE = re.compile(r'^\s*(?:#{1,4}\s*)?(?:step\s*\d+|шаг\s*\d+|\d+[.)]\s|итак|теперь|далее|вывод|план|analysis|plan|conclusion)', re.I)
MEDIA_EXT = (".mp4", ".mov", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".gif")
POLL_SEC = 5
EXEC_SHOW_LIMIT = 4000   # макс. символов финального «полного вывода» в консоли

SERVICE_MARKERS = (
    "credit", "кредит", "подписк", "subscription", "insufficient", "недостаточно",
    "требуется", "оформите", "upgrade", "plan", "тариф", "error", "failed",
    "limit", "quota", "превышен", "denied", "forbidden", "unavailable",
    "недоступн", "запрет", "платн", "pay", "balance", "баланс",
)
STATUS_MARKERS = (
    "генераци", "generat", "process", "обработк", "ждите", "please wait",
    "ожидани", "%", "процент", "создаю", "рисую", "render", "подготовк",
    "creating", "drawing", "composing",
)

LANG_EXT = {
    "python": ".py", "py": ".py", "python3": ".py",
    "javascript": ".js", "js": ".js", "node": ".js", "typescript": ".ts", "ts": ".ts",
    "jsx": ".jsx", "tsx": ".tsx", "html": ".html", "htm": ".html",
    "css": ".css", "scss": ".scss", "json": ".json", "yaml": ".yml", "yml": ".yml",
    "bash": ".sh", "shell": ".sh", "sh": ".sh", "zsh": ".sh", "cmd": ".bat",
    "batch": ".bat", "powershell": ".ps1", "ps1": ".ps1",
    "cpp": ".cpp", "c++": ".cpp", "c": ".c", "java": ".java", "kt": ".kt",
    "kotlin": ".kt", "cs": ".cs", "csharp": ".cs", "go": ".go", "rust": ".rs",
    "rs": ".rs", "php": ".php", "rb": ".rb", "ruby": ".rb", "sql": ".sql",
    "md": ".md", "markdown": ".md", "txt": ".txt", "toml": ".toml",
    "ini": ".ini", "xml": ".xml", "svg": ".svg", "dockerfile": ".dockerfile",
}

DEFAULTS = {
    "model_text": "qwen3.7-plus",
    "model_image": "",
    "model_video": "",
    "video_duration": 5,
    "thinking": False,
    "search": False,
    "reasoning_blocks": "auto",
    "code_exec": "ask",
    "exec_timeout": 30,
    "auto_save": False,
    "media_dir": "./media",
    "media_wait_sec": 300,
    "code_dir": "./code",
    "save_code_ask": True,
    "spa_version": "0.3.26",
    "bx_v": "2.5.37",
}


class QwenError(Exception):
    def __init__(self, error_id, error_text, status=None):
        self.error_id, self.error_text, self.status = error_id, error_text, status
        super().__init__(f"[{error_id}] {error_text}")


class CaptchaError(Exception):
    def __init__(self, url):
        self.url = url
        super().__init__(f"captcha: {url}")


# ---------- файлы ----------
def load_env():
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))
    return os.environ.get("QWEN_AUTH_TOKEN", ""), os.environ.get("QWEN_COOKIE", "")


def save_env(token, cookie):
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.write(f'QWEN_AUTH_TOKEN={token}\nQWEN_COOKIE="{cookie}"\n')
    print(f"💾 Ключи сохранены в {ENV_FILE}")


def load_settings():
    s = dict(DEFAULTS)
    if os.path.exists(CFG_FILE):
        try:
            s.update(json.load(open(CFG_FILE, encoding="utf-8")))
        except Exception:
            pass
    return s


def save_settings(s):
    try:
        json.dump(s, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------- парсинг ----------
def extract_captcha(obj):
    if isinstance(obj, dict):
        d = obj.get("data")
        if isinstance(d, dict) and d.get("url"):
            return d["url"]
        if obj.get("url"):
            return obj["url"]
    return None


def extract_pieces(evt):
    out = []
    for ch in evt.get("choices") or []:
        d = ch.get("delta") or {}
        m = ch.get("message") or {}
        phase = (d.get("phase") or m.get("phase") or "").lower()
        for src in (d, m):
            for key in ("reasoning_content", "reasoning", "thinking"):
                v = src.get(key)
                if v:
                    out.append(("think", v))
            c = src.get("content")
            if c:
                out.append(("think", c) if phase in THINK_PHASES else ("answer", c))
    if not out:
        for key in ("reasoning_content", "reasoning"):
            v = evt.get(key)
            if v:
                out.append(("think", v))
        c = evt.get("content")
        if c:
            out.append(("answer", c))
    return out


def extract_struct_code(evt):
    """Код из структурированных полей события (code+language, tool_calls, function_call)."""
    blocks = []
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {}, ch.get("message") or {}):
            if src.get("code") and src.get("language"):
                blocks.append((str(src["language"]).lower(), str(src["code"])))
            for tc in (src.get("tool_calls") or []):
                fn = (tc.get("function") or {})
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        a = json.loads(args)
                        if isinstance(a, dict) and a.get("code"):
                            blocks.append((str(a.get("language") or "python").lower(), str(a["code"])))
                    except ValueError:
                        pass
            fc = src.get("function_call")
            if isinstance(fc, dict):
                args = fc.get("arguments")
                if isinstance(args, str):
                    try:
                        a = json.loads(args)
                        if isinstance(a, dict) and a.get("code"):
                            blocks.append((str(a.get("language") or "python").lower(), str(a["code"])))
                    except ValueError:
                        pass
    return blocks


def phase_of(evt):
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {}, ch.get("message") or {}):
            p = src.get("phase")
            if p:
                return str(p).lower()
    return (evt.get("phase") or "").lower()


def walk_urls(obj, acc):
    if isinstance(obj, str):
        acc.extend(URL_RE.findall(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            walk_urls(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            walk_urls(v, acc)
    return acc


def collect_text(evt):
    parts = []
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {}, ch.get("message") or {}):
            c = src.get("content")
            if isinstance(c, str) and c.strip():
                parts.append(c.strip())
    for k in ("content", "message", "text"):
        v = evt.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v.strip())
    return " ".join(parts)


def collect_sources(evt, acc):
    def add_list(lst):
        if isinstance(lst, list):
            for it in lst:
                if isinstance(it, dict):
                    acc.append(it)
                elif isinstance(it, str):
                    acc.append({"url": it, "title": it})
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {}, ch.get("message") or {}):
            ex = src.get("extra") or {}
            add_list(ex.get("web_search_info"))
            add_list(ex.get("search_info"))
            add_list(ex.get("references"))
            add_list(ex.get("citations"))
            add_list(src.get("web_search_info"))
    add_list(evt.get("web_search_info"))
    add_list(evt.get("search_info"))
    add_list((evt.get("extra") or {}).get("web_search_info"))
    return acc


def media_urls_only(urls):
    media = [u for u in urls if u.lower().split("?")[0].endswith(MEDIA_EXT)]
    if media:
        return media
    cdn = [u for u in urls if any(x in u for x in ("cdn", "oss", "aliyuncs", "qwen"))]
    return cdn or urls


def is_service(text):
    t = text.lower()
    return any(m in t for m in SERVICE_MARKERS)


def is_status(text):
    t = text.lower()
    return any(m in t for m in STATUS_MARKERS)


def guess_ext(url, ct):
    if "mp4" in ct or ".mp4" in url: return ".mp4"
    if "webm" in ct or ".webm" in url: return ".webm"
    if "mov" in ct or ".mov" in url: return ".mov"
    if "webp" in ct or ".webp" in url: return ".webp"
    if "jpeg" in ct or ".jpg" in url or ".jpeg" in url: return ".jpg"
    if "png" in ct or ".png" in url: return ".png"
    if "gif" in ct or ".gif" in url: return ".gif"
    return ".bin"


def save_media(urls, kind, auto=False, folder="./media"):
    urls = list(dict.fromkeys(urls))
    if not urls:
        return
    if not auto:
        if input(f"Сохранить {kind} ({len(urls)} шт.)? (y/N): ").strip().lower() != "y":
            return
        folder = input(f"Директория ({folder}): ").strip() or folder
    os.makedirs(folder, exist_ok=True)
    for i, u in enumerate(urls, 1):
        try:
            r = requests.get(u, timeout=300, verify=VERIFY, stream=True)
            if r.status_code != 200:
                print(f"⚠️ HTTP {r.status_code}: {u[:70]}")
                continue
            ext = guess_ext(u, r.headers.get("content-type", ""))
            path = os.path.join(folder, f"{kind}_{int(time.time())}_{i}{ext}")
            with open(path, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
            print(f"✅ Сохранено: {path}")
        except Exception as e:
            print(f"⚠️ Ошибка сохранения: {e}")


# ---------- код: извлечение / сохранение ----------
def extract_code_blocks(text):
    blocks = []
    for m in CODE_RE.finditer(text or ""):
        lang = (m.group(1) or "txt").strip().lower()
        code = m.group(2).rstrip("\n")
        if code.strip():
            blocks.append((lang, code))
    return blocks


def offer_save_code(blocks, default_dir="./code"):
    if not blocks:
        return
    print(f"\n📝 Код в ответе: {len(blocks)} блок(ов) — " + ", ".join(l for l, _ in blocks))
    if input("Сохранить код в файлы? (y/N): ").strip().lower() != "y":
        return
    folder = input(f"Директория для кода [{default_dir}]: ").strip() or default_dir
    os.makedirs(folder, exist_ok=True)
    stamp = int(time.time())
    for i, (lang, code) in enumerate(blocks, 1):
        ext = LANG_EXT.get(lang, ".txt")
        dname = f"code_{stamp}_{i}{ext}"
        name = input(f"Имя файла #{i} ({lang}) [{dname}]: ").strip() or dname
        if not os.path.splitext(name)[1]:
            name += ext
        path = os.path.join(folder, name)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(code + "\n")
            print(f"✅ Сохранено: {path}")
        except Exception as e:
            print(f"⚠️ Не удалось сохранить {path}: {e}")


# ---------- интерпретатор со СТРИМИНГОМ вывода ----------
LANG_ALIAS = {
    "python3": "python", "py": "python",
    "node": "javascript", "nodejs": "javascript", "js": "javascript",
    "sh": "bash", "shell": "bash", "zsh": "bash",
    "bat": "batch", "cmd": "batch",
    "ps": "powershell", "ps1": "powershell",
}


def run_code_stream(lang, code, timeout=30, on_line=None):
    """Запускает код, стримя каждую строку через on_line(stream, text).
    Возвращает (returncode|None, full_stdout, full_stderr, error|None)."""
    lang = LANG_ALIAS.get((lang or "").lower(), (lang or "").lower())
    runners = {
        "python":     (lambda p: [sys.executable, "-X", "utf8", p], ".py"),
        "javascript": (lambda p: ["node", p], ".js"),
        "bash":       (lambda p: ["bash", p], ".sh"),
        "batch":      (lambda p: ["cmd", "/c", p], ".bat"),
        "powershell": (lambda p: ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", p], ".ps1"),
    }
    if lang not in runners:
        return None, "", "", (f"язык '{lang}' интерпретатор не запускает "
                              f"(умеет: python, javascript, bash, batch, powershell)")
    tpl, ext = runners[lang]
    tmpdir = ".exec_tmp"
    os.makedirs(tmpdir, exist_ok=True)
    path = os.path.join(tmpdir, f"run_{int(time.time() * 1000)}{ext}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(code + "\n")
    cmd = tpl(path)
    exe = cmd[0]
    if exe != sys.executable and shutil.which(exe) is None:
        return None, "", "", f"не найден '{exe}' в PATH — установи его или выбери другой язык"
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace",
                                cwd=tmpdir, bufsize=1)
    except Exception as e:
        return None, "", "", str(e)

    out_buf, err_buf = [], []

    def reader(pipe, buf, stream):
        try:
            for line in iter(pipe.readline, ""):
                if not line:
                    break
                line = line.rstrip("\n")
                buf.append(line)
                if on_line:
                    on_line(stream, line)
            pipe.close()
        except Exception:
            pass

    t1 = threading.Thread(target=reader, args=(proc.stdout, out_buf, "stdout"), daemon=True)
    t2 = threading.Thread(target=reader, args=(proc.stderr, err_buf, "stderr"), daemon=True)
    t1.start(); t2.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            proc.kill()
        except Exception:
            pass
    t1.join(timeout=2); t2.join(timeout=2)

    full_out = "\n".join(out_buf)
    full_err = "\n".join(err_buf)
    if timed_out:
        return None, full_out, full_err, f"таймаут {timeout} сек — код выполнялся слишком долго"
    return proc.returncode, full_out, full_err, None


# ---------- клиент ----------
class QwenChat:
    def __init__(self, token, cookie, settings):
        self.token, self.cookie = token, cookie
        self.st = settings
        self.chat_id = None
        self.last_id = None
        self.models = []
        self.chat_list = []
        self.exec_log = []   # история запусков интерпретатора

    @property
    def model_text(self):  return self.st["model_text"]
    @property
    def model_image(self): return self.st["model_image"]
    @property
    def model_video(self): return self.st["model_video"]
    @property
    def thinking(self):    return bool(self.st["thinking"])
    @property
    def search(self):      return bool(self.st["search"])

    def headers(self, sse=False):
        return {
            "accept": "text/event-stream" if sse else "application/json, text/plain, */*",
            "accept-language": "ru-RU,ru;q=0.9",
            "authorization": f"Bearer {self.token}",
            "bx-v": self.st["bx_v"],
            "version": self.st["spa_version"],
            "cookie": self.cookie,
            "origin": BASE,
            "referer": BASE + "/",
            "priority": "u=1, i",
            "sec-ch-ua": '"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "source": "web",
            "user-agent": UA_WEB,
            "x-request-id": str(uuid.uuid4()),
        }

    # ---------- модели ----------
    def load_models(self):
        try:
            r = requests.get(f"{API}/models/", headers=self.headers(),
                             timeout=30, verify=VERIFY)
            if r.status_code != 200:
                print(f"⚠️ Модели: HTTP {r.status_code}")
                return []
            data = r.json()
        except Exception as e:
            print(f"⚠️ Модели не загрузились: {e}")
            return []
        cands = []
        def find_list(o):
            if isinstance(o, list):
                if o and isinstance(o[0], dict) and ("id" in o[0] or "name" in o[0]):
                    cands.append(o)
                else:
                    for x in o:
                        find_list(x)
            elif isinstance(o, dict):
                for v in o.values():
                    find_list(v)
        find_list(data)
        best = []
        for lst in cands:
            sc = sum(1 for m in lst if isinstance(m, dict) and m.get("id"))
            if sc > sum(1 for m in best if isinstance(m, dict) and m.get("id")):
                best = lst
        out = []
        for m in best:
            if isinstance(m, dict) and (m.get("id") or m.get("name")):
                mid = m.get("id") or m.get("name")
                out.append({"id": mid, "name": m.get("name") or mid,
                            "caps": m.get("capabilities") or {}})
        self.models = out
        return out

    def _cap_has(self, caps, key):
        try:
            if isinstance(caps, dict):
                return bool(caps.get(key))
            if isinstance(caps, list):
                return key in " ".join(map(str, caps)).lower()
        except Exception:
            pass
        return False

    def _flags(self, caps):
        f = ""
        if self._cap_has(caps, "vision") or self._cap_has(caps, "image"): f += " 👁"
        if self._cap_has(caps, "thinking"): f += " 🧠"
        if self._cap_has(caps, "video"): f += " 🎬"
        return f

    def show_models(self, cur=None):
        if not self.models:
            self.load_models()
        if not self.models:
            print("⚠️ Список моделей пуст.")
            return False
        print("\n📋 Модели:")
        for i, m in enumerate(self.models, 1):
            mark = "  ← текущая" if cur and m["id"] == cur else ""
            print(f"{i:>3}. {m['name']}  [{m['id']}]{self._flags(m['caps'])}{mark}")
        print("  0. оставить")
        return True

    def _pick(self, cur=None):
        if not self.show_models(cur):
            return None
        while True:
            ans = input("Выбор (номер / id / часть имени, 0=оставить): ").strip()
            if not ans:
                continue
            if ans == "0":
                return cur
            if ans.isdigit():
                idx = int(ans) - 1
                if 0 <= idx < len(self.models):
                    return self.models[idx]["id"]
                print("⚠️ Нет такой позиции.")
                continue
            low = ans.lower()
            hits = [m for m in self.models if low in m["id"].lower() or low in m["name"].lower()]
            if len(hits) == 1:
                return hits[0]["id"]
            if len(hits) > 1:
                print("Совпадения:")
                for h in hits:
                    print(f"   {h['id']}  ({h['name']})")
                continue
            if input(f"⚠️ '{ans}' нет в списке. Поставить вручную? (y/n): ").strip().lower() == "y":
                return ans

    # ---------- рассуждения: блоки или нет ----------
    def _blocks_enabled(self, model_id):
        mode = str(self.st.get("reasoning_blocks", "auto")).lower()
        if mode in ("on", "force", "true"):
            return True
        if mode in ("off", "false"):
            return False
        low = (model_id or "").lower()
        if "omni" in low:
            return False
        m = next((x for x in self.models if x["id"].lower() == low), None)
        if m is not None:
            return self._cap_has(m["caps"], "thinking")
        return True

    # ---------- интерпретатор: стриминг + полный вывод + история ----------
    def _exec_inline(self, lang, code, idx):
        mode = str(self.st.get("code_exec", "off")).lower()
        if mode == "off" or not (code or "").strip():
            return False
        preview = code if len(code) <= 700 else code[:700] + "\n…"
        print(f"\n{GRAY}🧾 [интерпретатор] блок #{idx} · язык={lang} · подхватил код:{RESET}")
        print(preview)
        do = (mode == "auto")
        if mode == "ask":
            a = input(f"▶ Выполнить блок #{idx} ({lang}) на твоём ПК? (y/N): ").strip().lower()
            do = (a == "y")
        if not do:
            print(f"{GRAY}🧾 [интерпретатор] блок #{idx} пропущен (ты не разрешил запуск){RESET}")
            return True
        print(f"{GRAY}🖥 [интерпретатор] блок #{idx}: выполняю {lang} — стримлю вывод в реальном времени "
              f"(таймаут {self.st.get('exec_timeout')}с)…{RESET}", flush=True)

        live = []
        def on_line(stream, text):
            live.append((stream, text))
            if stream == "stderr":
                print(f"{RED}[stderr]{RESET} {text}", flush=True)
            else:
                print(f"{GRAY}[stdout]{RESET} {text}", flush=True)

        rc, full_out, full_err, err = run_code_stream(
            lang, code, int(self.st.get("exec_timeout", 30)), on_line=on_line)
        if err:
            print(f"⚠️ [интерпретатор] блок #{idx}: {err}")

        # ===== полный собранный вывод («который был») =====
        print(f"{GRAY}📜 [интерпретатор] блок #{idx} — полный вывод, который был:{RESET}")
        shown = False
        if full_out:
            disp = full_out if len(full_out) <= EXEC_SHOW_LIMIT else full_out[:EXEC_SHOW_LIMIT] + "\n…(обрезано, полный в /logs)"
            print(f"{GRAY}── stdout ──{RESET}")
            print(disp)
            shown = True
        if full_err:
            disp = full_err if len(full_err) <= EXEC_SHOW_LIMIT else full_err[:EXEC_SHOW_LIMIT] + "\n…(обрезано, полный в /logs)"
            print(f"{RED}── stderr ──{RESET}")
            print(disp)
            shown = True
        if not shown:
            print("(программа завершилась без вывода)")
        if rc is not None:
            print(f"{GRAY}🖥 [интерпретатор] блок #{idx} завершён · код возврата {rc}{RESET}")

        # ===== история запусков =====
        rec = {"n": idx, "lang": lang, "code": code, "rc": rc,
               "stdout": full_out, "stderr": full_err, "err": err,
               "live": live, "time": int(time.time())}
        self.exec_log.append(rec)
        print(f"{GRAY}🖥 [интерпретатор] закончил — продолжаю ответ модели "
              f"(запись №{len(self.exec_log)} в /logs){RESET}\n", flush=True)
        return True

    # ---------- медиа-модели ----------
    MEDIA_MARKERS = {
        "t2i": ("image", "t2i", "picture", "photo", "draw", "flux", "edit", "wan"),
        "t2v": ("video", "t2v", "movie", "clip", "animate", "sora", "veo", "wan",
                "happy", "horse", "i2v"),
    }
    MEDIA_CAPS = {"t2i": ("image", "vision"), "t2v": ("video",)}

    def pick_media_model(self, kind):
        if not self.models:
            self.load_models()
        mk = self.MEDIA_MARKERS[kind]
        ck = self.MEDIA_CAPS[kind]
        filt = [m for m in self.models
                if any(k in m["id"].lower() or k in m["name"].lower() for k in mk)
                or any(self._cap_has(m["caps"], c) for c in ck)]
        if filt:
            print(f"\n🎯 Подходящие модели для {kind}:")
            for i, m in enumerate(filt, 1):
                print(f"{i:>3}. {m['name']}  [{m['id']}]")
            ans = input("Номер (или id вручную, Enter=общий список): ").strip()
            if ans.isdigit() and 1 <= int(ans) <= len(filt):
                return filt[int(ans) - 1]["id"]
            if ans:
                return ans
        return self._pick()

    def prepare_media(self, kind):
        key = "model_image" if kind == "t2i" else "model_video"
        cur = self.st.get(key) or ""
        if not cur:
            cur = self.pick_media_model(kind)
            if not cur:
                return None, {}
            self.st[key] = cur
            save_settings(self.st)
            print(f"🔁 Модель {kind} запомнена: {cur}")
        params = {}
        if kind == "t2v":
            m_in = input(f"Модель видео [{cur}] (Enter=оставить): ").strip()
            if m_in and m_in != cur:
                cur = m_in
                self.st[key] = cur
                save_settings(self.st)
            dd = self.st.get("video_duration", 5)
            d_in = input(f"Длительность, сек [{dd}]: ").strip()
            duration = int(d_in) if d_in.isdigit() else int(dd)
            self.st["video_duration"] = duration
            save_settings(self.st)
            ratio = input("Соотношение сторон [16:9]: ").strip() or "16:9"
            params = {"duration": duration, "ratio": ratio}
        else:
            m_in = input(f"Модель картинок [{cur}] (Enter=оставить): ").strip()
            if m_in and m_in != cur:
                cur = m_in
                self.st[key] = cur
                save_settings(self.st)
            ratio = input("Соотношение/размер [1:1]: ").strip() or "1:1"
            params = {"ratio": ratio}
        return cur, params

    # ---------- ключи ----------
    def validate(self):
        if not self.token or not self.cookie:
            return False, "ключи пустые"
        try:
            r = requests.get(BASE + "/api/v1/auths/", headers=self.headers(),
                             timeout=15, verify=VERIFY)
            if r.status_code == 200:
                try:
                    d = r.json()
                    who = d.get("email") or d.get("name") or d.get("id") or "ок"
                    return True, f"пользователь: {who}"
                except ValueError:
                    return False, "ответ не JSON (WAF/капча)"
            if r.status_code == 401:
                return False, "токен протух или неверен (HTTP 401)"
            e = self.parse_error(r)
            return False, f"[{e.error_id}] {e.error_text}"
        except requests.exceptions.RequestException as e:
            return False, f"проблема сети: {e}"

    # ---------- ошибки ----------
    def parse_error(self, resp):
        status = getattr(resp, "status_code", None)
        err_id, err_text = "UNKNOWN", ""
        body = getattr(resp, "text", "") or ""
        try:
            data = resp.json()
            if isinstance(data, dict):
                if isinstance(data.get("error"), dict):
                    e = data["error"]
                    err_id = e.get("code") or e.get("id") or e.get("type") or "UNKNOWN"
                    err_text = e.get("message") or e.get("detail") or str(e)
                elif data.get("success") is False:
                    err_id = data.get("error_code") or data.get("code") or "UNKNOWN"
                    err_text = data.get("error_message") or data.get("message") or str(data)
                elif "ret" in data:
                    ret = data["ret"]
                    err_id = ret[0] if isinstance(ret, list) and ret else "UNKNOWN"
                    err_text = "; ".join(map(str, ret))
                    if isinstance(data.get("data"), dict) and data["data"].get("url"):
                        err_text += " | капча: " + data["data"]["url"]
                elif "code" in data or "message" in data:
                    err_id = str(data.get("code") or "UNKNOWN")
                    err_text = str(data.get("message") or data)
                else:
                    err_text = str(data)[:300]
        except (ValueError, AttributeError):
            err_text = body[:300] if body else "(пустой ответ)"
            m = re.search(r'(request[_-]?id|trace[_-]?id)["\s:=]+([a-zA-Z0-9\-_]+)', body, re.I)
            if m:
                err_id = m.group(2)
        if err_id == "UNKNOWN":
            err_id = (getattr(resp, "headers", {}) or {}).get("x-request-id", "UNKNOWN")
        return QwenError(err_id, err_text, status)

    def print_error(self, e):
        print("\n" + "!" * 60)
        print("❌ ОШИБКА")
        print(f"   ID:    {e.error_id}")
        print(f"   Текст: {e.error_text}")
        if e.status:
            print(f"   HTTP:  {e.status}")
        print("!" * 60 + "\n")

    # ---------- капча ----------
    def handle_captcha(self, err):
        print("\n" + "=" * 60)
        print("🧩 КАПЧА! Ссылка:")
        print(err.url)
        print("=" * 60)
        try:
            webbrowser.open(err.url)
            print("Открыл в браузере.")
        except Exception:
            print("(не удалось открыть браузер — открой ссылку вручную)")
        print("Реши капчу во вкладке, затем скопируй СВЕЖУЮ cookie")
        print("(F12 → Network → любой запрос → cookie:) и вставь ниже.")
        print("Enter без ввода = оставить старую.")
        new = input("Новая cookie: ").strip()
        if new:
            self.cookie = new
            save_env(self.token, self.cookie)
            print("✅ Cookie обновлена.")

    # ---------- чат ----------
    def create_chat(self):
        mods = list(dict.fromkeys([m for m in
                  (self.model_text, self.model_image, self.model_video) if m]))
        try:
            r = requests.post(f"{API}/chats/new",
                              json={"title": "cmd", "models": mods or [self.model_text],
                                    "chat_mode": "normal", "chat_type": "t2t",
                                    "timestamp": int(time.time() * 1000)},
                              headers=self.headers(), timeout=30, verify=VERIFY)
            if r.status_code != 200:
                raise self.parse_error(r)
            data = r.json()
            cap = extract_captcha(data)
            if cap:
                raise CaptchaError(cap)
            cid = (data.get("data") or {}).get("id")
            if not cid:
                raise QwenError("NO_CHAT_ID", r.text[:200])
            self.chat_id = cid
            self.last_id = None
            print(f"✅ Чат: {cid}  (текст: {self.model_text})")
            return True
        except CaptchaError as e:
            self.handle_captcha(e)
            return self.create_chat()
        except QwenError as e:
            self.print_error(e); return False
        except requests.exceptions.RequestException as e:
            self.print_error(QwenError("NETWORK_ERROR", str(e))); return False

    # ---------- история / списки ----------
    def _history_msgs(self, chat_id=None):
        cid = chat_id or self.chat_id
        if not cid:
            return []
        try:
            r = requests.get(f"{API}/chats/{cid}", headers=self.headers(),
                             timeout=30, verify=VERIFY)
        except Exception:
            return []
        if r.status_code != 200:
            return []
        data = r.json().get("data") or {}
        msgs = (data.get("chat") or {}).get("messages") or {}
        if isinstance(msgs, dict):
            msgs = list(msgs.values())
        msgs.sort(key=lambda m: m.get("timestamp") or 0)
        return msgs

    def _msg_text(self, m):
        parts = [p["content"] for p in (m.get("content_list") or [])
                 if p.get("content") and p.get("phase") in (None, "answer")]
        return "".join(parts) or (m.get("content") if isinstance(m.get("content"), str) else "")

    def refresh_last_id(self):
        try:
            msgs = self._history_msgs()
            if msgs:
                self.last_id = msgs[-1].get("id") or msgs[-1].get("messageId") or msgs[-1].get("fid")
        except Exception:
            pass

    def last_answer_from_history(self):
        try:
            for m in reversed(self._history_msgs()):
                if m.get("role") == "assistant":
                    txt = self._msg_text(m)
                    if txt:
                        return txt
        except Exception:
            pass
        return None

    def media_from_history(self):
        try:
            for m in reversed(self._history_msgs()):
                if m.get("role") == "assistant":
                    acc = []
                    walk_urls(m.get("content_list"), acc)
                    walk_urls(m.get("content"), acc)
                    walk_urls(m.get("extra"), acc)
                    cand = media_urls_only(acc)
                    if cand:
                        return cand
        except Exception:
            pass
        return []

    def list_chats(self):
        try:
            r = requests.get(f"{API}/chats/", params={"page": 1},
                             headers=self.headers(), timeout=30, verify=VERIFY)
            if r.status_code != 200:
                raise self.parse_error(r)
            data = r.json()
        except QwenError as e:
            self.print_error(e); return []
        except Exception as e:
            print(f"⚠️ Чаты не загрузились: {e}"); return []
        cands = []
        def find(o):
            if isinstance(o, list):
                if o and isinstance(o[0], dict) and ("id" in o[0] or "title" in o[0]):
                    cands.append(o)
                else:
                    for x in o:
                        find(x)
            elif isinstance(o, dict):
                for v in o.values():
                    find(v)
        find(data)
        best = max(cands, key=lambda l: sum(1 for m in l if isinstance(m, dict) and m.get("id")), default=[])
        out = []
        for m in best:
            if isinstance(m, dict) and m.get("id"):
                out.append({"id": m["id"], "title": m.get("title") or "без названия",
                            "upd": m.get("updated_at") or m.get("timestamp") or 0})
        out.sort(key=lambda x: x["upd"] or 0, reverse=True)
        self.chat_list = out
        return out

    def show_chats(self):
        lst = self.list_chats()
        if not lst:
            print("⚠️ Чатов нет или не удалось загрузить.")
            return False
        print(f"\n📂 Твои чаты ({len(lst)}):")
        for i, c in enumerate(lst, 1):
            upd = ""
            try:
                if c["upd"]:
                    upd = time.strftime("%d.%m %H:%M", time.localtime(c["upd"] / 1000 if c["upd"] > 1e12 else c["upd"]))
            except Exception:
                pass
            star = " ★" if c["id"] == self.chat_id else ""
            print(f"{i:>3}. {c['title'][:48]}{star}  {upd}  [{c['id'][:8]}…]")
        print("Войти: /open <номер | id | часть названия>")
        return True

    def open_chat(self, sel):
        lst = self.chat_list or self.list_chats()
        if not lst:
            print("⚠️ Нет чатов.")
            return False
        cid = None
        if sel.isdigit():
            i = int(sel) - 1
            if 0 <= i < len(lst):
                cid = lst[i]["id"]
            else:
                print("⚠️ Нет такого номера.")
                return False
        else:
            exact = [c for c in lst if c["id"] == sel or c["id"].startswith(sel)]
            if len(exact) == 1:
                cid = exact[0]["id"]
            else:
                low = sel.lower()
                hits = [c for c in lst if low in (c["title"] or "").lower()]
                if len(hits) == 1:
                    cid = hits[0]["id"]
                elif hits:
                    print("Несколько совпадений:")
                    for h in hits:
                        print(f"   {h['id'][:8]}…  {h['title'][:40]}")
                    return False
        if not cid:
            print("⚠️ Чат не найден.")
            return False
        self.chat_id = cid
        self.last_id = None
        title = next((c["title"] for c in lst if c["id"] == cid), cid[:8])
        msgs = self._history_msgs(cid)
        print(f"\n📜 Вошёл в чат: {title}  ({len(msgs)} сообщений)")
        for m in msgs[-8:]:
            role = m.get("role", "?")
            txt = self._msg_text(m).replace("\n", " ")
            icon = {"user": "🧑", "assistant": "🤖"}.get(role, "•")
            print(f"  {icon} {role}: {txt[:110]}" + ("…" if len(txt) > 110 else ""))
        if msgs:
            self.last_id = msgs[-1].get("id") or msgs[-1].get("messageId") or msgs[-1].get("fid")
            mm = msgs[-1].get("models")
            if mm:
                print(f"  🔧 модель чата: {mm[0]} (текущая: {self.model_text}) — /model <id> чтобы сменить")
        print("Продолжай писать — диалог идёт в этом чате. /new — новый чат.\n")
        return True

    def show_history(self, n=10):
        msgs = self._history_msgs()
        if not msgs:
            print("⚠️ История пуста.")
            return
        print(f"\n📜 История чата (последние {min(n, len(msgs))}):")
        for m in msgs[-n:]:
            role = m.get("role", "?")
            txt = self._msg_text(m).replace("\n", " ")
            icon = {"user": "🧑", "assistant": "🤖"}.get(role, "•")
            print(f"  {icon} {role}: {txt[:140]}" + ("…" if len(txt) > 140 else ""))

    # ---------- история запусков интерпретатора ----------
    def show_exec_logs(self):
        if not self.exec_log:
            print("📜 История запусков интерпретатора пуста.")
            return
        print(f"\n📜 История запусков интерпретатора ({len(self.exec_log)}):")
        for pos, e in enumerate(self.exec_log, 1):
            rcs = f"rc={e['rc']}" if e['rc'] is not None else ("ошибка/таймаут" if e['err'] else "?")
            size = len(e['stdout']) + len(e['stderr'])
            tm = time.strftime('%H:%M:%S', time.localtime(e['time']))
            print(f"  №{pos:>2} · блок#{e['n']} · {e['lang']:<10} · {rcs} · вывод {size} симв. · {tm}")
        print("Подробно: /log <№>   Очистить: /clearlogs")

    def show_exec_log(self, sel):
        try:
            pos = int(sel)
        except ValueError:
            print("⚠️ Укажи номер записи цифрой (смотри /logs).")
            return
        if not (1 <= pos <= len(self.exec_log)):
            print("⚠️ Нет такой записи.")
            return
        e = self.exec_log[pos - 1]
        print(f"\n📜 Запись №{pos} · блок#{e['n']} · {e['lang']} · rc={e['rc']}")
        print(f"{GRAY}── код ──{RESET}")
        print(e["code"])
        if e["stdout"]:
            print(f"{GRAY}── stdout (полный, который был) ──{RESET}")
            print(e["stdout"])
        if e["stderr"]:
            print(f"{RED}── stderr (полный, который был) ──{RESET}")
            print(e["stderr"])
        if e["err"]:
            print(f"⚠️ {e['err']}")
        if not e["stdout"] and not e["stderr"] and not e["err"]:
            print("(программа завершилась без вывода)")

    # ---------- отправка ----------
    def send(self, text, chat_type="t2t"):
        if not self.chat_id:
            self.print_error(QwenError("NO_CHAT", "чат не создан")); return None

        media_params = {}
        if chat_type == "t2t":
            model_used = self.model_text
            searching = self.search
        else:
            model_used, media_params = self.prepare_media(chat_type)
            if not model_used:
                self.print_error(QwenError("NO_MEDIA_MODEL",
                                           f"не выбрана модель для {chat_type} (меню /settings)"))
                return None
            searching = False

        blocks_on = self.thinking and chat_type == "t2t" and self._blocks_enabled(model_used)

        ts = int(time.time() * 1000)
        pid = self.last_id
        feat = {"output_schema": "phase",
                "thinking_enabled": self.thinking and chat_type == "t2t"}
        msg = {
            "fid": str(uuid.uuid4()), "parentId": pid,
            "childrenIds": [str(uuid.uuid4())], "role": "user", "content": text,
            "user_action": "chat" if chat_type == "t2t" else "image",
            "files": [], "timestamp": ts, "models": [model_used],
            "chat_type": chat_type,
            "feature_config": feat,
            "extra": {"meta": {"subChatType": chat_type}},
            "sub_chat_type": chat_type, "parent_id": pid,
        }
        body = {"stream": True, "incremental_output": True, "chat_id": self.chat_id,
                "chat_mode": "normal", "model": model_used, "parent_id": pid,
                "messages": [msg], "timestamp": ts}

        # нативный поиск Qwen — серверные флаги (локального DuckDuckGo больше нет)
        if searching:
            msg["web_search"] = True
            msg["enable_search"] = True
            body["enable_search"] = True
            body["web_search"] = True
            feat["search_enabled"] = True
            feat["web_search"] = True
            feat["enable_search"] = True

        if media_params:
            meta = msg["extra"]["meta"]
            for k, v in media_params.items():
                if v is None:
                    continue
                msg[k] = v
                meta[k] = v
                feat[k] = v

        try:
            r = requests.post(f"{API}/chat/completions?chat_id={self.chat_id}",
                              json=body, headers=self.headers(sse=True),
                              stream=True, timeout=(10, 600), verify=VERIFY)
            if r.status_code != 200:
                raise self.parse_error(r)

            answer, sources, urls, raw_lines = [], [], [], []
            search_buf = []
            service, status = [], []
            mode = None
            shown_search = False
            block_no, cur_phase, think_buf = 0, None, ""
            think_code_seen = False
            answer_buf = ""
            executed_spans = set()
            exec_count = 0
            struct_seen = set()

            def open_block(ph):
                nonlocal block_no, cur_phase, think_buf
                block_no += 1
                cur_phase = ph
                think_buf = ""
                print(f"\n{GRAY}┌─ 💭 [{block_no}] {ph or 'thinking'} ─{RESET}", flush=True)

            def maybe_mark_think_code(t):
                nonlocal think_code_seen
                if not think_code_seen and ('```' in t or re.search(r'\b(import|def|print|subprocess|requests)\b', t)):
                    think_code_seen = True

            label = {"t2t": "Qwen: ", "t2i": "🎨 Картинка: ", "t2v": "🎬 Видео: "}[chat_type]
            print(label, end="", flush=True)

            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                raw_lines.append(line)
                s = line[5:].strip() if line.startswith("data:") else line.strip()
                if not s or s == "[DONE]":
                    continue
                try:
                    evt = json.loads(s)
                except ValueError:
                    continue
                if isinstance(evt, dict):
                    cap = extract_captcha(evt)
                    if cap:
                        raise CaptchaError(cap)
                    if evt.get("ret") or evt.get("error"):
                        raise self.parse_error(type("R", (), {
                            "status_code": 200, "text": s, "headers": {},
                            "json": lambda e=evt: e})())

                collect_sources(evt, sources)
                ph = phase_of(evt)

                if chat_type != "t2t":
                    acc = walk_urls(evt, [])
                    cand = media_urls_only(acc)
                    if cand:
                        urls += cand
                        continue
                    txt = collect_text(evt)
                    if not txt:
                        continue
                    if is_service(txt):
                        print(f"\nℹ️ {txt}", flush=True)
                        service.append(txt)
                    elif is_status(txt):
                        print(f"\n⏳ {txt[:120]}", flush=True)
                        status.append(txt)
                    else:
                        print(f"\n• {txt[:120]}", flush=True)
                        status.append(txt)
                    continue

                # нативная фаза поиска Qwen
                if any(k in ph for k in SEARCH_PHASES):
                    if not shown_search:
                        print(f"\n{GRAY}🔍 [нативный поиск Qwen] выполняется…{RESET}", flush=True)
                        shown_search = True
                    txt = collect_text(evt)
                    if txt:
                        search_buf.append(txt)
                        print(f"{GRAY}{txt}{RESET}", end="", flush=True)
                    continue

                pieces = extract_pieces(evt)
                if not pieces:
                    raw_lines.append(s)
                for kind, txt in pieces:
                    if kind == "think":
                        maybe_mark_think_code(txt)
                        if blocks_on:
                            new_block = (ph != cur_phase) or \
                                         (think_buf.endswith("\n") and STEP_RE.match(txt))
                            if new_block:
                                open_block(ph)
                            print(f"{GRAY}{txt}{RESET}", end="", flush=True)
                            think_buf += txt
                        else:
                            if mode != "think":
                                print(f"\n{GRAY}💭 [рассуждение]{RESET}", flush=True)
                                mode = "think"
                            print(f"{GRAY}{txt}{RESET}", end="", flush=True)
                    else:
                        # ===== ОТВЕТ: печать + немедленный запуск закрытых блоков кода =====
                        if blocks_on and block_no:
                            print(f"{GRAY}└─{RESET}", flush=True)
                            block_no = 0
                        if mode == "think":
                            print(f"\n{RESET}💬 ", end="", flush=True)
                        elif blocks_on:
                            print(f"\n{RESET}💬 ", end="", flush=True)
                        mode = "answer"
                        print(txt, end="", flush=True)
                        answer.append(txt)
                        answer_buf += txt
                        if '`' in txt:
                            for m in CODE_RE.finditer(answer_buf):
                                span = (m.start(), m.end())
                                if span in executed_spans:
                                    continue
                                executed_spans.add(span)
                                lang = (m.group(1) or "txt").strip().lower()
                                code = m.group(2).rstrip("\n")
                                if code.strip():
                                    exec_count += 1
                                    self._exec_inline(lang, code, exec_count)
                        for lang, code in extract_struct_code(evt):
                            key = (lang, code.strip()[:200])
                            if key in struct_seen or not code.strip():
                                continue
                            struct_seen.add(key)
                            exec_count += 1
                            self._exec_inline(lang, code, exec_count)
            print("\n")

            self.refresh_last_id()

            # ===== МЕДИА =====
            if chat_type != "t2t":
                if urls:
                    urls = list(dict.fromkeys(urls))
                    print("✅ Готово! Ссылки:")
                    for u in urls:
                        print("  ", u)
                    save_media(urls, "video" if chat_type == "t2v" else "image",
                               self.st["auto_save"], self.st["media_dir"])
                    return urls
                if service:
                    print("❌ Генерация не выполнена (сервисное сообщение от сервера):")
                    for t in dict.fromkeys(service):
                        print("   ℹ️", t)
                    return None
                total = int(self.st["media_wait_sec"])
                tries = max(1, total // POLL_SEC)
                print(f"⏳ Ссылок в стриме нет — жду результат в истории (до {total} сек)",
                      end="", flush=True)
                for _ in range(tries):
                    time.sleep(POLL_SEC)
                    hist = self.media_from_history()
                    if hist:
                        urls = hist
                        break
                    print(".", end="", flush=True)
                print()
                if urls:
                    urls = list(dict.fromkeys(urls))
                    print("✅ Готово! Ссылки:")
                    for u in urls:
                        print("  ", u)
                    save_media(urls, "video" if chat_type == "t2v" else "image",
                               self.st["auto_save"], self.st["media_dir"])
                else:
                    self.print_error(QwenError("NO_URL",
                                               f"результат не появился за {total} сек"))
                return urls

            # ===== ТЕКСТ / ПОИСК =====
            final = "".join(answer)
            if not final and search_buf:
                final = "".join(search_buf)
                print("💬 (текст взят из фазы поиска):")
                print(final, "\n")
            if not final:
                fb = self.last_answer_from_history()
                if fb:
                    print("💬 (поток пуст, ответ из истории):")
                    print(fb, "\n")
                    final = fb
                else:
                    print("⚠️ Пусто. Сырые строки (диагностика):")
                    print("\n".join(raw_lines[:8]) or "(ничего)")
                    if searching:
                        print("💡 Поиск включён, но ответа нет. Попробуй /search ещё раз "
                              "или обнови cookie (капча могла съесть поиск).")
                    return None

            # нативные источники Qwen
            if sources:
                uniq, seen = [], set()
                for s in sources:
                    key = s.get("url") or s.get("title") or json.dumps(s, sort_keys=True)
                    if key not in seen:
                        seen.add(key)
                        uniq.append(s)
                print("📚 Источники Qwen:")
                for s in uniq[:8]:
                    title = (s.get("title") or s.get("url") or "")[:80]
                    host = s.get("hostname") or ""
                    print(f"  - {title}" + (f"  [{host}]" if host else ""))

            # объяснение, если интерпретатор молчал из-за кода в рассуждении
            if exec_count == 0 and think_code_seen and str(self.st.get("code_exec", "off")).lower() != "off":
                print(f"{GRAY}ℹ️ [интерпретатор] код был внутри рассуждения модели — это её план, "
                      f"а не готовый ответ; локально не запускаю. Исполняю только код из финального ответа.{RESET}")

            # сохранение кода в файлы
            if self.st.get("save_code_ask", True):
                blocks = extract_code_blocks(final)
                if blocks:
                    offer_save_code(blocks, self.st.get("code_dir", "./code"))
            return final
        except CaptchaError as e:
            print()
            self.handle_captcha(e)
            fb = self.last_answer_from_history()
            if fb:
                print("💬 (ответ дочитан из истории после капчи):")
                print(fb, "\n")
                self.refresh_last_id()
                return fb
            return self.send(text, chat_type)
        except QwenError as e:
            self.print_error(e); return None
        except requests.exceptions.RequestException as e:
            self.print_error(QwenError("NETWORK_ERROR", str(e))); return None


# ---------- меню настроек ----------
def settings_menu(q):
    while True:
        s = q.st
        print("\n" + "=" * 58)
        print("⚙️  НАСТРОЙКИ (config.json)")
        print("=" * 58)
        print(f" 1. Модель текста       : {s['model_text']}")
        print(f" 2. Модель картинок     : {s['model_image'] or '— не выбрана'}")
        print(f" 3. Модель видео        : {s['model_video'] or '— не выбрана'}")
        print(f" 4. Длительность видео  : {s['video_duration']} сек")
        print(f" 5. Рассуждения         : {'вкл' if s['thinking'] else 'выкл'}")
        print(f" 6. Блоки рассуждения   : {s['reasoning_blocks']}  (auto/on/off)")
        print(f" 7. Веб-поиск (натив.)  : {'вкл' if s['search'] else 'выкл'}")
        print(f" 8. Интерпретатор кода  : {s['code_exec']}  (off/ask/auto)")
        print(f" 9. Таймаут выполнения  : {s['exec_timeout']} сек")
        print(f"10. Автосохранение медиа: {'вкл' if s['auto_save'] else 'выкл'}")
        print(f"11. Папка медиа         : {s['media_dir']}")
        print(f"12. Ожидание медиа      : {s['media_wait_sec']} сек")
        print(f"13. Папка для кода      : {s['code_dir']}")
        print(f"14. Спрашивать сохранение кода: {'вкл' if s['save_code_ask'] else 'выкл'}")
        print(f"15. Версия SPA          : {s['spa_version']}")
        print(f"16. bx-v                : {s['bx_v']}")
        print(" 0. Выйти из меню")
        c = input("\nПункт: ").strip()
        if c == "0" or not c:
            save_settings(s); return
        if c == "1":
            v = q._pick(cur=s["model_text"]);  s["model_text"] = v or s["model_text"]
        elif c == "2":
            v = q._pick(cur=s["model_image"]); s["model_image"] = v if v is not None else s["model_image"]
        elif c == "3":
            v = q._pick(cur=s["model_video"]); s["model_video"] = v if v is not None else s["model_video"]
        elif c == "4":
            try: s["video_duration"] = max(1, int(input("Секунды: ").strip()))
            except ValueError: pass
        elif c == "5":
            s["thinking"] = not s["thinking"]
        elif c == "6":
            v = input("Блоки (auto/on/off): ").strip().lower()
            if v in ("auto", "on", "off"): s["reasoning_blocks"] = v
        elif c == "7":
            s["search"] = not s["search"]
        elif c == "8":
            v = input("Интерпретатор (off/ask/auto): ").strip().lower()
            if v in ("off", "ask", "auto"): s["code_exec"] = v
        elif c == "9":
            try: s["exec_timeout"] = max(1, int(input("Секунды: ").strip()))
            except ValueError: pass
        elif c == "10":
            s["auto_save"] = not s["auto_save"]
        elif c == "11":
            s["media_dir"] = input("Папка медиа: ").strip() or s["media_dir"]
        elif c == "12":
            try: s["media_wait_sec"] = max(5, int(input("Секунды ожидания: ").strip()))
            except ValueError: pass
        elif c == "13":
            s["code_dir"] = input("Папка для кода: ").strip() or s["code_dir"]
        elif c == "14":
            s["save_code_ask"] = not s["save_code_ask"]
        elif c == "15":
            s["spa_version"] = input("version header: ").strip() or s["spa_version"]
        elif c == "16":
            s["bx_v"] = input("bx-v header: ").strip() or s["bx_v"]
        else:
            print("⚠️ Нет такого пункта.")
        save_settings(s)
        print("💾 Сохранено.")


def summary(q):
    s = q.st
    print("\n📌 Настройки:")
    print(f"   текст: {s['model_text']} | картинки: {s['model_image'] or '—'} | "
          f"видео: {s['model_video'] or '—'} ({s['video_duration']}с)")
    print(f"   рассуждения: {'вкл' if s['thinking'] else 'выкл'} "
          f"(блоки: {s['reasoning_blocks']}) | нативный поиск Qwen: {'вкл' if s['search'] else 'выкл'}")
    print(f"   интерпретатор: {s['code_exec']} (таймаут {s['exec_timeout']}с, стриминг + полный вывод + /logs) | "
          f"сохранение кода: {'спрашивать' if s['save_code_ask'] else 'выкл'} → {s['code_dir']}")
    print(f"   медиа: автосохранение {'вкл' if s['auto_save'] else 'выкл'} → {s['media_dir']} "
          f"| ожидание {s['media_wait_sec']}с")


# ---------- main ----------
def main():
    print("=" * 60)
    print("🥬 QWEN CMD CHAT (.env + config.json)")
    print("=" * 60)
    token, cookie = load_env()
    st = load_settings()
    q = QwenChat(token, cookie, st)

    if not token or not cookie:
        print(f"\n{ENV_FILE} не найден или пуст.")
    else:
        print(f"🔎 Проверяю ключи из {ENV_FILE}...")

    while True:
        ok, msg = q.validate()
        if ok:
            print(f"✅ Ключи рабочие ({msg}).")
            break
        print(f"❌ Ключи не работают: {msg}")
        if input("Заменить ключи? (y/n): ").strip().lower() != "y":
            print("Выход."); return
        q.token = input("Новый токен (после Bearer): ").strip()
        q.cookie = input("Новая cookie (вся строка): ").strip()
        save_env(q.token, q.cookie)
        print("🔎 Проверяю новые...")

    print("📥 Загружаю модели с /api/v2/models/ ...")
    loaded = q.load_models()
    if loaded:
        print(f"✅ Загружено моделей: {len(loaded)}")
        ids = [m["id"] for m in loaded]
        if q.model_text not in ids:
            print(f"⚠️ Сохранённая модель текста '{q.model_text}' нет в списке.")
            v = q._pick(cur=q.model_text)
            if v: q.st["model_text"] = v; save_settings(q.st)
    else:
        print("⚠️ Список не загрузился — использую сохранённую модель.")

    summary(q)
    print("\n💬 Создание чата...")
    if not q.create_chat():
        return
    print("Команды: /settings /chats /open <n> /history /new /model /thinking /search "
          "/exec <off|ask|auto> /logs /log <№> /clearlogs /video <промт> /image <промт> /key /exit\n")

    while True:
        try:
            text = input("Ты: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text == "/exit":
            break
        if text == "/settings":
            settings_menu(q); summary(q)
            continue
        if text == "/thinking":
            q.st["thinking"] = not q.st["thinking"]; save_settings(q.st)
            print(f"🧠 Рассуждения: {'вкл' if q.st['thinking'] else 'выкл'}")
            continue
        if text == "/search":
            q.st["search"] = not q.st["search"]; save_settings(q.st)
            print(f"🔍 Нативный поиск Qwen: {'вкл' if q.st['search'] else 'выкл'}")
            continue
        if text.startswith("/exec"):
            v = text.split(None, 1)[1].strip().lower() if " " in text else ""
            if v in ("off", "ask", "auto"):
                q.st["code_exec"] = v; save_settings(q.st)
                print(f"🖥 Интерпретатор: {v} (стриминг вывода + полный вывод + /logs)")
            else:
                print(f"🖥 Интерпретатор: {q.st['code_exec']} (режимы: /exec off|ask|auto)")
            continue
        if text == "/logs":
            q.show_exec_logs()
            continue
        if text.startswith("/log "):
            q.show_exec_log(text.split(None, 1)[1].strip())
            continue
        if text == "/clearlogs":
            q.exec_log = []
            print("🧹 История запусков интерпретатора очищена.")
            continue
        if text == "/chats":
            q.show_chats()
            continue
        if text.startswith("/open"):
            sel = text.split(None, 1)[1].strip() if " " in text else ""
            if not sel:
                q.show_chats()
            else:
                q.open_chat(sel)
            continue
        if text == "/history":
            q.show_history()
            continue
        if text == "/new":
            q.create_chat()
            continue
        if text == "/model":
            v = q._pick(cur=q.model_text)
            if v: q.st["model_text"] = v; save_settings(q.st); print(f"🔁 Модель текста: {v}")
            continue
        if text.startswith("/model "):
            q.st["model_text"] = text[7:].strip(); save_settings(q.st)
            print(f"🔁 Модель текста: {q.st['model_text']}")
            continue
        if text == "/key":
            q.token = input("Новый токен: ").strip() or q.token
            q.cookie = input("Новая cookie: ").strip() or q.cookie
            save_env(q.token, q.cookie)
            ok, msg = q.validate(); print("✅" if ok else "❌", msg)
            continue
        if text.startswith("/video ") or text.startswith("/image "):
            kind = "t2v" if text.startswith("/video ") else "t2i"
            prompt = text.split(None, 1)[1].strip()
            q.send(prompt, chat_type=kind)
            continue
        q.send(text)
    print("До встречи! 👋")


if __name__ == "__main__":
    main()