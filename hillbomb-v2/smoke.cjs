// Real renderer boot, touch controls and physical movement test, not a mocked map.
const {chromium}=require('playwright');
const fs=require('fs');
const android=process.argv.includes('--android');
(async()=>{
 let browser,page;
 if(android){
  const targets=await (await fetch('http://127.0.0.1:9222/json/list')).json();
  const t=targets.find(x=>x.type==='page'||x.type==='webview');
  if(!t?.webSocketDebuggerUrl)throw Error('No Android WebView target');
  browser=await chromium.connectOverCDP(t.webSocketDebuggerUrl);
  page=browser.contexts().flatMap(c=>c.pages())[0];
 }else{
  browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--disable-dev-shm-usage']});
  const context=await browser.newContext({viewport:{width:900,height:430},deviceScaleFactor:1,isMobile:true,hasTouch:true});
  await context.route('**/*',r=>new URL(r.request().url()).hostname==='127.0.0.1'?r.continue():r.abort());
  page=await context.newPage();
 }
 const errors=[];page.on('pageerror',e=>{errors.push(String(e));console.log('PAGE_ERROR',String(e))});
 page.on('console',m=>{if(m.text().includes('[world2] real SF ready'))console.log(m.text())});
 if(!android)await page.goto('http://127.0.0.1:8190/?mobile=1&tiles=0&q=low&mode=explore&play',{waitUntil:'domcontentloaded'});
 const interval=setInterval(async()=>{try{console.log('BOOT_PROGRESS',JSON.stringify(await page.evaluate(()=>({stage:document.querySelector('#boot .stage')?.textContent,error:window.__hbLastError,frames:window.__hbFrames||0}))));}catch{}},10000);
 try{
  await page.waitForFunction(()=>window.__hbReady && window.__hbFrames>=2 && window.__G?.state==='play',null,{timeout:240000,polling:500});
  await page.locator('#hb-mobile').waitFor({state:'visible',timeout:30000});
  const initial=await page.evaluate(()=>({x:window.__G.player.pos.x,z:window.__G.player.pos.z,mode:window.__G.player.mode,frames:window.__hbFrames}));
  if(initial.mode!=='car')throw Error('Original car spawn missing');
  const gas=page.getByRole('button',{name:'GAS',exact:true});const b=await gas.boundingBox();
  if(!b)throw Error('Gas control missing');
  await page.mouse.move(b.x+b.width/2,b.y+b.height/2);await page.mouse.down();
  try{await page.waitForFunction(({x,z})=>Math.hypot(window.__G.player.pos.x-x,window.__G.player.pos.z-z)>.35,initial,{timeout:90000,polling:500});}finally{await page.mouse.up()}
  const end=await page.evaluate(()=>({x:window.__G.player.pos.x,z:window.__G.player.pos.z,frames:window.__hbFrames,mode:window.__G.player.mode,error:window.__hbLastError}));
  if(errors.length||end.error)throw Error(errors.join('\n')+' '+end.error);
  console.log(android?'ANDROID_GAMEPLAY_VERIFIED':'BROWSER_GAMEPLAY_VERIFIED',JSON.stringify({initial,end,meters:Math.hypot(end.x-initial.x,end.z-initial.z)}));
 }finally{clearInterval(interval);await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
