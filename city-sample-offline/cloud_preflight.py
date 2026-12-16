#!/usr/bin/env python3
"""Check an authorized cloud workstation before spending credits on City Sample.
Read-only; does not download assets, authenticate, provision, or start a build."""
import argparse, json, os, pathlib, shutil, sys, zipfile
GIB=1024**3
def memory():
    if sys.platform=="win32":
        import ctypes
        class Memory(ctypes.Structure):
            _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_available","virtual_total","virtual_available","extended")]
        m=Memory();m.length=ctypes.sizeof(m)
        return m.total if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None
    if hasattr(os,"sysconf"):
        try:return os.sysconf("SC_PHYS_PAGES")*os.sysconf("SC_PAGE_SIZE")
        except (ValueError,OSError):pass
    return None
def inspect(project,engine,work,map_name):
    result=[]
    def add(name,ok,detail):result.append({"check":name,"ok":bool(ok),"detail":str(detail)})
    free=shutil.disk_usage(work).free/GIB
    mem=memory()
    add("workspace free space",free>=300,f"{free:.1f} GiB free; 300 GiB planning threshold, not official minimum")
    add("RAM",mem is not None and mem/GIB>=32,f"{mem/GIB:.1f} GiB" if mem else "unknown")
    add("64-bit host",sys.maxsize>2**32,sys.platform)
    add("project descriptor",(project/"CitySample.uproject").is_file(),project/"CitySample.uproject")
    filename=project/"Content/Map"/(map_name+"_City_LVL.umap")
    try:
        with filename.open("rb") as f:header=f.read(64)
        add("real map package",header[:4] in (b"\xc1\x83\x2a\x9e",b"\x9e\x2a\x83\xc1"),"Git LFS pointer" if header.startswith(b"version https://git-lfs") else header[:4].hex())
    except OSError as e:add("real map package",False,str(e))
    bat=engine/"Engine/Build/BatchFiles"/("RunUAT.bat" if sys.platform=="win32" else "RunUAT.sh")
    add("Unreal automation tool",bat.is_file(),bat)
    sdk=os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    add("Android SDK",bool(sdk and pathlib.Path(sdk).is_dir()),"configured" if sdk else "not configured")
    return result
def inspect_apk(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        arm=any(n.startswith("lib/arm64-v8a/") and n.endswith(".so") for n in names)
        native_ue=any(n.startswith("lib/arm64-v8a/") and pathlib.PurePosixPath(n).name in ("libUnreal.so","libUE4.so") for n in names)
        data=[n for n in names if n.startswith("assets/") and n.lower().endswith((".pak",".ucas",".obb",".obb.png"))]
        return {"arm64_native":arm,"unreal_native":native_ue,"embedded_game_data":data,"embedded_payload_bytes":sum(z.getinfo(n).file_size for n in data),"note":"Structural evidence only; offline launch and real City Sample content require device test."}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--project",type=pathlib.Path)
    a.add_argument("--engine",type=pathlib.Path)
    a.add_argument("--work",type=pathlib.Path,default=pathlib.Path("."))
    a.add_argument("--map",choices=["Small","Big"],default="Small")
    a.add_argument("--apk",type=pathlib.Path)
    v=a.parse_args()
    if v.apk:
        r=inspect_apk(v.apk);print(json.dumps(r,indent=2));return 0 if r["unreal_native"] and r["embedded_game_data"] else 2
    if not v.project or not v.engine:a.error("--project and --engine required unless --apk is used")
    r=inspect(v.project,v.engine,v.work,v.map);print(json.dumps(r,indent=2));return 0 if all(i["ok"] for i in r) else 2
if __name__=="__main__":sys.exit(main())
