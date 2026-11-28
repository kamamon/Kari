// 響笛・銃槍・軽弩・重弩（v0.80.0。ChatGPT の #39 の案を取り込んだ。D-180。docs/spec.md の 33 章）。
// 動きは、Kari のいまのリグから作った候補（大槌・長尖槍の動きの時間を変えて使う reuse と、その場の身振り gesture）。原作の動きのデータは使っていない。
// 係数・時間は Kari の仮の値。id の xw_ は、この 4 系統の動き・軌道・曲線・音の印（保留の組 v056 でも同じものを使う）
import { B, state, family, curve, r4, sheathOf } from './lib.mjs';
const clone = structuredClone;
const ID = (f,n) => 'player.'+f+'.'+n;
export function extraWeapons() {
  function kit(id, old, shape, hands) {
    const oldF = state.stances[old];
    const k = family(id, hands ?? clone(oldF.hands), shape);
    k.fam.stances = clone(oldF.stances);
    k.fam.sheath = clone(oldF.sheath);
    return {...k,id,shape,old};
  }
  // Retiming a current Kari motion also retimes feet and movement. No duplicate hit windows.
  function reuse(k,name,source,duration,opts={}) {
    const a = state.out[k.old].actions.find(x=>x.actionId===ID(k.old,source));
    if (!a) throw Error('missing motion source: '+source);
    const m=clone(state.motions[a.clip]), ratio=duration/m.dur, t=x=>r4(x*ratio);
    const clip='xw_'+k.id+'_'+name;
    m.family=k.id; m.dur=duration;
    for(const ks of Object.values(m.ch)) for(const row of ks) row[0]=t(row[0]);
    for(const ks of Object.values(m.feet)) for(const row of ks){row[0]=t(row[0]);row[1]=t(row[1]);}
    if(m.skipBody) m.skipBody=m.skipBody.map(t);
    if(m.spin) throw Error('unsupported source spin '+source);
    let root;
    if(m.root){ const keys=m.root.map(([a,b])=>[t(a),b]); root=curve(clip,keys); m.root=keys; }
    state.motions[clip]=m;
    const track=k.trackOf(clip,k.shape,m);
    const hw=a.hitWindows??[];
    const hits=opts.coefs?hw.map((h,i)=>({id:name+'_'+i,from:Math.round(t(h.from)),to:Math.round(t(h.to)),track,coef:opts.coefs[i]??opts.coefs[0],type:opts.type??h.damageType,hitstop:h.hitstopTicks})):undefined;
    const active=hits?.length?[hits[0].from,Math.max(...hits.map(h=>h.to))]:undefined;
    const cancelAt=Math.min(duration-1,Math.max(active?.[1]??0,Math.round(duration*.76)));
    k.action(name,{clip,dur:duration,track,curve:root,active,hits,
      cancels:opts.into?[[cancelAt,duration,opts.into]]:[],
      finish:opts.finish??a.onFinish,trail:!!hits?.length,
      ...(opts.sound?{sound:[Math.max(1,active?.[0]??Math.floor(duration*.45)),opts.sound]}:{}),
      ...(opts.guard?{guardWindows:[{from:0,to:duration}]}:{}),
      ...(opts.dodge?{dodge:true,invulnerable:[{from:3,to:Math.min(duration-1,16)}],staminaCost:12}:{}),
    });
  }
  // A new stationary gesture with a body anticipation, contact/recoil and recovery.
  // All keys are actor-local/chest-local data consumed by the same IK as the other families.
  function gesture(k,name,duration,keys,o={}) {
    const clip='xw_'+k.id+'_'+name;
    const idle=k.fam.stances.idle;
    const m=k.motion(clip,{dur:duration,from:o.from??idle,to:o.to??idle,root:o.root,keys,feet:o.feet,skipBody:o.skipBody});
    const track=k.trackOf(clip,k.shape,m);
    let hits;
    if(o.hit){const ht=o.hit.shape?k.trackOf(clip+'_hit',o.hit.shape,m):track;
      hits=[{id:name,track:ht,coef:o.hit.coef,type:o.hit.type,hitstop:o.hit.stop??3}];}
    const at=o.active?.[1]??Math.floor(duration*.6);
    k.action(name,{clip,dur:duration,track,curve:o.root,active:o.active,hits,
      finish:o.finish??'drawn_idle',trail:!!hits?.length&&!o.hit?.shell,
      ...(o.shoot?{shoot:o.shoot}:{}),...(o.sound?{sound:o.sound}:{}),
      ...(o.guard?{guardWindows:[{from:0,to:duration}]}:{}),
      ...(o.dodge?{dodge:true,invulnerable:[{from:3,to:Math.min(16,duration-1)}],staminaCost:12}:{}),
      ...(o.into?{cancels:[[Math.max(at,Math.floor(duration*.8)),duration,o.into]]}:{}),
    });
  }
  const shift=(ctl,n,scale=1)=>[ctl.hip[0],ctl.hip[1]-n*.05*scale,ctl.hip[2]+n*.025*scale];
  // ---- 響笛（v0.85.0。D-185。2G の狩猟笛を手本に、ぶん回し 2 つ・柄の突き・演奏の構えと 3 つの音の動きを作り直した。docs/spec.md の 33.9）----
  // 叩きつけ（2 回当たる）と抜刀納刀は、大槌（v0.55.0・v0.62.0 に 2G を手本に作り直した動き）の時間を変えて使う。
  const horn=kit('hunting_horn','war_maul',{from:.95,to:1.27,radius:.20,maxTurn:1200});
  // 手のキーは、大槌と同じ「胸の座標」（両肩の中点が原点。+X 左・+Y 上・+Z 胸の前）。両手は柄に 0.5m 離して付くので、握りは体の右わきから離さない。
  // 斜めの軌道は、胸の座標では縦の弧（大槌の振り上げ・振り下ろしと同じ、手の届く範囲）のまま、上体のひねりで作る
  const faceOf=(d)=>{const phi=Math.atan2(d[1],d[2])-89*Math.PI/180;return [0,r4(Math.sin(phi)),r4(Math.cos(phi))];};
  const hk=(t,grip,dir,body={})=>({t,grip,dir,edge:faceOf(dir),...body});
  const hf=horn.fam.stances.idle.feet, hL=[hf.L[0],hf.L[2],hf.L[3]], hR=[hf.R[0],hf.R[2],hf.R[3]];
  // 左ぶん回し（主の 1 段目）: 上体を右へひねって笛を担ぎ上げ、左足を踏み込みながら、右上から左下へ振り抜く
  curve('xw_hunting_horn_swing_left',[[0,0],[14,.02],[26,.28],[32,.32],[56,.32]]);
  gesture(horn,'swing_left',56,[
    hk(9,[-.1,-.06,.16],[.12,.84,-.2],{hip:[0,-.06,-.02],hipR:[2,-46,0],spine:[2,-9,0],chest:[0,-11,0]}),
    hk(13,[-.08,.1,.2],[.1,.8,-.59],{hip:[0,-.06,-.04],hipR:[-2,-56,0],spine:[-2,-10,0],chest:[-4,-12,0]}),
    hk(20,[-.1,-.2,.1],[.15,.85,.5],{hip:[0,-.08,.02],hipR:[4,-38,0],spine:[4,-6,0],chest:[2,-5,0]}),
    hk(26,[-.16,-.34,-.04],[.3,.2,.93],{hip:[0,-.1,.07],hipR:[10,-14,0],spine:[10,3,0],chest:[4,6,0]}),
    hk(31,[-.16,-.26,-.1],[.3,-.28,.91],{hip:[.02,-.12,.08],hipR:[14,8,0],spine:[14,10,0],chest:[6,12,0]}),
    hk(38,[-.16,-.26,-.1],[.3,-.28,.91],{hip:[.02,-.12,.08],hipR:[14,10,0],spine:[13,10,0],chest:[6,12,0]}),
    hk(47,[-.17,-.44,.1],[.7,.55,.45],{hip:[0,-.07,.03],hipR:[5,-18,0],spine:[6,-2,0],chest:[3,-3,0]}),
  ],{root:'xw_hunting_horn_swing_left',feet:{L:[[13,23,hL[0],hL[1]+.05,hL[2],.05]],R:[[33,43,hR[0],hR[1],hR[2],.04]]},
    active:[19,33],hit:{coef:.32,type:'blunt'},sound:[19,'hb_swing_01'],into:['xw_hh_right','xw_hh_slam','roll']});
  // 右ぶん回し（主の 2 段目）: 上体を左へひねって担ぎ上げ、左上から右下へ振り抜く（左ぶん回しの逆のひねり）
  curve('xw_hunting_horn_swing_right',[[0,0],[16,.02],[30,.22],[36,.26],[64,.26]]);
  gesture(horn,'swing_right',64,[
    hk(10,[-.1,-.06,.16],[.12,.84,-.2],{hip:[0,-.06,-.02],hipR:[2,-8,0],spine:[2,6,0],chest:[0,8,0]}),
    hk(16,[-.08,.1,.2],[.1,.8,-.59],{hip:[0,-.06,-.04],hipR:[-2,4,0],spine:[-2,9,0],chest:[-4,11,0]}),
    hk(24,[-.1,-.2,.1],[.15,.85,.5],{hip:[0,-.08,.02],hipR:[4,-14,0],spine:[4,4,0],chest:[2,4,0]}),
    hk(29,[-.16,-.34,-.04],[.3,.2,.93],{hip:[0,-.1,.07],hipR:[10,-40,0],spine:[10,-6,0],chest:[4,-8,0]}),
    hk(35,[-.16,-.26,-.1],[.3,-.28,.91],{hip:[-.02,-.12,.08],hipR:[14,-50,0],spine:[14,-9,0],chest:[6,-10,0]}),
    hk(43,[-.16,-.26,-.1],[.3,-.28,.91],{hip:[-.02,-.12,.08],hipR:[14,-51,0],spine:[13,-9,0],chest:[6,-10,0]}),
    hk(54,[-.17,-.44,.1],[.66,.6,.45],{hip:[0,-.07,.03],hipR:[5,-42,0],spine:[6,-8,0],chest:[3,-10,0]}),
  ],{root:'xw_hunting_horn_swing_right',feet:{L:[[15,26,hL[0],hL[1]+.04,hL[2],.05]],R:[[38,48,hR[0],hR[1],hR[2],.04]]},
    active:[22,36],hit:{coef:.34,type:'blunt'},sound:[22,'hb_swing_02'],into:['xw_hh_left','xw_hh_slam','roll']});
  // 柄の突き（副）: 笛を引きつけて、腰と上体を入れて、胴の前へ短く突き出す（当たるのは、手元に近い所）
  gesture(horn,'poke',40,[
    hk(7,[-.18,-.4,0],[.38,.5,.78],{hip:[0,-.08,-.04],hipR:[4,-42,0],spine:[4,-8,0],chest:[2,-10,0]}),
    hk(14,[-.16,-.32,0],[.3,.25,.92],{hip:[0,-.1,.07],hipR:[7,-20,0],spine:[9,-1,0],chest:[4,0,0]}),
    hk(20,[-.16,-.32,.01],[.3,.25,.92],{hip:[0,-.1,.08],hipR:[7,-20,0],spine:[9,-1,0],chest:[4,0,0]}),
    hk(29,[-.17,-.42,.08],[.5,.6,.62],{hip:[0,-.07,.02],hipR:[4,-28,0],spine:[5,-5,0],chest:[2,-7,0]}),
  ],{active:[14,20],hit:{coef:.13,type:'blunt',shape:{from:.1,to:.45,radius:.12}},sound:[14,'hb_swing_02'],into:['xw_hh_left','roll']});
  reuse(horn,'slam','pound',102,{coefs:[.21,.62],type:'blunt',sound:'hb_swing_01',into:['roll']});
  // 演奏の構え: 笛を体の前に立てて持つ（左手は顔の高さ）。構えている間は、この姿のまま歩ける（描画の hold）
  const RG=[-.1,-.42,.2], RD=[.22,.95,.2], RB={hip:[0,-.04,0],hipR:[2,-14,0],spine:[2,-3,0],chest:[-2,-3,0]};
  const recital=(horn.fam.stances.recital=horn.pose({feet:{L:[.13,.1,8],R:[-.14,-.1,-20]},...RB,grip:RG,dir:RD,edge:faceOf(RD),on:[1]},horn.fam.stances.idle.ctl));
  const rf={L:[[4,14,.13,.1,8,.04]],R:[[15,24,-.14,-.1,-20,.04]]}, rb={L:[[4,13,hL[0],hL[1],hL[2],.04]],R:[[14,23,hR[0],hR[1],hR[2],.04]]};
  // 構えに入る（固有）: 笛を外へ回してから、体の前に立てる（音は鳴らさない）。23 で構えに入る
  gesture(horn,'recital_enter',48,[
    hk(12,[-.14,-.46,.18],[.5,.82,.28],{hip:[0,-.05,0],hipR:[3,-24,0],spine:[3,-5,0],chest:[0,-6,0]}),
    hk(23,RG,RD,RB),
  ],{to:recital,feet:rf,active:[23,24],into:['roll']});
  // 音 1（構えの主）: 笛を左へ傾けて鳴らす
  gesture(horn,'play_note1',60,[
    hk(12,[-.09,-.42,.2],[.4,.89,.2],{hip:[.01,-.05,0],hipR:[2,-10,0],spine:[2,0,2],chest:[-2,2,3]}),
    hk(28,[-.08,-.41,.2],[.52,.83,.2],{hip:[.02,-.05,0],hipR:[2,-8,0],spine:[2,2,3],chest:[-3,5,4]}),
    hk(44,[-.1,-.42,.2],[.28,.94,.2],{hip:[.01,-.04,0],hipR:[2,-12,0],spine:[2,-2,1],chest:[-2,-2,1]}),
  ],{from:recital,to:recital,active:[28,29],sound:[28,'xw_note_1'],into:['roll']});
  // 音 2（構えの副）: 右へ傾けて鳴らす
  gesture(horn,'play_note2',64,[
    hk(13,[-.11,-.42,.2],[0,.98,.2],{hip:[-.01,-.05,0],hipR:[2,-18,0],spine:[2,-6,-2],chest:[-2,-7,-3]}),
    hk(30,[-.12,-.41,.2],[-.16,.97,.2],{hip:[-.02,-.05,0],hipR:[2,-20,0],spine:[2,-8,-3],chest:[-3,-10,-4]}),
    hk(47,[-.1,-.42,.2],[.14,.97,.2],{hip:[-.01,-.04,0],hipR:[2,-16,0],spine:[2,-4,-1],chest:[-2,-5,-1]}),
  ],{from:recital,to:recital,active:[30,31],sound:[30,'xw_note_2'],into:['roll']});
  // 音 3（構えの同時押し）: 笛を持ち上げ、胸を反らせて鳴らす
  gesture(horn,'play_note3',68,[
    hk(14,[-.1,-.36,.21],[.2,.97,.14],{hip:[0,-.03,0],hipR:[1,-14,0],spine:[-1,-3,0],chest:[-5,-3,0]}),
    hk(32,[-.1,-.3,.22],[.2,.975,.06],{hip:[0,-.02,-.01],hipR:[0,-14,0],spine:[-4,-3,0],chest:[-8,-3,0]}),
    hk(50,[-.1,-.4,.2],[.22,.96,.17],{hip:[0,-.04,0],hipR:[2,-14,0],spine:[1,-3,0],chest:[-3,-3,0]}),
  ],{from:recital,to:recital,active:[32,33],sound:[32,'xw_note_3'],into:['roll']});
  // 構えを解く（構えの固有）: 笛を倒して、抜刀の構えへ戻す。17 で解ける
  gesture(horn,'recital_exit',36,[
    hk(17,[-.14,-.46,.18],[.44,.86,.26],{hip:[0,-.05,0],hipR:[3,-22,0],spine:[3,-5,0],chest:[0,-6,0]}),
  ],{from:recital,feet:rb,active:[17,18],into:['roll']});
  reuse(horn,'draw','draw',44,{sound:'hb_draw_01'});
  reuse(horn,'sheathe','sheathe',46,{sound:'hb_sheathe_01'});
  // ---- 銃槍（v0.83.0。D-183。2G のガンランスを手本に、砲撃・上方砲撃・斬り上げ・装填・大砲撃の動きを作り直した。docs/spec.md の 33.8）----
  // 突き 3 段・構え突き・跳び・抜刀納刀は、長尖槍（v0.59.0 に 2G を手本に作り直した動き）の時間を変えて使う（2G でも、槍と銃槍の突きと足さばきは近い）。
  // 砲撃は、反動で後ろへ滑る（移動曲線が負 = 向いている方の逆へ。足は、低く浮かせて一緒に下げる = 滑る）。
  const gl=kit('gunlance','long_lance',{from:.9,to:2.36,radius:.10,maxTurn:900});
  reuse(gl,'thrust','thrust1',45,{coefs:[.42],into:['xw_gl_thrust2','xw_gl_shell','xw_gl_upper','roll'],sound:'hb_swing_02'});
  reuse(gl,'thrust2','thrust2',45,{coefs:[.46],into:['xw_gl_thrust3','xw_gl_shell','xw_gl_upper','roll'],sound:'hb_swing_02'});
  reuse(gl,'thrust3','thrust3',53,{coefs:[.6],into:['xw_gl_shell','roll'],sound:'hb_swing_02'});
  reuse(gl,'guard_thrust','guard_thrust',50,{coefs:[.34],guard:true,sound:'hb_swing_02'});
  const GE=[0,-1,0]; // 銃槍に刃の向きは無いので、下に固定する（長尖槍と同じ）
  const glF=gl.fam.stances.idle.feet, footL=[glF.L[0],glF.L[2],glF.L[3]], footR=[glF.R[0],glF.R[2],glF.R[3]];
  /** 反動で滑る足（両足を低く浮かせたまま、体と一緒に下がる） */
  const skid=(from,to,h=.015)=>({R:[[from,to,footR[0],footR[1],footR[2],h]],L:[[from+1,to+1,footL[0],footL[1],footL[2],h]]});
  // 斬り上げ（主と副の同時押し）: 穂先を下げて引き → 左足を踏み込みながら、下から頭の上まで振り上げる → 上で止める → 下ろす
  curve('xw_gunlance_uppercut',[[0,0],[6,0.01],[16,0.2],[22,0.22],[56,0.22]]);
  gesture(gl,'uppercut',56,[
    {t:6,hip:[0,-.14,-.03],hipR:[6,-42,0],spine:[8,-6,0],chest:[4,-8,0],gripA:[-.34,.94,-.02],dirA:[.06,-.3,.95],edgeA:GE},
    {t:12,hip:[0,-.12,.02],hipR:[5,-30,0],spine:[6,-3,0],chest:[2,-2,0],gripA:[-.3,1.02,.16],dirA:[.04,-.1,.99],edgeA:GE},
    {t:17,hip:[0,-.08,.05],hipR:[3,-18,0],spine:[2,0,0],chest:[-2,4,0],gripA:[-.26,1.22,.3],dirA:[.02,.45,.89],edgeA:GE},
    {t:22,hip:[0,-.05,.04],hipR:[1,-14,0],spine:[-3,2,0],chest:[-6,6,0],gripA:[-.24,1.4,.26],dirA:[0,.88,.47],edgeA:GE},
    {t:30,hip:[0,-.05,.03],hipR:[1,-16,0],spine:[-3,2,0],chest:[-6,5,0],gripA:[-.25,1.38,.24],dirA:[0,.84,.54],edgeA:GE},
    {t:43,hip:[0,-.08,.01],hipR:[4,-30,0],spine:[4,-3,0],chest:[1,-3,0],gripA:[-.3,1.16,.14],dirA:[.04,.38,.92],edgeA:GE},
  ],{root:'xw_gunlance_uppercut',feet:{L:[[5,13,footL[0],footL[1]+.035,footL[2],.04]],R:[[26,34,footR[0],footR[1],footR[2],.04]]},
    active:[13,22],hit:{coef:.58,type:'cut'},sound:[13,'hb_swing_02'],into:['xw_gl_thrust','xw_gl_shell_up','roll']});
  // 砲撃（副）: 腰を落として銃口を正面へ突き出す → 撃つ → 反動で腕が跳ね、体が後ろへ 0.28m 滑る
  curve('xw_gunlance_shell',[[0,0],[17,0],[19,-.06],[26,-.24],[32,-.28],[58,-.28]]);
  gesture(gl,'shell',58,[
    {t:8,hip:[0,-.13,-.02],hipR:[6,-38,0],spine:[6,-5,0],chest:[3,-6,0],gripA:[-.3,1.08,.02],dirA:[.02,0,1],edgeA:GE},
    {t:16,hip:[0,-.14,.03],hipR:[7,-26,0],spine:[7,-2,0],chest:[3,0,0],gripA:[-.24,1.12,.34],dirA:[.01,0,1],edgeA:GE},
    {t:18,hip:[0,-.14,.03],hipR:[7,-26,0],spine:[7,-2,0],chest:[3,0,0],gripA:[-.24,1.12,.36],dirA:[.01,0,1],edgeA:GE},
    {t:23,hip:[0,-.12,-.05],hipR:[3,-34,0],spine:[2,-5,0],chest:[-3,-6,0],gripA:[-.29,1.16,.08],dirA:[.03,.14,.99],edgeA:GE},
    {t:36,hip:[0,-.12,-.03],hipR:[4,-34,0],spine:[4,-4,0],chest:[1,-4,0],gripA:[-.3,1.08,.08],dirA:[.05,.06,1],edgeA:GE},
  ],{root:'xw_gunlance_shell',feet:skid(18,31),active:[18,22],hit:{coef:.37,type:'shot',shape:{from:1.82,to:2.85,radius:.36},shell:true,stop:4},sound:[18,'xw_shell'],into:['xw_gl_thrust','xw_gl_shell','roll']});
  // 上方砲撃（斬り上げの後の副）: 銃口を斜め上へ上げて撃つ。反動は下へ（腰が沈む）
  gesture(gl,'shell_up',60,[
    {t:8,hip:[0,-.1,-.02],hipR:[4,-36,0],spine:[3,-5,0],chest:[-2,-6,0],gripA:[-.3,1.12,.04],dirA:[.03,.45,.89],edgeA:GE},
    {t:16,hip:[0,-.09,0],hipR:[3,-30,0],spine:[1,-3,0],chest:[-4,-3,0],gripA:[-.26,1.2,.16],dirA:[.02,.72,.69],edgeA:GE},
    {t:20,hip:[0,-.09,0],hipR:[3,-30,0],spine:[1,-3,0],chest:[-4,-3,0],gripA:[-.26,1.21,.17],dirA:[.02,.72,.69],edgeA:GE},
    {t:25,hip:[0,-.16,-.03],hipR:[5,-34,0],spine:[8,-4,0],chest:[2,-5,0],gripA:[-.28,1.1,.06],dirA:[.03,.8,.6],edgeA:GE},
    {t:40,hip:[0,-.11,-.01],hipR:[4,-34,0],spine:[5,-4,0],chest:[2,-4,0],gripA:[-.3,1.06,.08],dirA:[.05,.3,.95],edgeA:GE},
  ],{active:[20,24],hit:{coef:.37,type:'shot',shape:{from:1.82,to:2.85,radius:.36},shell:true,stop:4},sound:[20,'xw_shell'],into:['xw_gl_thrust','xw_gl_shell_up','roll']});
  // 大砲撃（防御を構えたまま、主と副の同時押し）: 足を開いて腰を深く落とし、銃口を正面に据えて溜める（〜85）→ 撃つ → 反動で 1.1m 滑る → 銃口を下げて熱を抜く
  curve('xw_gunlance_wyvern_fire',[[0,0],[85,0],[90,-.2],[98,-.62],[106,-.98],[112,-1.08],[118,-1.1],[174,-1.1]]);
  gesture(gl,'wyvern_fire',174,[
    {t:12,hip:[0,-.2,-.04],hipR:[8,-40,0],spine:[10,-5,0],chest:[5,-6,0],gripA:[-.32,.98,-.04],dirA:[.02,.02,1],edgeA:GE},
    {t:30,hip:[0,-.22,0],hipR:[8,-32,0],spine:[10,-3,0],chest:[5,-2,0],gripA:[-.27,1.0,.22],dirA:[.01,0,1],edgeA:GE},
    {t:58,hip:[0,-.23,0],hipR:[8,-32,0],spine:[11,-3,0],chest:[5,-2,0],gripA:[-.27,1.01,.24],dirA:[.01,0,1],edgeA:GE},
    {t:86,hip:[0,-.22,0],hipR:[8,-32,0],spine:[10,-3,0],chest:[5,-2,0],gripA:[-.27,1.0,.22],dirA:[.01,0,1],edgeA:GE},
    {t:93,hip:[0,-.17,-.01],hipR:[2,-36,0],spine:[1,-6,0],chest:[-6,-8,0],gripA:[-.31,1.12,-.02],dirA:[.03,.3,.95],edgeA:GE},
    {t:114,hip:[0,-.2,-.03],hipR:[6,-36,0],spine:[7,-5,0],chest:[2,-6,0],gripA:[-.3,1.04,.02],dirA:[.04,.1,.99],edgeA:GE},
    {t:138,hip:[0,-.16,-.02],hipR:[6,-34,0],spine:[8,-4,0],chest:[6,-4,0],gripA:[-.3,.98,.1],dirA:[.06,-.22,.97],edgeA:GE},
    {t:160,hip:[0,-.1,0],hipR:[4,-34,0],spine:[5,-4,0],chest:[2,-4,0],gripA:[-.3,1.0,.1],dirA:[.06,-.05,1],edgeA:GE},
  ],{root:'xw_gunlance_wyvern_fire',feet:{R:[[3,11,footR[0]-.02,footR[1]-.08,footR[2]-3,.05],[86,112,footR[0]-.02,footR[1]-.08,footR[2]-3,.02],[146,156,footR[0],footR[1],footR[2],.04]],L:[[86,113,footL[0],footL[1]+.02,footL[2],.02],[158,166,footL[0],footL[1],footL[2],.04]]},
    active:[86,103],hit:{coef:2.5,type:'shot',shape:{from:1.85,to:3.6,radius:.62},shell:true,stop:8},sound:[86,'xw_shell_heavy']});
  // 装填（防御を構えたまま、副。砲弾が空の時の副）: 穂先を斜め上へ立てて、砲身を引いて（40）押し込む（53 で込め終わる）
  gesture(gl,'reload',91,[
    {t:14,hip:[0,-.1,0],hipR:[4,-36,0],spine:[4,-5,0],chest:[0,-8,0],gripA:[-.3,1.06,.1],dirA:[.1,.5,.86],edgeA:GE},
    {t:26,hip:[0,-.1,0],hipR:[4,-38,0],spine:[3,-6,0],chest:[-1,-10,0],gripA:[-.27,1.12,.14],dirA:[.16,.86,.48],edgeA:GE},
    {t:40,hip:[0,-.12,0],hipR:[4,-38,0],spine:[5,-6,0],chest:[1,-10,0],gripA:[-.27,1.06,.14],dirA:[.16,.86,.48],edgeA:GE},
    {t:53,hip:[0,-.09,0],hipR:[4,-38,0],spine:[2,-6,0],chest:[-2,-10,0],gripA:[-.27,1.15,.14],dirA:[.16,.86,.48],edgeA:GE},
    {t:68,hip:[0,-.1,0],hipR:[4,-36,0],spine:[4,-5,0],chest:[0,-8,0],gripA:[-.29,1.08,.12],dirA:[.1,.5,.86],edgeA:GE},
  ],{active:[53,54],sound:[53,'xw_reload']});
  gesture(gl,'guard',36,[{t:9,...gl.fam.stances.guard.ctl},{t:28,...gl.fam.stances.guard.ctl}],{guard:true});
  reuse(gl,'hop','hop',30,{dodge:true});
  reuse(gl,'backstep','backstep',38,{dodge:true});
  reuse(gl,'draw','draw',42,{sound:'hb_draw_01'});
  reuse(gl,'sheathe','sheathe',46,{sound:'hb_sheathe_01'});
  for(const heavy of [false,true]){
    const id=heavy?'heavy_bowgun':'light_bowgun', len=heavy?1.05:.78;
    const k=kit(id,'long_lance',{from:.20,to:len,radius:.065,maxTurn:900},{primary:'R',second:'along',along:.28,wrist:[0,155]});
    delete k.fam.stances.guard;
    const base=clone(state.stances.long_lance.stances.idle);
    // Both hands carry the firearm along the rig's +Y axis (world-forward when aimed).
    const options=[];
    for(const x of [-.23,-.16,-.10]) for(const y of [1.12,1.18,1.24]) for(const z of [.10,.16,.22]) for(const dy of [0,.04,.08]){
      const st=k.pose({feet:{L:[base.feet.L[0],base.feet.L[2],base.feet.L[3]],R:[base.feet.R[0],base.feet.R[2],base.feet.R[3]]},hip:base.ctl.hip,hipR:[4,-20,0],spine:[5,-4,0],chest:[2,-4,0],gripA:[x,y,z],dirA:[0,dy,1],edgeA:[0,-1,0],on:[1]},base.ctl);
      const s=B.solveBody(st.ctl,st.feet.L,st.feet.R,k.fam.hands);
      const score=B.vlen(B.vsub(s.frames.handL,s.frames.targetL))+B.vlen(B.vsub(s.frames.handR,s.frames.targetR)) + Math.abs(s.weapon.dir[0])*.2;
      options.push({st,score,g:[x,y,z],dy});
    }
    options.sort((a,b)=>a.score-b.score);
    k.fam.stances.idle=options[0].st;
    k.fam.sheath=sheathOf('chest',[-.20,.40,-.18],[.08,.995,-.06],[0,0,1]);
    const sd=k.fam.stances.sheathed; sd.ctl.on=[0];sd.ctl.grab=[0];
    // ---- 軽弩・重弩の動き（v0.85.0。D-186。2G のボウガンを手本に、射撃の反動・速射・装填・据え構え・狙いの構えを作り直した。docs/spec.md の 33.10）----
    // 構え（立ち）は、#39 の「両手で胸の前に構える」形のまま（手の届く所を探して決めたもの）。キーは、その握り G と向き D からの差で書く
    const c=k.fam.stances.idle.ctl, dur=heavy?74:42, shotAt=heavy?24:14;
    const G=options[0].g, DY=options[0].dy, f=k.fam.stances.idle.feet, fL=[f.L[0],f.L[2],f.L[3]], fR=[f.R[0],f.R[2],f.R[3]];
    const GE=[0,-1,0];
    /** 握りを G から (dx, dy, dz) ずらし、銃口を up だけ上（side だけ左）へ向けたキー。体は立ちから (腰の上下, 腰の前後, 上体の前傾) だけ動かす */
    const gk=(t,[dx,dy,dz],up=0,o={})=>({t,gripA:[r4(G[0]+dx),r4(G[1]+dy),r4(G[2]+dz)],dirA:[o.side??0,r4(DY+up),1],edgeA:GE,
      hip:[c.hip[0],r4(c.hip[1]+(o.sink??0)),r4(c.hip[2]+(o.back??0))],spine:[r4(c.spine[0]+(o.lean??0)*.5),c.spine[1],c.spine[2]],chest:[r4(c.chest[0]+(o.lean??0)),c.chest[1],c.chest[2]],
      ...(o.on!==undefined?{on:[o.on]}:{})});
    const shot=(tick,coefficient)=>({tick,count:1,spreadDeg:0,speed:[heavy?46:40],coefficient:[coefficient]});
    // 狙いの構え（固有を押している間。描画の hold）: 銃を目の高さへ上げて、頬を寄せる
    k.fam.stances.aim=k.pose({feet:{L:fL,R:fR},hip:c.hip,hipR:c.hipR,spine:[c.spine[0]+2,c.spine[1],c.spine[2]],chest:[c.chest[0]+3,c.chest[1],c.chest[2]],look:[0,-4],
      gripA:[G[0]+.01,G[1]+(heavy?.05:.08),G[2]+.02],dirA:[0,0,1],edgeA:GE,on:[1]},c);
    if(!heavy){
      // 射撃（主）: 銃を少し押し出して射ち、反動で銃口が跳ねて、胸が起きる
      gesture(k,'fire',dur,[gk(6,[0,.02,.02],0,{lean:2,sink:-.01}),gk(13,[0,.02,.03],0,{lean:2,sink:-.01}),gk(17,[0,.045,-.07],.16,{lean:-4,back:-.02}),gk(26,[0,.01,-.02],.05,{lean:-1})],
        {active:[shotAt,shotAt+1],shoot:[shot(shotAt,.39)],sound:[shotAt,'xw_shot'],into:['roll']});
      // 速射（同時押し。通常弾）: 3 発を続けて射つ。1 発ごとに銃口が上がっていき、最後に大きく起きる
      const keys=[gk(8,[0,.02,.03],0,{lean:3,sink:-.02})];
      [14,28,42].forEach((tick,i)=>keys.push(gk(tick-1,[0,.02+.012*i,.03-.015*i],.03*i,{lean:3-i,sink:-.02}),gk(tick+3,[0,.03+.012*i,-.06-.01*i],.14+.04*i,{lean:-2-2*i,back:-.01-.01*i}),gk(tick+9,[0,.02+.012*i,-.01-.01*i],.05+.03*i,{lean:1-i,sink:-.02})));
      keys.push(gk(60,[0,.01,-.02],.04,{lean:-1}));
      gesture(k,'rapid_fire',76,keys,{active:[14,43],shoot:[shot(14,.22),shot(28,.22),shot(42,.22)],sound:[14,'xw_shot'],into:['roll']});
      // 3 発とも音を鳴らす（弾を使うのは 1 度）
      const a=state.out[id].actions.at(-1);for(const tick of [28,42]) a.events.push({tick,type:'sound',id:'xw_shot'});a.events.sort((a,b)=>a.tick-b.tick);
    } else {
      // 射撃（主）: 腰を落として射ち、重い反動で銃口が大きく跳ね、0.12m 後ろへ滑る
      const skid={R:[[shotAt,shotAt+12,fR[0],fR[1],fR[2],.015]],L:[[shotAt+1,shotAt+13,fL[0],fL[1],fL[2],.015]]};
      const cr=curve('xw_'+id+'_fire',[[0,0],[shotAt-1,0],[shotAt+2,-.04],[shotAt+9,-.11],[shotAt+14,-.12],[dur,-.12]]);
      gesture(k,'fire',dur,[gk(10,[0,-.02,.02],0,{lean:3,sink:-.05}),gk(23,[0,-.02,.03],0,{lean:3,sink:-.06}),gk(28,[0,.05,-.13],.2,{lean:-7,sink:-.03,back:-.04}),gk(44,[0,0,-.04],.06,{lean:-2,sink:-.03}),gk(60,[0,0,0],0,{})],
        {root:cr,feet:skid,active:[shotAt,shotAt+1],shoot:[shot(shotAt,.98)],sound:[shotAt,'xw_shot'],into:['roll']});
      // 据え構え（同時押し）: 足を開いて腰を深く落とし、銃を低く据える。次の 1 発まで、この姿のまま（描画の hold）
      const brace=(k.fam.stances.brace=k.pose({feet:{L:[fL[0]+.02,fL[1]+.04,fL[2]],R:[fR[0]-.03,fR[1]-.1,fR[2]-4]},hip:[c.hip[0],c.hip[1]-.2,c.hip[2]-.02],hipR:c.hipR,spine:[c.spine[0]+6,c.spine[1],c.spine[2]],chest:[c.chest[0]+4,c.chest[1],c.chest[2]],
        gripA:[G[0],G[1]-.2,G[2]+.03],dirA:[0,.01,1],edgeA:GE,on:[1]},c));
      gesture(k,'charge_stance',48,[gk(12,[0,-.08,.01],0,{lean:4,sink:-.1}),gk(28,[0,-.2,.03],.01-DY,{lean:6,sink:-.2,back:-.02})],
        {to:brace,feet:{L:[[4,12,fL[0]+.02,fL[1]+.04,fL[2],.04]],R:[[13,22,fR[0]-.03,fR[1]-.1,fR[2]-4,.05]]},active:[28,29]});
      // 据え構えからの射撃: 低い姿のまま射ち、反動を腰で受けて（滑らない）、立ち上がる
      gesture(k,'fire_braced',dur,[gk(10,[0,-.2,.04],.01-DY,{lean:7,sink:-.2,back:-.02}),gk(23,[0,-.2,.04],.01-DY,{lean:7,sink:-.21,back:-.02}),gk(28,[0,-.16,-.06],.12,{lean:1,sink:-.2,back:-.05}),gk(42,[0,-.18,0],.03,{lean:5,sink:-.18,back:-.03}),gk(60,[0,-.04,0],0,{lean:1,sink:-.05})],
        {from:brace,feet:{R:[[48,58,fR[0],fR[1],fR[2],.05]],L:[[59,67,fL[0],fL[1],fL[2],.04]]},active:[shotAt,shotAt+1],shoot:[shot(shotAt,.98)],sound:[shotAt,'xw_shot'],into:['roll']});
    }
    // 装填（弾が空・弾の種類を替えた後の主）: 軽弩は銃口を斜め上へ立て、左手を離して弾を取り、込める。重弩は銃口を下げて、膝を緩めて込める
    const rd=heavy?139:86, ra=heavy?76:48;
    gesture(k,'reload',rd,heavy
      ?[gk(18,[.02,-.14,.02],-.5,{side:.15,sink:-.08,lean:5}),gk(30,[.02,-.16,.02],-.6,{side:.18,sink:-.1,lean:6,on:.1}),gk(62,[.02,-.16,.02],-.6,{side:.18,sink:-.1,lean:6,on:.1}),gk(ra,[.02,-.14,.02],-.6,{side:.18,sink:-.11,lean:7,on:1}),gk(96,[.02,-.15,-.01],-.55,{side:.16,sink:-.1,lean:6}),gk(106,[.02,-.15,.02],-.55,{side:.16,sink:-.09,lean:5}),gk(124,[0,-.04,0],-.1,{sink:-.03,lean:2})]
      :[gk(12,[.02,-.08,.02],.7,{side:.25,lean:-1}),gk(20,[.02,-.1,.02],.8,{side:.28,lean:-1,on:.12}),gk(40,[.02,-.1,.02],.8,{side:.28,lean:-1,on:.12}),gk(ra,[.02,-.11,.02],.8,{side:.28,sink:-.01,on:1}),gk(56,[.02,-.09,.02],.75,{side:.26}),gk(70,[0,-.02,.01],.25,{side:.08})],
      {active:[ra,ra+1],sound:[ra,'xw_reload']});
    // 狙うのは、系統の aim（固有を押している間。環弓と同じ仕組み）。#39 の「照準の切り替え」の行動は持たない
    const dn=heavy?'dodge':'backstep', dd=heavy?50:38, cr2=curve('xw_'+id+'_dodge',[[0,0],[8,0],[dd-12,heavy?1.0:1.25],[dd,heavy?1.0:1.25]]);
    gesture(k,dn,dd,[{t:8,hip:shift(c,1.5)},{t:Math.floor(dd*.6),hip:shift(c,1.2)}],{root:cr2,dodge:true,feet:{L:[[5,Math.floor(dd*.55),f.L[0],f.L[2],f.L[3],.12]],R:[[8,Math.floor(dd*.64),f.R[0],f.R[2],f.R[3],.12]]}});
    gesture(k,'sheathe',heavy?60:48,[{t:14,on:[0]},{t:28,grab:[.4]}],{to:sd,skipBody:[14,heavy?60:48],finish:'sheathed_idle',sound:[28,'hb_sheathe_01']});
    // Reverse the already reach-checked sheathing path, including hand attachment.
    const rev=clone(state.motions['xw_'+id+'_sheathe']), duration=rev.dur;
    rev.base=B.evalMotion(rev,duration).ctl;
    for(const ks of Object.values(rev.ch)){for(const row of ks)row[0]=r4(duration-row[0]);ks.reverse();}
    if(rev.skipBody)rev.skipBody=[duration-rev.skipBody[1],duration-rev.skipBody[0]];
    const clip='xw_'+id+'_draw';state.motions[clip]=rev;
    const track=k.trackOf(clip,k.shape,rev);
    k.action('draw',{clip,dur:duration,track,finish:'drawn_idle',sound:[duration-28,'hb_draw_01']});
  }
}
