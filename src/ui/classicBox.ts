// The same item box is available from the existing chest/shop/farm/life panels.
import type { Content } from '../data/schemas';
import { BOX_EXPANSION_COST, BOX_PAGE, POUCH_PAGE, boxRoom, boxView, pouchRoom, pouchSlots, carryLimit, type BoxCommand, type BoxZone, type BoxSlot } from '../save/classicBox';
import type { SaveManager, SaveResult } from '../save/saveManager';
import { MIXES, afford } from '../game/hubLife';
import { lifeOf } from '../data/hubLife';
import { iconEl } from './icons';
import { weaponStat, armorStat } from './gearText';
import { gearRarity, itemInfo } from '../data/itemInfo';
import { pictoEl, rarityColor } from './pictogram';
const el=<K extends keyof HTMLElementTagNameMap>(tag:K,cls='',txt=''):HTMLElementTagNameMap[K]=>{const e=document.createElement(tag);if(cls)e.className=cls;e.textContent=txt;return e;};
export class ClassicBoxPanel{
 readonly root=el('details','base-section classic-box');
 private body=el('div','classic-box-body');
 private status=el('p','classic-box-status');
 private page={box:0,pouch:0};private zone:BoxZone='box';private index=0;
 private busy=false;private swapFrom:{zone:BoxZone;index:number;revision:number}|null=null;
 private equipment=false;private gearPage=0;private gearSelected=0;
 constructor(private c:Content,private save:SaveManager,private changed:()=>void){
  this.root.append(el('summary','','アイテムボックス'),this.status,this.body);
  this.status.setAttribute('role','status');
  this.root.addEventListener('toggle',()=>{if(this.root.open)this.render(this.equipment);});
 }
 private name(id:string){return this.c.items.get(id)?.name??this.c.materials.get(id)?.name??id+'（未収録）';}
 private button(txt:string,fn:()=>void,disabled=false){const b=el('button','classic-box-btn',txt);b.type='button';b.disabled=disabled||this.busy;b.onclick=()=>{if(!this.busy&&!b.disabled)fn();};return b;}
 private async run(op:()=>Promise<SaveResult>,message:string){
  if(this.busy)return;this.busy=true;this.status.textContent='保存中…';this.render(this.equipment);
  let r:SaveResult;try{r=await op();}catch(e){r={ok:false,reason:'failed',message:String(e)};}
  this.busy=false;this.status.textContent=r.ok?message:r.message;this.status.classList.toggle('bad',!r.ok);if(r.ok)this.changed();this.render(this.equipment);
 }
 private cmd(cmd:BoxCommand,label:string){const rev=this.save.doc.revision;void this.run(()=>this.save.box(cmd,rev),label);}
 private grid(zone:BoxZone,slots:BoxSlot[],size:number){
  const n=Math.ceil(slots.length/size),pane=el('section','classic-zone '+zone),nav=el('div','classic-box-nav');
  this.page[zone]=Math.max(0,Math.min(n-1,this.page[zone]));
  const page=this.page[zone],change=(v:number)=>{this.page[zone]=v;this.zone=zone;this.index=v*size;this.render(this.equipment);};
  nav.append(this.button('◀',()=>change((page+n-1)%n)),el('b','',(zone==='box'?'ボックス':'ポーチ')+' '+(page+1)+' / '+n),this.button('▶',()=>change((page+1)%n)));
  const grid=el('div','classic-grid');
  for(let i=page*size;i<Math.min(slots.length,(page+1)*size);i++){
   const x=slots[i],b=this.button('',()=>{this.zone=zone;this.index=i;this.render(this.equipment);});
   b.className='classic-slot'+(this.zone===zone&&this.index===i?' selected':'')+(this.swapFrom?.zone===zone&&this.swapFrom.index===i?' marked':'');
   b.dataset.zone=zone;b.dataset.index=String(i);
   b.addEventListener('keydown',e=>{const cols=zone==='box'?10:2;const delta=({ArrowLeft:-1,ArrowRight:1,ArrowUp:-cols,ArrowDown:cols,PageUp:-size,PageDown:size} as Record<string,number>)[e.key];if(delta===undefined)return;e.preventDefault();e.stopPropagation();this.zone=zone;this.index=Math.max(0,Math.min(slots.length-1,i+delta));this.page[zone]=Math.floor(this.index/size);this.render(this.equipment);this.body.querySelector<HTMLElement>('.classic-slot[data-zone="'+zone+'"][data-index="'+this.index+'"]')?.focus({preventScroll:true});});b.setAttribute('aria-label',x?this.name(x.itemId)+' '+x.count+'個':'空き枠 '+(i+1));
   // 枠の絵は、種類の絵文字（v0.82.0。小さな枠でも形で見分けられる。原画は、選んだ時の説明に大きく出す）
   if(x){b.dataset.item=x.itemId;b.append(pictoEl(this.c,x.itemId,'classic-icon'),el('small','classic-count',String(x.count)));}
   grid.append(b);
  }
  pane.append(nav,grid);return pane;
 }
 render(equipment=false){
  this.equipment=equipment;if(!this.root.open)return;
  const d=this.save.doc,view=boxView(d),p=pouchSlots(d),slots=this.zone==='box'?view.slots:p,x=slots[this.index],pages=d.classicBox?.pages??8;
  const openMix=this.body.querySelector<HTMLDetailsElement>('.classic-mix')?.open??false;
  const openSets=this.body.querySelector<HTMLDetailsElement>('.classic-sets')?.open??false;
  const openGear=this.body.querySelector<HTMLDetailsElement>('.classic-gear')?.open??false;
  this.body.replaceChildren();
  const top=el('div','classic-box-top');
  top.append(el('b','','収納 '+view.slots.filter(Boolean).length+' / '+view.slots.length+'　｜　ポーチ '+p.filter(Boolean).length+' / 24'),el('small','','通貨 '+d.money));
  if(view.overflow.length)top.append(el('p','classic-warning','旧データの容量超過 '+view.overflow.reduce((n,s)=>n+s.count,0)+'個。拡張・整理で順次表示されます。消去されません。'));
  this.body.append(top);
  const main=el('div','classic-box-main');main.append(this.grid('box',view.slots,BOX_PAGE),this.grid('pouch',p,POUCH_PAGE));
  // 説明（右。箱を送っても見える）と、操作の行（箱の上。数・移動・売却・並び替え）を分ける（v0.82.0）
  const info=el('section','classic-box-info'),ops=el('div','classic-box-ops');
  if(x){
   // 選んだ物の説明（v0.82.0。D-182）: 絵・名前・種類と希少度・何か・入手・使い道・持っている数
   const i=itemInfo(this.c,x.itemId),head=el('div','classic-info-head'),kind=el('p','classic-info-kind',i.kindLabel);
   info.dataset.item=x.itemId;
   if(i.kind==='material'){const r=el('span','classic-info-rarity','希少度 '+i.rarity);r.style.color=rarityColor(i.rarity);kind.append('　',r);}
   head.append(pictoEl(this.c,x.itemId,'classic-info-picto'));
   const art=iconEl(x.itemId,'classic-info-art');if(art)head.append(art);
   head.append(el('h4','',i.name));info.append(head,kind,el('p','classic-info-summary',i.summary));
   const lines=(label:string,list:string[])=>{if(!list.length)return;const box=el('div','classic-info-list'),ul=el('ul');box.dataset.list=label;for(const t of list)ul.append(el('li','',t));box.append(el('b','',label),ul);info.append(box);};
   lines('入手',i.sources);lines('使い道',i.uses.length||i.kind!=='material'?i.uses:[i.sell?'この版では、売るほかに使い道がありません':'この版では、まだ使い道がありません']);
   const total=(a:BoxSlot[])=>a.reduce((n,q)=>n+(q?.itemId===x.itemId?q.count:0),0);
   info.append(el('p','classic-info-count','この枠 '+x.count+' 個 ｜ 箱 '+total(view.slots)+'・ポーチ '+total(p)+' ｜ ポーチに持てる数 '+carryLimit(this.c,x.itemId)));
   const room=this.zone==='box'?pouchRoom(d,this.c,x.itemId):boxRoom(d,x.itemId),max=Math.min(room,x.count);
   const qty=el('input','classic-qty');qty.type='number';qty.min='1';qty.max=String(x.count);qty.step='1';qty.value='1';qty.setAttribute('aria-label','移動・売却数量');qty.disabled=this.busy;
   const val=()=>Number(qty.value);
   const controls=el('div','classic-qty-row');controls.append(this.button('−',()=>qty.value=String(Math.max(1,val()-1))),qty,this.button('＋',()=>qty.value=String(Math.min(x.count,val()+1))),this.button('最大',()=>qty.value=String(max||x.count)));
   ops.append(controls,this.button(this.zone==='box'?'取り出す →':'← しまう',()=>this.cmd({kind:'move',from:this.zone,index:this.index,itemId:x.itemId,count:val()},'移動しました'),max<=0));
   if(i.sell)ops.append(this.button('売却 '+i.sell+' / 個',()=>{const n=val();if(Number.isInteger(n)&&n>0&&window.confirm(this.name(x.itemId)+'を'+n+'個売却しますか？'))this.cmd({kind:'sell',zone:this.zone,index:this.index,itemId:x.itemId,count:n},'売却しました');}));
  }else info.append(el('h4','','空き枠'),el('p','classic-info-summary','物の入った枠を選ぶと、ここに、それが何か・どこで手に入るか・何に使うかが出ます。'));
  const old=this.swapFrom;
  ops.append(this.button(old?'ここへ入れ替え':'並び替え',()=>{if(!old){this.swapFrom={zone:this.zone,index:this.index,revision:d.revision};this.render(this.equipment);}else{this.swapFrom=null;if(old.zone===this.zone&&old.revision===d.revision)this.cmd({kind:'swap',zone:this.zone,a:old.index,b:this.index},'枠を交換しました');else this.render(this.equipment);}},!!old&&(old.zone!==this.zone||old.revision!==d.revision)));
  if(old)ops.append(this.button('取消',()=>{this.swapFrom=null;this.render(this.equipment);}));
  main.append(ops,info);this.body.append(main);
  const actions=el('div','classic-box-actions');
  actions.append(this.button('ボックス整頓',()=>this.cmd({kind:'sort',zone:'box'},'整頓しました')),this.button('ポーチ整頓',()=>this.cmd({kind:'sort',zone:'pouch'},'整頓しました')),this.button('すべてしまう',()=>this.cmd({kind:'depositAll'},'すべてしまいました'),p.every(x=>x===null)));
  if(pages<10){const cost=BOX_EXPANSION_COST[pages-8];actions.append(this.button('収納拡張 +100枠（'+cost+'）',()=>{if(window.confirm(cost+'通貨で収納を拡張しますか？'))this.cmd({kind:'expand'},'100枠拡張しました');},d.money<cost));}
  this.body.append(actions);
  const mix=el('details','classic-mix');mix.open=openMix;mix.append(el('summary','','ボックス内調合'));
  for(const m of MIXES){const row=el('div','classic-mix-row');row.append(el('span','',m.name+' ×'+m.out.count+'　'+m.cost.items.map(s=>this.name(s.itemId)+' '+(d.items[s.itemId]??0)+' / '+s.count).join('、')+'　'+m.cost.money+'通貨'),this.button('調合',()=>void this.run(()=>this.save.hubLife({kind:'mix',id:m.id},d.revision),'調合しました'),!afford(d,m.cost)));mix.append(row);}
  this.body.append(mix);
  if(equipment){
   this.body.append(this.gear(openGear));
   const sets=el('details','classic-sets');sets.open=openSets;sets.append(el('summary','','装備マイセット（20組）・武器／防具 '+(d.weapons.length+d.armor.length)+' / '+pages*100));
   for(let i=1;i<=20;i++){const slot=String(i),set=lifeOf(d).sets[slot],r=el('div','classic-mix-row');r.append(el('span','','セット '+slot+'　'+(set?this.c.weapons.get(set.weapon)?.name??set.weapon:'未登録')),this.button('登録',()=>void this.run(()=>this.save.hubLife({kind:'saveSet',slot},d.revision),'登録しました')),this.button('装備',()=>void this.run(()=>this.save.hubLife({kind:'applySet',slot},d.revision),'装備しました'),!set),this.button('解除',()=>void this.run(()=>this.save.hubLife({kind:'deleteSet',slot},d.revision),'解除しました'),!set));sets.append(r);}
   this.body.append(sets);
  }
 }
 private gear(open:boolean):HTMLDetailsElement{
  const d=this.save.doc,ids=[...d.weapons,...d.armor],capacity=(d.classicBox?.pages??8)*100,pages=Math.max(1,Math.ceil(Math.max(ids.length,capacity)/100));
  const root=el('details','classic-gear');root.open=open;root.append(el('summary','','装備ボックス '+ids.length+' / '+capacity+'枠'));
  this.gearPage=Math.min(pages-1,this.gearPage);
  const nav=el('div','classic-box-nav');const go=(page:number)=>{this.gearPage=(page+pages)%pages;this.gearSelected=this.gearPage*100;this.render(this.equipment);};
  nav.append(this.button('◀',()=>go(this.gearPage-1)),el('b','',(this.gearPage+1)+' / '+pages),this.button('▶',()=>go(this.gearPage+1)));
  const grid=el('div','classic-grid classic-equipment-grid');
  for(let i=this.gearPage*100;i<(this.gearPage+1)*100;i++){
   const id=ids[i],w=id?this.c.weapons.get(id):undefined,a=id?this.c.armor.get(id):undefined,b=this.button('',()=>{this.gearSelected=i;this.render(this.equipment);});
   b.className='classic-slot'+(i===this.gearSelected?' selected':'');b.setAttribute('aria-label',w?.name??a?.name??id??('空き枠 '+(i+1)));
   if(id){const worn=d.equippedWeaponId===id||d.equippedArmorIds.includes(id);b.dataset.gear=id;b.append(pictoEl(this.c,id,'classic-icon'));if(worn){b.classList.add('worn');b.setAttribute('aria-label',(w?.name??a?.name??id)+'（装備中）');b.append(el('small','classic-count classic-worn','E'));}}
   grid.append(b);
  }
  const id=ids[this.gearSelected],w=id?this.c.weapons.get(id):undefined,a=id?this.c.armor.get(id):undefined,info=el('div','classic-box-info');
  if(id){
   // 選んだ装備の説明（v0.82.0）: 系統・部位の絵（色は級）・名前・種類と級・性能・系統の説明
   const head=el('div','classic-info-head'),worn=d.equippedWeaponId===id||d.equippedArmorIds.includes(id);
   const rank=this.c.ranks.get((w??a)?.rankId??'')?.name,kind=w?'武器（'+(this.c.families.get(w.family)?.name??w.family)+'）':a?'防具（'+this.c.armorRules.slotNames[a.slot]+'）':'未収録';
   info.dataset.gear=id;
   head.append(pictoEl(this.c,id,'classic-info-picto'));
   const art=w||a?iconEl(id,'classic-info-art'):null;if(art&&!art.src.endsWith('.svg'))head.append(art);
   const kindLine=el('p','classic-info-kind',kind+(rank?'　'+rank:'')+'　');
   if(w||a){const r=el('span','classic-info-rarity','希少度 '+gearRarity(this.c,id));r.style.color=rarityColor(gearRarity(this.c,id));kindLine.append(r);}
   if(worn)kindLine.append('　装備中');
   head.append(el('h4','',w?.name??a?.name??id));info.append(head,kindLine);
  }else info.append(el('h4','','空き枠'));
  if(w){info.append(el('p','classic-info-summary',weaponStat(this.c,w)));const sum=this.c.families.get(w.family)?.summary;if(sum)info.append(el('p','classic-info-note',sum));info.append(this.button('装備する',()=>void this.run(()=>this.save.equip(w.id),'装備しました'),d.equippedWeaponId===w.id));}
  if(a){info.append(el('p','classic-info-summary',armorStat(this.c,a)),this.button('装備する',()=>void this.run(()=>this.save.equipArmor(a.slot,a.id),'装備しました'),d.equippedArmorIds.includes(a.id)),this.button('外す',()=>void this.run(()=>this.save.equipArmor(a.slot,null),'装備を外しました'),!d.equippedArmorIds.includes(a.id)));}
  if(id&&!w&&!a)info.append(el('p','','未収録の装備です。データは保持します。'));
  const main=el('div','classic-gear-main');main.append(grid,info);
  root.append(nav,main);return root;
 }
}
