#!/usr/bin/env python3
"""Prepare a private, legally acquired City Sample project for an experimental Android build.
No source assets are included. Run on a COPY of the project, not the original.
"""
import argparse, json, pathlib, re, shutil, subprocess, sys
from tempfile import TemporaryDirectory

MAP="/Game/Map/Small_City_LVL"
BIG_MAP="/Game/Map/Big_City_LVL"
LFS=b"version https://git-lfs.github.com/spec/v1"
def edit_ini(path, changes, remove_prefixes=(), additions=None):
    text=path.read_text(encoding="utf-8-sig") if path.exists() else ""
    lines=text.splitlines()
    out=[]
    section=""
    seen=set()
    found=set()
    additions=additions or {}
    def finish():
        if section not in found:
            for k,v in changes.get(section,{}).items():
                if (section,k) not in seen:out.append(f"{k}={v}")
            out.extend(additions.get(section,[]))
            if section:found.add(section)
    for line in lines:
        m=re.fullmatch(r"\s*\[([^\]]+)\]\s*",line)
        if m:
            finish()
            section=m.group(1)
            out.append(line)
            continue
        key=line.partition("=")[0].strip()
        if any(section==sec and line.lstrip().startswith(prefix) for sec,prefix in remove_prefixes):
            continue
        if key in changes.get(section,{}):
            if (section,key) not in seen:
                out.append(f"{key}={changes[section][key]}")
                seen.add((section,key))
        elif line not in additions.get(section,[]):
            out.append(line)
    finish()
    for sec in dict.fromkeys([*changes,*additions]):
        if sec not in found:
            out.extend(["",f"[{sec}]"])
            out.extend(f"{k}={v}" for k,v in changes.get(sec,{}).items())
            out.extend(additions.get(sec,[]))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("\n".join(out)+"\n",encoding="utf-8")

def check_asset(path):
    if not path.is_file():raise RuntimeError("Missing original asset: "+str(path))
    with path.open("rb") as f:header=f.read(64)
    if header.startswith(LFS):raise RuntimeError("Unresolved Git LFS pointer: "+str(path))
    if len(header)<4 or header[:4] not in (b"\xc1\x83\x2a\x9e",b"\x9e\x2a\x83\xc1"):
        raise RuntimeError("Not a recognized Unreal package: "+str(path))

def prepare(project, config_only=False):
    uproject=project/"CitySample.uproject"
    if not uproject.exists():raise RuntimeError("Select the folder containing CitySample.uproject")
    if not config_only:
        check_asset(project/("Content"+MAP.removeprefix("/Game")+".umap"))
        assets=project/"Content/Building"
        if not assets.exists():raise RuntimeError("Missing original building assets")
        count=0
        for p in assets.rglob("*.uasset"):
            check_asset(p)
            count+=1
        if count<100:raise RuntimeError("Incomplete building asset collection")
        print("Verified package headers for",count,"building assets")
    cfg=project/"Config"
    backup=project/"MobilePortOriginalConfig"
    if not backup.exists():
        shutil.copytree(cfg,backup)
        shutil.copy2(uproject,backup/"CitySample.uproject")
    descriptor=json.loads(uproject.read_text(encoding="utf-8-sig"))
    platforms=descriptor.setdefault("TargetPlatforms",[])
    if "Android" not in platforms:platforms.append("Android")
    uproject.write_text(json.dumps(descriptor,indent=2)+"\n")
    render="/Script/Engine.RendererSettings"
    maps="/Script/EngineSettings.GameMapsSettings"
    system="SystemSettings"
    android="/Script/AndroidRuntimeSettings.AndroidRuntimeSettings"
    settings={maps:{"GameDefaultMap":MAP+"."+MAP.rsplit("/",1)[1]},render:{
        "r.RayTracing":"False","r.DynamicGlobalIlluminationMethod":"0",
        "r.ReflectionMethod":"0","r.Shadow.Virtual.Enable":"0","r.MobileHDR":"True",
        "r.Mobile.ShadingPath":"0","r.Mobile.AllowMovableDirectionalLights":"True",
        "r.Mobile.EnableStaticAndCSMShadowReceivers":"True","r.AllowStaticLighting":"True",
        "r.DefaultFeature.MotionBlur":"False","r.DefaultFeature.AmbientOcclusion":"False",
        "r.Nanite.ProjectEnabled":"False"},
        system:{"r.Nanite":"0","r.Lumen.HardwareRayTracing":"0","r.LumenScene.FarField":"0",
        "r.Streaming.PoolSize":"700","r.Streaming.MipBias":"1","r.ShadowQuality":"2",
        "r.ViewDistanceScale":"0.65","r.MotionBlurQuality":"0","r.VolumetricFog":"0",
        "r.BloomQuality":"2","t.MaxFPS":"30"},
        android:{"PackageName":"com.westhaven.citysampleoffline","bBuildForArm64":"True",
        "bSupportsVulkan":"True","bSupportsVulkanSM5":"False","bBuildForES31":"True",
        "Orientation":"Landscape","bPackageDataInsideApk":"True","bUseExternalFilesDir":"True"}}
    edit_ini(cfg/"DefaultEngine.ini",settings)
    packaging="/Script/UnrealEd.ProjectPackagingSettings"
    edit_ini(cfg/"DefaultGame.ini",{packaging:{"bCookAll":"False","bCookMapsOnly":"False","UsePakFile":"True","bCompressed":"True"}},[(packaging,"+MapsToCook="),(packaging,"-MapsToCook="),(packaging,"!MapsToCook=")],{packaging:["!MapsToCook=ClearArray",'+MapsToCook=(FilePath="'+MAP+'")']})
    edit_ini(cfg/"DefaultInput.ini",{"/Script/Engine.InputSettings":{"bAlwaysShowTouchInterface":"True","bShowConsoleOnFourFingerTap":"False","DefaultTouchInterface":"/Engine/MobileResources/HUD/DefaultVirtualJoysticks.DefaultVirtualJoysticks"}})
    print("Experimental Android config applied. This does not rebuild geometry, materials or gameplay HUD.")
    print("Backup:",backup)
def build(project, engine, output):
    if not engine:raise RuntimeError("--engine must point to a compatible Unreal installation with Android SDK/NDK")
    path=engine/"Engine/Build/BatchFiles"/("RunUAT.bat" if sys.platform=="win32" else "RunUAT.sh")
    if not path.is_file():raise RuntimeError("Missing Unreal RunUAT: "+str(path))
    output.mkdir(parents=True,exist_ok=True)
    command=[str(path),"BuildCookRun","-project="+str(project/"CitySample.uproject"),"-noP4",
        "-platform=Android","-cookflavor=ASTC","-clientconfig=Development","-map="+MAP,
        "-build","-cook","-stage","-pak","-package","-archive","-archivedirectory="+str(output),"-unattended"]
    if sys.platform=="win32":command=["cmd","/c",*command]
    subprocess.run(command,check=True)
    apks=list(output.rglob("*.apk"))
    if not apks:raise RuntimeError("Build returned without APK")
    for p in apks:print("BUILD_APK",p,p.stat().st_size)
    if list(output.rglob("*.obb")):print("WARNING: separate expansion data exists; not a single self-contained APK")
def selftest():
    with TemporaryDirectory() as d:
        p=pathlib.Path(d)
        (p/"Config").mkdir()
        (p/"CitySample.uproject").write_text('{"TargetPlatforms":["Windows"]}')
        (p/"Config/DefaultEngine.ini").write_text("[/Script/EngineSettings.GameMapsSettings]\nGameDefaultMap=Original\n[/Script/Engine.RendererSettings]\nr.RayTracing=True\n[SystemSettings]\nr.Nanite=1\n")
        (p/"Config/DefaultGame.ini").write_text('[/Script/UnrealEd.ProjectPackagingSettings]\n+MapsToCook=(FilePath="/Game/Map/Big_City_LVL")\n')
        prepare(p,True)
        files=[p/"Config/DefaultEngine.ini",p/"Config/DefaultGame.ini",p/"Config/DefaultInput.ini",p/"CitySample.uproject"]
        first=[f.read_text() for f in files]
        prepare(p,True)
        assert [f.read_text() for f in files]==first, "patch not idempotent"
        assert "r.RayTracing=False" in first[0] and "GameDefaultMap="+MAP in first[0]
        assert "Big_City_LVL" not in first[1] and first[1].count("+MapsToCook=")==1
        assert "Android" in json.loads(first[3])["TargetPlatforms"]
        try:prepare(p,False)
        except RuntimeError as e:assert "Missing original asset" in str(e)
        else:raise AssertionError("Missing map was accepted")
        f=p/"pointer.uasset";f.write_bytes(LFS+b"\n")
        try:check_asset(f)
        except RuntimeError as e:assert "Unresolved" in str(e)
        else:raise AssertionError("LFS pointer accepted")
        print("SELFTEST_OK")
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--project",type=pathlib.Path)
    a.add_argument("--engine",type=pathlib.Path)
    a.add_argument("--output",type=pathlib.Path,default=pathlib.Path("CitySampleAndroidBuild"))
    a.add_argument("--map",choices=["small","big"],default="small",help="Small is a test map; big is the original Matrix city")
    a.add_argument("--config-only",action="store_true",help="Patch configuration without claiming that assets exist; cannot build")
    a.add_argument("--build",action="store_true")
    a.add_argument("--selftest",action="store_true")
    args=a.parse_args()
    if args.map=="big":MAP=BIG_MAP
    if args.selftest:
        MAP="/Game/Map/Small_City_LVL"
        selftest()
    else:
        if not args.project:a.error("--project required")
        if args.build and args.config_only:a.error("--config-only cannot be combined with --build")
        prepare(args.project.resolve(),args.config_only)
        if args.build:build(args.project.resolve(),args.engine.resolve() if args.engine else None,args.output.resolve())
