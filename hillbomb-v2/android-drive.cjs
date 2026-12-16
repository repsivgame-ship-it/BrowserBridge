// Android emulator only: exercise real WebView using CDP, not simulated game state.
const delay=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 let targets=[];
 for(let i=0;i<30;i++){try{targets=await (await fetch('http://127.0.0.1:9222/json/list')).json();if(targets.some(t=>t.webSocketDebuggerUrl))break}catch{}await delay(1000)}
 const t=targets.find(t=>t.webSocketDebuggerUrl);if(!t)throw Error('No WebView debugging target');
 const ws=new WebSocket(t.webSocketDebuggerUrl);
 await new Promise((ok,no)=>{ws.addEventListener('open',ok,{once:true});ws.addEventListener('error',no,{once:true})});
 let id=0;const pending=new Map();
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const {ok,no,timer}=pending.get(m.id);pending.delete(m.id);clearTimeout(timer);if(m.error)no(Error(JSON.stringify(m.error)));else ok(m.result)}});
 const send=(method,params={})=>new Promise((ok,no)=>{const n=++id;const timer=setTimeout(()=>{pending.delete(n);no(Error('CDP timeout '+method))},45000);pending.set(n,{ok,no,timer});ws.send(JSON.stringify({id:n,method,params}))});
 const evaluate=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value};
 try{
  let b;
  for(let i=0;i<20;i++){b=await evaluate("(()=>{const e=[...document.querySelectorAll('#hb-mobile button')].find(x=>x.textContent==='GAS');if(!e)return null;const r=e.getBoundingClientRect();return r.width&&r.height?{x:r.x+r.width/2,y:r.y+r.height/2}:null})()");if(b)break;await delay(1000)}
  if(!b)throw Error('Mobile gas control not visible');
  const begin=await evaluate("({x:__G.player.pos.x,z:__G.player.pos.z,frames:__hbFrames,mode:__G.player.mode,error:__hbLastError})");
  if(begin.mode!=='car'||begin.error)throw Error(JSON.stringify(begin));
  await send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:b.x,y:b.y,id:1}]});
  let end;
  try{
   for(let i=0;i<30;i++){await delay(1000);end=await evaluate("({x:__G.player.pos.x,z:__G.player.pos.z,frames:__hbFrames,throttle:__input.axes.throttle,error:__hbLastError})");if(Math.hypot(end.x-begin.x,end.z-begin.z)>.35&&end.throttle>.1)break;}
  }finally{await send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})}
  const moved=end&&Math.hypot(end.x-begin.x,end.z-begin.z);
  if(!end||moved<=.35||end.throttle<=.1||end.error||end.frames<=begin.frames)throw Error('Android touch drive failed '+JSON.stringify({begin,end,moved}));
  console.log('ANDROID_GAMEPLAY_VERIFIED',JSON.stringify({begin,end,moved}));
 }finally{ws.close()}
})().catch(e=>{console.error(e);process.exit(1)});
