package com.citysample.mobile;
import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.content.pm.ActivityInfo;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.util.*;

public class MainActivity extends Activity {
 static final String STREAM="https://connector.eagle3dstreaming.com/v5/demo/Matrix_City_Sample/npcdemo";
 WebView web; FrameLayout root, overlay; LinearLayout actions; TextView modeButton, status; int mode=0; Handler handler=new Handler(Looper.getMainLooper());
 final Map<Integer, Set<String>> owners=new HashMap<>(); final Map<Integer,Long> times=new HashMap<>();
 int dp(float x){return (int)(x*getResources().getDisplayMetrics().density+.5f);}
 @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);getWindow().getDecorView().setSystemUiVisibility(5894|1024|512);setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
 root=new FrameLayout(this);root.setBackgroundColor(Color.BLACK);setContentView(root);
 web=new WebView(this);web.setBackgroundColor(Color.BLACK);web.setFocusable(true);web.setFocusableInTouchMode(true);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setMediaPlaybackRequiresUserGesture(false);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
 web.setWebChromeClient(new WebChromeClient(){@Override public void onPermissionRequest(PermissionRequest r){r.deny();}});web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){String h=r.getUrl().getHost();return r.isForMainFrame()&&(h==null||!(h.equals("eagle3dstreaming.com")||h.endsWith(".eagle3dstreaming.com")));} @Override public void onPageFinished(WebView w,String u){status.setText("CITY SAMPLE · Tippe auf Play");w.requestFocus();}});root.addView(web,new FrameLayout.LayoutParams(-1,-1));
 overlay=new FrameLayout(this);overlay.setClickable(false);root.addView(overlay,new FrameLayout.LayoutParams(-1,-1));
 status=chip("CITY SAMPLE · Verbinden",11);place(status,-2,34,Gravity.TOP|Gravity.LEFT,12,10,0,0);
 LinearLayout top=new LinearLayout(this);top.setOrientation(LinearLayout.HORIZONTAL);modeButton=chip("Gehen",13);top.addView(modeButton);modeButton.setOnClickListener(v->{releaseAll();mode=(mode+1)%3;render();});TextView menu=chip("Menü",13);top.addView(menu);menu.setOnClickListener(v->tap(KeyEvent.KEYCODE_O));TextView refresh=chip("↻",16);top.addView(refresh);refresh.setOnClickListener(v->{releaseAll();web.reload();});TextView hide=chip("HUD",13);top.addView(hide);hide.setOnClickListener(v->{releaseAll();for(int i=0;i<overlay.getChildCount();i++){View c=overlay.getChildAt(i);if(c!=top&&c!=status)c.setVisibility(c.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE);}});place(top,-2,-2,Gravity.TOP|Gravity.RIGHT,0,8,12,0);
 place(new Stick(false),126,126,Gravity.BOTTOM|Gravity.LEFT,19,0,0,18);
 place(new Stick(true),100,100,Gravity.BOTTOM|Gravity.RIGHT,0,0,18,18);
 actions=new LinearLayout(this);actions.setOrientation(LinearLayout.HORIZONTAL);actions.setGravity(Gravity.CENTER);place(actions,-2,-2,Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL,0,0,0,14);render();web.loadUrl(STREAM);}
 TextView chip(String t,int size){TextView v=new TextView(this);v.setText(t);v.setTextColor(Color.WHITE);v.setTextSize(size);v.setGravity(Gravity.CENTER);v.setPadding(dp(9),dp(7),dp(9),dp(7));v.setBackground(bg(0xBC20242C,12));v.setFocusable(false);return v;}
 GradientDrawable bg(int color,int r){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(r));d.setStroke(dp(1),0x66FFFFFF);return d;}
 void place(View v,int w,int h,int g,int l,int t,int r,int b){FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(w<0?w:dp(w),h<0?h:dp(h),g);p.setMargins(dp(l),dp(t),dp(r),dp(b));overlay.addView(v,p);}
 void send(int code,boolean down){long now=SystemClock.uptimeMillis();long start=down?now:times.containsKey(code)?times.get(code):now;if(down)times.put(code,start);else times.remove(code);web.requestFocus();int meta=owners.containsKey(KeyEvent.KEYCODE_SHIFT_LEFT)?KeyEvent.META_SHIFT_ON:0;KeyEvent e=new KeyEvent(start,now,down?KeyEvent.ACTION_DOWN:KeyEvent.ACTION_UP,code,0,meta,KeyCharacterMap.VIRTUAL_KEYBOARD,0,0,InputDevice.SOURCE_KEYBOARD);web.dispatchKeyEvent(e);status.setText("CITY SAMPLE · "+(down?"↓ ":"↑ ")+KeyEvent.keyCodeToString(code).replace("KEYCODE_",""));}
 void key(int code,boolean down,String owner){Set<String> set=owners.get(code);if(down){if(set==null){set=new HashSet<>();owners.put(code,set);set.add(owner);send(code,true);}else set.add(owner);}else if(set!=null){set.remove(owner);if(set.isEmpty()){owners.remove(code);send(code,false);}}}
 void tap(int code){String owner="tap"+SystemClock.uptimeMillis();key(code,true,owner);handler.postDelayed(()->key(code,false,owner),110);}
 void releaseAll(){for(Integer c:new ArrayList<>(owners.keySet())){owners.remove(c);send(c,false);}}
 void action(String name,int code,boolean hold){TextView b=chip(name,11);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(dp(54),dp(51));p.setMargins(dp(3),0,dp(3),0);actions.addView(b,p);b.setBackground(bg(0xA9202730,27));b.setOnTouchListener((v,e)->{String owner="button"+code;switch(e.getActionMasked()){case MotionEvent.ACTION_DOWN:b.setBackground(bg(0xDD597B9F,27));if(hold)key(code,true,owner);else tap(code);return true;case MotionEvent.ACTION_UP:case MotionEvent.ACTION_CANCEL:b.setBackground(bg(0xA9202730,27));if(hold)key(code,false,owner);return true;}return true;});}
 void render(){actions.removeAllViews();modeButton.setText(new String[]{"Gehen","Fahren","Fliegen"}[mode]);if(mode==0){action("AUTO",KeyEvent.KEYCODE_C,false);action("SPRINT",KeyEvent.KEYCODE_SHIFT_LEFT,true);action("FLUG",KeyEvent.KEYCODE_X,false);action("HUD",KeyEvent.KEYCODE_Z,false);}else if(mode==1){action("AUTO",KeyEvent.KEYCODE_C,false);action("GAS",KeyEvent.KEYCODE_W,true);action("BREMSE",KeyEvent.KEYCODE_S,true);action("HANDBR.",KeyEvent.KEYCODE_SPACE,true);}else{action("HOCH",KeyEvent.KEYCODE_E,true);action("RUNTER",KeyEvent.KEYCODE_Q,true);action("TEMPO+",KeyEvent.KEYCODE_F,false);action("TEMPO−",KeyEvent.KEYCODE_R,false);action("LANDEN",KeyEvent.KEYCODE_X,false);}}
 class Stick extends View {boolean camera; float x,y; Paint paint=new Paint(3); Set<Integer> moving=new HashSet<>(); boolean active=false; Runnable tick=new Runnable(){public void run(){if(!active||!camera)return;int dx=(int)(x*16),dy=(int)(y*16);if(dx!=0||dy!=0){String js="(()=>{const v=[...document.querySelectorAll('video')].sort((a,b)=>b.clientWidth*b.clientHeight-a.clientWidth*a.clientHeight)[0];if(!v)return;const r=v.getBoundingClientRect();v.dispatchEvent(new MouseEvent('mousemove',{bubbles:true,clientX:r.left+r.width/2+"+dx+",clientY:r.top+r.height/2+"+dy+",movementX:"+dx+",movementY:"+dy+"}));})()";web.evaluateJavascript(js,null);}handler.postDelayed(this,40);}};
 Stick(boolean c){super(MainActivity.this);camera=c;setFocusable(false);}
 @Override protected void onDraw(Canvas c){float cx=getWidth()/2f,cy=getHeight()/2f,r=Math.min(cx,cy)-dp(2);paint.setColor(0x50202530);paint.setStyle(Paint.Style.FILL);c.drawCircle(cx,cy,r,paint);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(dp(1.5f));paint.setColor(0x99FFFFFF);c.drawCircle(cx,cy,r,paint);paint.setStyle(Paint.Style.FILL);paint.setColor(0x9DE5EAF0);c.drawCircle(cx+x*r*.6f,cy+y*r*.6f,r*.35f,paint);paint.setTextSize(dp(10));paint.setColor(Color.WHITE);paint.setTextAlign(Paint.Align.CENTER);c.drawText(camera?"KAMERA":"BEWEGEN",cx,cy-r*.72f,paint);}
 void update(float px,float py){float r=Math.min(getWidth(),getHeight())*.31f;x=(px-getWidth()/2f)/r;y=(py-getHeight()/2f)/r;float d=Math.max(1,(float)Math.hypot(x,y));x/=d;y/=d;if(!camera){Set<Integer> n=new HashSet<>();if(x<-.23f)n.add(KeyEvent.KEYCODE_A);if(x>.23f)n.add(KeyEvent.KEYCODE_D);if(y<-.23f)n.add(KeyEvent.KEYCODE_W);if(y>.23f)n.add(KeyEvent.KEYCODE_S);for(int k:moving)if(!n.contains(k))key(k,false,"joystick");for(int k:n)if(!moving.contains(k))key(k,true,"joystick");moving=n;}invalidate();}
 @Override public boolean onTouchEvent(MotionEvent e){switch(e.getActionMasked()){case MotionEvent.ACTION_DOWN:active=true;update(e.getX(),e.getY());if(camera)handler.post(tick);return true;case MotionEvent.ACTION_MOVE:update(e.getX(),e.getY());return true;case MotionEvent.ACTION_UP:case MotionEvent.ACTION_CANCEL:active=false;handler.removeCallbacks(tick);for(int k:moving)key(k,false,"joystick");moving.clear();x=y=0;invalidate();return true;}return true;}}
 @Override protected void onPause(){releaseAll();super.onPause();}
 @Override protected void onDestroy(){releaseAll();handler.removeCallbacksAndMessages(null);web.destroy();super.onDestroy();}
}