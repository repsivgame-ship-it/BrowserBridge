const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--disable-dev-shm-usage']});
 try{
  const c=await browser.newContext({viewport:{width:900,height:430},deviceScaleFactor:1});
  // Do not intercept local GLB POSTs: Playwright serializes intercepted bodies.
  await c.route(/^https?:\/\/(?!127\.0\.0\.1:8190(?:\/|$))/,r=>r.abort());
  const page=await c.newPage();
  page.on('pageerror',e=>console.log('SOURCE_ERROR',String(e)));
  page.on('console',m=>{if(/native|export|real SF ready/i.test(m.text()))console.log(m.text().slice(0,1000))});
  await page.goto('http://127.0.0.1:8190/?mobile=1&tiles=0&q=low&mode=explore&play&keepgeo=1&texpack=0',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.__hbReady&&window.__hbFrames>=4&&window.__nativeExtract,null,{timeout:240000,polling:500});
  await page.evaluate(()=>window.__manual=true);
  const stats=await page.evaluate(()=>window.__nativeExtract());
  console.log('ORIGINAL_GEOMETRY_EXTRACTED',JSON.stringify(stats));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
