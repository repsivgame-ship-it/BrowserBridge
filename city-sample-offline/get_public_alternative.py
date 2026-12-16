#!/usr/bin/env python3
"""Download a public, explicitly licensed city model for an alternative prototype.
Not Epic City Sample. No accounts or authentication."""
import urllib.request,urllib.parse, pathlib, re, json, zipfile, struct, hashlib, collections
from html.parser import HTMLParser
out=pathlib.Path("city-download");out.mkdir(exist_ok=True)
LIMIT=180*1024*1024
BASE="https://3d.hel.ninja/data/mesh/Helsinki3D-MESH_2017_OBJ_2km-250m_ZIP/"
class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            u=dict(attrs).get("href")
            if u:self.links.append(u)
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Westhaven asset prototype/1"}),timeout=25)
def links(url):
    with get(url) as r: p=Links();p.feed(r.read(2*1024*1024).decode("utf8","replace"))
    return [urllib.parse.urljoin(url,x) for x in p.links if x not in ("../","./") and not x.startswith("?")]
def download(url,p):
    with get(url) as r,p.open("wb") as w:
        n=int(r.headers.get("Content-Length","0"))
        if n>LIMIT:raise ValueError("file exceeds sample budget")
        while True:
            b=r.read(1024*1024)
            if not b:break
            w.write(b)
            if w.tell()>LIMIT:raise ValueError("file exceeds sample budget")
    return p.stat().st_size
def publish(p,url,description,credit,extra):
    d=dict(file=p.name,source=url,description=description,license=credit,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),**extra)
    (out/"SOURCE.json").write_text(json.dumps(d,indent=2))
    print("ASSET_VERIFIED",json.dumps(d),flush=True)
def helsinki():
    queue=collections.deque([BASE]);seen=set();candidates=[]
    while queue and len(seen)<12:
        u=queue.popleft()
        if u in seen or not u.startswith(BASE):continue
        seen.add(u)
        ls=links(u)
        candidates += [x for x in ls if x.startswith(BASE) and x.lower().endswith(".zip")]
        sub=[x for x in ls if x.startswith(BASE) and x.endswith("/") and x not in seen]
        sub.sort(key=lambda x:("678492" not in x,"250" not in x,x))
        queue.extend(sub)
        if candidates:break
    print("HELSINKI_CANDIDATES",len(candidates),candidates[:5],flush=True)
    candidates.sort(key=lambda x:("678492" not in x,"250" not in x,x))
    for url in candidates[:8]:
        p=out/"helsinki-city-tile.zip"
        try:
            download(url,p)
            with zipfile.ZipFile(p) as z:
                names=z.namelist()
                objs=[n for n in names if n.lower().endswith(".obj")]
                textures=[n for n in names if n.lower().endswith((".jpg",".jpeg",".png"))]
                if not objs or not textures:raise ValueError("No textured OBJ in ZIP")
            publish(p,url,"Photogrammetry tile of real Helsinki, NOT Matrix City Sample","City of Helsinki, Helsinki 3D Mesh, CC BY 4.0",dict(obj_count=len(objs),texture_count=len(textures),examples=objs[:5]))
            return True
        except Exception as e:
            print("TILE_FAILED",url,str(e),flush=True);p.unlink(missing_ok=True)
    return False
def catalog_entries(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values():yield from catalog_entries(v)
    elif isinstance(obj,list):
        for v in obj:yield from catalog_entries(v)
def mint():
    for branch in ("main","master"):
        u="https://raw.githubusercontent.com/mintdotgg/free-3d-models/"+branch+"/catalog.json"
        try:
            with get(u) as r:cat=json.load(r)
            break
        except Exception as e:print("CATALOG_FAILED",str(e),flush=True)
    else:return False
    for target in ("new-york-city-block","city-block-diorama"):
        for o in catalog_entries(cat):
            fields=[str(v) for v in o.values() if isinstance(v,str)]
            if not any(target in x.lower() or target.replace("-"," ")==x.lower() for x in fields):continue
            urls=[x for x in fields if x.startswith("https://") and ".glb" in x.lower()]
            for url in urls:
                p=out/(target+".glb")
                try:
                    download(url,p)
                    with p.open("rb") as f:
                        magic,version,size=struct.unpack("<4sII",f.read(12))
                        if magic!=b"glTF" or version!=2 or size!=p.stat().st_size:raise ValueError("Invalid GLB")
                        n,t=struct.unpack("<I4s",f.read(8))
                        if t!=b"JSON":raise ValueError("Missing glTF JSON")
                        j=json.loads(f.read(n))
                    if not j.get("meshes") or not j.get("images"):raise ValueError("Model is not textured")
                    publish(p,url,"Small New York style AI-generated model, NOT Matrix City Sample","Mint, CC0 1.0",dict(meshes=len(j["meshes"]),images=len(j["images"]),materials=len(j.get("materials",[]))))
                    return True
                except Exception as e:print("GLB_FAILED",str(e),flush=True);p.unlink(missing_ok=True)
    return False
try:ok=helsinki()
except Exception as e:print("HELSINKI_FAILED",str(e),flush=True);ok=False
if not ok:ok=mint()
if not ok:raise SystemExit("No verified public model downloaded")
