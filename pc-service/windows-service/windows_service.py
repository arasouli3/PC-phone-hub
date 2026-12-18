"""Windows PC Hub service; shares the Android client's newline-delimited JSON protocol."""
import asyncio, base64, ctypes, io, json, queue, socket, subprocess, threading, time, urllib.request
from ctypes import wintypes
import psutil
from PIL import Image

HOST, PORT = "127.0.0.1", 5577
outbox = queue.Queue()
art_cache = {}
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOVE, LEFTDOWN, LEFTUP, RIGHTDOWN, RIGHTUP, WHEEL = 1, 2, 4, 8, 16, 0x800
KEYUP = 2
VK = {"next": 0xB0, "prev": 0xB1, "play_pause": 0xB3}

class MI(ctypes.Structure):
    _fields_ = [("dx",wintypes.LONG),("dy",wintypes.LONG),("data",wintypes.DWORD),("flags",wintypes.DWORD),("time",wintypes.DWORD),("extra",ctypes.POINTER(ctypes.c_ulong))]
class KI(ctypes.Structure):
    _fields_ = [("vk",wintypes.WORD),("scan",wintypes.WORD),("flags",wintypes.DWORD),("time",wintypes.DWORD),("extra",ctypes.POINTER(ctypes.c_ulong))]
class IU(ctypes.Union):
    _fields_ = [("mi",MI),("ki",KI)]
class INP(ctypes.Structure):
    _fields_ = [("type",wintypes.DWORD),("u",IU)]

def mouse(flags, dx=0, dy=0, data=0):
    x=INP(type=INPUT_MOUSE,u=IU(mi=MI(dx,dy,data,flags,0,None)))
    if ctypes.windll.user32.SendInput(1,ctypes.byref(x),ctypes.sizeof(INP)) != 1: raise ctypes.WinError()
def key(vk):
    for flags in (0,KEYUP):
        x=INP(type=INPUT_KEYBOARD,u=IU(ki=KI(vk,0,flags,0,None)))
        ctypes.windll.user32.SendInput(1,ctypes.byref(x),ctypes.sizeof(INP))

def cpu():
    return {"usage_percent":psutil.cpu_percent(interval=None),"package_temp_c":None}
def gpu():
    try:
        p=subprocess.run(["nvidia-smi","--query-gpu=utilization.gpu,temperature.gpu","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=2)
        a,b=[int(v.strip()) for v in p.stdout.splitlines()[0].split(",")[:2]]
        return {"usage_percent":a,"temp_c":b}
    except Exception: return {"usage_percent":0,"temp_c":0}

def endpoint():
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    d=AudioUtilities.GetSpeakers()
    return d.Activate(IAudioEndpointVolume._iid_,CLSCTX_ALL,None).QueryInterface(IAudioEndpointVolume)
def volume():
    initialized = False
    try:
        from comtypes import CoInitialize, CoUninitialize
        CoInitialize()
        initialized = True
        return round(endpoint().GetMasterVolumeLevelScalar() * 100)
    except Exception as e:
        print("Volume read unavailable:", e)
        return None
    finally:
        if initialized:
            CoUninitialize()

def set_volume(p):
    initialized = False
    try:
        from comtypes import CoInitialize, CoUninitialize
        CoInitialize()
        initialized = True
        endpoint().SetMasterVolumeLevelScalar(max(0, min(100, int(p))) / 100.0, None)
    except Exception as e:
        print("Volume write unavailable:", e)
    finally:
        if initialized:
            CoUninitialize()

def devices():
    initialized = False
    try:
        from comtypes import CoInitialize, CoUninitialize
        from pycaw.pycaw import AudioUtilities
        CoInitialize()
        initialized = True
        default = AudioUtilities.GetSpeakers()
        did = getattr(default, "id", None)
        return [{"name": d.id, "description": d.FriendlyName, "is_default": d.id == did}
                for d in AudioUtilities.GetAllDevices() if getattr(d, "id", None)]
    except Exception as e:
        print("Audio enumeration:", e)
        return []
    finally:
        if initialized:
            CoUninitialize()
def set_output(name):
    print("Default output switching is not implemented yet:",name)

async def media_sessions():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
    manager=await GlobalSystemMediaTransportControlsSessionManager.request_async()
    result=[]
    for s in manager.get_sessions():
        p=await s.try_get_media_properties_async()
        state=str(s.get_playback_info().playback_status).lower()
        sid=s.source_app_user_model_id or "windows-media"
        stamp=p.title+"\0"+p.artist
        changed=art_cache.get(sid)!=stamp
        art_cache[sid]=stamp
        art=None
        if changed and p.thumbnail:
            try:
                stream=await p.thumbnail.open_read_async()
                n=min(int(stream.size),8*1024*1024)
                from winrt.windows.storage.streams import DataReader
                reader=DataReader(stream); await reader.load_async(n)
                raw=bytearray(n); reader.read_bytes(raw)
                im=Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((240,240))
                buf=io.BytesIO(); im.save(buf,format="JPEG",quality=80)
                art=base64.b64encode(buf.getvalue()).decode("ascii")
            except Exception: pass
        result.append({"player_id":sid,"title":p.title or "","artist":p.artist or "",
                       "playing":"playing" in state,"art_changed":changed,"art_b64":art})
    return result
def media_payload():
    try: players=asyncio.run(media_sessions())
    except Exception as e: print("Media session API unavailable:",e); players=[]
    return {"type":"now_playing_batch","players":players,"volume_percent":volume()}

def local_ip():
    try:
        s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.connect(("8.8.8.8",80))
        ip=s.getsockname()[0]; s.close(); return ip
    except Exception: return "unknown"
ip_cache={"value":"unknown","at":0}
def public_ip():
    if time.time()-ip_cache["at"]>30:
        try:
            with urllib.request.urlopen("https://api.ipify.org",timeout=3) as r: ip_cache["value"]=r.read().decode().strip()
        except Exception as e: print("Public IP lookup:",e)
        ip_cache["at"]=time.time()
    return ip_cache["value"]

scroll=0.0
def command(c):
    global scroll
    t=c.get("type")
    try:
        if t=="move": mouse(MOVE,int(c.get("dx",0)),int(c.get("dy",0)))
        elif t=="click":
            a= c.get("button")=="right"; mouse(RIGHTDOWN if a else LEFTDOWN); mouse(RIGHTUP if a else LEFTUP)
        elif t=="mouse_down": mouse(RIGHTDOWN if c.get("button")=="right" else LEFTDOWN)
        elif t=="mouse_up": mouse(RIGHTUP if c.get("button")=="right" else LEFTUP)
        elif t=="scroll":
            scroll += -int(c.get("dy",0))*8
            n=int(scroll)
            if n: mouse(WHEEL,data=n); scroll-=n
        elif t=="set_volume": set_volume(c.get("percent",50))
        elif t=="set_output_device": set_output(str(c.get("name","")))
        elif t=="media" and c.get("action") in VK: key(VK[c["action"]])
    except Exception as e: print("Command failed",t,e)

def send(conn,obj): conn.sendall((json.dumps(obj,ensure_ascii=False)+"\n").encode())
def writer(conn,stop):
    a=b=c=0
    while not stop.is_set():
        try:
            while True: send(conn,json.loads(outbox.get_nowait()))
        except queue.Empty: pass
        now=time.time()
        try:
            if now-a>=1:
                send(conn,{"type":"stats","cpu":cpu(),"gpu":gpu(),"ram_percent":psutil.virtual_memory().percent,"ts":now}); a=now
            if now-b>=2: send(conn,media_payload()); b=now
            if now-c>=5:
                send(conn,{"type":"audio_devices","devices":devices()})
                send(conn,{"type":"network_info","local_ip":local_ip(),"global_ip":public_ip()}); c=now
        except OSError: stop.set(); break
        time.sleep(.05)
def reader(conn,stop):
    buf=b""
    while not stop.is_set():
        try: data=conn.recv(4096)
        except OSError: break
        if not data: break
        buf+=data
        while b"\n" in buf:
            line,buf=buf.split(b"\n",1)
            if line.strip():
                try: command(json.loads(line.decode()))
                except Exception as e: print("Invalid command:",e)
    stop.set()
def main():
    psutil.cpu_percent(None)
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); server.bind((HOST,PORT)); server.listen(1)
        print(f"Windows PC Hub listening on {HOST}:{PORT}")
        while True:
            conn,addr=server.accept(); print("Phone connected",addr); stop=threading.Event()
            tw=threading.Thread(target=writer,args=(conn,stop),daemon=True); tr=threading.Thread(target=reader,args=(conn,stop),daemon=True)
            tw.start(); tr.start(); tr.join(); stop.set()
            try: conn.shutdown(socket.SHUT_RDWR)
            except OSError: pass
            conn.close(); tw.join(2); print("Phone disconnected")
if __name__=="__main__": main()
