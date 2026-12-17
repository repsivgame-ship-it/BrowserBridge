#!/usr/bin/env python3
"""Build-time-only bridge. The Android runtime never loads Three.js or a WebView."""
from pathlib import Path
import sys
p=Path(sys.argv[1])
src=p/"src/main.js"
text=src.read_text()
anchor="Object.assign(window, { __G: G, __world: world, __scene: scene, __camera: camera, __env: env, __player: G.player, __sim: G.sim, __input: input, __renderer: renderer });"
assert anchor in text
exporter=Path(__file__).with_name("export-original.js")
(p/"src/native-export.js").write_bytes(exporter.read_bytes())
text=text.replace(anchor,anchor+"\nwindow.__nativeExtract=async()=>{const {exportOriginalDistrict}=await import('./native-export.js');return exportOriginalDistrict(scene,world,{radius:420});};",1)
src.write_text(text)
print("NATIVE_EXPORT_BRIDGE_READY")
