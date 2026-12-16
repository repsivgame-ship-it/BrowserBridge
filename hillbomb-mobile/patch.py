#!/usr/bin/env python3
"""Apply independent mobile glue to a temporary personal test checkout."""
import pathlib, sys
p=pathlib.Path(sys.argv[1])
overlay=pathlib.Path(__file__).with_name("mobile.js")
(p/"src/hb-mobile.js").write_bytes(overlay.read_bytes())
def replace(path,old,new):
    f=p/path
    s=f.read_text()
    if old not in s:raise RuntimeError("Upstream changed: "+str(path)+" missing "+old[:100])
    f.write_text(s.replace(old,new,1))
replace("index.html","<meta charset=\"utf-8\" />","<meta charset=\"utf-8\" /><meta name=\"viewport\" content=\"width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover\" />")
replace("src/main.js","import { createInput } from './player/input.js';","import { createInput } from './player/input.js';\nimport { installMobile } from './hb-mobile.js';\ninstallMobile();")
replace("src/main.js","input.wantPointerLock = true;","input.wantPointerLock = !params.has('mobile');")
replace("src/player/input.js","const pressT = new Map(),","addEventListener('hb-touch-look', e => { mdx += Number(e.detail?.dx)||0; mdy += Number(e.detail?.dy)||0; lastMouseMove = performance.now(); });\n  const pressT = new Map(),")
replace("src/player/input.js","Object.assign(api.axes, { throttle, brake, steer, moveX, moveY, lookX, lookY, digitalSteer, digitalPedals });","const touch = window.__hbTouchAxes;\n    if (touch?.active) { moveX = touch.x; moveY = touch.y; steer = touch.x; digitalSteer = false; }\n    Object.assign(api.axes, { throttle, brake, steer, moveX, moveY, lookX, lookY, digitalSteer, digitalPedals });")
replace("src/game/quality.js","if (!PRESETS[preset]) { const d = detectPreset();","if (!PRESETS[preset] && params.has('mobile')) preset='low';\n  if (!PRESETS[preset]) { const d = detectPreset();")
replace("src/game/quality.js","const q = { ...PRESETS[preset], name: preset === 'ultra' ? 'high' : preset, preset, auto, gpu };","const q = { ...PRESETS[preset], name: preset === 'ultra' ? 'high' : preset, preset, auto, gpu };\n  if (params.has('mobile') && preset==='low') Object.assign(q,{pixelRatio:0.85,traffic:8,facadeRes:256,texCap:768,minScale:0.5});")
print("MOBILE_PATCH_OK")
