package com.westhaven.hillbomb.browser;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.widget.*;
import android.graphics.Color;

public class MainActivity extends Activity {
 public void onCreate(Bundle b){
  super.onCreate(b);
  LinearLayout l=new LinearLayout(this);l.setOrientation(1);l.setPadding(32,32,32,32);l.setBackgroundColor(Color.rgb(20,23,30));
  TextView t=new TextView(this);t.setTextColor(Color.WHITE);t.setTextSize(20);
  t.setText("HILLBOMB im Browser\n\nVerwendet die bereits installierte Original-App. Kein weiterer Stadt-Download.\n\nDie kleine Karte ist ein Ausweichmodus, falls die große Stadt zu viel Speicher braucht.");
  l.addView(t);
  for(String mode:new String[]{"Große Stadt starten","Kleine Karte starten"}){
   Button bt=new Button(this);bt.setText(mode);l.addView(bt);bt.setOnClickListener(v->{
    Intent i=new Intent(this,LocalService.class);i.putExtra("small",mode.startsWith("Kleine"));startForegroundService(i);
    t.setText("Lokaler Spielserver wird gestartet. Chrome öffnet sich automatisch.");
   });
  }
  Button stop=new Button(this);stop.setText("Spielserver beenden");l.addView(stop);stop.setOnClickListener(v->stopService(new Intent(this,LocalService.class)));
  setContentView(l);
 }
}
