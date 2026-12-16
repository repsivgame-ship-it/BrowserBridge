#!/usr/bin/env python3
"""Generate a small independent offline launcher that reads the installed original APK."""
from pathlib import Path
src=Path("hillbomb-mobile/MainActivity.java").read_text()
def sub(a,b):
    global src
    if a not in src: raise RuntimeError("Missing host anchor: "+a[:80])
    src=src.replace(a,b,1)
sub("package com.westhaven.hillbomb;","package com.westhaven.hillbomb.repair;")
sub("import java.util.*;","import java.util.*;\nimport java.util.zip.*;\nimport android.content.res.AssetManager;\nimport android.content.pm.PackageManager;")
sub(" WebView web;"," WebView web;\n AssetManager original;\n ZipFile originalZip;\n static final String ORIGINAL=\"com.westhaven.hillbomb\";")
sub("  immersive();\n  web=new WebView(this);",'''  immersive();
  try {
   original=getPackageManager().getResourcesForApplication(ORIGINAL).getAssets();
   try { originalZip=new ZipFile(getPackageManager().getApplicationInfo(ORIGINAL,0).publicSourceDir); } catch(Exception ignored){}
   try(InputStream test=openOriginal("game/index.html")) { if(test.read()<0)throw new IOException("Empty game"); }
  } catch(Exception ex) {
   TextView t=new TextView(this);t.setTextColor(Color.WHITE);t.setBackgroundColor(Color.BLACK);t.setTextSize(20);t.setPadding(35,35,35,35);
   t.setText("HILLBOMB ist nicht erreichbar.\\n\\nDie große Original-App muss installiert bleiben.\\n"+ex.toString());
   setContentView(t);return;
  }
  web=new WebView(this);''')
sub('  web.setWebChromeClient(new WebChromeClient(){','''  web.setWebChromeClient(new WebChromeClient(){
   @Override public boolean onConsoleMessage(ConsoleMessage m){android.util.Log.d("HillbombRepair",m.message()+" @"+m.lineNumber());return true;}''')
sub('    Toast.makeText(MainActivity.this,"Grafikspeicher erschöpft. Bitte App neu starten.",Toast.LENGTH_LONG).show();finish();return true;','''    w.destroy();web=null;
    TextView t=new TextView(MainActivity.this);t.setTextColor(Color.WHITE);t.setBackgroundColor(Color.BLACK);t.setPadding(30,30,30,30);t.setTextSize(19);
    t.setText("Der Android-WebView wurde beendet.\\n"+(d.didCrash()?"Renderer-Absturz":"Möglicher Speichermangel")+"\\nDie Originaldaten sind weiterhin installiert. Tippen zum Neustart.");
    t.setOnClickListener(v->recreate());setContentView(t);return true;''')
sub('/index.html?mobile=1&tiles=0','/index.html?mobile=1&tiles=0&q=low')
sub(' WebResourceResponse local(WebResourceRequest r){',''' InputStream openOriginal(String path)throws IOException{
  if(originalZip!=null){ZipEntry e=originalZip.getEntry("assets/"+path);if(e!=null)return originalZip.getInputStream(e);}
  return original.open(path,AssetManager.ACCESS_STREAMING);
 }
 byte[] readAll(InputStream in)throws IOException{try(InputStream src=in;ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[16384];int n;while((n=src.read(b))!=-1)out.write(b,0,n);return out.toByteArray();}}
 WebResourceResponse local(WebResourceRequest r){''')
sub('   InputStream in=getAssets().open("game"+p,android.content.res.AssetManager.ACCESS_STREAMING);\n   Map<String,String> h=new HashMap<>();h.put("Cache-Control","no-cache");\n   return new WebResourceResponse(mime(p),null,200,"OK",h,in);','''   InputStream in;
   String type=mime(p);
   Map<String,String> h=new HashMap<>();h.put("Cache-Control","no-cache");
   if(p.equals("/repair.js")){
     in=getAssets().open("repair.js");type="application/javascript";
   }else if(p.equals("/index.html")){
     String html=new String(readAll(openOriginal("game"+p)),java.nio.charset.StandardCharsets.UTF_8);
     html=html.replace("<head>","<head><script src=\\"/repair.js\\"></script>");
     in=new ByteArrayInputStream(html.getBytes(java.nio.charset.StandardCharsets.UTF_8));type="text/html";
   }else{
     in=openOriginal("game"+p);
     if(p.startsWith("/assets/map/")&&p.endsWith(".gz")){
       in=new GZIPInputStream(in,65536);type="application/octet-stream";
       android.util.Log.d("HillbombRepair","Native gzip: "+p);
     }
   }
   String charset=(type.equals("text/html")||type.equals("application/javascript")||type.equals("application/json")||type.equals("text/css"))?"UTF-8":null;
   return new WebResourceResponse(type,charset,200,"OK",h,in);''')
sub('  }catch(IOException e){return error(404,"Not found");}','  }catch(IOException e){android.util.Log.e("HillbombRepair","Local asset "+p,e);return error(404,"Not found");}')
sub(' @Override public void onBackPressed(){web.evaluateJavascript',' @Override public void onBackPressed(){if(web==null){super.onBackPressed();return;}web.evaluateJavascript')
sub(' @Override protected void onPause(){super.onPause();web.onPause();}',' @Override protected void onPause(){super.onPause();if(web!=null)web.onPause();}')
sub(' @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}',' @Override protected void onDestroy(){if(web!=null)web.destroy();if(originalZip!=null)try{originalZip.close();}catch(IOException ignored){}super.onDestroy();}')
out=Path("build/repair/MainActivity.java");out.parent.mkdir(parents=True,exist_ok=True);out.write_text(src)
print("REPAIR_HOST_GENERATED")
