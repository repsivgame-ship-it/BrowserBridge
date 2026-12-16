// Mobile input overlay. Runs only with ?mobile=1.
export function installMobile() {
 if(!new URLSearchParams(location.search).has('mobile')) return;
 const style=document.createElement('style');style.textContent=[
 'html,body{margin:0;overscroll-behavior:none;touch-action:none;user-select:none}',
 'canvas{touch-action:none}',
 '#hb-mobile{position:fixed;inset:0;z-index:28;pointer-events:none;font:700 12px system-ui;color:#fff;display:none}',
 '#hb-mobile button,#hb-stick{pointer-events:auto;touch-action:none;-webkit-tap-highlight-color:transparent;user-select:none}',
 '#hb-mobile button{border:1px solid #ffffff70;color:white;background:#18222db8;border-radius:50%;width:54px;height:54px;display:grid;place-items:center;box-shadow:0 2px 6px #0005;font:700 11px system-ui;padding:0}',
 '#hb-mobile button.on{background:#e8eff7aa;color:#17212a}',
 '#hb-stick{position:absolute;left:8vw;bottom:8vh;width:clamp(86px,22vh,128px);aspect-ratio:1;border:1.5px solid #ffffff75;border-radius:50%;background:#17212b55;display:grid;place-items:center}',
 '#hb-stick:before{content:"";position:absolute;inset:23%;border:1px solid #ffffff22;border-radius:50%}',
 '#hb-knob{width:43%;aspect-ratio:1;background:#e8edf0a0;border:1px solid #fff9;border-radius:50%;pointer-events:none}',
 '#hb-actions{position:absolute;right:7vw;bottom:7vh;display:flex;flex-direction:column;align-items:flex-end;gap:8px}',
 '.hb-row{display:flex;align-items:center;gap:9px}',
 '#hb-actions .big{width:64px;height:64px;font-size:12px}',
 '#hb-actions .small{width:43px;height:43px;font-size:10px}',
 '#hb-top{position:absolute;right:5vw;top:3vh;display:flex;gap:6px}',
 '#hb-top button{width:42px;height:36px;border-radius:9px;font-size:11px}',
 '#hb-resume{position:fixed;right:12px;top:12px;z-index:9999;display:none;padding:9px;border-radius:8px;background:#1a222ddd;color:white;border:1px solid #fff8;font:700 12px system-ui}',
 'body.hb-touch #hud .h-bl{bottom:auto;top:11vh;left:3vw;transform:scale(.62);transform-origin:top left}',
 'body.hb-touch #hud .h-br{bottom:auto;top:11vh;right:3vw;transform:scale(.58);transform-origin:top right}',
 'body.hb-touch #hud .h-tr{right:25vw;top:2vh;transform:scale(.65);transform-origin:top right}',
 'body.hb-touch #hud .h-hint{display:none}',
 'body.hb-touch #title .logo{font-size:clamp(40px,11vh,90px)}',
 'body.hb-touch #title{padding-bottom:4vh}',
 'body.hb-touch #title .tag{margin:6px 0 10px}',
 'body.hb-touch #title .menu{margin-bottom:5px!important}'
 ].join('\n');document.head.appendChild(style);document.body.classList.add('hb-touch');
 const root=document.createElement('div');root.id='hb-mobile';root.innerHTML='<div id="hb-stick" aria-label="Joystick"><div id="hb-knob"></div></div><div id="hb-actions"></div><div id="hb-top"></div>';document.body.appendChild(root);
 const resume=document.createElement('button');resume.id='hb-resume';resume.textContent='Zurück';document.body.appendChild(resume);
 const stick=root.querySelector('#hb-stick'),knob=root.querySelector('#hb-knob'),actions=root.querySelector('#hb-actions'),top=root.querySelector('#hb-top');
 const axes=window.__hbTouchAxes={x:0,y:0,active:false};const held=new Map();let mode='',shown=false,pid=null,look=null;
 const keys={KeyF:'f',KeyE:'e',KeyC:'c',KeyM:'m',Escape:'Escape',Space:' ',ShiftLeft:'Shift',KeyW:'w',KeyS:'s',KeyR:'r',KeyH:'h'};
 const emit=(code,down)=>window.dispatchEvent(new KeyboardEvent(down?'keydown':'keyup',{code,key:keys[code]||code,bubbles:true,cancelable:true}));
 function press(code,owner){let s=held.get(code);if(!s){s=new Set();held.set(code,s);emit(code,true)}s.add(owner)}
 function release(code,owner){const s=held.get(code);if(!s)return;s.delete(owner);if(!s.size){held.delete(code);emit(code,false)}}
 function tap(code){const o=Symbol();press(code,o);setTimeout(()=>release(code,o),100)}
 function clear(){for(const code of held.keys())emit(code,false);held.clear();axes.x=axes.y=0;axes.active=false;knob.style.transform='translate(0,0)';pid=null;look=null;root.querySelectorAll('.on').forEach(b=>b.classList.remove('on'))}
 function button(parent,label,code,size='',hold=false){const b=document.createElement('button');b.textContent=label;b.className=size;b.setAttribute('aria-label',label);parent.appendChild(b);
 b.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();b.setPointerCapture(e.pointerId);b.classList.add('on');if(hold)press(code,b);else tap(code)});
 const stop=e=>{if(hold)release(code,b);b.classList.remove('on');};['pointerup','pointercancel','lostpointercapture'].forEach(t=>b.addEventListener(t,stop));return b}
 const row=()=>{const r=document.createElement('div');r.className='hb-row';actions.appendChild(r);return r};
 button(top,'KARTE','KeyM');button(top,'KAMERA','KeyC');button(top,'MENÜ','Escape');resume.addEventListener('click',()=>tap('Escape'));
 function layout(foot){clear();actions.replaceChildren();let r=row();button(r,'INTERAKT','KeyE','small');button(r,foot?'AUTO':'AUS','KeyF','small');r=row();if(foot){button(r,'SPRINT','ShiftLeft','',true);button(r,'SPRUNG','Space','big')}else{button(r,'HANDBR.','Space','small',true);button(r,'HUPE','KeyH','small');r=row();button(r,'BREMSE','KeyS','big',true);button(r,'GAS','KeyW','big',true)}}
 function updateStick(e){const r=stick.getBoundingClientRect(),radius=r.width*.32;let x=(e.clientX-r.left-r.width/2)/radius,y=(e.clientY-r.top-r.height/2)/radius;const d=Math.max(1,Math.hypot(x,y));x/=d;y/=d;axes.x=Math.abs(x)<.09?0:x;axes.y=Math.abs(y)<.09?0:-y;axes.active=true;knob.style.transform='translate('+x*radius+'px,'+y*radius+'px)'}
 stick.addEventListener('pointerdown',e=>{if(pid!==null)return;e.preventDefault();pid=e.pointerId;stick.setPointerCapture(pid);updateStick(e)});
 stick.addEventListener('pointermove',e=>{if(e.pointerId===pid)updateStick(e)});
 const stopStick=e=>{if(e.pointerId===pid){pid=null;axes.active=false;axes.x=axes.y=0;knob.style.transform='translate(0,0)'}};
 ['pointerup','pointercancel','lostpointercapture'].forEach(t=>stick.addEventListener(t,stopStick));
 document.addEventListener('pointerdown',e=>{if(!shown||e.pointerType!=='touch'||look||e.target!==window.__renderer?.domElement)return;look={id:e.pointerId,x:e.clientX,y:e.clientY};try{e.target.setPointerCapture(e.pointerId)}catch{}},true);
 document.addEventListener('pointermove',e=>{if(!look||e.pointerId!==look.id)return;const dx=e.clientX-look.x,dy=e.clientY-look.y;look.x=e.clientX;look.y=e.clientY;window.dispatchEvent(new CustomEvent('hb-touch-look',{detail:{dx:dx*1.6,dy:dy*1.6}}))},true);
 ['pointerup','pointercancel','lostpointercapture'].forEach(t=>document.addEventListener(t,e=>{if(look?.id===e.pointerId)look=null},true));
 window.addEventListener('blur',clear);document.addEventListener('visibilitychange',()=>{if(document.hidden)clear()});
 setInterval(()=>{const G=window.__G;const next=G?.player?.mode==='foot'?'foot':'car';const modal=document.body.classList.contains('ui-modal');const visible=G?.state==='play'&&!modal&&!G.photo?.active;if(next!==mode){mode=next;layout(mode==='foot')}if(visible!==shown){shown=visible;if(!visible)clear();root.style.display=visible?'block':'none'}resume.style.display=G&&modal?'block':'none';if(window.__input)window.__input.wantPointerLock=false},100);
}
