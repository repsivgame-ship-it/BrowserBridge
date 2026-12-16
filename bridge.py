"""BrowserBridge: bounded browser jobs for public web content and authorized forms."""
import argparse, hashlib, json, pathlib, re, urllib.parse, urllib.request, zipfile
import ipaddress, socket, socketserver, select, threading
import os, subprocess, shutil, tempfile, platform
from contextlib import contextmanager
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "sources.json").read_text())
DEMO = "https://demo.browserbridge.invalid/"
MAX_BYTES = min(CONFIG["max_download_bytes"], 250 * 1024 * 1024)
MAX_STEPS = 40
MAX_DOWNLOADS = 10
MAX_UPLOAD_BYTES = 25*1024*1024
MAX_POST_BYTES = 1024*1024
MAX_MULTIPART_BYTES = 26*1024*1024
MAX_TABS = 5
UNLIMITED = False
ACTIONS = {"upload_post","upload","post","save_tabs","hover","click_text","click_role","check","uncheck","select","scroll_to","wait_for","extract","links","screenshot_full","screenshot_element","inspect","open","click","fill","press","scroll","back","forward","reload","screenshot","snapshot","tab","new_tab","close_tab","wait","download","download_url","assert_text"}
EXTS = {".html",".htm",".css",".js",".glb",".gltf",".obj",".fbx",".blend",".stl",".zip",".png",".jpg",".jpeg",".webp",".ktx2",".hdr",".exr",".mtl",".bin",".ogg",".wav",".mp3",".usdz",".txt",".pdf",".csv",".json",".svg",".mp4",".webm",".woff2",".tiff",".ply",".7z"}
DEMO_HTML = """<!doctype html><html><meta charset=utf-8><title>BrowserBridge demo</title>
<body style="font:20px system-ui;margin:60px;min-height:1800px"><h1>BrowserBridge demo</h1>
<label for=query>Search</label> <input id=query> <button id=search>Search</button>
<p id=result>Ready</p><form action="/upload" method="post" enctype="multipart/form-data"><label for="file">File</label><input id="file" name="file" type="file"><button type="submit">Upload demo</button></form><label><input id=check type=checkbox> Include assets</label><select id=quality><option value=low>Low</option><option value=high>High</option></select><table id=items><tr><th>Asset</th><th>Type</th></tr><tr><td>Cube</td><td>GLB</td></tr></table><a id=download href="#" download="demo.txt">Download demo file</a>
<script>document.querySelector('#search').onclick=()=>document.querySelector('#result').textContent='Search: '+document.querySelector('#query').value; document.querySelector('#download').href=URL.createObjectURL(new Blob(['BrowserBridge demo asset'],{type:'text/plain'}));</script></body></html>"""

def public_ip(value):
    ip = ipaddress.ip_address(value.split("%")[0])
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast and not ip.is_reserved

def allowed(url):
    try:
        u = urllib.parse.urlsplit(url)
        h = (u.hostname or "").rstrip(".").lower()
        if u.scheme != "https" or u.username or u.password or u.port not in (None, 443):
            return False
        if h == "demo.browserbridge.invalid":
            return True
        try:
            return public_ip(h)
        except ValueError:
            pass
        return ("." in h and not h.endswith((".localhost", ".local", ".internal", ".invalid", ".test", ".onion", ".home.arpa"))
                and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                        for label in h.encode("idna").decode("ascii").split(".")))
    except (ValueError, UnicodeError):
        return False

# Pin the actual outbound connection to a checked public address. This also
# applies to subresources, redirects and DNS changes, not just the initial URL.
class PublicTunnel(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(15)
        try:
            line = self.rfile.readline(8192).decode("ascii").strip().split()
            if len(line) != 3 or line[0] != "CONNECT":
                return
            target = line[1]
            if not allowed("https://" + target) or urllib.parse.urlsplit("https://" + target).port != 443:
                return
            host = urllib.parse.urlsplit("https://" + target).hostname
            if host == "demo.browserbridge.invalid":
                return
            for _ in range(100):
                header = self.rfile.readline(8192)
                if header in (b"\r\n", b"\n"): break
                if not header: return
            else: return
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            if not addresses or any(not public_ip(a[4][0]) for a in addresses):
                return
            upstream = None
            for family, kind, proto, _, addr in addresses:
                candidate = socket.socket(family, kind, proto)
                candidate.settimeout(8)
                try:
                    candidate.connect(addr)
                    upstream = candidate
                    break
                except OSError:
                    candidate.close()
            if upstream is None: return
            with upstream:
                self.connection.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                upstream.settimeout(30)
                while True:
                    readable, _, _ = select.select([self.connection, upstream], [], [], 45)
                    if not readable: return
                    for source in readable:
                        data = source.recv(65536)
                        if not data: return
                        (upstream if source is self.connection else self.connection).sendall(data)
        except (OSError, ValueError, UnicodeError):
            return

@contextmanager
def public_proxy():
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), PublicTunnel) as server:
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield "http://127.0.0.1:" + str(server.server_address[1])
        finally:
            server.shutdown()

def checked_url(url):
    if not isinstance(url,str) or len(url)>4000 or not allowed(url):
        raise ValueError("URL not allowed")
    return url

def origin(url):
    u=urllib.parse.urlsplit(checked_url(url))
    host=u.hostname.lower().rstrip(".")
    return "https://" + ("[" + host + "]" if ":" in host else host)

def upload_path(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}",name):
        raise ValueError("Invalid upload filename")
    base=(ROOT/"uploads").resolve()
    p=base/name
    if p.is_symlink() or p.resolve().parent!=base or not p.is_file():
        raise ValueError("Upload file not staged under uploads/")
    if not UNLIMITED and p.stat().st_size>MAX_UPLOAD_BYTES:
        raise ValueError("Upload exceeds 25 MiB")
    return p

def validate(job):
    if not isinstance(job,dict) or not {"id","steps"} <= set(job) <= {"id","steps","browser_mode","write_origins","resume_tabs","record_video"} or not isinstance(job["id"],str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",job["id"]):
        raise ValueError("Invalid job id or fields")
    if job.get("browser_mode","headless") not in ("headless","visible"):
        raise ValueError("Invalid browser_mode; expected headless or visible")
    if type(job.get("record_video",False)) is not bool: raise ValueError("Invalid record_video flag")
    if job.get("record_video") and job.get("browser_mode","headless")!="headless": raise ValueError("Video requires headless mode")
    destinations=job.get("write_origins",[])
    if not isinstance(destinations,list) or len(destinations)>8 or any(not isinstance(x,str) or x!=origin(x) for x in destinations):
        raise ValueError("write_origins must contain exact public HTTPS origins")
    resume=job.get("resume_tabs",[])
    if not isinstance(resume,list) or (not UNLIMITED and len(resume)>MAX_TABS):
        raise ValueError("Expected up to five resume tabs")
    for url in resume: checked_url(url)
    if not isinstance(job["steps"],list) or not job["steps"] or (not UNLIMITED and len(job["steps"])>MAX_STEPS):
        raise ValueError("Expected 1-40 steps")
    for s in job["steps"]:
        if not isinstance(s,dict) or s.get("action") not in ACTIONS:
            raise ValueError("Invalid action")
        a=s["action"]
        required={"upload_post":{"url","name","field"},"upload":{"selector","name"},"post":{"url","body"},"save_tabs":set(),"open":{"url"},"fill":{"selector","text"},"press":{"selector","key"},"scroll":{"dy"},"tab":{"index"},"wait":{"ms"},"download":{"selector","name"},"download_url":{"url","name"},"assert_text":{"text"},"hover":{"selector"},"click_text":{"text"},"click_role":{"role","name"},"check":{"selector"},"uncheck":{"selector"},"select":{"selector","value"},"scroll_to":{"selector"},"wait_for":{"selector","ms"},"extract":{"selector"},"inspect":{"selector"},"screenshot_element":{"selector"}}.get(a,set())
        if a=="click":
            required={"selector"} if "selector" in s else {"x","y"}
        if set(s)-({"optional","hold_ms"} if a=="press" else {"optional"})!={"action"}|required: raise ValueError("Unexpected step fields")
        if "optional" in s and type(s["optional"]) is not bool: raise ValueError("Invalid optional flag")
        for k in ("selector","text","key","role","value"):
            if k in s and (not isinstance(s[k],str) or not 1<=len(s[k])<=500):
                raise ValueError("Invalid "+k)
        if a=="click_role" and (s["role"] not in {"button","link","checkbox","radio","tab","menuitem","option","heading"} or not isinstance(s["name"],str) or not 1<=len(s["name"])<=500): raise ValueError("Invalid role or name")
        if a in ("open","download_url","post","upload_post"): checked_url(s["url"])
        if a=="post":
            if origin(s["url"]) not in destinations: raise ValueError("POST origin must be explicitly approved")
            if not isinstance(s["body"],str) or (not UNLIMITED and len(s["body"].encode("utf-8"))>MAX_POST_BYTES):
                raise ValueError("POST body exceeds 1 MiB")
            json.loads(s["body"])
        if a=="upload_post":
            if origin(s["url"]) not in destinations: raise ValueError("Upload POST origin must be explicitly approved")
            if not isinstance(s["field"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",s["field"]): raise ValueError("Invalid multipart field")
        if a in ("upload","upload_post"):
            if not destinations: raise ValueError("Uploads require write_origins")
            if not isinstance(s["name"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}",s["name"]):
                raise ValueError("Invalid upload filename")
        if a=="press" and s["key"] not in {"Enter","Tab","Escape","ArrowDown","ArrowUp","ArrowLeft","ArrowRight","Space","Backspace","w","a","s","d","e","m","Shift"}: raise ValueError("Key not allowed")
        if a=="press" and "hold_ms" in s and (type(s["hold_ms"]) is not int or not 0<=s["hold_ms"]<=8000): raise ValueError("Invalid hold_ms")
        for k,lo,hi in (("x",0,1439 if job.get("browser_mode")=="visible" else 1364),("y",0,999 if job.get("browser_mode")=="visible" else 849),("dy",-5000,5000),("ms",0,float("inf") if UNLIMITED else 15000),("index",0,float("inf") if UNLIMITED else MAX_TABS-1)):
            if k in s and (type(s[k]) is not int or not lo<=s[k]<=hi): raise ValueError("Invalid "+k)
        if not UNLIMITED and a=="wait" and s["ms"]>3000: raise ValueError("Wait exceeds 3000 ms")
        if a=="wait_for" and s["ms"]<1: raise ValueError("Wait timeout must be positive")
        if a in ("download","download_url") and (not isinstance(s["name"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}",s["name"]) or pathlib.Path(s["name"]).suffix.lower() not in EXTS):
            raise ValueError("Invalid download name")
    return job

def write_json(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")

def multipart_body(req, staged):
    # Chromium's request metadata can omit the binary file bytes from multipart
    # bodies. Restore the selected public file from the controlled staging area.
    body=req.post_data_buffer or b""
    content_type=req.headers.get("content-type","")
    if not content_type.lower().startswith("multipart/form-data"):
        return body
    from email.message import Message
    msg=Message()
    msg["Content-Type"]=content_type
    boundary=msg.get_param("boundary")
    if not boundary or len(boundary)>200: raise ValueError("Invalid multipart boundary")
    delimiter=b"--"+boundary.encode("ascii")
    parts=body.split(delimiter)
    if len(parts)<3: raise ValueError("Browser did not expose multipart envelope; use upload_post")
    for i,part in enumerate(parts):
        headers,sep,content=part.partition(b"\r\n\r\n")
        if not sep: continue
        match=re.search(rb'filename="([^"]*)"',headers)
        if not match or not match.group(1): continue
        filename=match.group(1).decode("utf-8")
        if filename not in staged: raise ValueError("Unapproved multipart file")
        data=staged[filename].read_bytes()
        if delimiter in data: raise ValueError("Multipart boundary collision")
        parts[i]=headers+sep+data+b"\r\n"
    body=delimiter.join(parts)
    if not UNLIMITED and len(body)>MAX_MULTIPART_BYTES: raise ValueError("POST size limit")
    return body

def route_request(route, write_origins=(), staged=None):
    req=route.request
    if not allowed(req.url):
        route.abort()
        return
    if req.method=="POST":
        if origin(req.url) not in write_origins or (not UNLIMITED and len(req.post_data_buffer or b"")>MAX_MULTIPART_BYTES):
            route.abort()
            return
        try:
            body=multipart_body(req,staged or {})
        except (ValueError,UnicodeError,OSError):
            route.abort()
            return
        if origin(req.url)==origin(DEMO):
            if urllib.parse.urlsplit(req.url).path=="/upload" and b"BrowserBridge upload fixture" not in body:
                route.fulfill(status=400,content_type="text/plain",body="Fixture missing")
            else:
                route.fulfill(status=200,content_type="text/plain",body="BrowserBridge demo POST accepted")
            return
        # Do not let a POST silently follow redirects to a different destination.
        headers={k:v for k,v in req.headers.items() if k.lower() not in ("content-length","transfer-encoding")}
        response=route.fetch(max_redirects=0,timeout=30000,post_data=body,headers=headers)
        if 300<=response.status<400:
            route.abort()
        else:
            route.fulfill(response=response)
        return
    if req.method not in ("GET","HEAD","OPTIONS"):
        route.abort()
        return
    if urllib.parse.urlsplit(req.url).hostname=="demo.browserbridge.invalid":
        if urllib.parse.urlsplit(req.url).path=="/demo.txt":
            route.fulfill(status=200,headers={"content-type":"application/octet-stream","content-disposition":"attachment; filename=demo.txt"},body="BrowserBridge demo asset\n")
        else:
            route.fulfill(status=200,content_type="text/html",body=DEMO_HTML)
    else:
        route.continue_()

class NoPostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError("POST redirect requires a new explicitly approved action")

def direct_post(url,body,proxy):
    checked_url(url)
    opener=urllib.request.build_opener(NoPostRedirect(),urllib.request.ProxyHandler({"https":proxy}))
    req=urllib.request.Request(url,data=body.encode("utf-8"),headers={"Content-Type":"application/json","User-Agent":"BrowserBridge/3.0"},method="POST")
    with opener.open(req,timeout=30) as response:
        payload=response.read() if UNLIMITED else response.read(MAX_POST_BYTES+1)
        if not UNLIMITED and len(payload)>MAX_POST_BYTES: raise ValueError("POST response exceeds 1 MiB")
        return {"status":response.status,"body":payload.decode("utf-8",errors="replace")[:20000]}

def upload_post(url,name,field,proxy):
    import uuid, mimetypes
    file=upload_path(name)
    data=file.read_bytes()
    boundary="BrowserBridge-"+uuid.uuid4().hex
    mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\nContent-Type: {mime}\r\n\r\n'.encode()+data+f"\r\n--{boundary}--\r\n".encode())
    opener=urllib.request.build_opener(NoPostRedirect(),urllib.request.ProxyHandler({"https":proxy}))
    req=urllib.request.Request(url,data=body,headers={"Content-Type":"multipart/form-data; boundary="+boundary,"User-Agent":"BrowserBridge/3.0"},method="POST")
    with opener.open(req,timeout=30) as response:
        payload=response.read() if UNLIMITED else response.read(MAX_POST_BYTES+1)
        if not UNLIMITED and len(payload)>MAX_POST_BYTES: raise ValueError("Upload response exceeds 1 MiB")
        return {"status":response.status,"body":payload.decode("utf-8",errors="replace")[:20000],"name":name,"bytes":len(data)}

def session_tabs(ctx):
    # Public export contains no cookies, query parameters, or URL fragments.
    return {"resume_tabs":[urllib.parse.urlunsplit(urllib.parse.urlsplit(p.url)._replace(query="",fragment="")) for p in ctx.pages if allowed(p.url)]}

def private_session_write(path, ctx):
    payload={"storage_state":ctx.storage_state(indexed_db=True),"resume_tabs":[p.url for p in ctx.pages if allowed(p.url)]}
    path=pathlib.Path(path).expanduser().resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".browserbridge-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as file: json.dump(payload,file,ensure_ascii=False)
        os.replace(tmp,path)
    finally:
        pathlib.Path(tmp).unlink(missing_ok=True)

class CheckedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def direct_download(url, target, remaining, proxy=None):
    checked_url(url)
    opener = urllib.request.build_opener(CheckedRedirect(), urllib.request.ProxyHandler({"https": proxy} if proxy else {}))
    request = urllib.request.Request(url, headers={"User-Agent":"BrowserBridge/2.0","Accept-Encoding":"identity"})
    size=0; digest=hashlib.sha256()
    try:
        with opener.open(request,timeout=20) as response:
            checked_url(response.geturl())
            if response.headers.get_content_type() in ("text/html","application/xhtml+xml"):
                raise ValueError("HTML page instead of file")
            hint=response.headers.get("Content-Length")
            if remaining is not None and hint and int(hint)>remaining: raise ValueError("Download size limit")
            with target.open("xb") as f:
                while True:
                    chunk=response.read(65536 if remaining is None else min(65536,remaining-size+1))
                    if not chunk: break
                    size+=len(chunk)
                    if remaining is not None and size>remaining: raise ValueError("Download size limit")
                    digest.update(chunk); f.write(chunk)
            if not size: raise ValueError("Empty download")
            if target.suffix.lower()==".glb":
                with target.open("rb") as f: header=f.read(12)
                if len(header)!=12 or header[:4]!=b"glTF" or int.from_bytes(header[4:8],"little")!=2 or int.from_bytes(header[8:12],"little")!=size:
                    raise ValueError("Invalid GLB header or length")
            return size,digest.hexdigest(),response.geturl()
    except Exception:
        target.unlink(missing_ok=True)
        raise

def validate_asset(path, size):
    if not size: raise ValueError("Empty download")
    if path.suffix.lower()==".glb":
        with path.open("rb") as f: header=f.read(12)
        if len(header)!=12 or header[:4]!=b"glTF" or int.from_bytes(header[4:8],"little")!=2 or int.from_bytes(header[8:12],"little")!=size:
            raise ValueError("Invalid GLB header or length")

def extract_elements(page, selector, limit=100):
    return page.locator(selector).evaluate_all("""(els,limit) => els.slice(0,limit).map(e=>{
        const r=e.getBoundingClientRect();
        return {tag:e.tagName,text:(e.innerText||e.textContent||'').trim().slice(0,2000),
        id:e.id,role:e.getAttribute('role'),aria_label:e.getAttribute('aria-label'),
        href:e.getAttribute('href')?e.href:null,src:e.getAttribute('src')?e.src:null,
        alt:e.getAttribute('alt'),value:e.matches('select')?String(e.value).slice(0,500):null,
        checked:e.matches('input[type=checkbox],input[type=radio]')?e.checked:null,
        rect:{x:Math.round(r.x),y:Math.round(r.y),width:Math.round(r.width),height:Math.round(r.height)}};
    })""",limit)

@contextmanager
def virtual_display(visible):
    """Dedicated virtual desktop, never capture the user's existing desktop."""
    if not visible:
        yield None
        return
    if not shutil.which("Xvfb"):
        raise RuntimeError("Visible browser mode requires Xvfb (Linux)")
    read_fd, write_fd = os.pipe()
    process = None
    try:
        try:
            process = subprocess.Popen(
                ["Xvfb", "-displayfd", str(write_fd), "-screen", "0", "1440x1000x24",
                 "-nolisten", "tcp"],
                pass_fds=(write_fd,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finally:
            os.close(write_fd)
        ready, _, _ = select.select([read_fd], [], [], 15)
        if not ready:
            raise RuntimeError("Xvfb did not start")
        number = os.read(read_fd, 32).decode("ascii").strip()
        if not number.isdigit():
            raise RuntimeError("Xvfb did not allocate a display")
        yield ":" + number
    finally:
        os.close(read_fd)
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

def snapshot(page, ctx, out, number, display=None):
    if display:
        page.bring_to_front()
    page.wait_for_timeout(350)
    if page.url!="about:blank": checked_url(page.url)
    text=page.locator("body").inner_text(timeout=5000)[:12000]
    controls=page.locator("a[href],button,input,select,textarea,[role=button]").evaluate_all("""els => els.filter(e=>e.getBoundingClientRect().width>0).sort((a,b)=>Number(!!b.closest('main,[role=main]'))-Number(!!a.closest('main,[role=main]'))).slice(0,200).map(e=>({tag:e.tagName,id:e.id,text:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('placeholder')||'').slice(0,160),href:e.getAttribute('href'),type:e.getAttribute('type'),aria_label:e.getAttribute('aria-label'),testid:e.getAttribute('data-testid'),rect:{x:Math.round(e.getBoundingClientRect().x),y:Math.round(e.getBoundingClientRect().y),width:Math.round(e.getBoundingClientRect().width),height:Math.round(e.getBoundingClientRect().height)}}))""")
    shot=f"step-{number:02d}.png"
    page.screenshot(path=str(out/shot),timeout=12000,animations="disabled")
    state={"url":page.url,"title":page.title()[:300],"text":text,"controls":controls,"tabs":[p.url for p in ctx.pages],"screenshot":shot}
    if display:
        from PIL import ImageGrab
        chrome_shot=f"browser-{number:02d}.png"
        # Capture the actual X11 framebuffer, not a reconstruction of browser UI.
        ImageGrab.grab(xdisplay=display).save(out/chrome_shot)
        state["browser_screenshot"]=chrome_shot
    write_json(out/f"step-{number:02d}.json",state)
    return state

def run(job,out,private_state=None,private_save=None,private_run=False):
    if private_run:
        validate_private(job)
        if private_state or private_save: raise ValueError('Private ephemeral runs do not persist sessions')
    results=[]; manifest=[]; total=0; diagnostics=[]
    visible=job.get("browser_mode","headless")=="visible"
    with virtual_display(visible) as display, public_proxy() as proxy, sync_playwright() as p:
        args=["--disable-quic","--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]
        launch={"headless":not visible,"proxy":{"server":proxy,"bypass":"<-loopback>"},"args":args}
        if visible:
            launch["env"]={**os.environ,"DISPLAY":display}
            args.extend(["--window-size=1440,1000","--window-position=0,0","--no-first-run"])
        browser=p.chromium.launch(**launch)
        try:
            geometry={"no_viewport":True} if visible else {"viewport":{"width":1365,"height":850}}
            if private_state: geometry["storage_state"]=private_state["storage_state"]
            if job.get("record_video"): geometry.update(record_video_dir=str(out/"video"),record_video_size={"width":960,"height":600})
            ctx=browser.new_context(**geometry,service_workers="block",accept_downloads=True)
            ctx.set_default_timeout(12000)
            ctx.set_default_navigation_timeout(30000)
            staged={}
            ctx.route("**/*",lambda route:route_request(route,job.get("write_origins",[]),staged))
            ctx.route_web_socket("**/*",lambda ws:ws.close())
            def record(kind, message):
                if not private_run and len(diagnostics)<100:
                    diagnostics.append({"kind":kind,"message":str(message)[:500]})
            def watch(page):
                page.on("pageerror",lambda e:record("pageerror",e))
                page.on("console",lambda m:record("console_error",m.text) if m.type=="error" else None)
                page.on("requestfailed",lambda req:record("requestfailed",req.failure or "request failed"))
            ctx.on("page",watch)
            page=ctx.new_page()
            tabs=(private_state or {}).get("resume_tabs",job.get("resume_tabs",[]))
            for n,url in enumerate(tabs if UNLIMITED else tabs[:MAX_TABS]):
                checked_url(url)
                if n: page=ctx.new_page()
                page.goto(url,wait_until="domcontentloaded")
            for i,s in enumerate(job["steps"],1):
                a=s["action"]; data=None
                try:
                    if a=="open":
                        response=page.goto(s["url"],wait_until="domcontentloaded")
                        if response and response.status>=400: raise ValueError("HTTP "+str(response.status))
                    elif a=="upload":
                        if origin(page.url) not in job.get("write_origins",[]): raise ValueError("Upload page origin not approved")
                        file=upload_path(s["name"])
                        staged[file.name]=file
                        page.locator(s["selector"]).set_input_files(str(file))
                        data={"name":file.name,"bytes":file.stat().st_size}
                    elif a=="upload_post":
                        data=upload_post(s["url"],s["name"],s["field"],proxy)
                        write_json(out/f"upload-{i:02d}.json",data)
                    elif a=="post":
                        if origin(s["url"])==origin(DEMO):
                            # Synthetic endpoint for offline integration tests only.
                            data={"status":200,"body":"BrowserBridge demo POST accepted","synthetic":True}
                        else:
                            data=direct_post(s["url"],s["body"],proxy)
                        write_json(out/f"post-{i:02d}.json",data)
                    elif a=="save_tabs":
                        data=session_tabs(ctx)
                        write_json(out/"session-tabs.json",data)
                    elif a=="click":
                        if "selector" in s: page.locator(s["selector"]).click()
                        else: page.mouse.click(s["x"],s["y"])
                    elif a=="click_text": page.get_by_text(s["text"],exact=True).click()
                    elif a=="click_role": page.get_by_role(s["role"],name=s["name"],exact=True).click()
                    elif a=="hover": page.locator(s["selector"]).hover()
                    elif a=="check": page.locator(s["selector"]).check()
                    elif a=="uncheck": page.locator(s["selector"]).uncheck()
                    elif a=="select": page.locator(s["selector"]).select_option(value=s["value"])
                    elif a=="scroll_to": page.locator(s["selector"]).scroll_into_view_if_needed()
                    elif a=="wait_for": page.locator(s["selector"]).wait_for(state="visible",timeout=s["ms"])
                    elif a in ("extract","inspect","links"):
                        selector="a[href]" if a=="links" else s["selector"]
                        data=extract_elements(page,selector,200 if a=="links" else 100)
                        if a=="inspect" and len(data)!=1: raise ValueError("Inspect expects exactly one match")
                        write_json(out/f"extract-{i:02d}.json",data)
                    elif a=="screenshot_full":
                        dims=page.evaluate("() => [document.documentElement.scrollWidth,document.documentElement.scrollHeight]")
                        if dims[0]>3000 or dims[1]>16000: raise ValueError("Full screenshot too large")
                        name=f"full-{i:02d}.png"; page.screenshot(path=str(out/name),full_page=True,timeout=12000,animations="disabled")
                        data={"file":name}
                    elif a=="screenshot_element":
                        element=page.locator(s["selector"]); rect=element.bounding_box()
                        if not rect or rect["width"]>3000 or rect["height"]>16000: raise ValueError("Element not visible or too large")
                        name=f"element-{i:02d}.png"; element.screenshot(path=str(out/name),timeout=12000,animations="disabled")
                        data={"file":name}
                    elif a=="fill": page.locator(s["selector"]).fill(s["text"])
                    elif a=="press": page.locator(s["selector"]).press(s["key"],delay=s.get("hold_ms",0))
                    elif a=="scroll": page.mouse.wheel(0,s["dy"])
                    elif a=="back": page.go_back(wait_until="domcontentloaded")
                    elif a=="forward": page.go_forward(wait_until="domcontentloaded")
                    elif a=="reload": page.reload(wait_until="domcontentloaded")
                    elif a=="new_tab":
                        if not UNLIMITED and len(ctx.pages)>=MAX_TABS: raise ValueError("Tab limit")
                        page=ctx.new_page()
                    elif a=="tab": page=ctx.pages[s["index"]]
                    elif a=="close_tab":
                        if len(ctx.pages)<2: raise ValueError("Cannot close last tab")
                        page.close(); page=ctx.pages[-1]
                    elif a=="wait": page.wait_for_timeout(s["ms"])
                    elif a=="assert_text":
                        page.get_by_text(s["text"],exact=False).first.wait_for(state="visible",timeout=12000)
                    elif a=="download_url":
                        if (not UNLIMITED and len(manifest)>=MAX_DOWNLOADS) or any(f["name"].lower()==s["name"].lower() for f in manifest): raise ValueError("Download count or duplicate")
                        folder=out/"files"; folder.mkdir(exist_ok=True)
                        size,digest,final_url=direct_download(s["url"],folder/s["name"],None if UNLIMITED else MAX_BYTES-total,proxy)
                        total+=size
                        manifest.append({"name":s["name"],"url":final_url,"bytes":size,"sha256":digest,"license":"Verify before reuse"})
                    elif a=="download":
                        if (not UNLIMITED and len(manifest)>=MAX_DOWNLOADS) or any(f["name"].lower()==s["name"].lower() for f in manifest): raise ValueError("Download count or duplicate")
                        with page.expect_download(timeout=20000) as info:
                            page.locator(s["selector"]).click()
                        dl=info.value
                        if not (page.url == DEMO and dl.url.startswith('blob:https://demo.browserbridge.invalid/')):
                            checked_url(dl.url)
                        source=dl.path()
                        size=source.stat().st_size
                        if not UNLIMITED and total+size>MAX_BYTES: raise ValueError("Download size limit")
                        folder=out/"files"; folder.mkdir(exist_ok=True)
                        target=folder/s["name"]; dl.save_as(str(target))
                        try: validate_asset(target,size)
                        except Exception:
                            target.unlink(missing_ok=True); raise
                        with target.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
                        total+=size
                        manifest.append({"name":s["name"],"url":dl.url,"bytes":size,"sha256":digest,"license":"Verify before reuse"})
                    if not UNLIMITED and len(ctx.pages)>MAX_TABS: raise ValueError("Too many tabs")
                    if private_run:
                        results.append({"step":i,"action":a,"ok":True})
                    else:
                        state=snapshot(page,ctx,out,i,display)
                        results.append({"step":i,"action":a,"ok":True,"state":state,"data":data})
                except Exception as e:
                    results.append({"step":i,"action":a,"ok":False,"optional":s.get("optional",False),"error":"Step failed" if private_run else str(e)[:800]})
                    if not private_run:
                        try: results[-1]["state"]=snapshot(page,ctx,out,i,display)
                        except Exception: pass
                    if not s.get("optional",False): break
            if private_save: private_session_write(private_save,ctx)
            if job.get("record_video"): ctx.close()
        finally:
            browser.close()
    if manifest:
        with zipfile.ZipFile(out/"assets.zip","w",zipfile.ZIP_DEFLATED) as z:
            for f in manifest: z.write(out/"files"/f["name"],f["name"])
            z.writestr("manifest.json",json.dumps(manifest,indent=2))
    if not private_run: write_json(out/"diagnostics.json",diagnostics)
    return {"ok":len(results)==len(job["steps"]) and all(r["ok"] or r.get("optional",False) for r in results),"id":job["id"],"browser_mode":job.get("browser_mode","headless"),"steps":results,"downloads":manifest,"warnings":sum(not r["ok"] for r in results),"diagnostic_count":len(diagnostics)}

PRIVATE_ACTIONS = {"open","click","click_text","click_role","fill","press","scroll","back","forward","reload","tab","new_tab","close_tab","wait","assert_text","hover","check","uncheck","select","scroll_to","wait_for"}

def validate_private(job):
    validate(job)
    if job.get("record_video") or any(s["action"] not in PRIVATE_ACTIONS for s in job["steps"]):
        raise ValueError("Private mode does not permit recording, exports, downloads or direct upload/POST actions")
    return job

def private_cli(args):
    import sys
    if os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"):
        print("PRIVATE_RESULT {\"ok\":false,\"reason\":\"local-only\"}")
        return 1
    if args.job != "-" or args.session_in or args.session_out or args.out != "result":
        print("PRIVATE_RESULT {\"ok\":false,\"reason\":\"stdin-only; no output or session paths\"}")
        return 1
    for name in ("DEBUG", "PWDEBUG", "DEBUG_FILE", "NODE_DEBUG"):
        os.environ.pop(name,None)
    try:
        job=validate_private(json.load(sys.stdin))
        with tempfile.TemporaryDirectory(prefix="browserbridge-private-") as directory:
            result=run(job,pathlib.Path(directory),private_run=True)
        summary={"ok":result["ok"],"steps":[{"step":r["step"],"ok":r["ok"]} for r in result["steps"]]}
    except Exception:
        summary={"ok":False,"reason":"Private job failed"}
    print("PRIVATE_RESULT "+json.dumps(summary),flush=True)
    return 0 if summary["ok"] else 1

def main():
    global UNLIMITED
    ap=argparse.ArgumentParser()
    ap.add_argument("--job",default="jobs/request.json")
    ap.add_argument("--out",default="result")
    ap.add_argument("--unlimited",action="store_true",help="Local only: remove transfer sizes, step counts, download counts, tab counts and explicit wait caps")
    ap.add_argument("--session-in",help="Private local session JSON; never commit or upload")
    ap.add_argument("--session-out",help="Private local session JSON; never commit or upload")
    ap.add_argument("--private",action="store_true",help="Local ephemeral mode; read job from stdin, no recordings or detailed logs")
    args=ap.parse_args()
    if args.private: return private_cli(args)
    out=pathlib.Path(args.out); out.mkdir(exist_ok=False)
    try:
        if args.unlimited and os.environ.get("GITHUB_ACTIONS")=="true": raise ValueError("Unlimited mode is local-only; hosted jobs retain resource budgets")
        UNLIMITED=args.unlimited
        if os.environ.get("GITHUB_ACTIONS")=="true" and (args.session_in or args.session_out): raise ValueError("Private sessions are local-only")
        if args.session_out and pathlib.Path(args.session_out).resolve().is_relative_to(out.resolve()): raise ValueError("Private session must be outside results")
        private=json.loads(pathlib.Path(args.session_in).read_text()) if args.session_in else None
        result=run(validate(json.loads(pathlib.Path(args.job).read_text())),out,private,args.session_out)
        write_json(out/"environment.json",{"system":platform.system(),"release":platform.release(),"machine":platform.machine(),"python":platform.python_version()})
    except Exception as e: result={"ok":False,"error":str(e)[:800]}
    write_json(out/"result.json",result)
    summary={k:v for k,v in result.items() if k!="steps"}
    summary["steps"]=[{"step":r["step"],"action":r["action"],"ok":r["ok"],"error":r.get("error"),"optional":r.get("optional",False),"data_preview":str(r.get("data"))[:2000],"state":{k:r["state"][k] for k in ("url","title","screenshot","tabs","controls","browser_screenshot") if k in r["state"]} if "state" in r else None,"text_preview":r.get("state",{}).get("text","")[:1500]} for r in result.get("steps",[])]
    print("BROWSERBRIDGE_RESULT "+json.dumps(summary,ensure_ascii=True),flush=True)
    return 0 if result["ok"] else 1

if __name__=="__main__": raise SystemExit(main())
