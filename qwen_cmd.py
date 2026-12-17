# qwen_cmd.py — Qwen. Выбор языка (RU/EN) при запуске. Voice по умолчанию ВЫКЛ. Режимы нативно.
# Ctrl+C мгновенно останавливает. Реальные коды ошибок. Видео: ссылка есть — не ждём. Чат сохраняется.
# pip install requests mss sounddevice numpy pillow SpeechRecognition edge-tts pyautogui truststore
import asyncio,base64,io,json,os,re,shutil,subprocess,sys,threading,time,uuid,warnings,webbrowser,traceback
import requests,urllib3
warnings.filterwarnings("ignore",category=DeprecationWarning);warnings.filterwarnings("ignore",category=RuntimeWarning)
LANG="ru"
def L(ru,en):return ru if LANG=="ru" else en
MAIN_BUSY=False;BL=threading.Lock()
def set_busy(v):
    global MAIN_BUSY
    with BL: MAIN_BUSY=bool(v)
def is_busy():
    with BL: return MAIN_BUSY
def setup_console():
    ok=False
    if os.name=="nt":
        os.system("chcp 65001 >nul");os.system("")
        try:
            import ctypes;k=ctypes.windll.kernel32;h=k.GetStdHandle(-11);m=ctypes.c_ulong()
            if k.GetConsoleMode(h,ctypes.byref(m)):k.SetConsoleMode(h,m.value|0x0004);ok=True
        except Exception:ok=False
    else:ok=True
    try:sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    except Exception:pass
    return ok
CO=setup_console()
GRAY="\033[90m" if CO else "";RESET="\033[0m" if CO else "";YELLOW="\033[93m" if CO else ""
CYAN="\033[96m" if CO else "";GREEN="\033[92m" if CO else "";RED="\033[91m" if CO else ""
try:
    import truststore;truststore.inject_into_ssl();VERIFY=True
except ImportError:
    urllib3.disable_warnings();VERIFY=False
QB="https://chat.qwen.ai";QA=QB+"/api/v2"
ENV=".env";CFG="config.json"
THINK=("think","thinking","thinking_summary","reasoning")
SEARCH=("search","web_search","research","retrieval")
URLRE=re.compile(r'https?://[^\s<>"\'\\)]+')
CODERE=re.compile(r'```([\w+#.-]*)\r?\n(.*?)```',re.S)
ATTRE=re.compile(r'["\']([^"\']+\.(?:png|jpg|jpeg|webp|gif|bmp))["\']',re.I)
VEXT=(".mp4",".mov",".webm",".mkv",".avi");IEXT=(".png",".jpg",".jpeg",".webp",".gif",".bmp")
LOOK=("[look]","не вижу","скриншот","пришли фото","пришли скрин","no image","не прилетел","покажи экран")
SVC=("credit","кредит","подписк","subscription","insufficient","недостаточно","требуется","оформите","upgrade",
 "plan","тариф","error","failed","limit","quota","превышен","denied","forbidden","unavailable","недоступн","запрет","платн","pay","balance","баланс")
CAPM=("punish","x5secdata","__tmd__","captcha","robot","не робот","убедиться, что вы","слайдер","滑块","пазл","alibaba group","rgv587","fail_sys_user_validate")
LEXT={"python":".py","py":".py","javascript":".js","js":".js","node":".js","typescript":".ts","html":".html","htm":".html",
 "css":".css","json":".json","bash":".sh","sh":".sh","batch":".bat","powershell":".ps1","cpp":".cpp","c":".c","java":".java",
 "go":".go","rust":".rs","php":".php","rb":".rb","sql":".sql","md":".md","txt":".txt","xml":".xml","svg":".svg","yaml":".yml"}
MIME={"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","webp":"image/webp","gif":"image/gif","bmp":"image/bmp"}
DEF={"lang":"ru","model_text":"qwen3.7-plus","model_image":"","model_video":"","video_duration":5,
 "thinking":False,"search":False,"web_dev":False,"auto_save":False,"media_dir":"./media","media_wait_sec":300,
 "code_dir":"./code","web_dir":"./web","save_code_ask":True,"spa_version":"0.3.26","bx_v":"2.5.37","speak_all":False,
 "screen_silence_sec":3,"screen_max_listen":60,"screen_vad_threshold":0.008,"screen_device":-1,"screen_tts":True,
 "screen_cursor":True,"screen_max_width":1280,"screen_jpeg_quality":75,"screen_voice":"ru-RU-DmitryNeural","screen_tts_engine":"auto"}
class QErr(Exception):
    def __init__(s,e,t,st=None):s.eid,s.et,s.status=e,t,st;super().__init__(f"[{e}] {t}")
class CapErr(Exception):
    def __init__(s,u):s.url=u or "";super().__init__(s.url)
def load_env():
    d={"qt":"","qc":""}
    if os.path.exists(ENV):
        for ln in open(ENV,encoding="utf-8"):
            ln=ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k,v=ln.split("=",1);v=v.strip().strip('"');k=k.strip()
                if k=="QWEN_AUTH_TOKEN":d["qt"]=v
                elif k=="QWEN_COOKIE":d["qc"]=v
    return d
def save_env(d):
    open(ENV,"w",encoding="utf-8").write(f'QWEN_AUTH_TOKEN={d["qt"]}\nQWEN_COOKIE="{d["qc"]}"\n')
    print(f"💾 {ENV}")
def load_cfg():
    s=dict(DEF)
    if os.path.exists(CFG):
        try:s.update(json.load(open(CFG,encoding="utf-8")))
        except Exception:pass
    return s
def save_cfg(s):
    try:json.dump(s,open(CFG,"w",encoding="utf-8"),ensure_ascii=False,indent=2)
    except Exception:pass
def cap_url(b):
    if not b:return None
    low=b.lower()
    if not any(m in low for m in CAPM):return None
    for u in URLRE.findall(b):
        if any(x in u.lower() for x in ("punish","x5secdata","__tmd__")):return u
    return "PUNISH_PAGE"
def ext_cap(o):
    if isinstance(o,dict):
        d=o.get("data")
        if isinstance(d,dict) and d.get("url"):return d["url"]
        if o.get("url"):return o["url"]
        if "ret" in o:
            c=cap_url(json.dumps(o,ensure_ascii=False))
            if c:return c
    return None
def is_cap(x):
    if isinstance(x,str):return cap_url(x) is not None
    if isinstance(x,dict):return bool(ext_cap(x)) or cap_url(json.dumps(x,ensure_ascii=False)) is not None
    return False
def srv_err(e):
    if not isinstance(e,dict):return None
    if e.get("success") is False or (e.get("code") not in (None,0) and not e.get("choices")):
        d=e.get("data") or {}
        if not isinstance(d,dict):d={}
        return QErr(str(d.get("code") or e.get("code") or e.get("error_code") or "ERR"),str(d.get("details") or d.get("message") or e.get("msg") or e.get("message") or ""))
    return None
def needs_look(t):return any(m in (t or "").lower() for m in LOOK)
def dec_data(u):
    m=re.match(r'data:([^;]+);base64,(.+)$',u or "",re.S)
    if not m:return None,None
    try:return base64.b64decode(m.group(2)),m.group(1)
    except Exception:return None,None
def pieces(e):
    out=[]
    for ch in e.get("choices") or []:
        d=ch.get("delta") or {};m=ch.get("message") or {}
        ph=(d.get("phase") or m.get("phase") or "").lower()
        for s in (d,m):
            for k in ("reasoning_content","reasoning","thinking"):
                if s.get(k):out.append(("think",s[k]))
            c=s.get("content")
            if c:out.append(("think",c) if ph in THINK else ("answer",c))
    if not out:
        for k in ("reasoning_content","reasoning"):
            if e.get(k):out.append(("think",e[k]))
        if e.get("content"):out.append(("answer",e["content"]))
    return out
def phase(e):
    for ch in e.get("choices") or []:
        for s in (ch.get("delta") or {},ch.get("message") or {}):
            if s.get("phase"):return str(s["phase"]).lower()
    return (e.get("phase") or "").lower()
def walk(o,a):
    if isinstance(o,str):a.extend(URLRE.findall(o))
    elif isinstance(o,dict):
        for v in o.values():walk(v,a)
    elif isinstance(o,list):
        for v in o:walk(v,a)
    return a
def ctext(e):
    p=[]
    for ch in e.get("choices") or []:
        for s in (ch.get("delta") or {},ch.get("message") or {}):
            c=s.get("content")
            if isinstance(c,str) and c.strip():p.append(c.strip())
    for k in ("content","message","text"):
        v=e.get(k)
        if isinstance(v,str) and v.strip():p.append(v.strip())
    return " ".join(p)
def csrc(e,a):
    def add(l):
        if isinstance(l,list):
            for it in l:
                if isinstance(it,dict):a.append(it)
                elif isinstance(it,str):a.append({"url":it,"title":it})
    for ch in e.get("choices") or []:
        for s in (ch.get("delta") or {},ch.get("message") or {}):
            ex=s.get("extra") or {}
            for k in ("web_search_info","search_info","references","citations"):add(ex.get(k))
            for k in ("web_search_info","search_info"):add(s.get(k))
    for k in ("web_search_info","search_info"):add(e.get(k))
    add((e.get("extra") or {}).get("web_search_info"));return a
def murls(u,k):
    u=list(dict.fromkeys(u))
    if k=="t2v":
        good=[x for x in u if x.lower().split("?")[0].endswith(VEXT)]
        if good:return good
        return [x for x in u if not x.lower().split("?")[0].endswith(IEXT) and any(y in x.lower() for y in ("cdn","oss","aliyuncs","qwen","video"))]
    good=[x for x in u if x.lower().split("?")[0].endswith(IEXT)]
    if good:return good
    return [x for x in u if not x.lower().split("?")[0].endswith(VEXT) and any(y in x.lower() for y in ("cdn","oss","aliyuncs","qwen","image"))]
def is_svc(t):return any(m in t.lower() for m in SVC)
def gext(u,c):
    for k,e in (("mp4",".mp4"),("webm",".webm"),("mov",".mov"),("webp",".webp"),("jpeg",".jpg"),("png",".png"),("gif",".gif")):
        if k in c or k in u:return e
    return ".bin"
def save_media(u,k,auto=False,f="./media"):
    u=list(dict.fromkeys(u))
    if not u:return
    if not auto:
        if input(L(f"Сохранить {k}? (y/N): ",f"Save {k}? (y/N): ")).strip().lower()!="y":return
        f=input(L(f"Директория ({f}): ",f"Directory ({f}): ")).strip() or f
    os.makedirs(f,exist_ok=True)
    for i,x in enumerate(u,1):
        try:
            r=requests.get(x,timeout=300,verify=VERIFY,stream=True)
            if r.status_code!=200:print(f"⚠️ HTTP {r.status_code}");continue
            p=os.path.join(f,f"{k}_{int(time.time())}_{i}{gext(x,r.headers.get('content-type',''))}")
            open(p,"wb").write(r.content);print(f"✅ {p}")
        except Exception as e:print(f"⚠️ {e}")
def cblocks(t):return [((m.group(1) or "txt").strip().lower(),m.group(2).rstrip("\n")) for m in CODERE.finditer(t or "") if m.group(2).strip()]
def save_code(b,dd="./code",web=False):
    if not b:return None
    print(f"\n📝 "+L("Код: ","Code: ")+f"{len(b)} — "+", ".join(l for l,_ in b))
    if web:
        if input(L("Сохранить как веб-проект? (Y/n): ","Save as web project? (Y/n): ")).strip().lower()=="n":return None
        f=input(L(f"Папка [{dd}]: ",f"Folder [{dd}]: ")).strip() or dd
    else:
        if input(L("Сохранить в файлы? (y/N): ","Save to files? (y/N): ")).strip().lower()!="y":return None
        f=input(L(f"Директория [{dd}]: ",f"Directory [{dd}]: ")).strip() or dd
    os.makedirs(f,exist_ok=True);st=int(time.time());sv=[]
    for i,(l,c) in enumerate(b,1):
        e=LEXT.get(l,".txt")
        dn="index.html" if web and l in ("html","htm","") else ("style.css" if web and l=="css" else ("script.js" if web and l in ("js","javascript") else f"code_{st}_{i}{e}"))
        n=input(L(f"Имя #{i} ({l}) [{dn}]: ",f"Name #{i} ({l}) [{dn}]: ")).strip() or dn
        if not os.path.splitext(n)[1]:n+=e
        p=os.path.join(f,n)
        try:open(p,"w",encoding="utf-8").write(c+"\n");print(f"✅ {p}");sv.append(p)
        except Exception as ex:print(f"⚠️ {ex}")
    return sv
def open_browser(ps):
    h=[p for p in (ps or []) if p.lower().endswith(".html")]
    if not h:return
    if input(L(f"Открыть {os.path.basename(h[0])}? (y/N): ",f"Open {os.path.basename(h[0])}? (y/N): ")).strip().lower()!="y":return
    webbrowser.open("file:///"+os.path.abspath(h[0]).replace("\\","/"));print("🌐")
PIL=False
try:
    from PIL import Image,ImageDraw;PIL=True
except ImportError:pass
PAG=False
try:
    import pyautogui;PAG=True
except ImportError:pass
MSS=False
try:
    import mss;MSS=True
except ImportError:pass
SD=False
try:
    import sounddevice as sd;import numpy as np;SD=True
except ImportError:pass
SR=False
try:
    import speech_recognition as sr;SR=True
except ImportError:pass
TTS=False
try:
    import pyttsx3;TTS=True
except ImportError:pass
EDGE=False
try:
    import edge_tts;EDGE=True
except ImportError:pass
def capture(cur=True):
    if not MSS:return None,L("mss нет","mss missing")
    try:
        with mss.MSS() as s:
            mon=s.monitors[1];img=s.grab(mon);png=mss.tools.to_png(img.rgb,img.size)
            if cur and PIL and PAG:
                try:
                    pil=Image.frombytes("RGB",img.size,img.rgb);dr=ImageDraw.Draw(pil)
                    cx,cy=pyautogui.position();rx,ry=cx-mon["left"],cy-mon["top"]
                    if 0<=rx<img.size[0] and 0<=ry<img.size[1]:
                        dr.ellipse([rx-7,ry-7,rx+7,ry+7],outline="red",width=3)
                        dr.line([rx,ry-12,rx,ry+12],fill="red",width=2);dr.line([rx-12,ry,rx+12,ry],fill="red",width=2)
                    b=io.BytesIO();pil.save(b,format="PNG");png=b.getvalue()
                except Exception:pass
            return png,None
    except Exception as e:return None,str(e)
def compress(raw,mw=1280,q=75):
    if not PIL:return raw,"image/png"
    try:
        im=Image.open(io.BytesIO(raw))
        if im.mode in ("RGBA","LA","P"):
            bg=Image.new("RGB",im.size,(255,255,255));im=im.convert("RGBA");bg.paste(im,mask=im.split()[-1]);im=bg
        else:im=im.convert("RGB")
        w,h=im.size
        if w>mw:im=im.resize((mw,int(h*mw/w)),Image.LANCZOS)
        b=io.BytesIO();im.save(b,format="JPEG",quality=q,optimize=True);return b.getvalue(),"image/jpeg"
    except Exception:return raw,"image/png"
def dataurl(raw,mw=1280,q=75):
    d,m=compress(raw,mw,q);return f"data:{m};base64,{base64.b64encode(d).decode()}"
def imgfile(u,n="image.jpg"):return {"type":"image","url":u,"name":n,"size":len(u)}
def parse_att(t):
    a,rem=[],t
    for p in ATTRE.findall(t):
        p=p.strip()
        if os.path.exists(p):a.append(p);rem=rem.replace(f'"{p}"','').replace(f"'{p}",'')
        else:print(L(f"⚠️ не найден: {p}",f"⚠️ not found: {p}"))
    return a,rem.strip()
DEV={"idx":None}
def in_devs():
    try:di=sd.default.device[0] if sd.default.device else None
    except Exception:di=None
    ds=[]
    try:
        for i,d in enumerate(sd.query_devices()):
            if d.get("max_input_channels",0)>0:ds.append(i)
    except Exception:return []
    if di is not None and di in ds:ds.remove(di);ds.insert(0,di)
    return ds
def pick_dev(f=-1):
    if f is not None and int(f)>=0:return int(f)
    if DEV["idx"] is not None:return DEV["idx"]
    ds=in_devs()
    if not ds:return None
    best=ds[0];br=-1.0
    for d in ds[:8]:
        try:
            with sd.InputStream(samplerate=16000,channels=1,dtype="float32",blocksize=4800,device=d) as s:
                pk=0.0
                for _ in range(4):
                    x,_=s.read(4800);pk=max(pk,float(np.max(np.abs(np.nan_to_num(x)))))
                if pk>br:br=pk;best=d
        except Exception:continue
    DEV["idx"]=best;return best
def wav(fr,sr_=16000):
    import wave
    a=np.concatenate(fr,axis=0) if fr else np.zeros((0,1),dtype="float32")
    a=np.nan_to_num(a,nan=0.0,posinf=0.0,neginf=0.0)
    pcm=(np.clip(a,-1,1)*32767).astype(np.int16);b=io.BytesIO()
    with wave.open(b,"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr_);w.writeframes(pcm.tobytes())
    return b.getvalue()
def rec_sil(sil=3,mx=60,thr=0.008,dev=-1):
    if not SD:return None
    d=pick_dev(dev)
    if d is None:return None
    sr_=16000;blk=int(sr_*0.1)
    try:
        fr=[];sli=0.0;sp=False;st=time.time()
        with sd.InputStream(samplerate=sr_,channels=1,dtype="float32",blocksize=blk,device=d) as s:
            nz=[]
            for _ in range(3):
                x,_=s.read(blk);nz.append(float(np.sqrt(np.mean(np.nan_to_num(x)**2))))
            t=max(thr,(sum(nz)/max(1,len(nz)))*2.5)
            while time.time()-st<mx:
                x,_=s.read(blk);x=np.nan_to_num(x)
                rms=float(np.sqrt(np.mean(x**2)));fr.append(x.copy())
                if rms>t:sp=True;sli=0.0
                elif sp:
                    sli+=0.1
                    if sli>=sil:break
        return wav(fr,sr_) if sp else None
    except Exception:return None
def listen(sil=3,mx=60,thr=0.008,dev=-1):
    w=rec_sil(sil,mx,thr,dev)
    if not w or not SR:return None
    try:
        r=sr.Recognizer()
        with sr.AudioFile(io.BytesIO(w)) as s:a=r.record(s)
        return r.recognize_google(a,language=("ru-RU" if LANG=="ru" else "en-US"))
    except Exception:return None
def play_mp3(p):
    ps=('Add-Type -AssemblyName PresentationCore;$p=New-Object System.Windows.Media.MediaPlayer;'
        f'$p.Open("{p}");$p.Play();$w=0;while(-not $p.NaturalDuration.HasTimeSpan -and $w -lt 60){{Start-Sleep -Milliseconds 100;$w++}};'
        'if($p.NaturalDuration.HasTimeSpan){$e=$p.NaturalDuration.TimeSpan.TotalSeconds;while($p.Position.TotalSeconds -lt $e-0.1){Start-Sleep -Milliseconds 150}};$p.Close()')
    try:subprocess.run(["powershell","-NoProfile","-Command",ps],timeout=180,capture_output=True);return True
    except Exception:return False
def sapi(t):
    s=t.replace("'","''")[:900]
    ps="Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"+f"$s.Speak('{s}')"
    try:subprocess.run(["powershell","-NoProfile","-Command",ps],timeout=180,capture_output=True);return True
    except Exception:return False
def speak(t,voice="ru-RU-DmitryNeural",eng="auto"):
    t=re.sub(r"```.*?```",L(" код. "," code. "),(t or "").strip(),flags=re.S)[:700]
    if not t:return
    order={"edge":["edge"],"sapi":["sapi"],"pyttsx3":["pyttsx3"]}.get(eng,["edge","sapi","pyttsx3"])
    for e in order:
        if e=="edge" and EDGE:
            try:
                os.makedirs(".exec_tmp",exist_ok=True);mp=os.path.join(".exec_tmp",f"tts_{int(time.time()*1000)}.mp3")
                asyncio.run(edge_tts.Communicate(t,voice).save(mp))
                if os.path.getsize(mp)>500 and play_mp3(mp):return
            except Exception:pass
        elif e=="sapi":
            if sapi(t):return
        elif e=="pyttsx3" and TTS and threading.current_thread() is threading.main_thread():
            try:
                en=pyttsx3.init();en.setProperty("rate",175);ch=None
                for v in en.getProperty("voices"):
                    if "ru" in [str(x).lower() for x in (v.languages or [])] or "russian" in (v.name or "").lower():ch=v.id;break
                if ch:en.setProperty("voice",ch)
                en.say(t);en.runAndWait();en.stop();return
            except Exception:pass
    print(YELLOW+L("⚠ звука нет: pip install edge-tts","⚠ no audio: pip install edge-tts")+RESET)
def pp(kind,txt,state):
    if kind=="think":
        if state.get("m")!="think":print(f"\n{GRAY}💭{RESET}",flush=True);state["m"]="think"
        print(f"{GRAY}{txt}{RESET}",end="",flush=True)
    else:
        if state.get("m")=="think":print(f"\n{RESET}💬 ",end="",flush=True)
        state["m"]="answer";print(txt,end="",flush=True)
class Screen:
    def __init__(s,q):s.q=q;s.running=False;s.th=None;s.turns=0
    def start(s):
        if s.running:print(L("⚠ уже активен","⚠ already active"));return
        miss=[]
        if not SD:miss.append("sounddevice numpy")
        if not SR:miss.append("SpeechRecognition")
        if not MSS:miss.append("mss")
        if not PIL:miss.append("pillow")
        if miss:print(f"❌ pip install {' '.join(miss)}");return
        s.running=True;s.turns=0;s.th=threading.Thread(target=s._loop,daemon=True);s.th.start()
        print(CYAN+L(f"🎙 /screen: слушаю до {s.q.st['screen_silence_sec']}с тишины.",f"🎙 /screen: listening until {s.q.st['screen_silence_sec']}s silence.")+RESET+" "+L("/screen off — стоп.","/screen off — stop."))
    def stop(s):
        s.running=False
        if s.th:s.th.join(timeout=8)
        print(CYAN+L(f"🎙 стоп ({s.turns})",f"🎙 stopped ({s.turns})")+RESET)
    def _loop(s):
        q=s.q;st=q.st
        while s.running:
            try:
                if is_busy():time.sleep(0.5);continue
                said=listen(int(st["screen_silence_sec"]),int(st["screen_max_listen"]),float(st["screen_vad_threshold"]),int(st["screen_device"]))
                if not said or is_busy():continue
                s.turns+=1;print(f"\n{CYAN}🗣 {said}{RESET}")
                img=None
                if needs_look(said):
                    png,err=capture(bool(st["screen_cursor"]))
                    if png:img=dataurl(png,int(st["screen_max_width"]),int(st["screen_jpeg_quality"]))
                ans=q.ask(said,img)
                if needs_look(ans) and img is None:
                    png,err=capture(bool(st["screen_cursor"]))
                    if png:
                        img=dataurl(png,int(st["screen_max_width"]),int(st["screen_jpeg_quality"]))
                        ans=q.ask(said,img)
                ans=(ans or "").replace("[LOOK]","").strip()
                if ans:
                    print(f"{CYAN}🤖 {ans}{RESET}")
                    if st["screen_tts"]:speak(ans,st["screen_voice"],st["screen_tts_engine"])
                else:print(YELLOW+L("⚠ пусто","⚠ empty")+RESET)
            except Exception as e:
                if not is_busy():print(YELLOW+f"⚠ screen: {str(e)[:80]}"+RESET)
                time.sleep(1)
class Chat:
    def __init__(s,env,st):
        s.env=env;s.st=st
        s.qid=None;s.qlast=None
        s.qmodels=[];s.qcaps={}
        s.screen=Screen(s);s._pts=0;s.qlist=[]
    @property
    def thinking(s):return bool(s.st["thinking"])
    @property
    def search(s):return bool(s.st["search"])
    @property
    def webdev(s):return bool(s.st["web_dev"])
    def persist(s):
        s.st["q_chat"]=s.qid;s.st["q_last"]=s.qlast
        save_cfg(s.st)
    def qh(s,sse=False):
        return {"accept":"text/event-stream" if sse else "application/json, text/plain, */*","accept-language":"ru-RU,ru;q=0.9",
         "authorization":f"Bearer {s.env['qt']}","bx-v":s.st["bx_v"],"version":s.st["spa_version"],"cookie":s.env["qc"],
         "origin":QB,"referer":QB+"/","priority":"u=1, i",
         "sec-ch-ua":'"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',"sec-ch-ua-mobile":"?0","sec-ch-ua-platform":'"Windows"',
         "sec-fetch-dest":"empty","sec-fetch-mode":"cors","sec-fetch-site":"same-origin","source":"web",
         "user-agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36","x-request-id":str(uuid.uuid4())}
    def perr(s,e):
        print(f"\n{'!'*60}\n"+L("❌ ОШИБКА","❌ ERROR")+"\n"+L("   Код: ","   Code: ")+str(e.eid)+"\n"+L("   Сообщение: ","   Message: ")+str(e.et))
        if e.status:print(f"   HTTP: {e.status}")
        print("!"*60+"\n")
    def qcap(s,url,req=False):
        print(f"\n{'='*60}\n"+L("🧩 КАПЧА Qwen — РЕШИ ВРУЧНУЮ","🧩 Qwen CAPTCHA — SOLVE MANUALLY")+"\n"+'='*60)
        print(YELLOW+L("Решай на ГЛАВНОЙ странице чата:","Solve on the MAIN chat page:")+RESET+"\n"+CYAN+f"➡ {QB}/"+RESET)
        if url and url!="PUNISH_PAGE":print(f"{GRAY}➡ {url}{RESET}")
        print(L("F12 → Network → запрос к chat.qwen.ai → cookie:","F12 → Network → request to chat.qwen.ai → cookie:"))
        if req:
            for _ in range(2):
                n=input(L("➡ Свежая cookie: ","➡ Fresh cookie: ")).strip()
                if n:s.env["qc"]=n;save_env(s.env);print("✅");return "ok"
            return "fail"
        a=input(L("Решил? Enter=повтор, или вставь cookie: ","Solved? Enter=retry, or paste cookie: ")).strip()
        if a:s.env["qc"]=a;save_env(s.env);print("✅")
        return "ok"
    def dig_id(s,o):
        if isinstance(o,dict):
            for k in ("id","chat_session_id","session_id","message_id"):
                if o.get(k):return o[k]
            for v in o.values():
                g=s.dig_id(v)
                if g:return g
        elif isinstance(o,list):
            for v in o:
                g=s.dig_id(v)
                if g:return g
        return None
    def q_upload(s,raw,mime,name):
        h={k:v for k,v in s.qh().items() if k.lower()!="content-type"}
        for ep in (f"{QA}/files/",f"{QB}/api/v1/files/",f"{QB}/api/files/upload",f"{QA}/uploads/"):
            try:
                r=requests.post(ep,files={"file":(name,raw,mime)},headers=h,timeout=60,verify=VERIFY)
                if r.status_code in (200,201):
                    try:d=r.json()
                    except ValueError:continue
                    def dig(o):
                        if isinstance(o,dict):
                            for k in ("url","file_url","path","src"):
                                v=o.get(k)
                                if isinstance(v,str) and v.startswith("http"):return v
                            for v in o.values():
                                g=dig(v)
                                if g:return g
                        elif isinstance(o,list):
                            for v in o:
                                g=dig(v)
                                if g:return g
                        return None
                    u=dig(d)
                    if u:return u
                    fid=s.dig_id(d)
                    if fid:return f"{QB}/api/v1/files/{fid}/content"
            except Exception:continue
        return None
    def q_files(s,srcs):
        files=[];ok=0
        for raw,mime,name in srcs:
            u=s.q_upload(raw,mime,name)
            if u:files.append({"type":"image","url":u,"name":name,"size":len(raw)});ok+=1;print(f"{GREEN}⬆ {name}{RESET}")
            else:
                files.append(imgfile(f"data:{mime};base64,{base64.b64encode(raw).decode()}",name));print(YELLOW+f"⚠ {name} base64"+RESET)
        return files,ok
    def q_models(s):
        try:
            r=requests.get(f"{QA}/models/",headers=s.qh(),timeout=30,verify=VERIFY)
            if r.status_code!=200:return []
            data=r.json()
        except Exception as e:print(L(f"⚠️ модели: {e}",f"⚠️ models: {e}"));return []
        raw=[]
        def fl(o):
            nonlocal raw
            if isinstance(o,list) and o and isinstance(o[0],dict) and ("id" in o[0] or "name" in o[0]):
                if len(o)>len(raw):raw=o
            elif isinstance(o,dict):
                for v in o.values():fl(v)
        fl(data);out=[];s.qcaps={}
        for m in raw:
            if not isinstance(m,dict):continue
            mid=m.get("id") or m.get("name")
            if not mid:continue
            meta=(m.get("info") or {}).get("meta") or {};caps=meta.get("capabilities") or m.get("capabilities") or {}
            s.qcaps[mid]={"thinking":bool(caps.get("thinking")),"vision":bool(caps.get("vision")),"video":bool(caps.get("video")),"chat_types":meta.get("chat_type") or []}
            out.append({"id":mid,"name":m.get("name") or mid})
        s.qmodels=out;return out
    def q_new(s,_d=0):
        mods=list(dict.fromkeys([m for m in (s.st["model_text"],s.st["model_image"],s.st["model_video"]) if m]))
        try:
            r=requests.post(f"{QA}/chats/new",json={"title":"cmd","models":mods or [s.st["model_text"]],"chat_mode":"normal","chat_type":"t2t","timestamp":int(time.time()*1000)},headers=s.qh(),timeout=30,verify=VERIFY)
            if r.status_code!=200:
                if is_cap(r.text):raise CapErr(cap_url(r.text) or "PUNISH_PAGE")
                raise s.qparse(r)
            d=r.json();c=ext_cap(d)
            if c:raise CapErr(c)
            cid=(d.get("data") or {}).get("id")
            if not cid:raise QErr("NO_CHAT",r.text[:200])
            s.qid=cid;s.qlast=None;s.persist();print(L(f"✅ Qwen чат: {cid}",f"✅ Qwen chat: {cid}"));return True
        except CapErr as e:
            if _d>=2:s.perr(QErr("CAP_LOOP",L("обнови cookie /key","update cookie /key")));return False
            if s.qcap(e.url,req=(_d>=1))=="fail":return False
            return s.q_new(_d+1)
        except QErr as e:s.perr(e);return False
        except requests.exceptions.RequestException as e:s.perr(QErr("NET",str(e)));return False
    def qparse(s,r):
        body=getattr(r,"text","") or "";st=getattr(r,"status_code",None)
        try:d=r.json()
        except Exception:d=None
        if isinstance(d,dict):
            se=srv_err(d)
            if se:
                if st:se.status=st
                return se
            if isinstance(d.get("error"),dict):
                e=d["error"];return QErr(str(e.get("code") or e.get("id") or e.get("type") or st or "ERR"),str(e.get("message") or e.get("detail") or e),st)
            if isinstance(d.get("error"),str):
                return QErr(str(d.get("code") or st or "ERR"),d["error"],st)
            if d.get("detail"):
                return QErr(str(d.get("code") or st or "ERR"),str(d["detail"]),st)
            if "ret" in d:
                ret=d["ret"];return QErr(str(ret[0] if isinstance(ret,list) and ret else st or "ERR"),"; ".join(map(str,ret)),st)
            if d.get("code") or d.get("message"):
                return QErr(str(d.get("code") or st or "ERR"),str(d.get("message") or d),st)
            return QErr(str(st or "ERR"),str(d)[:300],st)
        c=cap_url(body)
        if c:return QErr("CAPTCHA",c,st)
        return QErr(str(st or "ERR"),body[:300] or L("(пусто)","(empty)"),st)
    def q_hist(s):
        try:
            r=requests.get(f"{QA}/chats/{s.qid}",headers=s.qh(),timeout=30,verify=VERIFY)
            if r.status_code!=200:return []
            m=(r.json().get("data") or {}).get("chat",{}).get("messages") or {}
            if isinstance(m,dict):m=list(m.values())
            m.sort(key=lambda x:x.get("timestamp") or 0);return m
        except Exception:return []
    def mtext(s,m):
        p=[x["content"] for x in (m.get("content_list") or []) if x.get("content") and x.get("phase") in (None,"answer")]
        return "".join(p) or (m.get("content") if isinstance(m.get("content"),str) else "")
    def q_refresh(s):
        m=s.q_hist()
        if m:s.qlast=m[-1].get("id") or m[-1].get("messageId") or m[-1].get("fid");s.persist()
    def q_stream(s,body):
        set_busy(True);res={"a":[],"src":[],"raw":[],"sb":[],"stop":False}
        try:
            r=requests.post(f"{QA}/chat/completions?chat_id={s.qid}",json=body,headers=s.qh(True),stream=True,timeout=(10,600),verify=VERIFY)
            if r.status_code!=200:
                if is_cap(r.text):raise CapErr(cap_url(r.text) or "PUNISH_PAGE")
                raise s.qparse(r)
            done=threading.Event()
            def reader():
                state={};shown=False
                try:
                    for ln in r.iter_lines(decode_unicode=True):
                        if res["stop"]:break
                        if not ln:continue
                        res["raw"].append(ln)
                        t=ln[5:].strip() if ln.startswith("data:") else ln.strip()
                        if not t or t=="[DONE]":continue
                        try:e=json.loads(t)
                        except ValueError:continue
                        se=srv_err(e)
                        if se:res["err"]=se;break
                        if isinstance(e,dict) and not e.get("choices"):
                            c=ext_cap(e)
                            if c:res["cap"]=c;break
                            if e.get("ret") or e.get("error"):
                                res["err"]=s.qparse(type("R",(),{"status_code":200,"text":t,"headers":{},"json":lambda x=e:x})());break
                        csrc(e,res["src"]);ph=phase(e)
                        if any(k in ph for k in SEARCH):
                            if not shown:print(f"\n{GRAY}"+L("🔍 ищу...","🔍 searching...")+RESET,flush=True);shown=True
                            tx=ctext(e)
                            if tx:res["sb"].append(tx);print(f"{GRAY}{tx}{RESET}",end="",flush=True)
                            continue
                        pc=pieces(e)
                        if not pc:res["raw"].append(t)
                        for k,tx in pc:
                            pp(k,tx,state)
                            if k=="answer":res["a"].append(tx)
                except Exception:
                    pass
                finally:
                    done.set()
            th=threading.Thread(target=reader,daemon=True);th.start()
            try:
                while not done.is_set():
                    time.sleep(0.1)
            except KeyboardInterrupt:
                res["stop"]=True
                try:r.close()
                except Exception:pass
                done.wait(timeout=3)
            if res.get("cap"):raise CapErr(res["cap"])
            if res.get("err"):raise res["err"]
            return res
        finally:
            set_busy(False)
    def send(s,text,ctype="t2t",_d=0,image_url=None,look_ok=True,quiet=False):
        if not s.qid:
            if not s.q_new():return None
        atts,clean=parse_att(text);mp={}
        searching=False
        if ctype=="t2t":model=s.st["model_text"];searching=s.search
        else:
            model,mp=s.prepare_media(ctype)
            if not model:s.perr(QErr("NO_MEDIA",ctype));return None
        caps=s.qcaps.get(model,{})
        think=s.thinking and ctype=="t2t" and bool(caps.get("thinking"))
        web=s.webdev and ctype=="t2t";eff="web_dev" if web else ctype
        srcs=[]
        for p in atts:
            try:srcs.append((open(p,"rb").read(),MIME.get(os.path.splitext(p)[1].lower().lstrip("."),"image/png"),os.path.basename(p)))
            except Exception as e:print(f"⚠️ {p}: {e}")
        if image_url:
            raw,mime=dec_data(image_url)
            if raw:srcs.append((raw,mime,"screen.jpg"))
        files=[];upok=0
        if srcs:files,upok=s.q_files(srcs)
        ts=int(time.time()*1000);pid=s.qlast
        feat={"output_schema":"phase","thinking_enabled":bool(think)}
        if web:feat["web_dev"]=True;feat["artifacts"]=True
        if searching:feat["search_enabled"]=True;feat["enable_search"]=True
        msg={"fid":str(uuid.uuid4()),"parentId":pid,"childrenIds":[str(uuid.uuid4())],"role":"user","content":clean,
         "user_action":"chat" if ctype=="t2t" else "image","files":files,"timestamp":ts,"models":[model],"chat_type":eff,
         "feature_config":feat,"extra":{"meta":{"subChatType":eff}},"sub_chat_type":eff,"parent_id":pid}
        if searching:msg["web_search"]=True;msg["enable_search"]=True
        body={"stream":True,"incremental_output":True,"chat_id":s.qid,"chat_mode":"web_dev" if web else "normal",
         "model":model,"parent_id":pid,"messages":[msg],"timestamp":ts}
        if searching:body["enable_search"]=True;body["web_search"]=True
        if mp:
            meta=msg["extra"]["meta"]
            for k,v in mp.items():
                if v is not None:msg[k]=v;meta[k]=v;feat[k]=v
        if ctype!="t2t":s._pts=ts
        if not quiet:
            lab={"t2t":("Qwen [🌐]: " if web else ("Qwen [🔍]: " if searching else "Qwen: ")),"t2i":"🎨 ","t2v":"🎬 "}[ctype]
            print(lab,end="",flush=True)
        final="";src=[];urls=[];raw=[];stop=False
        try:
            res=s.q_stream(body)
            if not quiet:print("\n")
            stop=bool(res["stop"])
            if stop and not quiet:print(YELLOW+L("⏹ остановлено (Ctrl+C)","⏹ stopped (Ctrl+C)")+RESET)
            src=res["src"];raw=res["raw"];final="".join(res["a"]) or "".join(res["sb"])
            if ctype!="t2t":
                for ln in raw:urls+=murls(URLRE.findall(ln),ctype)
        except CapErr as e:
            if not quiet:print()
            if _d>=2:s.perr(QErr("CAP_LOOP",L("обнови cookie /key","update cookie /key")));return None
            if s.qcap(e.url,req=(_d>=1))=="fail":return None
            return s.send(text,ctype,_d+1,image_url,look_ok,quiet)
        except QErr as e:
            if not quiet:s.perr(e)
            return None
        except requests.exceptions.RequestException as e:
            if not quiet:s.perr(QErr("NET",str(e)))
            return None
        s.q_refresh()
        if ctype!="t2t":
            urls=list(dict.fromkeys(urls))
            if not urls and not stop:
                h=s.q_media_last(ctype)
                if h:urls=h
            if not urls and not stop:
                tot=int(s.st["media_wait_sec"]);print(L(f"⏳ жду (до {tot}с)...",f"⏳ waiting (up to {tot}s)..."),end="",flush=True)
                try:
                    for _ in range(max(1,tot//5)):
                        time.sleep(5)
                        h=s.q_media_last(ctype)
                        if h:urls=h;break
                        print(".",end="",flush=True)
                except KeyboardInterrupt:stop=True;print(f"\n{YELLOW}⏹{RESET}")
                print()
            if urls:
                urls=list(dict.fromkeys(urls));print(L("✅ ссылки:","✅ links:"))
                for u in urls:print("  ",u)
                save_media(urls,"video" if ctype=="t2v" else "image",s.st["auto_save"],s.st["media_dir"])
            elif not stop:
                if is_svc(" ".join(raw)):print(L("❌ сервисное сообщение","❌ service message"))
                else:s.perr(QErr("NO_URL",L("нет результата","no result")))
            return urls
        if not final:
            fb=s.q_last_after(ts)
            if fb:
                if not quiet:print(L("💬 (из истории):","💬 (from history):"));print(fb,"\n")
                final=fb
            else:
                if not quiet and not stop:print(L("⚠️ пусто.","⚠️ empty."));print("\n".join(raw[:6]) or "")
                return None
        if not quiet:
            if src:
                uq=[];seen=set()
                for x in src:
                    k=x.get("url") or x.get("title") or json.dumps(x,sort_keys=True)
                    if k not in seen:seen.add(k);uq.append(x)
                if uq:
                    print(L("📚 источники:","📚 sources:"))
                    for x in uq[:8]:print("  -",(x.get("title") or x.get("url") or "")[:80])
            if look_ok and needs_look(final) and not stop:print(GRAY+L("💡 /look чтобы прислать скриншот","💡 /look to send a screenshot")+RESET)
            b=cblocks(final)
            if b and s.st["save_code_ask"] and not stop:
                if web:
                    sv=save_code(b,s.st["web_dir"],True)
                    if sv:open_browser(sv)
                else:save_code(b,s.st["code_dir"])
            cf=final.replace("[LOOK]","").strip()
            if s.st["speak_all"] and cf and not stop:speak(cf,s.st["screen_voice"],s.st["screen_tts_engine"])
        return final
    def ask(s,text,image_url=None):
        return s.send(text,"t2t",0,image_url,False,quiet=True) or ""
    def q_last_after(s,ts):
        for m in reversed(s.q_hist()):
            if (m.get("timestamp") or 0)<=ts:break
            if m.get("role")=="assistant":
                t=s.mtext(m)
                if t:return t
        return None
    def q_media_last(s,k):
        for m in reversed(s.q_hist()):
            if m.get("role")=="assistant":
                a=[];walk(m.get("content_list"),a);walk(m.get("content"),a);walk(m.get("extra"),a)
                return murls(a,k)
        return []
    def prepare_media(s,k):
        key="model_image" if k=="t2i" else "model_video";cur=s.st.get(key) or ""
        if not cur:
            cur=s.pick_model(media=k)
            if not cur:return None,{}
            s.st[key]=cur;save_cfg(s.st)
        par={}
        if k=="t2v":
            mi=input(L(f"Модель видео [{cur}]: ",f"Video model [{cur}]: ")).strip()
            if mi and mi!=cur:cur=mi;s.st[key]=cur;save_cfg(s.st)
            dd=s.st["video_duration"];di=input(L(f"Длительность [{dd}]: ",f"Duration [{dd}]: ")).strip()
            du=int(di) if di.isdigit() else int(dd);s.st["video_duration"]=du;save_cfg(s.st)
            par={"duration":du,"ratio":input(L("Соотношение [16:9]: ","Aspect [16:9]: ")).strip() or "16:9"}
        else:
            mi=input(L(f"Модель картинок [{cur}]: ",f"Image model [{cur}]: ")).strip()
            if mi and mi!=cur:cur=mi;s.st[key]=cur;save_cfg(s.st)
            par={"ratio":input(L("Соотношение [1:1]: ","Aspect [1:1]: ")).strip() or "1:1"}
        return cur,par
    def pick_model(s,cur=None,media=None):
        if not s.qmodels:s.q_models()
        pool=[m["id"] for m in s.qmodels]
        if media:
            mk=("image","t2i","wan","flux") if media=="t2i" else ("video","t2v","wan","happy")
            pool=[m for m in pool if any(x in m.lower() for x in mk)] or pool
        print("\n📋 "+L("Модели:","Models:"))
        for i,m in enumerate(pool,1):print(f"{i:>3}. {m}"+("  ←" if m==cur else ""))
        print("  0. "+L("оставить","keep"))
        while True:
            a=input(L("Выбор: ","Choice: ")).strip()
            if not a:continue
            if a=="0":return cur
            if a.isdigit():
                i=int(a)-1
                if 0<=i<len(pool):return pool[i]
                continue
            hit=[m for m in pool if a.lower() in m.lower()]
            if len(hit)==1:return hit[0]
            if hit:
                for h in hit:print("  ",h)
                continue
            if input(L(f"'{a}' нет. Поставить? (y/n): ",f"'{a}' not found. Set anyway? (y/n): ")).strip().lower()=="y":return a
    def list_chats(s):
        try:
            r=requests.get(f"{QA}/chats/",params={"page":1},headers=s.qh(),timeout=30,verify=VERIFY)
            if r.status_code!=200:raise s.qparse(r)
            data=r.json()
        except QErr as e:s.perr(e);return []
        except Exception as e:print(f"⚠️ {e}");return []
        cands=[]
        def find(o):
            if isinstance(o,list):
                if o and isinstance(o[0],dict) and ("id" in o[0] or "title" in o[0]):cands.append(o)
                else:
                    for x in o:find(x)
            elif isinstance(o,dict):
                for v in o.values():find(v)
        find(data)
        best=max(cands,key=lambda l:sum(1 for m in l if isinstance(m,dict) and m.get("id")),default=[])
        out=[{"id":m["id"],"title":m.get("title") or L("без названия","untitled"),"upd":m.get("updated_at") or m.get("timestamp") or 0} for m in best if isinstance(m,dict) and m.get("id")]
        out.sort(key=lambda x:x["upd"] or 0,reverse=True);s.qlist=out;return out
    def show_chats(s):
        lst=s.list_chats()
        if not lst:print(L("⚠️ чатов нет","⚠️ no chats"));return False
        print(f"\n📂 "+L("Чаты","Chats")+f" ({len(lst)}):")
        for i,c in enumerate(lst,1):
            upd=""
            try:
                if c["upd"]:
                    t=c["upd"]/1000 if c["upd"]>1e12 else c["upd"];upd=time.strftime("%d.%m %H:%M",time.localtime(t))
            except Exception:pass
            print(f"{i:>3}. {c['title'][:48]}{' 📍' if c['id']==s.qid else ''}  {upd}  [{c['id'][:8]}…]")
        print(L("/open <номер|id|часть>","/open <number|id|part>"))
        return True
    def open_chat(s,sel):
        lst=s.qlist or s.list_chats()
        if not lst:print(L("⚠️ нет чатов","⚠️ no chats"));return False
        cid=None
        if sel.isdigit():
            i=int(sel)-1
            if 0<=i<len(lst):cid=lst[i]["id"]
        else:
            ex=[c for c in lst if c["id"]==sel or c["id"].startswith(sel)]
            if len(ex)==1:cid=ex[0]["id"]
            else:
                hit=[c for c in lst if sel.lower() in (c["title"] or "").lower()]
                if len(hit)==1:cid=hit[0]["id"]
                elif hit:
                    for h in hit:print("  ",h["id"][:8],h["title"][:40])
                    return False
        if not cid:print(L("⚠️ не найден","⚠️ not found"));return False
        s.qid=cid;s.qlast=None
        msgs=s.q_hist()
        title=next((c["title"] for c in lst if c["id"]==cid),cid[:8])
        print(f"\n📜 "+L("Вошёл:","Opened:")+f" {title} ({len(msgs)} "+L("сообщ.","msgs")+")")
        for m in msgs[-8:]:
            role=m.get("role","?");tx=s.mtext(m).replace("\n"," ")
            print(f"  {'🧑' if role=='user' else '🤖'} {role}: {tx[:110]}")
        if msgs:
            last=msgs[-1];s.qlast=last.get("id") or last.get("messageId") or last.get("fid")
        s.persist();s.show_last(msgs)
        print(L("Пиши — диалог в этом чате. /new — новый.","Type — dialog continues here. /new — new chat.")+"\n")
        return True
    def show_last(s,msgs):
        if not msgs:return
        m=msgs[-1];role=m.get("role","?")
        tx=s.mtext(m)
        print(f"\n{CYAN}── "+L("последнее","last")+f" [{role}] ──{RESET}\n{tx or L('(пусто)','(empty)')}\n")
    def show_history(s,n=10):
        msgs=s.q_hist()
        if not msgs:print(L("⚠️ пусто","⚠️ empty"));return
        print(f"\n📜 "+L("последние","last")+f" {min(n,len(msgs))}:")
        for m in msgs[-n:]:
            role=m.get("role","?");tx=s.mtext(m).replace("\n"," ")[:140]
            print(f"  {'🧑' if role=='user' else '🤖'} {role}: {tx}")
    def resume(s):
        cid=s.st.get("q_chat")
        if cid:
            try:
                r=requests.get(f"{QA}/chats/{cid}",headers=s.qh(),timeout=30,verify=VERIFY)
                if r.status_code==200:
                    s.qid=cid;m=s.q_hist()
                    s.qlast=(m[-1].get("id") or m[-1].get("messageId") or m[-1].get("fid")) if m else s.st.get("q_last")
                    s.persist();print(L(f"♻️ Qwen чат: {cid} ({len(m)} сообщ.)",f"♻️ Qwen chat: {cid} ({len(m)} msgs)"));s.show_last(m);return True
                else:
                    e=s.qparse(r);print(YELLOW+L(f"⚠ сохранённый чат недоступен: HTTP {r.status_code} [{e.eid}] {e.et} — создаю новый",f"⚠ saved chat unavailable: HTTP {r.status_code} [{e.eid}] {e.et} — creating new")+RESET)
            except Exception:pass
        return s.q_new()
    def validate(s):
        if not s.env["qt"] or not s.env["qc"]:return False,L("нет Qwen ключей (/key)","no Qwen keys (/key)")
        try:
            r=requests.get(QB+"/api/v1/auths/",headers=s.qh(),timeout=15,verify=VERIFY)
            if r.status_code==200:
                try:d=r.json();return True,f"user: {d.get('email') or d.get('id') or 'ok'}"
                except ValueError:return False,L("не JSON (WAF)","not JSON (WAF)")
            e=s.qparse(r)
            hint=""
            if r.status_code==401:hint=L(" → токен протух, обнови через /key"," → token expired, update via /key")
            elif r.status_code==403:hint=L(" → доступ запрещён/капча, обнови cookie через /key"," → forbidden/captcha, update cookie via /key")
            return False,f"HTTP {r.status_code} | "+L("код=","code=")+f"{e.eid} | {e.et}{hint}"
        except requests.exceptions.RequestException as e:return False,L(f"сеть: {e}",f"network: {e}")
def settings_menu(q):
    while True:
        s=q.st
        on=L("вкл","on");off=L("выкл","off")
        print(f"\n{'='*58}\n⚙️ "+L("НАСТРОЙКИ","SETTINGS")+"\n"+'='*58)
        print(f" 1. "+L("Модель текста","Text model")+f" : {s['model_text']}")
        print(f" 2. "+L("Модель картинок","Image model")+f": {s['model_image'] or '—'}")
        print(f" 3. "+L("Модель видео","Video model")+f"  : {s['model_video'] or '—'}")
        print(f" 4. "+L("Длит. видео","Video duration")+f"   : {s['video_duration']}s")
        print(f" 5. "+L("Рассуждения","Thinking")+f"   : {on if s['thinking'] else off}")
        print(f" 6. "+L("Веб-поиск","Web search")+f"     : {on if s['search'] else off}")
        print(f" 7. 🌐 Web-dev    : {on if s['web_dev'] else off}")
        print(f" 8. 🔊 "+L("Озвучка","Voice")+f"    : {on if s['speak_all'] else off}")
        print(f" 9. "+L("Автосохранение","Auto-save")+f": {on if s['auto_save'] else off}")
        print(f"10. "+L("Папка медиа","Media folder")+f"   : {s['media_dir']}")
        print(f"11. "+L("Ожидание медиа","Media wait")+f": {s['media_wait_sec']}s")
        print(f"12. "+L("Папка кода","Code folder")+f"    : {s['code_dir']}")
        print(f"13. "+L("Папка web","Web folder")+f"     : {s['web_dir']}")
        print(f"14. SPA version   : {s['spa_version']}")
        print(f"15. bx-v          : {s['bx_v']}")
        print(f"16. "+L("Язык","Language")+f"        : {s['lang']}")
        print(f"{'—'*40}\n{CYAN}🎙 "+L("экран","screen")+RESET)
        print(f"17. "+L("Тишина стопа","Silence stop")+f"  : {s['screen_silence_sec']}s")
        print(f"18. "+L("Макс слушания","Max listen")+f" : {s['screen_max_listen']}s")
        print(f"19. VAD "+L("порог","threshold")+f"     : {s['screen_vad_threshold']}")
        print(f"20. "+L("Микрофон #","Mic #")+f"    : {s['screen_device']}")
        print(f"21. TTS /screen   : {on if s['screen_tts'] else off}")
        print(f"22. "+L("Курсор","Cursor")+f"        : {on if s['screen_cursor'] else off}")
        print(f"23. "+L("Макс ширина","Max width")+f"   : {s['screen_max_width']}px")
        print(f"24. JPEG "+L("качество","quality")+f" : {s['screen_jpeg_quality']}")
        print(f"25. "+L("Голос edge","Edge voice")+f"    : {s['screen_voice']}")
        print(f"26. "+L("Движок TTS","TTS engine")+f"    : {s['screen_tts_engine']}")
        print(" 0. "+L("Выйти","Exit"))
        c=input("\n"+L("Пункт: ","Item: ")).strip()
        if c in ("0",""):save_cfg(s);return
        if c=="1":
            v=q.pick_model(cur=s["model_text"]);s["model_text"]=v or s["model_text"]
        elif c=="2":
            v=q.pick_model(cur=s["model_image"],media="t2i");s["model_image"]=v or s["model_image"]
        elif c=="3":
            v=q.pick_model(cur=s["model_video"],media="t2v");s["model_video"]=v or s["model_video"]
        elif c=="4":
            try:s["video_duration"]=max(1,int(input(L("Сек: ","Sec: ")).strip()))
            except ValueError:pass
        elif c=="5":s["thinking"]=not s["thinking"]
        elif c=="6":s["search"]=not s["search"]
        elif c=="7":s["web_dev"]=not s["web_dev"]
        elif c=="8":s["speak_all"]=not s["speak_all"]
        elif c=="9":s["auto_save"]=not s["auto_save"]
        elif c=="10":s["media_dir"]=input(L("Папка: ","Folder: ")).strip() or s["media_dir"]
        elif c=="11":
            try:s["media_wait_sec"]=max(5,int(input(L("Сек: ","Sec: ")).strip()))
            except ValueError:pass
        elif c=="12":s["code_dir"]=input(L("Папка: ","Folder: ")).strip() or s["code_dir"]
        elif c=="13":s["web_dir"]=input(L("Папка: ","Folder: ")).strip() or s["web_dir"]
        elif c=="14":s["spa_version"]=input("version: ").strip() or s["spa_version"]
        elif c=="15":s["bx_v"]=input("bx-v: ").strip() or s["bx_v"]
        elif c=="16":
            v=input("ru/en: ").strip().lower()
            if v in ("ru","en"):
                s["lang"]=v
                global LANG;LANG=v
        elif c=="17":
            try:s["screen_silence_sec"]=max(1,int(input(L("Сек: ","Sec: ")).strip()))
            except ValueError:pass
        elif c=="18":
            try:s["screen_max_listen"]=max(5,int(input(L("Сек: ","Sec: ")).strip()))
            except ValueError:pass
        elif c=="19":
            try:s["screen_vad_threshold"]=max(0.001,float(input("0.001-0.1: ").strip()))
            except ValueError:pass
        elif c=="20":
            try:s["screen_device"]=int(input(L("Номер (-1 авто): ","Number (-1 auto): ")).strip());DEV["idx"]=None
            except ValueError:pass
        elif c=="21":s["screen_tts"]=not s["screen_tts"]
        elif c=="22":s["screen_cursor"]=not s["screen_cursor"]
        elif c=="23":
            try:s["screen_max_width"]=max(640,int(input("px: ").strip()))
            except ValueError:pass
        elif c=="24":
            try:s["screen_jpeg_quality"]=min(95,max(40,int(input("40-95: ").strip())))
            except ValueError:pass
        elif c=="25":
            v=input(L("Голос: ","Voice: ")).strip()
            if v:s["screen_voice"]=v
        elif c=="26":
            v=input("auto/edge/sapi/pyttsx3: ").strip().lower()
            if v in ("auto","edge","sapi","pyttsx3"):s["screen_tts_engine"]=v
        save_cfg(s);print("💾")
def summary(q):
    s=q.st
    on=L("вкл","on");off=L("выкл","off")
    print(f"\n📌 "+L("модель","model")+f":{s['model_text']} | 🖼:{s['model_image'] or '—'} | 🎬:{s['model_video'] or '—'}")
    print(f"   🧠:{on if s['thinking'] else off} | 🔍:{on if s['search'] else off} | 🌐:{on if s['web_dev'] else off} | 🔊:{on if s['speak_all'] else off} | Ctrl+C="+L("стоп","stop"))
def choose_lang(st):
    global LANG
    print("\n🌐 Language / Язык:")
    print("  1) Русский")
    print("  2) English")
    print(f"  Enter = {st.get('lang','ru')}")
    c=input(">>> ").strip()
    if c=="1":st["lang"]="ru"
    elif c=="2":st["lang"]="en"
    LANG=st.get("lang","ru")
    save_cfg(st)
def main():
    global LANG
    print("="*60);print("🥬 QWEN CMD CHAT");print("="*60)
    env=load_env();st=load_cfg()
    LANG=st.get("lang","ru")
    choose_lang(st)
    q=Chat(env,st)
    while True:
        try:ok,msg=q.validate()
        except Exception:
            traceback.print_exc();ok,msg=False,L("краш validate","validate crash")
        if ok:print(f"✅ {msg}");break
        print(f"❌ {msg}")
        if input(L("Ввести/обновить ключи? (y/n): ","Enter/update keys? (y/n): ")).strip().lower()!="y":return
        env["qt"]=input("QWEN_AUTH_TOKEN: ").strip() or env["qt"]
        env["qc"]=input("QWEN_COOKIE: ").strip() or env["qc"]
        save_env(env)
    print(L("📥 модели...","📥 models..."))
    try:q.q_models()
    except Exception:traceback.print_exc()
    summary(q)
    print("\n💬 "+L("чат...","chat..."))
    try:okres=q.resume()
    except Exception:
        traceback.print_exc();okres=False
    if not okres:
        input("\n"+L("Enter чтобы выйти...","Enter to exit..."));return
    print(L("Команды: /settings /chats /open /history /new /model /thinking /search",
            "Commands: /settings /chats /open /history /new /model /thinking /search"))
    print("         /web-developer /screen [on|off] /look /voice /say /video /image /key /exit\n")
    while True:
        try:text=input(L("Ты: ","You: ")).strip()
        except (EOFError,KeyboardInterrupt):print();break
        if not text:continue
        if text=="/exit":
            if q.screen.running:q.screen.stop()
            q.persist();break
        if text=="/settings":settings_menu(q);summary(q);continue
        if text=="/chats":q.show_chats();continue
        if text.startswith("/open"):
            sel=text.split(None,1)[1].strip() if " " in text else ""
            if not sel:q.show_chats()
            else:q.open_chat(sel)
            continue
        if text=="/history":q.show_history();continue
        if text=="/thinking":
            q.st["thinking"]=not q.st["thinking"];save_cfg(q.st);print(f"🧠 {L('вкл' if q.st['thinking'] else 'выкл','on' if q.st['thinking'] else 'off')}");continue
        if text=="/search":
            q.st["search"]=not q.st["search"];save_cfg(q.st);print(f"🔍 {L('вкл' if q.st['search'] else 'выкл','on' if q.st['search'] else 'off')}");continue
        if text=="/voice":
            q.st["speak_all"]=not q.st["speak_all"];save_cfg(q.st);print(f"🔊 {L('вкл' if q.st['speak_all'] else 'выкл','on' if q.st['speak_all'] else 'off')}");continue
        if text.startswith("/say"):
            speak(text[4:].strip() or L("Проверка звука.","Sound check."),q.st["screen_voice"],q.st["screen_tts_engine"]);continue
        if text.lower() in ("/web-developer","/webdev","/wd"):
            q.st["web_dev"]=not q.st["web_dev"];save_cfg(q.st);print(f"🌐 {L('ВКЛ' if q.st['web_dev'] else 'ВЫКЛ','ON' if q.st['web_dev'] else 'OFF')}");continue
        if text.lower().startswith("/screen"):
            a=text.split(None,1)[1].strip().lower() if " " in text else ""
            if a in ("off","stop"):q.screen.stop()
            elif a in ("on","","start"):q.screen.start()
            else:print(f"🎙 {L('активен' if q.screen.running else 'выкл','active' if q.screen.running else 'off')}")
            continue
        if text.lower().startswith("/look"):
            rest=text.split(None,1)[1].strip() if " " in text else ""
            png,err=capture(bool(q.st["screen_cursor"]))
            if not png:print(f"❌ {err}");continue
            img=dataurl(png,int(q.st["screen_max_width"]),int(q.st["screen_jpeg_quality"]))
            print(f"{GRAY}📸 ({len(img)//1024} KB){RESET}")
            try:q.send(rest or L("Посмотри на мой экран и опиши.","Look at my screen and describe."),image_url=img,look_ok=False)
            except KeyboardInterrupt:print(f"\n{YELLOW}⏹{RESET}")
            continue
        if text=="/new":q.q_new();continue
        if text=="/model":
            v=q.pick_model(cur=q.st["model_text"])
            if v:q.st["model_text"]=v;save_cfg(q.st);print(f"🔁 {v}")
            continue
        if text.startswith("/model "):
            q.st["model_text"]=text[7:].strip();save_cfg(q.st);print(f"🔁 {q.st['model_text']}");continue
        if text=="/key":
            env["qt"]=input("QWEN_AUTH_TOKEN: ").strip() or env["qt"]
            env["qc"]=input("QWEN_COOKIE: ").strip() or env["qc"]
            save_env(env)
            try:ok,msg=q.validate()
            except Exception:ok,msg=False,L("краш","crash")
            print("✅" if ok else "❌",msg);continue
        if text.startswith("/video ") or text.startswith("/image "):
            k="t2v" if text.startswith("/video ") else "t2i"
            try:q.send(text.split(None,1)[1].strip(),ctype=k)
            except KeyboardInterrupt:print(f"\n{YELLOW}⏹{RESET}")
            continue
        try:q.send(text)
        except KeyboardInterrupt:print(f"\n{YELLOW}⏹ "+L("остановлено","stopped")+RESET)
    if q.screen.running:q.screen.stop()
    q.persist();print(L("До встречи! 👋","See you! 👋"))
if __name__=="__main__":
    try:main()
    except Exception:
        traceback.print_exc()
        input("\n💥 "+L("Краш. Enter чтобы закрыть...","Crash. Enter to close..."))
