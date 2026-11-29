# qwen_cmd.py — капча больше НЕ ложно срабатывает на тексте модели во время генерации
# (детект только по структуре WAF-ответа, не по словам в контенте).
# При входе в чат (/open и авто-продолжение) показывается ПОСЛЕДНЕЕ сообщение целиком.
# Чат сохраняется между запусками. web-developer = инструмент web_dev. hint [LOOK] только при /screen.
# pip install requests mss sounddevice numpy pillow SpeechRecognition edge-tts pyautogui truststore
import asyncio, base64, io, json, os, re, shutil, subprocess, sys, threading, time, uuid, warnings, webbrowser
import requests, urllib3
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

MAIN_BUSY=False; BUSY_LOCK=threading.Lock()
def set_busy(v):
    global MAIN_BUSY
    with BUSY_LOCK: MAIN_BUSY=bool(v)
def is_busy():
    with BUSY_LOCK: return MAIN_BUSY

def setup_console():
    ok=False
    if os.name=="nt":
        os.system("chcp 65001 >nul"); os.system("")
        try:
            import ctypes; k=ctypes.windll.kernel32; h=k.GetStdHandle(-11); m=ctypes.c_ulong()
            if k.GetConsoleMode(h,ctypes.byref(m)): k.SetConsoleMode(h,m.value|0x0004); ok=True
        except Exception: ok=False
    else: ok=True
    try: sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    except Exception: pass
    return ok
COLOR_OK=setup_console()
GRAY="\033[90m" if COLOR_OK else ""; RESET="\033[0m" if COLOR_OK else ""
YELLOW="\033[93m" if COLOR_OK else ""; CYAN="\033[96m" if COLOR_OK else ""
GREEN="\033[92m" if COLOR_OK else ""; RED="\033[91m" if COLOR_OK else ""
try:
    import truststore; truststore.inject_into_ssl(); VERIFY=True
except ImportError:
    urllib3.disable_warnings(); VERIFY=False

BASE="https://chat.qwen.ai"; API=BASE+"/api/v2"; MAIN_CHAT=BASE+"/"
ENV_FILE=".env"; CFG_FILE="config.json"
THINK_PHASES=("think","thinking","thinking_summary","reasoning")
SEARCH_PHASES=("search","web_search","research","retrieval")
URL_RE=re.compile(r'https?://[^\s<>"\'\\)]+')
CODE_RE=re.compile(r'```([\w+#.-]*)\r?\n(.*?)```',re.S)
ATTACH_RE=re.compile(r'["\']([^"\']+\.(?:png|jpg|jpeg|webp|gif|bmp))["\']',re.I)
VIDEO_EXT=(".mp4",".mov",".webm",".mkv",".avi"); IMG_EXT=(".png",".jpg",".jpeg",".webp",".gif",".bmp")
POLL_SEC=5
LOOK_MARKERS=("[look]","не вижу","скриншот","пришли фото","пришли скрин","no image","не прилетел","покажи экран")
SERVICE_MARKERS=("credit","кредит","подписк","subscription","insufficient","недостаточно","требуется",
 "оформите","upgrade","plan","тариф","error","failed","limit","quota","превышен","denied","forbidden",
 "unavailable","недоступн","запрет","платн","pay","balance","баланс")
CAPTCHA_MARKERS=("punish","x5secdata","__tmd__","captcha","robot","не робот","убедиться, что вы",
 "слайдер","滑块","пазл","alibaba group","rgv587","fail_sys_user_validate")
TEXT_HINT="Если тебе нужно увидеть экран пользователя, а скриншот не приложен — начни ответ с [LOOK]. Не выдумывай содержимое экрана."
LANG_EXT={"python":".py","py":".py","javascript":".js","js":".js","node":".js","typescript":".ts","html":".html",
 "htm":".html","css":".css","json":".json","bash":".sh","sh":".sh","batch":".bat","powershell":".ps1","cpp":".cpp",
 "c":".c","java":".java","go":".go","rust":".rs","php":".php","rb":".rb","sql":".sql","md":".md","txt":".txt","xml":".xml","svg":".svg","yaml":".yml"}
MIME_BY_EXT={"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","webp":"image/webp","gif":"image/gif","bmp":"image/bmp"}
DEFAULTS={"model_text":"qwen3.7-plus","model_image":"","model_video":"","video_duration":5,"thinking":False,
 "search":False,"web_dev":False,"auto_save":False,"media_dir":"./media",
 "media_wait_sec":300,"code_dir":"./code","web_dir":"./web","save_code_ask":True,"spa_version":"0.3.26","bx_v":"2.5.37",
 "speak_all":True,"screen_silence_sec":3,"screen_max_listen":60,"screen_vad_threshold":0.008,"screen_device":-1,
 "screen_tts":True,"screen_cursor":True,"screen_max_width":1280,"screen_jpeg_quality":75,
 "screen_voice":"ru-RU-DmitryNeural","screen_tts_engine":"auto"}

class QwenError(Exception):
    def __init__(self,eid,et,status=None): self.error_id,self.error_text,self.status=eid,et,status; super().__init__(f"[{eid}] {et}")
class CaptchaError(Exception):
    def __init__(self,url): self.url=url or ""; super().__init__(f"captcha: {self.url or MAIN_CHAT}")

def load_env():
    if os.path.exists(ENV_FILE):
        for line in open(ENV_FILE,encoding="utf-8"):
            line=line.strip()
            if line and not line.startswith("#") and "=" in line:
                k,v=line.split("=",1); os.environ.setdefault(k.strip(),v.strip().strip('"'))
    return os.environ.get("QWEN_AUTH_TOKEN",""),os.environ.get("QWEN_COOKIE","")
def save_env(t,c):
    open(ENV_FILE,"w",encoding="utf-8").write(f'QWEN_AUTH_TOKEN={t}\nQWEN_COOKIE="{c}"\n'); print(f"💾 {ENV_FILE}")
def load_settings():
    s=dict(DEFAULTS)
    if os.path.exists(CFG_FILE):
        try: s.update(json.load(open(CFG_FILE,encoding="utf-8")))
        except Exception: pass
    return s
def save_settings(s):
    try: json.dump(s,open(CFG_FILE,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    except Exception: pass

def captcha_url_from_text(b):
    if not b: return None
    low=b.lower()
    if not any(m in low for m in CAPTCHA_MARKERS): return None
    for u in URL_RE.findall(b):
        ul=u.lower()
        if "punish" in ul or "x5secdata" in ul or "__tmd__" in ul: return u
    return "PUNISH_PAGE"
def extract_captcha(o):
    if isinstance(o,dict):
        d=o.get("data")
        if isinstance(d,dict) and d.get("url"): return d["url"]
        if o.get("url"): return o["url"]
        if "ret" in o:
            cu=captcha_url_from_text(json.dumps(o,ensure_ascii=False))
            if cu: return cu
    return None
def is_captcha_payload(x):
    if isinstance(x,str): return captcha_url_from_text(x) is not None
    if isinstance(x,dict): return bool(extract_captcha(x)) or captcha_url_from_text(json.dumps(x,ensure_ascii=False)) is not None
    return False
def server_error_of(evt):
    if not isinstance(evt,dict): return None
    if evt.get("success") is False:
        d=evt.get("data") or {}
        code=d.get("code") or evt.get("code") or evt.get("error_code") or "SERVER_ERROR"
        det=d.get("details") or d.get("message") or evt.get("details") or evt.get("message") or ""
        return QwenError(str(code),str(det),None)
    if evt.get("code") and not evt.get("choices"):
        return QwenError(str(evt.get("code")),str(evt.get("details") or evt.get("message") or ""),None)
    return None
def needs_look(t):
    low=(t or "").lower(); return any(m in low for m in LOOK_MARKERS)
def decode_data_url(u):
    m=re.match(r'data:([^;]+);base64,(.+)$',u or "",re.S)
    if not m: return None,None
    try: return base64.b64decode(m.group(2)), m.group(1)
    except Exception: return None,None
def extract_pieces(evt):
    out=[]
    for ch in evt.get("choices") or []:
        d=ch.get("delta") or {}; m=ch.get("message") or {}
        ph=(d.get("phase") or m.get("phase") or "").lower()
        for src in (d,m):
            for k in ("reasoning_content","reasoning","thinking"):
                v=src.get(k)
                if v: out.append(("think",v))
            c=src.get("content")
            if c: out.append(("think",c) if ph in THINK_PHASES else ("answer",c))
    if not out:
        for k in ("reasoning_content","reasoning"):
            v=evt.get(k)
            if v: out.append(("think",v))
        c=evt.get("content")
        if c: out.append(("answer",c))
    return out
def phase_of(evt):
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {},ch.get("message") or {}):
            p=src.get("phase")
            if p: return str(p).lower()
    return (evt.get("phase") or "").lower()
def walk_urls(o,acc):
    if isinstance(o,str): acc.extend(URL_RE.findall(o))
    elif isinstance(o,dict):
        for v in o.values(): walk_urls(v,acc)
    elif isinstance(o,list):
        for v in o: walk_urls(v,acc)
    return acc
def collect_text(evt):
    p=[]
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {},ch.get("message") or {}):
            c=src.get("content")
            if isinstance(c,str) and c.strip(): p.append(c.strip())
    for k in ("content","message","text"):
        v=evt.get(k)
        if isinstance(v,str) and v.strip(): p.append(v.strip())
    return " ".join(p)
def collect_sources(evt,acc):
    def add(l):
        if isinstance(l,list):
            for it in l:
                if isinstance(it,dict): acc.append(it)
                elif isinstance(it,str): acc.append({"url":it,"title":it})
    for ch in evt.get("choices") or []:
        for src in (ch.get("delta") or {},ch.get("message") or {}):
            ex=src.get("extra") or {}
            for k in ("web_search_info","search_info","references","citations"): add(ex.get(k))
            for k in ("web_search_info","search_info"): add(src.get(k))
    for k in ("web_search_info","search_info"): add(evt.get(k))
    add((evt.get("extra") or {}).get("web_search_info")); return acc
def media_urls_for(urls,kind):
    want=VIDEO_EXT if kind=="t2v" else IMG_EXT
    d=[u for u in urls if u.lower().split("?")[0].endswith(want)]
    if d: return d
    return [u for u in urls if any(x in u.lower() for x in ("cdn","oss","aliyuncs","qwen")) and any(e in u.lower() for e in want)]
def is_service(t): return any(m in t.lower() for m in SERVICE_MARKERS)
def guess_ext(url,ct):
    for k,e in (("mp4",".mp4"),("webm",".webm"),("mov",".mov"),("webp",".webp"),("jpeg",".jpg"),("png",".png"),("gif",".gif")):
        if k in ct or k in url: return e
    return ".bin"
def save_media(urls,kind,auto=False,folder="./media"):
    urls=list(dict.fromkeys(urls))
    if not urls: return
    if not auto:
        if input(f"Сохранить {kind}? (y/N): ").strip().lower()!="y": return
        folder=input(f"Директория ({folder}): ").strip() or folder
    os.makedirs(folder,exist_ok=True)
    for i,u in enumerate(urls,1):
        try:
            r=requests.get(u,timeout=300,verify=VERIFY,stream=True)
            if r.status_code!=200: print(f"⚠️ HTTP {r.status_code}"); continue
            p=os.path.join(folder,f"{kind}_{int(time.time())}_{i}{guess_ext(u,r.headers.get('content-type',''))}")
            with open(p,"wb") as f:
                for ch in r.iter_content(1<<16): f.write(ch)
            print(f"✅ {p}")
        except Exception as e: print(f"⚠️ {e}")
def extract_code_blocks(t):
    return [((m.group(1) or "txt").strip().lower(),m.group(2).rstrip("\n")) for m in CODE_RE.finditer(t or "") if m.group(2).strip()]
def offer_save_code(blocks,dd="./code",web_dev=False):
    if not blocks: return None
    print(f"\n📝 Код: {len(blocks)} — "+", ".join(l for l,_ in blocks))
    if web_dev:
        if input("Сохранить как веб-проект? (Y/n): ").strip().lower()=="n": return None
        folder=input(f"Папка [{dd}]: ").strip() or dd
    else:
        if input("Сохранить в файлы? (y/N): ").strip().lower()!="y": return None
        folder=input(f"Директория [{dd}]: ").strip() or dd
    os.makedirs(folder,exist_ok=True); st=int(time.time()); saved=[]
    for i,(lang,code) in enumerate(blocks,1):
        ext=LANG_EXT.get(lang,".txt")
        dn="index.html" if web_dev and lang in ("html","htm","") else ("style.css" if web_dev and lang=="css" else ("script.js" if web_dev and lang in ("js","javascript") else f"code_{st}_{i}{ext}"))
        name=input(f"Имя #{i} ({lang}) [{dn}]: ").strip() or dn
        if not os.path.splitext(name)[1]: name+=ext
        p=os.path.join(folder,name)
        try: open(p,"w",encoding="utf-8").write(code+"\n"); print(f"✅ {p}"); saved.append(p)
        except Exception as e: print(f"⚠️ {e}")
    return saved
def open_in_browser(paths):
    h=[p for p in (paths or []) if p.lower().endswith(".html")]
    if not h: return
    if input(f"Открыть {os.path.basename(h[0])}? (y/N): ").strip().lower()!="y": return
    webbrowser.open("file:///"+os.path.abspath(h[0]).replace("\\","/")); print("🌐")

PIL_OK=False
try:
    from PIL import Image,ImageDraw; PIL_OK=True
except ImportError: pass
PYAUTOGUI_OK=False
try:
    import pyautogui; PYAUTOGUI_OK=True
except ImportError: pass
HAVE_CURSOR=PIL_OK and PYAUTOGUI_OK
MSS_OK=False
try:
    import mss; MSS_OK=True
except ImportError: pass
SD_OK=False
try:
    import sounddevice as sd; import numpy as np; SD_OK=True
except ImportError: pass
SR_OK=False
try:
    import speech_recognition as sr; SR_OK=True
except ImportError: pass
TTS_OK=False
try:
    import pyttsx3; TTS_OK=True
except ImportError: pass
EDGE_OK=False
try:
    import edge_tts; EDGE_OK=True
except ImportError: pass

def capture_screen(with_cursor=True):
    if not MSS_OK: return None,"mss нет"
    try:
        with mss.MSS() as sct:
            mon=sct.monitors[1]; img=sct.grab(mon); png=mss.tools.to_png(img.rgb,img.size)
            if with_cursor and HAVE_CURSOR:
                try:
                    pil=Image.frombytes("RGB",img.size,img.rgb); dr=ImageDraw.Draw(pil)
                    cx,cy=pyautogui.position(); rx,ry=cx-mon["left"],cy-mon["top"]
                    if 0<=rx<img.size[0] and 0<=ry<img.size[1]:
                        dr.ellipse([rx-7,ry-7,rx+7,ry+7],outline="red",width=3)
                        dr.line([rx,ry-12,rx,ry+12],fill="red",width=2); dr.line([rx-12,ry,rx+12,ry],fill="red",width=2)
                    b=io.BytesIO(); pil.save(b,format="PNG"); png=b.getvalue()
                except Exception: pass
            return png,None
    except Exception as e: return None,str(e)
def compress_image(raw,max_w=1280,quality=75):
    if not PIL_OK: return raw,"image/png"
    try:
        im=Image.open(io.BytesIO(raw))
        if im.mode in ("RGBA","LA","P"):
            bg=Image.new("RGB",im.size,(255,255,255)); im=im.convert("RGBA"); bg.paste(im,mask=im.split()[-1]); im=bg
        else: im=im.convert("RGB")
        w,h=im.size
        if w>max_w: im=im.resize((max_w,int(h*max_w/w)),Image.LANCZOS)
        b=io.BytesIO(); im.save(b,format="JPEG",quality=quality,optimize=True); return b.getvalue(),"image/jpeg"
    except Exception: return raw,"image/png"
def make_image_data_url(raw,max_w=1280,quality=75):
    d,m=compress_image(raw,max_w,quality); return f"data:{m};base64,{base64.b64encode(d).decode()}"
def image_file_obj(url,name="image.jpg"):
    return {"type":"image","url":url,"name":name,"size":len(url)}
def parse_attachments(text):
    atts,rem=[],text
    for path in ATTACH_RE.findall(text):
        path=path.strip()
        if os.path.exists(path): atts.append(path); rem=rem.replace(f'"{path}"','').replace(f"'{path}",'')
        else: print(f"⚠️ не найден: {path}")
    return atts,rem.strip()

DEV_CACHE={"idx":None}
def _input_devices():
    try: di=sd.default.device[0] if sd.default.device else None
    except Exception: di=None
    devs=[]
    try:
        for i,d in enumerate(sd.query_devices()):
            if d.get("max_input_channels",0)>0: devs.append(i)
    except Exception: return []
    if di is not None and di in devs: devs.remove(di); devs.insert(0,di)
    return devs
def pick_input_device(force=-1):
    if force is not None and int(force)>=0: return int(force)
    if DEV_CACHE["idx"] is not None: return DEV_CACHE["idx"]
    devs=_input_devices()
    if not devs: return None
    best=devs[0]; bestr=-1.0
    for d in devs[:8]:
        try:
            with sd.InputStream(samplerate=16000,channels=1,dtype="float32",blocksize=4800,device=d) as s:
                peak=0.0
                for _ in range(4):
                    x,_=s.read(4800); peak=max(peak,float(np.max(np.abs(np.nan_to_num(x)))))
                if peak>bestr: bestr=peak; best=d
        except Exception: continue
    DEV_CACHE["idx"]=best
    return best
def _wav_from_frames(frames,sr_=16000):
    import wave
    arr=np.concatenate(frames,axis=0) if frames else np.zeros((0,1),dtype="float32")
    arr=np.nan_to_num(arr,nan=0.0,posinf=0.0,neginf=0.0)
    pcm=(np.clip(arr,-1,1)*32767).astype(np.int16)
    b=io.BytesIO()
    with wave.open(b,"wb") as wf: wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr_); wf.writeframes(pcm.tobytes())
    return b.getvalue()
def record_until_silence(silence_sec=3,max_sec=60,threshold=0.008,device=-1):
    if not SD_OK: return None
    dev=pick_input_device(device)
    if dev is None: return None
    sr_=16000; block=int(sr_*0.1)
    try:
        frames=[]; silent=0.0; spoke=False; start=time.time()
        with sd.InputStream(samplerate=sr_,channels=1,dtype="float32",blocksize=block,device=dev) as stream:
            noise=[]
            for _ in range(3):
                d,_=stream.read(block); noise.append(float(np.sqrt(np.mean(np.nan_to_num(d)**2))))
            thr=max(threshold,(sum(noise)/max(1,len(noise)))*2.5)
            while time.time()-start<max_sec:
                d,_=stream.read(block); d=np.nan_to_num(d)
                rms=float(np.sqrt(np.mean(d**2)))
                frames.append(d.copy())
                if rms>thr: spoke=True; silent=0.0
                elif spoke:
                    silent+=0.1
                    if silent>=silence_sec: break
        if not spoke: return None
        return _wav_from_frames(frames,sr_)
    except Exception:
        return None
def listen_text(silence_sec=3,max_sec=60,threshold=0.008,device=-1):
    wav=record_until_silence(silence_sec,max_sec,threshold,device)
    if not wav: return None
    if not SR_OK: return None
    try:
        r=sr.Recognizer()
        with sr.AudioFile(io.BytesIO(wav)) as src: audio=r.record(src)
        return r.recognize_google(audio,language="ru-RU")
    except Exception: return None
def _play_mp3(path):
    ps=('Add-Type -AssemblyName PresentationCore;$p=New-Object System.Windows.Media.MediaPlayer;'
        f'$p.Open("{path}");$p.Play();$w=0;while(-not $p.NaturalDuration.HasTimeSpan -and $w -lt 60){{Start-Sleep -Milliseconds 100;$w++}};'
        'if($p.NaturalDuration.HasTimeSpan){$e=$p.NaturalDuration.TimeSpan.TotalSeconds;while($p.Position.TotalSeconds -lt $e-0.1){Start-Sleep -Milliseconds 150}};$p.Close()')
    try: subprocess.run(["powershell","-NoProfile","-Command",ps],timeout=180,capture_output=True); return True
    except Exception: return False
def _sapi(t):
    s=t.replace("'","''")[:900]
    ps="Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"+f"$s.Speak('{s}')"
    try: subprocess.run(["powershell","-NoProfile","-Command",ps],timeout=180,capture_output=True); return True
    except Exception: return False
def speak(text,voice="ru-RU-DmitryNeural",engine="auto"):
    text=(text or "").strip()
    text=re.sub(r"```.*?```"," код. ",text,flags=re.S)
    text=text[:700]
    if not text: return
    order={"edge":["edge"],"sapi":["sapi"],"pyttsx3":["pyttsx3"]}.get(engine,["edge","sapi","pyttsx3"])
    for e in order:
        if e=="edge" and EDGE_OK:
            try:
                os.makedirs(".exec_tmp",exist_ok=True)
                mp3=os.path.join(".exec_tmp",f"tts_{int(time.time()*1000)}.mp3")
                asyncio.run(edge_tts.Communicate(text,voice).save(mp3))
                if os.path.getsize(mp3)>500 and _play_mp3(mp3): return
            except Exception: pass
        elif e=="sapi":
            if _sapi(text): return
        elif e=="pyttsx3" and TTS_OK and threading.current_thread() is threading.main_thread():
            try:
                en=pyttsx3.init(); en.setProperty("rate",175); ch=None
                for v in en.getProperty("voices"):
                    if "ru" in [str(x).lower() for x in (v.languages or [])] or "russian" in (v.name or "").lower(): ch=v.id; break
                if ch: en.setProperty("voice",ch)
                en.say(text); en.runAndWait(); en.stop(); return
            except Exception: pass
    print(f"{YELLOW}⚠ звука нет: pip install edge-tts{RESET}")

class ScreenSession:
    def __init__(self,q): self.q=q; self.running=False; self.thread=None; self.turns=0
    def start(self):
        if self.running: print("⚠ уже активен"); return
        miss=[]
        if not SD_OK: miss.append("sounddevice numpy")
        if not SR_OK: miss.append("SpeechRecognition")
        if not MSS_OK: miss.append("mss")
        if not PIL_OK: miss.append("pillow")
        if miss: print(f"❌ pip install {' '.join(miss)}"); return
        self.running=True; self.turns=0
        self.thread=threading.Thread(target=self._loop,daemon=True); self.thread.start()
        d=pick_input_device(self.q.st.get("screen_device",-1))
        print(f"{CYAN}🎙 /screen: слушаю до {self.q.st['screen_silence_sec']}с тишины (микрофон #{d}).{RESET}")
        print(f"{GRAY}Авто-скрин: по словам «посмотри/экран» или по [LOOK] от ИИ. /screen off — стоп.{RESET}")
    def stop(self):
        self.running=False
        if self.thread: self.thread.join(timeout=8)
        print(f"{CYAN}🎙 стоп ({self.turns} реплик){RESET}")
    def _loop(self):
        q=self.q
        sil=int(q.st.get("screen_silence_sec",3)); mx=int(q.st.get("screen_max_listen",60))
        thr=float(q.st.get("screen_vad_threshold",0.008)); dev=int(q.st.get("screen_device",-1))
        use_tts=bool(q.st.get("screen_tts",True)); cur=bool(q.st.get("screen_cursor",True))
        maxw=int(q.st.get("screen_max_width",1280)); qual=int(q.st.get("screen_jpeg_quality",75))
        voice=q.st.get("screen_voice"); eng=q.st.get("screen_tts_engine","auto")
        while self.running:
            try:
                if is_busy(): time.sleep(0.5); continue
                said=listen_text(sil,mx,thr,dev)
                if not said: continue
                if is_busy(): continue
                self.turns+=1
                print(f"\n{CYAN}🗣 {said}{RESET}")
                img=None
                if needs_look(said):
                    png,err=capture_screen(cur)
                    if png: img=make_image_data_url(png,maxw,qual); print(f"{GRAY}📸 ({len(img)//1024} КБ){RESET}")
                ans=q.screen_ask(said,img)
                if needs_look(ans) and img is None:
                    png,err=capture_screen(cur)
                    if png:
                        img=make_image_data_url(png,maxw,qual)
                        print(f"{GRAY}📸 ИИ попросила [LOOK] — шлю снимок{RESET}")
                        ans=q.screen_ask("Вот скриншот моего экрана сейчас. Ответь по нему.",img)
                ans=(ans or "").replace("[LOOK]","").strip()
                if ans:
                    print(f"{CYAN}🤖 {ans}{RESET}")
                    if use_tts: speak(ans,voice,eng)
                else: print(f"{YELLOW}⚠ пустой ответ{RESET}")
            except Exception as e:
                if not is_busy(): print(f"{YELLOW}⚠ screen: {str(e)[:80]}{RESET}")
                time.sleep(1)

class QwenChat:
    def __init__(self,token,cookie,st):
        self.token,self.cookie=token,cookie; self.st=st
        self.chat_id=None; self.last_id=None; self.models=[]; self.model_caps={}
        self.screen=ScreenSession(self); self._pending_ts=0; self.chat_list=[]
    @property
    def model_text(self): return self.st["model_text"]
    @property
    def thinking(self): return bool(self.st["thinking"])
    @property
    def search(self): return bool(self.st["search"])
    @property
    def web_dev(self): return bool(self.st["web_dev"])
    def persist(self):
        self.st["chat_id"]=self.chat_id; self.st["last_id"]=self.last_id
        save_settings(self.st)
    def headers(self,sse=False):
        return {"accept":"text/event-stream" if sse else "application/json, text/plain, */*",
         "accept-language":"ru-RU,ru;q=0.9","authorization":f"Bearer {self.token}","bx-v":self.st["bx_v"],
         "version":self.st["spa_version"],"cookie":self.cookie,"origin":BASE,"referer":BASE+"/","priority":"u=1, i",
         "sec-ch-ua":'"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',"sec-ch-ua-mobile":"?0",
         "sec-ch-ua-platform":'"Windows"',"sec-fetch-dest":"empty","sec-fetch-mode":"cors","sec-fetch-site":"same-origin",
         "source":"web","user-agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36",
         "x-request-id":str(uuid.uuid4())}
    def upload_image(self, raw, mime, name="img.jpg"):
        endpoints=[f"{API}/files/", f"{BASE}/api/v1/files/", f"{BASE}/api/files/upload", f"{API}/uploads/"]
        h={k:v for k,v in self.headers().items() if k.lower()!="content-type"}
        def dig(o):
            if isinstance(o,dict):
                for k in ("url","file_url","path","src"):
                    v=o.get(k)
                    if isinstance(v,str) and v.startswith("http"): return v
                for v in o.values():
                    g=dig(v)
                    if g: return g
            elif isinstance(o,list):
                for v in o:
                    g=dig(v)
                    if g: return g
            return None
        for ep in endpoints:
            try:
                r=requests.post(ep, files={"file":(name,raw,mime)}, headers=h, timeout=60, verify=VERIFY)
                if r.status_code in (200,201):
                    try: d=r.json()
                    except ValueError: continue
                    url=dig(d)
                    if url: return url
                    fid=None
                    if isinstance(d,dict):
                        fid=d.get("id")
                        if not fid and isinstance(d.get("data"),dict): fid=d["data"].get("id")
                    if fid: return f"{BASE}/api/v1/files/{fid}/content"
            except Exception:
                continue
        return None
    def build_image_files(self, sources):
        files=[]; urls=[]; ok=0
        for raw,mime,name in sources:
            u=self.upload_image(raw,mime,name)
            if u:
                files.append({"type":"image","url":u,"name":name,"size":len(raw)}); urls.append(u); ok+=1
                print(f"{GREEN}⬆ загружено на сервер: {name}{RESET}")
            else:
                du=f"data:{mime};base64,{base64.b64encode(raw).decode()}"
                files.append(image_file_obj(du,name))
                print(f"{YELLOW}⚠ загрузка {name} не удалась — шлю base64 (может не дойти){RESET}")
        return files,urls,ok
    def load_models(self):
        try:
            r=requests.get(f"{API}/models/",headers=self.headers(),timeout=30,verify=VERIFY)
            if r.status_code!=200: return []
            data=r.json()
        except Exception as e: print(f"⚠️ модели: {e}"); return []
        raw=[]
        def fl(o):
            nonlocal raw
            if isinstance(o,list) and o and isinstance(o[0],dict) and ("id" in o[0] or "name" in o[0]):
                if len(o)>len(raw): raw=o
            elif isinstance(o,dict):
                for v in o.values(): fl(v)
        fl(data); out=[]; self.model_caps={}
        for m in raw:
            if not isinstance(m,dict): continue
            mid=m.get("id") or m.get("name")
            if not mid: continue
            meta=(m.get("info") or {}).get("meta") or {}; caps=meta.get("capabilities") or m.get("capabilities") or {}
            self.model_caps[mid]={"search":bool(caps.get("search")) or meta.get("auto_search",False),
             "thinking":bool(caps.get("thinking")),"vision":bool(caps.get("vision")),"video":bool(caps.get("video")),
             "audio":bool(caps.get("audio")),"chat_types":meta.get("chat_type") or [],"mcp":meta.get("mcp") or []}
            out.append({"id":mid,"name":m.get("name") or mid})
        self.models=out; return out
    def _cap(self,mid,k): return self.model_caps.get(mid,{}).get(k,False)
    def _flags(self,mid):
        c=self.model_caps.get(mid,{}); f=""
        if c.get("vision"):f+=" 👁"
        if c.get("thinking"):f+=" 🧠"
        if c.get("video"):f+=" 🎬"
        if c.get("search"):f+=" 🔍"
        if c.get("audio"):f+=" 🎤"
        if "web_dev" in c.get("chat_types",[]): f+=" 🌐"
        return f
    def show_models(self,cur=None):
        if not self.models: self.load_models()
        if not self.models: print("⚠️ пусто"); return False
        print("\n📋 Модели:")
        for i,m in enumerate(self.models,1):
            mk="  ← текущая" if cur and m["id"]==cur else ""
            print(f"{i:>3}. {m['name']}  [{m['id']}]{self._flags(m['id'])}{mk}")
        print("  0. оставить"); return True
    def _pick(self,cur=None):
        if not self.show_models(cur): return None
        while True:
            a=input("Выбор (номер/id/часть, 0=оставить): ").strip()
            if not a: continue
            if a=="0": return cur
            if a.isdigit():
                i=int(a)-1
                if 0<=i<len(self.models): return self.models[i]["id"]
                print("⚠️ нет"); continue
            low=a.lower(); hits=[m for m in self.models if low in m["id"].lower() or low in m["name"].lower()]
            if len(hits)==1: return hits[0]["id"]
            if len(hits)>1:
                for h in hits: print(f"   {h['id']}")
                continue
            if input(f"⚠️ '{a}' нет. Поставить? (y/n): ").strip().lower()=="y": return a
    MEDIA_MARKERS={"t2i":("image","t2i","picture","photo","draw","flux","wan"),
     "t2v":("video","t2v","movie","clip","animate","wan","happy","horse","i2v")}
    def pick_media_model(self,kind):
        if not self.models: self.load_models()
        mk=self.MEDIA_MARKERS[kind]; ck="video" if kind=="t2v" else "vision"
        filt=[m for m in self.models if any(k in m["id"].lower() or k in m["name"].lower() for k in mk) or self._cap(m["id"],ck)]
        if filt:
            print(f"\n🎯 для {kind}:")
            for i,m in enumerate(filt,1): print(f"{i:>3}. {m['name']} [{m['id']}]")
            a=input("Номер/id (Enter=общий): ").strip()
            if a.isdigit() and 1<=int(a)<=len(filt): return filt[int(a)-1]["id"]
            if a: return a
        return self._pick()
    def prepare_media(self,kind):
        key="model_image" if kind=="t2i" else "model_video"; cur=self.st.get(key) or ""
        if not cur:
            cur=self.pick_media_model(kind)
            if not cur: return None,{}
            self.st[key]=cur; save_settings(self.st); print(f"🔁 {kind}: {cur}")
        params={}
        if kind=="t2v":
            mi=input(f"Модель видео [{cur}]: ").strip()
            if mi and mi!=cur: cur=mi; self.st[key]=cur; save_settings(self.st)
            dd=self.st.get("video_duration",5); di=input(f"Длительность [{dd}]: ").strip()
            du=int(di) if di.isdigit() else int(dd); self.st["video_duration"]=du; save_settings(self.st)
            params={"duration":du,"ratio":input("Соотношение [16:9]: ").strip() or "16:9"}
        else:
            mi=input(f"Модель картинок [{cur}]: ").strip()
            if mi and mi!=cur: cur=mi; self.st[key]=cur; save_settings(self.st)
            params={"ratio":input("Соотношение [1:1]: ").strip() or "1:1"}
        return cur,params
    def validate(self):
        if not self.token or not self.cookie: return False,"ключи пустые"
        try:
            r=requests.get(BASE+"/api/v1/auths/",headers=self.headers(),timeout=15,verify=VERIFY)
            if r.status_code==200:
                try:
                    d=r.json(); return True,f"пользователь: {d.get('email') or d.get('id') or 'ок'}"
                except ValueError: return False,"не JSON (WAF)"
            if r.status_code==401: return False,"токен протух (401)"
            if is_captcha_payload(r.text): return False,"WAF-капча — реши в chat.qwen.ai и /key"
            e=self.parse_error(r); return False,f"[{e.error_id}] {e.error_text}"
        except requests.exceptions.RequestException as e: return False,f"сеть: {e}"
    def parse_error(self,resp):
        status=getattr(resp,"status_code",None); eid,et="UNKNOWN",""; body=getattr(resp,"text","") or ""
        try:
            d=resp.json()
            if isinstance(d,dict):
                se=server_error_of(d)
                if se: return se
                if isinstance(d.get("error"),dict):
                    e=d["error"]; eid=e.get("code") or e.get("id") or "UNKNOWN"; et=e.get("message") or str(e)
                elif "ret" in d:
                    ret=d["ret"]; eid=ret[0] if isinstance(ret,list) and ret else "UNKNOWN"; et="; ".join(map(str,ret))
                    cu=extract_captcha(d)
                    if cu: et+=" | капча: "+cu
                elif "code" in d or "message" in d:
                    eid=str(d.get("code") or "UNKNOWN"); et=str(d.get("message") or d)
                else: et=str(d)[:300]
        except (ValueError,AttributeError):
            cu=captcha_url_from_text(body)
            if cu: et="CAPTCHA: "+(cu if cu!="PUNISH_PAGE" else MAIN_CHAT)
            else:
                et=body[:300] or "(пусто)"
                m=re.search(r'(request[_-]?id|trace[_-]?id)["\s:=]+([a-zA-Z0-9\-_]+)',body,re.I)
                if m: eid=m.group(2)
        if eid=="UNKNOWN": eid=(getattr(resp,"headers",{}) or {}).get("x-request-id","UNKNOWN")
        return QwenError(eid,et,status)
    def print_error(self,e):
        print(f"\n{'!'*60}\n❌ ОШИБКА\n   ID: {e.error_id}\n   Текст: {e.error_text}")
        if e.status: print(f"   HTTP: {e.status}")
        print("!"*60+"\n")
    def handle_captcha(self,url,require=False):
        print(f"\n{'='*60}\n🧩 КАПЧА (WAF Alibaba) — РЕШИ ВРУЧНУЮ\n{'='*60}")
        print(f"{YELLOW}ВАЖНО: punish-ссылка часто НЕ проходит. Решай капчу на ГЛАВНОЙ странице чата:{RESET}")
        print(f"{CYAN}➡ {MAIN_CHAT}{RESET}")
        if url and url!="PUNISH_PAGE":
            print(f"{GRAY}(запасная punish-ссылка:){RESET}\n{GRAY}➡ {url}{RESET}")
        print("Реши ползунок/пазл на главной. Затем возьми СВЕЖУЮ cookie:")
        print("F12 → Network → любой запрос к chat.qwen.ai → Request Headers → cookie:")
        if require:
            for _ in range(2):
                n=input("➡ Вставь СВЕЖУЮ cookie (обязательно): ").strip()
                if n: self.cookie=n; save_env(self.token,self.cookie); print("✅ Cookie обновлена."); return "ok"
                print(f"{YELLOW}Без свежей cookie не обойти — попробуй ещё раз.{RESET}")
            print(f"{YELLOW}❌ Cookie не предоставлена — стоп.{RESET}"); return "fail"
        a=input("Решил капчу? Enter=повтор со старой, или вставь свежую cookie: ").strip()
        if a: self.cookie=a; save_env(self.token,self.cookie); print("✅")
        return "ok"
    def create_chat(self,_d=0):
        mods=list(dict.fromkeys([m for m in (self.model_text,self.st.get("model_image"),self.st.get("model_video")) if m]))
        try:
            r=requests.post(f"{API}/chats/new",json={"title":"cmd","models":mods or [self.model_text],
             "chat_mode":"normal","chat_type":"t2t","timestamp":int(time.time()*1000)},
             headers=self.headers(),timeout=30,verify=VERIFY)
            if r.status_code!=200:
                if is_captcha_payload(r.text): raise CaptchaError(captcha_url_from_text(r.text) or "PUNISH_PAGE")
                raise self.parse_error(r)
            d=r.json(); cap=extract_captcha(d)
            if cap: raise CaptchaError(cap)
            cid=(d.get("data") or {}).get("id")
            if not cid: raise QwenError("NO_CHAT_ID",r.text[:200])
            self.chat_id=cid; self.last_id=None
            self.persist()
            print(f"✅ Чат: {cid} ({self.model_text})"); return True
        except CaptchaError as e:
            if _d>=2: self.print_error(QwenError("CAPTCHA_LOOP","обнови cookie /key")); return False
            if self.handle_captcha(e.url,require=(_d>=1))=="fail": return False
            return self.create_chat(_d+1)
        except QwenError as e: self.print_error(e); return False
        except requests.exceptions.RequestException as e: self.print_error(QwenError("NETWORK",str(e))); return False
    def print_last_message(self,msgs):
        if not msgs: return
        lm=msgs[-1]; role=lm.get("role","?")
        print(f"\n{CYAN}── последнее сообщение [{role}] ──{RESET}")
        print(self._msg_text(lm) or "(пусто)")
        print()
    def resume_or_create(self):
        cid=self.st.get("chat_id")
        if cid:
            try:
                r=requests.get(f"{API}/chats/{cid}",headers=self.headers(),timeout=30,verify=VERIFY)
                if r.status_code==200:
                    self.chat_id=cid
                    msgs=self._history_msgs()
                    self.last_id=(msgs[-1].get("id") or msgs[-1].get("messageId") or msgs[-1].get("fid")) if msgs else self.st.get("last_id")
                    self.persist()
                    print(f"♻️ Продолжаю чат: {cid} ({len(msgs)} сообщений)")
                    self.print_last_message(msgs)
                    return True
            except Exception:
                pass
            print(f"{YELLOW}⚠ сохранённый чат недоступен — создаю новый{RESET}")
        return self.create_chat()
    def _history_msgs(self):
        try:
            r=requests.get(f"{API}/chats/{self.chat_id}",headers=self.headers(),timeout=30,verify=VERIFY)
            if r.status_code!=200: return []
            msgs=(r.json().get("data") or {}).get("chat",{}).get("messages") or {}
            if isinstance(msgs,dict): msgs=list(msgs.values())
            msgs.sort(key=lambda m:m.get("timestamp") or 0); return msgs
        except Exception: return []
    def _msg_text(self,m):
        parts=[p["content"] for p in (m.get("content_list") or []) if p.get("content") and p.get("phase") in (None,"answer")]
        return "".join(parts) or (m.get("content") if isinstance(m.get("content"),str) else "")
    def refresh_last_id(self):
        m=self._history_msgs()
        if m:
            self.last_id=m[-1].get("id") or m[-1].get("messageId") or m[-1].get("fid")
            self.persist()
    def last_answer_after(self,ts):
        for m in reversed(self._history_msgs()):
            if (m.get("timestamp") or 0)<=ts: break
            if m.get("role")=="assistant":
                t=self._msg_text(m)
                if t: return t
        return None
    def media_from_history_after(self,ts,kind):
        for m in reversed(self._history_msgs()):
            if m.get("role")!="assistant": continue
            if (m.get("timestamp") or 0)<=ts: break
            acc=[]; walk_urls(m.get("content_list"),acc); walk_urls(m.get("content"),acc); walk_urls(m.get("extra"),acc)
            c=media_urls_for(acc,kind)
            if c: return c
        return []
    def list_chats(self):
        try:
            r=requests.get(f"{API}/chats/",params={"page":1},headers=self.headers(),timeout=30,verify=VERIFY)
            if r.status_code!=200: raise self.parse_error(r)
            data=r.json()
        except QwenError as e:
            self.print_error(e); return []
        except Exception as e:
            print(f"⚠️ чаты: {e}"); return []
        cands=[]
        def find(o):
            if isinstance(o,list):
                if o and isinstance(o[0],dict) and ("id" in o[0] or "title" in o[0]): cands.append(o)
                else:
                    for x in o: find(x)
            elif isinstance(o,dict):
                for v in o.values(): find(v)
        find(data)
        best=max(cands,key=lambda l:sum(1 for m in l if isinstance(m,dict) and m.get("id")),default=[])
        out=[]
        for m in best:
            if isinstance(m,dict) and m.get("id"):
                out.append({"id":m["id"],"title":m.get("title") or "без названия",
                            "upd":m.get("updated_at") or m.get("timestamp") or 0})
        out.sort(key=lambda x:x["upd"] or 0,reverse=True)
        self.chat_list=out
        return out
    def show_chats(self):
        lst=self.list_chats()
        if not lst: print("⚠️ чатов нет или не удалось загрузить"); return False
        print(f"\n📂 Твои чаты ({len(lst)}):")
        for i,c in enumerate(lst,1):
            upd=""
            try:
                if c["upd"]:
                    ts=c["upd"]/1000 if c["upd"]>1e12 else c["upd"]
                    upd=time.strftime("%d.%m %H:%M",time.localtime(ts))
            except Exception: pass
            star=" ★" if c["id"]==self.chat_id else ""
            print(f"{i:>3}. {c['title'][:48]}{star}  {upd}  [{c['id'][:8]}…]")
        print("Войти: /open <номер | id | часть названия>")
        return True
    def open_chat(self,sel):
        lst=self.chat_list or self.list_chats()
        if not lst: print("⚠️ нет чатов"); return False
        cid=None
        if sel.isdigit():
            i=int(sel)-1
            if 0<=i<len(lst): cid=lst[i]["id"]
            else: print("⚠️ нет такого номера"); return False
        else:
            exact=[c for c in lst if c["id"]==sel or c["id"].startswith(sel)]
            if len(exact)==1: cid=exact[0]["id"]
            else:
                low=sel.lower(); hits=[c for c in lst if low in (c["title"] or "").lower()]
                if len(hits)==1: cid=hits[0]["id"]
                elif hits:
                    print("Несколько совпадений:")
                    for h in hits: print(f"   {h['id'][:8]}…  {h['title'][:40]}")
                    return False
        if not cid: print("⚠️ чат не найден"); return False
        self.chat_id=cid; self.last_id=None
        title=next((c["title"] for c in lst if c["id"]==cid),cid[:8])
        msgs=self._history_msgs()
        print(f"\n📜 Вошёл в чат: {title}  ({len(msgs)} сообщений)")
        for m in msgs[-8:]:
            role=m.get("role","?"); txt=self._msg_text(m).replace("\n"," ")
            icon={"user":"🧑","assistant":"🤖"}.get(role,"•")
            print(f"  {icon} {role}: {txt[:110]}"+("…" if len(txt)>110 else ""))
        if msgs:
            self.last_id=msgs[-1].get("id") or msgs[-1].get("messageId") or msgs[-1].get("fid")
        self.persist()
        self.print_last_message(msgs)
        print("Продолжай писать — диалог идёт в этом чате. /new — новый чат.\n")
        return True
    def show_history(self,n=10):
        msgs=self._history_msgs()
        if not msgs: print("⚠️ история пуста"); return
        print(f"\n📜 История (последние {min(n,len(msgs))}):")
        for m in msgs[-n:]:
            role=m.get("role","?"); txt=self._msg_text(m).replace("\n"," ")
            icon={"user":"🧑","assistant":"🤖"}.get(role,"•")
            print(f"  {icon} {role}: {txt[:140]}"+("…" if len(txt)>140 else ""))
    def _stream_once(self,body):
        set_busy(True)
        res={"answer":[],"sources":[],"urls":[],"raw":[],"sbuf":[]}
        try:
            r=requests.post(f"{API}/chat/completions?chat_id={self.chat_id}",json=body,
                headers=self.headers(sse=True),stream=True,timeout=(10,600),verify=VERIFY)
            if r.status_code!=200:
                if is_captcha_payload(r.text): raise CaptchaError(captcha_url_from_text(r.text) or "PUNISH_PAGE")
                raise self.parse_error(r)
            mode=None; shown=False
            for line in r.iter_lines(decode_unicode=True):
                if not line: continue
                res["raw"].append(line)
                s=line[5:].strip() if line.startswith("data:") else line.strip()
                if not s or s=="[DONE]": continue
                try: evt=json.loads(s)
                except ValueError: continue
                se=server_error_of(evt)
                if se: raise se
                # капча только по СТРУКТУРЕ WAF-ответа (без choices), НЕ по словам в тексте модели
                if isinstance(evt,dict) and not evt.get("choices"):
                    cap=extract_captcha(evt)
                    if cap: raise CaptchaError(cap)
                    if evt.get("ret") or evt.get("error"):
                        raise self.parse_error(type("R",(),{"status_code":200,"text":s,"headers":{},"json":lambda e=evt:e})())
                collect_sources(evt,res["sources"]); ph=phase_of(evt)
                if any(k in ph for k in SEARCH_PHASES):
                    if not shown: print(f"\n{GRAY}🔍 ищу в интернете...{RESET}",flush=True); shown=True
                    t=collect_text(evt)
                    if t: res["sbuf"].append(t); print(f"{GRAY}{t}{RESET}",end="",flush=True)
                    continue
                pieces=extract_pieces(evt)
                if not pieces: res["raw"].append(s)
                for kind,txt in pieces:
                    if kind=="think":
                        if mode!="think": print(f"\n{GRAY}💭{RESET}",flush=True); mode="think"
                        print(f"{GRAY}{txt}{RESET}",end="",flush=True)
                    else:
                        if mode=="think": print(f"\n{RESET}💬 ",end="",flush=True)
                        mode="answer"; print(txt,end="",flush=True); res["answer"].append(txt)
            return res
        finally:
            set_busy(False)
    def screen_ask(self,user_text,image_url=None):
        if not self.chat_id: return ""
        ts=int(time.time()*1000); pid=self.last_id
        text=f"Ты голосовой помощник: слышишь речь и (если приложен) видишь скриншот экрана. Отвечай кратко по-русски, 1-3 предложения. Если скриншота нет и он нужен — начни ответ с [LOOK].\n\nПользователь: {user_text}"
        files=[]
        if image_url:
            raw,mime=decode_data_url(image_url)
            if raw:
                f,u,ok=self.build_image_files([(raw,mime,"screen.jpg")]); files=f
        msg={"fid":str(uuid.uuid4()),"parentId":pid,"childrenIds":[str(uuid.uuid4())],"role":"user",
         "content":text,"user_action":"chat","files":files,"timestamp":ts,"models":[self.model_text],
         "chat_type":"t2t","feature_config":{"output_schema":"phase","thinking_enabled":False},
         "extra":{"meta":{"subChatType":"t2t"}},"sub_chat_type":"t2t","parent_id":pid}
        body={"stream":True,"incremental_output":True,"chat_id":self.chat_id,"chat_mode":"normal",
         "model":self.model_text,"parent_id":pid,"messages":[msg],"timestamp":ts}
        try:
            res=self._stream_once(body)
            self.refresh_last_id(); return "".join(res["answer"]) or "".join(res["sbuf"])
        except CaptchaError:
            return ""
        except Exception:
            return ""
    def send(self,text,chat_type="t2t",_d=0,image_url=None,look_allowed=True):
        if not self.chat_id: self.print_error(QwenError("NO_CHAT","чат не создан")); return None
        maxw=int(self.st.get("screen_max_width",1280)); qual=int(self.st.get("screen_jpeg_quality",75))
        atts,clean=parse_attachments(text); media_params={}
        searching=False
        if chat_type=="t2t":
            model=self.model_text; searching=self.search
        else:
            model,media_params=self.prepare_media(chat_type)
            if not model: self.print_error(QwenError("NO_MEDIA",f"нет модели {chat_type}")); return None
        caps=self.model_caps.get(model,{})
        think_on=self.thinking and chat_type=="t2t" and bool(caps.get("thinking"))
        web_tool=self.web_dev and chat_type=="t2t"
        eff="web_dev" if web_tool else chat_type
        img_sources=[]
        for p in atts:
            try:
                raw=open(p,"rb").read()
                ext=os.path.splitext(p)[1].lower().lstrip(".")
                img_sources.append((raw,MIME_BY_EXT.get(ext,"image/png"),os.path.basename(p)))
            except Exception as e: print(f"⚠️ {p}: {e}")
        if image_url:
            raw,mime=decode_data_url(image_url)
            if raw: img_sources.append((raw,mime,"screen.jpg"))
        files=[]; up_ok=0
        if img_sources:
            files,up_urls,up_ok=self.build_image_files(img_sources)
        if chat_type=="t2t" and self.screen.running:
            clean=f"{clean}\n\n[{TEXT_HINT}]"
        ts=int(time.time()*1000); pid=self.last_id
        feat={"output_schema":"phase","thinking_enabled":bool(think_on)}
        if web_tool:
            feat["web_dev"]=True; feat["artifacts"]=True
        if searching:
            feat["search_enabled"]=True; feat["enable_search"]=True
        msg={"fid":str(uuid.uuid4()),"parentId":pid,"childrenIds":[str(uuid.uuid4())],"role":"user",
         "content":clean,"user_action":"chat" if chat_type=="t2t" else "image","files":files,
         "timestamp":ts,"models":[model],"chat_type":eff,"feature_config":feat,
         "extra":{"meta":{"subChatType":eff}},"sub_chat_type":eff,"parent_id":pid}
        if searching:
            msg["web_search"]=True; msg["enable_search"]=True
        body={"stream":True,"incremental_output":True,"chat_id":self.chat_id,
         "chat_mode":"web_dev" if web_tool else "normal",
         "model":model,"parent_id":pid,"messages":[msg],"timestamp":ts}
        if searching:
            body["enable_search"]=True; body["web_search"]=True
        if media_params:
            meta=msg["extra"]["meta"]
            for k,v in media_params.items():
                if v is not None: msg[k]=v; meta[k]=v; feat[k]=v
        if chat_type!="t2t": self._pending_ts=ts
        label={"t2t":("Qwen [🌐 web-dev]: " if web_tool else ("Qwen [🔍]: " if searching else "Qwen: ")),
         "t2i":"🎨 ","t2v":"🎬 "}[chat_type]
        print(label,end="",flush=True)
        final=""; sources=[]; urls=[]; raw=[]
        try:
            res=self._stream_once(body)
            print("\n")
            sources=res["sources"]; raw=res["raw"]
            final="".join(res["answer"]) or "".join(res["sbuf"])
            if chat_type!="t2t":
                for ln in res["raw"]:
                    urls+=media_urls_for(URL_RE.findall(ln),chat_type)
        except CaptchaError as e:
            print()
            if _d>=2: self.print_error(QwenError("CAPTCHA_LOOP","обнови cookie /key")); return None
            if self.handle_captcha(e.url,require=(_d>=1))=="fail": return None
            return self.send(text,chat_type,_d+1,image_url,look_allowed)
        except QwenError as e:
            self.print_error(e); return None
        except requests.exceptions.RequestException as e:
            self.print_error(QwenError("NETWORK",str(e))); return None
        self.refresh_last_id()
        if chat_type!="t2t":
            if not urls:
                total=int(self.st["media_wait_sec"]); print(f"⏳ жду (до {total}с)...",end="",flush=True)
                for _ in range(max(1,total//POLL_SEC)):
                    time.sleep(POLL_SEC); h=self.media_from_history_after(self._pending_ts,chat_type)
                    if h: urls=h; break
                    print(".",end="",flush=True)
                print()
            if urls:
                urls=list(dict.fromkeys(urls)); print("✅ ссылки:")
                for u in urls: print("  ",u)
                save_media(urls,"video" if chat_type=="t2v" else "image",self.st["auto_save"],self.st["media_dir"])
            else:
                if is_service(" ".join(raw)): print("❌ сервисное сообщение (кредиты/лимит)")
                else: self.print_error(QwenError("NO_URL","нет результата"))
            return urls
        if not final:
            fb=self.last_answer_after(ts)
            if fb:
                print("💬 (из истории, новый ответ):"); print(fb,"\n"); final=fb
            else:
                print("⚠️ пусто."); print("\n".join(raw[:6]) or "(ничего)")
                if img_sources and up_ok==0:
                    print(f"{YELLOW}💡 Картинки не загрузились на сервер — проверь cookie (/key) и повтори.{RESET}")
                return None
        if img_sources and needs_look(final) and up_ok==0:
            print(f"{YELLOW}💡 Модель не увидела картинку (загрузка не удалась). Обнови cookie: /key{RESET}")
        if sources:
            uniqs,seen2=[],set()
            for s in sources:
                k=s.get("url") or s.get("title") or json.dumps(s,sort_keys=True)
                if k not in seen2: seen2.add(k); uniqs.append(s)
            if uniqs:
                print("📚 источники:")
                for s in uniqs[:8]:
                    t=(s.get("title") or s.get("url") or "")[:80]; h=s.get("hostname") or ""
                    print(f"  - {t}"+(f" [{h}]" if h else ""))
        if look_allowed and chat_type=="t2t" and needs_look(final):
            print(f"{GRAY}💡 ИИ хочет увидеть экран — напиши /look чтобы прислать скриншот.{RESET}")
        blocks=extract_code_blocks(final)
        if blocks and self.st.get("save_code_ask",True):
            if web_tool:
                sv=offer_save_code(blocks,self.st.get("web_dir","./web"),web_dev=True)
                if sv: open_in_browser(sv)
            else:
                offer_save_code(blocks,self.st.get("code_dir","./code"))
        clean_final=final.replace("[LOOK]","").strip()
        if self.st.get("speak_all",True) and clean_final:
            speak(clean_final,self.st.get("screen_voice"),self.st.get("screen_tts_engine","auto"))
        return final

def settings_menu(q):
    while True:
        s=q.st
        print(f"\n{'='*58}\n⚙️ НАСТРОЙКИ\n{'='*58}")
        print(f" 1. Модель текста : {s['model_text']}")
        print(f" 2. Модель картинок: {s['model_image'] or '—'}")
        print(f" 3. Модель видео  : {s['model_video'] or '—'}")
        print(f" 4. Длит. видео   : {s['video_duration']}с")
        print(f" 5. Рассуждения   : {'вкл' if s['thinking'] else 'выкл'}")
        print(f" 6. Веб-поиск     : {'вкл' if s['search'] else 'выкл'}")
        print(f" 7. 🌐 Web-разработка (инструмент web_dev): {'вкл' if s['web_dev'] else 'выкл'}")
        print(f" 8. 🔊 Озвучка всех: {'вкл' if s['speak_all'] else 'выкл'}")
        print(f" 9. Автосохранение: {'вкл' if s['auto_save'] else 'выкл'}")
        print(f"10. Папка медиа   : {s['media_dir']}")
        print(f"11. Ожидание медиа: {s['media_wait_sec']}с")
        print(f"12. Папка кода    : {s['code_dir']}")
        print(f"13. Папка web     : {s['web_dir']}")
        print(f"14. SPA version   : {s['spa_version']}")
        print(f"15. bx-v          : {s['bx_v']}")
        print(f"{'—'*40}\n{CYAN}🎙 голос/экран{RESET}")
        print(f"16. Тишина для стопа: {s['screen_silence_sec']}с")
        print(f"17. Макс слушания : {s['screen_max_listen']}с")
        print(f"18. VAD порог     : {s['screen_vad_threshold']}")
        print(f"19. Микрофон #    : {s['screen_device']} (-1=авто)")
        print(f"20. TTS в /screen : {'вкл' if s['screen_tts'] else 'выкл'}")
        print(f"21. Курсор        : {'вкл' if s['screen_cursor'] else 'выкл'}")
        print(f"22. Макс ширина   : {s['screen_max_width']}px")
        print(f"23. JPEG качество : {s['screen_jpeg_quality']}")
        print(f"24. Голос edge    : {s['screen_voice']}")
        print(f"25. Движок TTS    : {s['screen_tts_engine']}")
        print(" 0. Выйти")
        c=input("\nПункт: ").strip()
        if c=="0" or not c: save_settings(s); return
        if c=="1":
            v=q._pick(cur=s["model_text"]); s["model_text"]=v or s["model_text"]
        elif c=="2":
            v=q._pick(cur=s["model_image"]); s["model_image"]=v if v is not None else s["model_image"]
        elif c=="3":
            v=q._pick(cur=s["model_video"]); s["model_video"]=v if v is not None else s["model_video"]
        elif c=="4":
            try: s["video_duration"]=max(1,int(input("Сек: ").strip()))
            except ValueError: pass
        elif c=="5": s["thinking"]=not s["thinking"]
        elif c=="6": s["search"]=not s["search"]
        elif c=="7": s["web_dev"]=not s["web_dev"]
        elif c=="8": s["speak_all"]=not s["speak_all"]
        elif c=="9": s["auto_save"]=not s["auto_save"]
        elif c=="10": s["media_dir"]=input("Папка: ").strip() or s["media_dir"]
        elif c=="11":
            try: s["media_wait_sec"]=max(5,int(input("Сек: ").strip()))
            except ValueError: pass
        elif c=="12": s["code_dir"]=input("Папка: ").strip() or s["code_dir"]
        elif c=="13": s["web_dir"]=input("Папка: ").strip() or s["web_dir"]
        elif c=="14": s["spa_version"]=input("version: ").strip() or s["spa_version"]
        elif c=="15": s["bx_v"]=input("bx-v: ").strip() or s["bx_v"]
        elif c=="16":
            try: s["screen_silence_sec"]=max(1,int(input("Сек: ").strip()))
            except ValueError: pass
        elif c=="17":
            try: s["screen_max_listen"]=max(5,int(input("Сек: ").strip()))
            except ValueError: pass
        elif c=="18":
            try: s["screen_vad_threshold"]=max(0.001,float(input("0.001-0.1: ").strip()))
            except ValueError: pass
        elif c=="19":
            try:
                v=int(input("Номер микрофона (-1 авто): ").strip()); s["screen_device"]=v; DEV_CACHE["idx"]=None
            except ValueError: pass
        elif c=="20": s["screen_tts"]=not s["screen_tts"]
        elif c=="21": s["screen_cursor"]=not s["screen_cursor"]
        elif c=="22":
            try: s["screen_max_width"]=max(640,int(input("px: ").strip()))
            except ValueError: pass
        elif c=="23":
            try: s["screen_jpeg_quality"]=min(95,max(40,int(input("40-95: ").strip())))
            except ValueError: pass
        elif c=="24":
            v=input("Голос: ").strip()
            if v: s["screen_voice"]=v
        elif c=="25":
            v=input("auto/edge/sapi/pyttsx3: ").strip().lower()
            if v in ("auto","edge","sapi","pyttsx3"): s["screen_tts_engine"]=v
        save_settings(s); print("💾")
def summary(q):
    s=q.st
    print(f"\n📌 текст:{s['model_text']} | 🖼:{s['model_image'] or '—'} | 🎬:{s['model_video'] or '—'}")
    print(f"   🧠:{'вкл' if s['thinking'] else 'выкл'} | 🔍:{'вкл' if s['search'] else 'выкл'} | 🌐 web_dev:{'вкл' if s['web_dev'] else 'выкл'} | 🔊:{'вкл' if s['speak_all'] else 'выкл'}")
    print(f"   🎙 тишина {s['screen_silence_sec']}с | TTS:{s['screen_tts_engine']} | чат сохраняется между запусками")

def main():
    print("="*60); print("🥬 QWEN CMD CHAT"); print("="*60)
    token,cookie=load_env(); st=load_settings(); q=QwenChat(token,cookie,st)
    if not token or not cookie: print(f"\n{ENV_FILE} пуст.")
    else: print(f"🔎 {ENV_FILE}...")
    while True:
        ok,msg=q.validate()
        if ok: print(f"✅ {msg}"); break
        print(f"❌ {msg}")
        if "капча" in msg.lower() or "waf" in msg.lower():
            print(f"{CYAN}Открой ВРУЧНУЮ {MAIN_CHAT}, реши капчу на главной, затем обнови cookie через /key.{RESET}")
        if input("Заменить ключи? (y/n): ").strip().lower()!="y": return
        q.token=input("Токен: ").strip(); q.cookie=input("Cookie: ").strip(); save_env(q.token,q.cookie)
    print("📥 модели..."); loaded=q.load_models()
    if loaded:
        print(f"✅ {len(loaded)}")
        if q.model_text not in [m["id"] for m in loaded]:
            v=q._pick(cur=q.model_text)
            if v: q.st["model_text"]=v; save_settings(q.st)
    summary(q)
    print("\n💬 чат...")
    if not q.resume_or_create(): return
    print("Команды: /settings /chats /open <n|id|часть> /history /new /model /thinking /search")
    print("         /web-developer /screen [on|off] /look [текст] /voice /say <текст>")
    print("         /video <п> /image <п> /key /exit")
    print('♻️ чат продолжается после перезагрузки | при входе показывается последнее сообщение\n')
    while True:
        try: text=input("Ты: ").strip()
        except (EOFError,KeyboardInterrupt): break
        if not text: continue
        if text=="/exit":
            if q.screen.running: q.screen.stop()
            q.persist()
            break
        if text=="/settings": settings_menu(q); summary(q); continue
        if text=="/chats": q.show_chats(); continue
        if text.startswith("/open"):
            sel=text.split(None,1)[1].strip() if " " in text else ""
            if not sel: q.show_chats()
            else: q.open_chat(sel)
            continue
        if text=="/history": q.show_history(); continue
        if text=="/thinking":
            q.st["thinking"]=not q.st["thinking"]; save_settings(q.st); print(f"🧠 {'вкл' if q.st['thinking'] else 'выкл'}"); continue
        if text=="/search":
            q.st["search"]=not q.st["search"]; save_settings(q.st); print(f"🔍 {'вкл' if q.st['search'] else 'выкл'}"); continue
        if text=="/voice":
            q.st["speak_all"]=not q.st["speak_all"]; save_settings(q.st); print(f"🔊 озвучка: {'вкл' if q.st['speak_all'] else 'выкл'}"); continue
        if text.startswith("/say"):
            t=text[4:].strip() or "Проверка звука. Я говорю!"
            speak(t,q.st.get("screen_voice"),q.st.get("screen_tts_engine","auto")); continue
        if text.lower() in ("/web-developer","/webdev","/wd"):
            q.st["web_dev"]=not q.st["web_dev"]; save_settings(q.st)
            print(f"🌐 Инструмент «Веб-разработка»: {'ВКЛ (chat_type=web_dev)' if q.st['web_dev'] else 'ВЫКЛ'}"); continue
        if text.lower().startswith("/screen"):
            a=text.split(None,1)[1].strip().lower() if " " in text else ""
            if a in ("off","stop"): q.screen.stop()
            elif a in ("on","","start"): q.screen.start()
            else: print(f"🎙 {'активен' if q.screen.running else 'выкл'} (/screen on|off)")
            continue
        if text.lower().startswith("/look"):
            rest=text.split(None,1)[1].strip() if " " in text else ""
            png,err=capture_screen(bool(q.st.get("screen_cursor",True)))
            if not png: print(f"❌ скриншот: {err}"); continue
            img=make_image_data_url(png,int(q.st.get("screen_max_width",1280)),int(q.st.get("screen_jpeg_quality",75)))
            print(f"{GRAY}📸 ({len(img)//1024} КБ) → загрузка на сервер...{RESET}")
            q.send(rest or "Посмотри на мой экран и опиши, что там.",image_url=img,look_allowed=False)
            continue
        if text=="/new": q.create_chat(); continue
        if text=="/model":
            v=q._pick(cur=q.model_text)
            if v: q.st["model_text"]=v; save_settings(q.st); print(f"🔁 {v}")
            continue
        if text.startswith("/model "):
            q.st["model_text"]=text[7:].strip(); save_settings(q.st); print(f"🔁 {q.st['model_text']}"); continue
        if text=="/key":
            q.token=input("Токен: ").strip() or q.token; q.cookie=input("Cookie: ").strip() or q.cookie
            save_env(q.token,q.cookie); ok,msg=q.validate(); print("✅" if ok else "❌",msg); continue
        if text.startswith("/video ") or text.startswith("/image "):
            kind="t2v" if text.startswith("/video ") else "t2i"
            q.send(text.split(None,1)[1].strip(),chat_type=kind); continue
        q.send(text)
    if q.screen.running: q.screen.stop()
    q.persist()
    print("До встречи! 👋")

if __name__=="__main__":
    main()
