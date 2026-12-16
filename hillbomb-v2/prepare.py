#!/usr/bin/env python3
"""Mobile adaptation, using original HILLBOMB map and assets without changing geometry."""
from pathlib import Path
import gzip,json,sys,subprocess
p=Path(sys.argv[1])
# Reuse original independently authored touch integration.
subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/"hillbomb-mobile/patch.py"),str(p)],check=True)
def sub(path,a,b):
 f=p/path;s=f.read_text()
 if a not in s:raise RuntimeError("Upstream changed: "+str(path)+" "+a[:80])
 f.write_text(s.replace(a,b,1))
# Pre-decompress original city bytes at build time. Keep paths and content schema unchanged.
m=p/"public/assets/map"
meta=json.loads((m/"meta.json").read_text())
for name in ("height.bin.gz","surf.bin.gz","roads.json.gz","buildings.bin.gz","extras.json.gz"):
 f=m/name;raw=gzip.decompress(f.read_bytes());f.write_bytes(raw);meta["sizes"][name]=len(raw)
 print("LOCAL_MAP",name,len(raw),flush=True)
(m/"meta.json").write_text(json.dumps(meta))
sub("src/world/v2/mapdata.js","const bufs = await Promise.all(files.map(f => fetchBuf(f, (n) => { got.set(f, n); tick(); }).then(gunzip)));","""const bufs = [];
  for (const f of files) {
    const r = await fetch(BASE + f);
    if (!r.ok) throw new Error('Local map '+f+': '+r.status);
    const b = await gunzip(await r.arrayBuffer());
    if (b.byteLength !== meta.sizes[f]) throw new Error('Local map size mismatch: '+f);
    bufs.push(b); got.set(f, b.byteLength); tick();
    await new Promise(resolve => setTimeout(resolve, 0));
  }""")
sub("src/world/v2/world2.js","'Downloading San Francisco'","'Loading local San Francisco'")
# Initial streaming area is smaller on mobile. No tiles are removed from the game.
sub("src/world/v2/stream.js","this.providers.push(p); this.loaded.set(p.name, new Map());","""if (new URLSearchParams(location.search).has('mobile') && Number.isFinite(p.range)) {
      p.range = Math.min(p.range, /far|terrain/i.test(p.name) ? 1350 : 650);
    }
    this.providers.push(p); this.loaded.set(p.name, new Map());""")
# Boot fills only the nearby original tiles, with a paint opportunity between tasks.
sub("src/world/v2/stream.js","  // metres a tile's load priority", """  async fillMobile(x, z, progress) {
    this.focus.x=x;this.focus.z=z;
    const todo=this._plan();let i=0;
    for(const job of todo){this._run(job);progress?.(++i/Math.max(1,todo.length));await new Promise(r=>setTimeout(r,0));}
  }
  // metres a tile's load priority""")
sub("src/world/v2/world2.js","stream.fill(sp.x, sp.z, p => progress(0.66 + p * 0.28, 'Building the neighbourhood'));","""if (new URLSearchParams(location.search).has('mobile')) {
    await stream.fillMobile(sp.x, sp.z, p => progress(0.66 + p * 0.28, 'Building the neighbourhood'));
  } else stream.fill(sp.x, sp.z, p => progress(0.66 + p * 0.28, 'Building the neighbourhood'));""")
sub("src/game/quality.js","pixelRatio:0.85,traffic:8,facadeRes:256,texCap:768,minScale:0.5","pixelRatio:0.72,traffic:8,facadeRes:512,texCap:768,minScale:0.5")
# Avoid expensive boot precompile of every hidden landmark; compile on demand.
sub("src/main.js","try { renderer.compile(scene, camera); }","try { if (!params.has('mobile')) renderer.compile(scene, camera); }")
sub("src/main.js","const seen = new Set(), todo = [];","if (!params.has('mobile')) {\n  const seen = new Set(), todo = [];")
sub("src/main.js","} catch (err) { console.warn('[boot] hidden precompile', err); }","} } catch (err) { console.warn('[boot] hidden precompile', err); }")
sub("src/main.js","try { frame(1 / 60); frame(1 / 60); }","try { if (!params.has('mobile')) { frame(1 / 60); frame(1 / 60); } }")
sub("src/main.js","try { await texWarm.flush(); }","try { if (!params.has('mobile')) await texWarm.flush(); }")
sub("src/main.js","setLoad(1, 'Ready');","window.__hbReady = true;\nsetLoad(1, 'Ready');")
sub("src/main.js","const t0 = performance.now(); G.dynres?.begin(); frame(dt);","const t0 = performance.now(); G.dynres?.begin(); frame(dt); window.__hbFrames=(window.__hbFrames||0)+1; if(window.__hbFrames===2){console.info('HILLBOMB_FRAME_OK');window.__hbStartPos={x:G.player.pos.x,z:G.player.pos.z}} if(window.__hbStartPos&&!window.__hbMoveLogged&&Math.hypot(G.player.pos.x-window.__hbStartPos.x,G.player.pos.z-window.__hbStartPos.z)>.35){window.__hbMoveLogged=true;console.info('HILLBOMB_DRIVE_OK')}")
# Half-float color buffers aren't available on all mobile GPUs.
sub("src/render/post.js","type: THREE.HalfFloatType, samples: useAO ? 0 : quality.msaa","type: renderer.extensions.has('EXT_color_buffer_float') ? THREE.HalfFloatType : THREE.UnsignedByteType, samples: useAO ? 0 : quality.msaa")
# Use the original base scene + color output. Reduce post-processing passes on the mobile low preset.
sub("src/render/post.js","composer.addPass(bloom);","composer.addPass(bloom);\n  if (new URLSearchParams(location.search).has('mobile') && quality.name==='low') bloom.enabled=false;")
sub("src/render/post.js","if (useAO || !quality.msaa) { smaa =","if ((useAO || !quality.msaa) && !new URLSearchParams(location.search).has('mobile')) { smaa =")
# Visible JS diagnostics, including boot stage, and no title cinematics on phone.
sub("index.html","</head>","""<script>
window.__hbLastError='';
window.addEventListener('error',e=>{if(e instanceof ErrorEvent){window.__hbLastError=e.message;show(e.message)}});
window.addEventListener('unhandledrejection',e=>{window.__hbLastError=String(e.reason?.stack||e.reason);show(window.__hbLastError)});
function show(msg){let el=document.getElementById('hb-error');if(!el){el=document.createElement('pre');el.id='hb-error';el.style.cssText='position:fixed;inset:0;z-index:2147483647;background:#141820;color:white;padding:24px;white-space:pre-wrap;overflow:auto';document.body.appendChild(el)}el.textContent='HILLBOMB: '+msg}
</script></head>""")
print("HILLBOMB_V2_PATCH_OK")
