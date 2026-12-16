/* Independent repair bootstrap. No upstream game assets are bundled. */
(()=>{
const originalFetch=window.fetch.bind(window);
const mapFiles=new Set(['height.bin.gz','surf.bin.gz','roads.json.gz','buildings.bin.gz','extras.json.gz']);
let queue=Promise.resolve(),completed=0,last='Start',failed=false;
function status(s){last=s;const t=document.querySelector('#boot .stage');if(t)t.textContent=s}
function report(msg){
 if(failed)return;failed=true;
 const show=()=>{
 if(document.getElementById('wh-repair-error'))return;
 const el=document.createElement('section');el.id='wh-repair-error';
 el.style.cssText='position:fixed;inset:0;z-index:2147483647;background:#14151b;color:#fff;padding:6vw;display:flex;flex-direction:column;justify-content:center;gap:12px;font:16px system-ui;overflow:auto';
 const h=document.createElement('h2');h.textContent='HILLBOMB: Ladefehler';
 const p=document.createElement('p');p.textContent='Letzter Schritt: '+last;
 const pre=document.createElement('pre');pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;max-height:35vh;overflow:auto;font-size:13px';pre.textContent=String(msg).slice(0,2000);
 const b=document.createElement('button');b.textContent='Neu starten';b.style.cssText='align-self:flex-start;padding:12px 24px;font:inherit';b.onclick=()=>location.reload();
 el.append(h,p,pre,b);document.body.append(el);
 };
 if(document.body)show();else addEventListener('DOMContentLoaded',show,{once:true});
}
addEventListener('error',e=>{if(e instanceof ErrorEvent)report(e.message||e.error||'JavaScript error')});
addEventListener('unhandledrejection',e=>report(e.reason?.stack||e.reason||'Unbekannter Ladefehler'));
document.addEventListener('webglcontextlost',e=>{e.preventDefault();report('WebGL-Grafikkontext verloren. Möglicherweise nicht genügend Grafikspeicher.')},true);
window.fetch=function(input,init){
 let u;try{u=new URL(typeof input==='string'||input instanceof URL?String(input):input.url,location.href)}catch{return originalFetch(input,init)}
 const name=u.pathname.split('/').pop();
 if(u.origin!==location.origin||!u.pathname.startsWith('/assets/map/')||!mapFiles.has(name))return originalFetch(input,init);
 // Fetch and consume one decompressed local map response at a time; the
 // original map loader sees body=null and avoids concatenating stream chunks.
 const task=queue.then(async()=>{
   status('Stadt wird lokal geladen: '+(completed+1)+'/5');
   const r=await originalFetch(input,init);
   if(!r.ok)throw Error(name+': HTTP '+r.status);
   const b=await r.arrayBuffer();
   if(!b.byteLength)throw Error(name+': Datei leer');
   const v=new Uint8Array(b,0,Math.min(2,b.byteLength));
   if(v[0]===31&&v[1]===139)throw Error(name+': native Entpackung fehlgeschlagen');
   completed++;
   const bar=document.querySelector('#boot .bar i');if(bar)bar.style.width=(5+completed*9)+'%';
   status('Lokale Stadtdateien: '+completed+'/5');
   console.info('[repair] '+name+' '+b.byteLength+' bytes');
   return b;
 });
 queue=task.then(()=>{},e=>{report(e.message);});
 return task.then(b=>({ok:true,status:200,body:null,arrayBuffer:()=>Promise.resolve(b)}));
};
setInterval(()=>{const t=document.querySelector('#boot .stage');if(t&&t.textContent)last=t.textContent},1000);
})();