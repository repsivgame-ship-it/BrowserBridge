package com.westhaven.hillbomb.browser;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.widget.Toast;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.*;
import java.util.concurrent.*;
import java.util.zip.*;

public class LocalService extends Service {
 static final String ORIGINAL="com.westhaven.hillbomb";
 private ServerSocket server;
 private ZipFile game;
 private ExecutorService pool;
 private String token;
 private final Handler ui=new Handler(Looper.getMainLooper());
 @Override public IBinder onBind(Intent i){return null;}
 @Override public int onStartCommand(Intent i,int flags,int id){
  NotificationManager nm=getSystemService(NotificationManager.class);
  nm.createNotificationChannel(new NotificationChannel("local","HILLBOMB local server",NotificationManager.IMPORTANCE_LOW));
  PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,LocalService.class).setAction("STOP"),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  startForeground(31,new Notification.Builder(this,"local").setSmallIcon(android.R.drawable.ic_media_play).setContentTitle("HILLBOMB läuft lokal").setContentText("Keine Spieldaten aus dem Internet").addAction(new Notification.Action.Builder(null,"Beenden",stop).build()).build());
  if(i==null||"STOP".equals(i.getAction())){stopSelf();return START_NOT_STICKY;}
  try{
   if(server==null){
    game=new ZipFile(getPackageManager().getApplicationInfo(ORIGINAL,0).publicSourceDir);
    if(game.getEntry("assets/game/index.html")==null)throw new IOException("Original-App enthält keine Spielseite.");
    byte[] k=new byte[24];new SecureRandom().nextBytes(k);token=android.util.Base64.encodeToString(k,android.util.Base64.URL_SAFE|android.util.Base64.NO_WRAP|android.util.Base64.NO_PADDING);
    server=new ServerSocket(0,32,InetAddress.getByName("127.0.0.1"));
    pool=Executors.newFixedThreadPool(8);
    new Thread(()->{while(server!=null&&!server.isClosed()){try{Socket c=server.accept();pool.execute(()->serve(c));}catch(Exception e){break;}}},"hillbomb-loopback").start();
   }
   String u="http://127.0.0.1:"+server.getLocalPort()+"/index.html?mobile=1&tiles=0&q=low&mode=explore&session="+token+(i.getBooleanExtra("small",false)?"&map=v1":"");
   Intent b=new Intent(Intent.ACTION_VIEW,Uri.parse(u)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);b.setPackage("com.android.chrome");
   try{startActivity(b);}catch(ActivityNotFoundException ex){b.setPackage(null);startActivity(b);}
  }catch(Exception e){Toast.makeText(this,"Original-App nicht erreichbar: "+e.getMessage(),Toast.LENGTH_LONG).show();stopSelf();}
  return START_NOT_STICKY;
 }
 private static String line(InputStream in)throws IOException{
  ByteArrayOutputStream b=new ByteArrayOutputStream();int c;
  while((c=in.read())!=-1&&c!=10){if(c!=13)b.write(c);if(b.size()>8192)throw new IOException("line too long");}
  return c==-1&&b.size()==0?null:b.toString("UTF-8");
 }
 private String mime(String p){String x=p.toLowerCase(Locale.ROOT);
  if(x.endsWith(".js")||x.endsWith(".mjs"))return "application/javascript; charset=utf-8";
  if(x.endsWith(".html"))return "text/html; charset=utf-8";if(x.endsWith(".css"))return "text/css; charset=utf-8";
  if(x.endsWith(".json")||x.endsWith(".gltf"))return "application/json";
  if(x.endsWith(".png"))return "image/png";if(x.endsWith(".jpg")||x.endsWith(".jpeg"))return "image/jpeg";
  if(x.endsWith(".webp"))return "image/webp";if(x.endsWith(".svg"))return "image/svg+xml";
  if(x.endsWith(".mp3"))return "audio/mpeg";if(x.endsWith(".ogg"))return "audio/ogg";if(x.endsWith(".wav"))return "audio/wav";
  if(x.endsWith(".wasm"))return "application/wasm";if(x.endsWith(".woff2"))return "font/woff2";return "application/octet-stream";
 }
 private byte[] read(InputStream i)throws IOException{try(InputStream in=i;ByteArrayOutputStream o=new ByteArrayOutputStream()){byte[] b=new byte[16384];int n;while((n=in.read(b))!=-1)o.write(b,0,n);return o.toByteArray();}}
 private void send(OutputStream out,int code,String reason,String type,long len,String extra)throws IOException{
  out.write(("HTTP/1.1 "+code+" "+reason+"\r\nContent-Type: "+type+"\r\n"+(len>=0?"Content-Length: "+len+"\r\n":"")+"Connection: close\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n"+extra+"\r\n").getBytes(StandardCharsets.US_ASCII));
 }
 private void fail(OutputStream out,int code,String reason)throws IOException{byte[] b=reason.getBytes(StandardCharsets.UTF_8);send(out,code,reason,"text/plain",b.length,"");out.write(b);}
 private void serve(Socket c){try(Socket socket=c;InputStream in=new BufferedInputStream(c.getInputStream());OutputStream out=new BufferedOutputStream(c.getOutputStream())){
  c.setSoTimeout(15000);String first=line(in);if(first==null)return;String[] r=first.split(" ");if(r.length!=3)return;
  Map<String,String> headers=new HashMap<>();String h;for(int n=0;n<100&&(h=line(in))!=null&&!h.isEmpty();n++){int k=h.indexOf(':');if(k>0)headers.put(h.substring(0,k).toLowerCase(Locale.ROOT),h.substring(k+1).trim());}
  if(!("127.0.0.1:"+server.getLocalPort()).equals(headers.get("host"))){fail(out,403,"Forbidden");return;}
  if(!r[0].equals("GET")&&!r[0].equals("HEAD")){fail(out,405,"Method Not Allowed");return;}
  URI u=new URI(r[1]);String p=u.getPath();if(p==null||p.contains("..")||p.indexOf('\\')>=0||!p.startsWith("/")){fail(out,403,"Forbidden");return;}
  if(p.equals("/"))p="/index.html";
  boolean login=p.equals("/index.html")&&Arrays.asList((u.getRawQuery()==null?"":u.getRawQuery()).split("&")).contains("session="+token);
  boolean cookie=Arrays.stream(headers.getOrDefault("cookie","").split(";")).anyMatch(x->x.trim().equals("hb_session="+token));
  if(!login&&!cookie){fail(out,403,"Forbidden");return;}
  String extra=login?"Set-Cookie: hb_session="+token+"; Path=/; HttpOnly; SameSite=Strict\r\n":"";
  if(p.equals("/repair.js")){
   byte[] b=read(getAssets().open("repair.js"));send(out,200,"OK",mime(p),b.length,extra);if(!r[0].equals("HEAD"))out.write(b);return;
  }
  ZipEntry e=game.getEntry("assets/game"+p);if(e==null||e.isDirectory()){fail(out,404,"Not Found");return;}
  if(p.equals("/index.html")){
   String html=new String(read(game.getInputStream(e)),StandardCharsets.UTF_8).replace("<head>","<head><script src=\"/repair.js\"></script>");
   byte[] b=html.getBytes(StandardCharsets.UTF_8);send(out,200,"OK",mime(p),b.length,extra);if(!r[0].equals("HEAD"))out.write(b);return;
  }
  boolean gzip=p.startsWith("/assets/map/")&&p.endsWith(".gz");
  if(gzip){send(out,200,"OK","application/octet-stream",-1,extra);if(!r[0].equals("HEAD"))try(InputStream data=new GZIPInputStream(game.getInputStream(e),65536)){copy(data,out,Long.MAX_VALUE);}return;}
  long start=0,end=e.getSize()-1;int code=200;String range=headers.get("range");
  if(range!=null&&range.matches("bytes=[0-9]+-[0-9]*")){
   String[] parts=range.substring(6).split("-",-1);start=Long.parseLong(parts[0]);if(!parts[1].isEmpty())end=Math.min(end,Long.parseLong(parts[1]));
   if(start>end){fail(out,416,"Range Not Satisfiable");return;}code=206;extra+="Content-Range: bytes "+start+"-"+end+"/"+e.getSize()+"\r\n";
  }
  send(out,code,code==206?"Partial Content":"OK",mime(p),end-start+1,extra+"Accept-Ranges: bytes\r\n");
  if(!r[0].equals("HEAD"))try(InputStream data=game.getInputStream(e)){long skip=start;while(skip>0){long n=data.skip(skip);if(n<=0){if(data.read()<0)break;n=1;}skip-=n;}copy(data,out,end-start+1);}
 }catch(Exception e){android.util.Log.w("HillbombBrowser","Local HTTP",e);}}
 private void copy(InputStream in,OutputStream out,long remaining)throws IOException{byte[] b=new byte[65536];while(remaining>0){int n=in.read(b,0,(int)Math.min(remaining,b.length));if(n<0)break;out.write(b,0,n);remaining-=n;}}
 @Override public void onDestroy(){try{if(server!=null)server.close();}catch(Exception e){}if(pool!=null)pool.shutdownNow();try{if(game!=null)game.close();}catch(Exception e){}super.onDestroy();}
}