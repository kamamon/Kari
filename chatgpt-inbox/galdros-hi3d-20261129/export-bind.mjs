// Run from Kari root after npm run build. No repository source modifications.
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const out=process.argv[2]; if(!out) throw Error('Usage: node export-bind.mjs output.json');
const port=4185, url='http://localhost:'+port+'/Kari/';
const server=spawn(process.execPath,['node_modules/vite/bin/vite.js','preview','--port',String(port),'--strictPort','--base','/Kari/'],{stdio:'pipe'});
let browser;
try {
  let ready=false; for(let i=0;i<100;i++){try{if((await fetch(url+'viewer.html')).ok){ready=true;break;}}catch{}await new Promise(r=>setTimeout(r,200));}
  if(!ready) throw Error('Vite preview not ready');
  browser=await chromium.launch({executablePath:process.env.CHROME??'/usr/bin/google-chrome',args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const page=await browser.newPage();
  await page.goto(url+'viewer.html?subject=galdros');
  await page.waitForFunction(()=>window.__viewer?.monsters?.galdros,null,{timeout:15000});
  const data=await page.evaluate(()=>{
    const rig=window.__viewer.monsters.galdros.rig;
    const mesh=rig.root.children.filter(m=>m.isSkinnedMesh && m.name!=='core');
    if(!mesh.length)throw Error('Galdros bind geometry not found');
    const names=mesh[0].skeleton.bones.map(b=>b.name);
    if(names.length!==79)throw Error('Galdros bone contract changed');
    return {boneNames:names, meshes:mesh.map(m=>{
      const a=m.geometry.attributes;
      if(!a.aPart||!a.skinIndex||!a.skinWeight||!a.position)throw Error('missing geometry contract '+m.name);
      if(m.skeleton.bones.some((b,i)=>b.name!==names[i]))throw Error('skeleton order differs');
      return {name:m.name,position:Array.from(a.position.array),joints:Array.from(a.skinIndex.array),weights:Array.from(a.skinWeight.array),part:Array.from(a.aPart.array)};
    })};
  });
  writeFileSync(out,JSON.stringify(data));console.log('bind reference:',data.boneNames.length,'bones',data.meshes.length,'meshes');
} finally { if(browser)await browser.close();server.kill(); }
