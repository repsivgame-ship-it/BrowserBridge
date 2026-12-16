package com.westhaven.hillbomb;
import android.app.Activity;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import android.graphics.Color;
import android.net.Uri;
import java.io.*;
import java.util.*;

public class MainActivity extends Activity {
 static final String HOST="appassets.androidplatform.net";
 WebView web;
 @Override public void onCreate(Bundle b){
  super.onCreate(b);
  getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  immersive();
  web=new WebView(this);web.setBackgroundColor(Color.BLACK);
  web.setLayerType(View.LAYER_TYPE_HARDWARE,null);
  WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);
  s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMediaPlaybackRequiresUserGesture(false);
  s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportZoom(false);
  web.setWebChromeClient(new WebChromeClient(){
   @Override public void onPermissionRequest(PermissionRequest r){r.deny();}
  });
  web.setWebViewClient(new WebViewClient(){
   @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return !HOST.equals(r.getUrl().getHost());}
   @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){return local(r);}
   @Override public boolean onRenderProcessGone(WebView w,RenderProcessGoneDetail d){
    Toast.makeText(MainActivity.this,"Grafikspeicher erschöpft. Bitte App neu starten.",Toast.LENGTH_LONG).show();finish();return true;
   }
  });
  setContentView(web);web.loadUrl("https://"+HOST+"/index.html?mobile=1&tiles=0");
 }
 void immersive(){getWindow().getDecorView().setSystemUiVisibility(5894|1024|512);}
 @Override public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)immersive();}
 WebResourceResponse error(int n,String msg){return new WebResourceResponse("text/plain","UTF-8",n,msg,new HashMap<String,String>(),new ByteArrayInputStream(msg.getBytes()));}
 String mime(String p){
  String x=p.toLowerCase(Locale.ROOT);
  if(x.endsWith(".js")||x.endsWith(".mjs"))return "application/javascript";
  if(x.endsWith(".html"))return "text/html";if(x.endsWith(".css"))return "text/css";
  if(x.endsWith(".json")||x.endsWith(".gltf"))return "application/json";
  if(x.endsWith(".glb"))return "model/gltf-binary";if(x.endsWith(".wasm"))return "application/wasm";
  if(x.endsWith(".png"))return "image/png";if(x.endsWith(".jpg")||x.endsWith(".jpeg"))return "image/jpeg";
  if(x.endsWith(".webp"))return "image/webp";if(x.endsWith(".svg"))return "image/svg+xml";
  if(x.endsWith(".mp3"))return "audio/mpeg";if(x.endsWith(".ogg"))return "audio/ogg";if(x.endsWith(".wav"))return "audio/wav";
  if(x.endsWith(".woff2"))return "font/woff2";if(x.endsWith(".ktx2"))return "image/ktx2";
  return "application/octet-stream";
 }
 WebResourceResponse local(WebResourceRequest r){
  Uri u=r.getUrl();
  if(!"https".equals(u.getScheme())||!HOST.equals(u.getHost()))return error(403,"Offline");
  String p=u.getPath();if(p==null||p.equals("/"))p="/index.html";
  if(p.contains("..")||p.indexOf('\\')>=0)return error(403,"Forbidden");
  try{
   InputStream in=getAssets().open("game"+p,android.content.res.AssetManager.ACCESS_STREAMING);
   Map<String,String> h=new HashMap<>();h.put("Cache-Control","no-cache");
   return new WebResourceResponse(mime(p),null,200,"OK",h,in);
  }catch(IOException e){return error(404,"Not found");}
 }
 @Override public void onBackPressed(){web.evaluateJavascript("window.dispatchEvent(new KeyboardEvent('keydown',{code:'Escape',key:'Escape'}));setTimeout(()=>window.dispatchEvent(new KeyboardEvent('keyup',{code:'Escape',key:'Escape'})),120)",null);}
 @Override protected void onPause(){super.onPause();web.onPause();}
 @Override protected void onResume(){super.onResume();if(web!=null)web.onResume();}
 @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}