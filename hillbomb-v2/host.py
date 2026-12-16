#!/usr/bin/env python3
from pathlib import Path
src=Path("hillbomb-mobile/MainActivity.java").read_text()
def sub(a,b):
 global src
 assert a in src,a
 src=src.replace(a,b,1)
sub("package com.westhaven.hillbomb;","package com.westhaven.hillbomb.v2;")
sub("  web.setLayerType(View.LAYER_TYPE_HARDWARE,null);","  // Default hardware acceleration; no extra full-size hardware layer.")
sub("  WebSettings s=web.getSettings();","  WebView.setWebContentsDebuggingEnabled(true);\n  WebSettings s=web.getSettings();")
sub('   @Override public void onPermissionRequest(PermissionRequest r){r.deny();}','   @Override public void onPermissionRequest(PermissionRequest r){r.deny();}\n   @Override public boolean onConsoleMessage(ConsoleMessage m){android.util.Log.d("HillbombV2",m.message());return true;}')
sub('/index.html?mobile=1&tiles=0','/index.html?mobile=1&tiles=0&q=low&mode=explore&play')
sub('   Map<String,String> h=new HashMap<>();h.put("Cache-Control","no-cache");','''   Map<String,String> h=new HashMap<>();h.put("Cache-Control","no-cache");
   try(android.content.res.AssetFileDescriptor fd=getAssets().openFd("game"+p)){h.put("Content-Length",Long.toString(fd.getLength()));}catch(IOException ignored){}
   h.put("X-Content-Type-Options","nosniff");''')
sub('return new WebResourceResponse(mime(p),null,200,"OK",h,in);','return new WebResourceResponse(mime(p),p.endsWith(".js")||p.endsWith(".html")||p.endsWith(".json")||p.endsWith(".css")?"UTF-8":null,200,"OK",h,in);')
sub('  setContentView(web);web.loadUrl','''  setContentView(web);
  new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(()->{
   if(web!=null&&!isFinishing())web.evaluateJavascript("JSON.stringify({ready:!!window.__hbReady,stage:document.querySelector('#boot .stage')?.textContent,error:window.__hbLastError||''})",v->android.util.Log.i("HillbombV2","BOOT_STATUS "+v));
  },30000);
  web.loadUrl''')
out=Path("build/v2/MainActivity.java");out.parent.mkdir(parents=True,exist_ok=True);out.write_text(src)
