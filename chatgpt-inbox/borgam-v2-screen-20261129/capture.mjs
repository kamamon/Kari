import {spawn} from 'node:child_process';import {mkdirSync,writeFileSync} from 'node:fs';import {chromium} from 'playwright-core';
const out='tools/out/borgam-v2-screen/';mkdirSync(out,{recursive:true});
const server=spawn(process.execPath,['node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','4186','--strictPort','--base','/Kari/'],{stdio:'pipe'});
let browser;const report=[],errors=[];
try{
 await new Promise((resolve,reject)=>{const t=setTimeout(()=>reject(Error('Vite startup')),30000);server.stdout.on('data',d=>{console.log(String(d));if(String(d).includes('Local')){clearTimeout(t);resolve();}});server.stderr.on('data',d=>console.log(String(d)));server.on('error',reject);});
 browser=await chromium.launch({executablePath:process.env.CHROME??'/usr/bin/google-chrome',args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
 const ctx=await browser.newContext({viewport:{width:1600,height:900},deviceScaleFactor:1,isMobile:false});
 for(const quality of ['game','master']){
  const page=await ctx.newPage();
  page.on('pageerror',e=>{errors.push(String(e));console.log('PAGE ERROR '+e);});page.on('console',m=>{if(m.type()==='error')console.log('BROWSER '+m.text().slice(0,500))});
  await page.goto('http://127.0.0.1:4186/Kari/?hub=menu&frostaldQuality=game&venolkaQuality=game');
  await page.waitForSelector('#boot-start:not([hidden])',{timeout:90000});await page.click('#boot-start');
  await page.waitForFunction(()=>!!window.__vh,null,{timeout:45000});
  await page.evaluate(()=>{const a=window.__vh,q='quest.explore.mistforest.r1';const req=a.content.quests.get(q);if(!req)throw Error('quest missing');for(const r of req.requires??[])a.save.doc.progress.questClears[r]=1;a.startHunt(q);});
  await page.waitForFunction(()=>window.__vh.sim.hunt?.quest.id==='quest.explore.mistforest.r1'&&window.__vh.sim.tick>3,null,{timeout:90000});
  const data=await page.evaluate(async({quality,path})=>{const m=await import(path);return m.mount(window.__vh,quality)},{quality,path:'/Kari/chatgpt-inbox/borgam-v2-screen-20261129/mount.ts'});
  await page.waitForFunction(()=>{const v=window.__vh.view;return v.areaGroups.get('a2')?.visible&&v.scene.getObjectByName('borgam-preview')},null,{timeout:90000});
  await page.waitForTimeout(1000);
  await page.screenshot({path:out+'borgam-v2-'+quality+'-game.jpg',type:'jpeg',quality:91,timeout:120000});
  if(quality==='master'){
   await page.evaluate(async(path)=>{const m=await import(path);m.closeView();},'/Kari/chatgpt-inbox/borgam-v2-screen-20261129/mount.ts');
   await page.waitForTimeout(800);
   await page.screenshot({path:out+'borgam-v2-master-close.jpg',type:'jpeg',quality:93,timeout:120000});
  }
  if(quality==='master'){await page.evaluate(async(path)=>{const m=await import(path);m.improveLighting();},'/Kari/chatgpt-inbox/borgam-v2-screen-20261129/mount.ts');await page.waitForTimeout(800);await page.screenshot({path:out+'borgam-v2-master-lit.jpg',type:'jpeg',quality:94,timeout:120000});}
  report.push(data);console.log('BORGAM_PREVIEW_OK '+JSON.stringify(data));await page.close();
 }
 await ctx.close();
 if(errors.length)throw Error(errors.join('\n'));
}finally{writeFileSync(out+'report.json',JSON.stringify({report,errors},null,2));if(browser)await browser.close();server.kill();}
