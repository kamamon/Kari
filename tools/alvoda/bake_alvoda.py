"""Generate Kari-compatible data from the exact exported 60Hz GLB transforms.
Baked files are candidate inputs. Never edit generated files by hand.

Kari（Claude。v0.89.0）: ChatGPT の Pull Request #60 の道具。変えた所は「Kari（Claude」と書いてある（tools/alvoda/README.md）。
出力は public/data（ゲームのデータ）と tools/alvoda/data（図鑑の案・後隙の測った値）。npm run alvoda:bake で走る。"""
import json, math, argparse
from pathlib import Path
import numpy as np
from build_alvoda import B,J,rest,ATT,OTHER,DURS,world_frames,P,BODY
ROOT=P.parent.parent; OUT=ROOT/'public/data'; NOTES=P/'data'; BASE='monster.alvoda.'
def write(out,rel,obj):
 p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
def a(n,x=0,y=0,z=0):return (n,np.array([x,y,z],float))
def pos(a,f=None,t=0):i=J[a[0]];return rest[i]+a[1] if f is None else f[0][t,i]+f[1][t,i]@a[1]
def vec(x):return np.round(x,5).tolist()
def span(a0,b,r):return (a(a0),a(b),r)
PARTS=[
 ('head','頭部',(.62,.74,.58),.28,280,'shell',[span('head','nose',.58)]),
 ('sac','貯水嚢',(.72,.64,.68),.40,250,'hide',[(a('sac_l'),a('sac_r'),.37)]),
 ('claw_l','左前脚',(.49,.55,.44),.25,220,'hide',[span('fore_upper_l','fore_elbow_l',.47),span('fore_elbow_l','fore_palm_l',.35),span('fore_palm_l','fore_claw_2_l',.25)]),
 ('claw_r','右前脚',(.49,.55,.44),.25,220,'hide',[span('fore_upper_r','fore_elbow_r',.47),span('fore_elbow_r','fore_palm_r',.35),span('fore_palm_r','fore_claw_2_r',.25)]),
 # Kari（Claude。v0.92.0）: 背鰭の当たりを、原画に合わせて高くした見た目（いちばん高い条で 約 2.7m。art_model.py の fins）に合わせた。
 # 下の帯（高さの 4 割）と上の帯（8 割）を、条の骨に付ける（たたむ・ゆれる動きに付いていく）。もとは、下の帯 1 本（高さ 1.35m まで）
 ('fin','背鰭',(.49,.40,.65),.35,240,'hide',[(a('fin_03',y=.75,z=-.45),a('fin_05',y=1.0,z=-.6),.42),(a('fin_05',y=1.0,z=-.6),a('fin_08',y=.7,z=-.45),.42),(a('fin_03',y=1.35,z=-.95),a('fin_05',y=2.05,z=-1.3),.42),(a('fin_05',y=2.05,z=-1.3),a('fin_08',y=1.3,z=-.95),.42)]),
 ('tail','尾鰭',(.55,.44,.58),.30,260,'hide',[span('tail_08','tail_12',.42),span('tail_12','tail_17',.33),(a('caudal_04'),a('caudal_07',y=1.25,z=-.85),.35)]),
 ('hind','後脚',(.51,.55,.46),.28,None,'hide',[span('hind_upper_l','hind_elbow_l',.44),span('hind_elbow_l','hind_palm_l',.30),span('hind_upper_r','hind_elbow_r',.44),span('hind_elbow_r','hind_palm_r',.30)]),
 ('body','胴',(.42,.47,.40),.24,None,'hide',[span('chest','body',1.0),span('body','pelvis',1.0),span('pelvis','tail_07',.65)])]
# Kari（Claude。v0.100.0。D-210）: Hi3D の体（hi3d_body.py）の当たり。骨の位置は hi3d_rig.py。太さは、体の断面を測った値。
# 背鰭は、条の付け根（背の線）から、膜の上の縁（前 +0.6m・真ん中から後ろ +1.3〜1.7m）まで。尾鰭は、尾の先の 4 節の上下の葉
HI3D_PARTS=[
 ('head','頭部',(.62,.74,.58),.28,280,'shell',[span('head','nose',.58)]),
 ('sac','貯水嚢',(.72,.64,.68),.40,250,'hide',[(a('sac_l'),a('sac_r'),.45)]),
 ('claw_l','左前脚',(.49,.55,.44),.25,220,'hide',[span('fore_upper_l','fore_elbow_l',.5),span('fore_elbow_l','fore_palm_l',.38),span('fore_palm_l','fore_claw_2_l',.28)]),
 ('claw_r','右前脚',(.49,.55,.44),.25,220,'hide',[span('fore_upper_r','fore_elbow_r',.5),span('fore_elbow_r','fore_palm_r',.38),span('fore_palm_r','fore_claw_2_r',.28)]),
 ('fin','背鰭',(.49,.40,.65),.35,240,'hide',[(a('fin_03',y=.3),a('fin_06',y=.45),.38),(a('fin_06',y=.45),a('fin_11',y=.5),.38),(a('fin_04',y=.9,z=-.1),a('fin_07',y=1.3),.38),(a('fin_07',y=1.3),a('fin_10',y=1.3),.38)]),
 ('tail','尾鰭',(.55,.44,.58),.30,260,'hide',[span('tail_08','tail_13',.40),span('tail_13','tail_17',.30),(a('tail_14',y=.7,z=-.3),a('tail_17',y=.9,z=-.1),.42),(a('tail_14',y=-.6),a('tail_17',y=-1.0),.38)]),
 ('hind','後脚',(.51,.55,.46),.28,None,'hide',[span('hind_upper_l','hind_elbow_l',.5),span('hind_elbow_l','hind_palm_l',.34),span('hind_upper_r','hind_elbow_r',.5),span('hind_elbow_r','hind_palm_r',.34)]),
 ('body','胴',(.42,.47,.40),.24,None,'hide',[span('chest','body',.95),span('body','pelvis',.95),span('pelvis','tail_07',.6)])]
HI3D_COLLISION=[{'z':3.6,'r':.7},{'z':1.8,'r':1.6},{'z':-0.3,'r':1.6},{'z':-2.4,'r':.6},{'z':-4.2,'r':.4},{'z':-6.1,'r':.35}]
if BODY=='hi3d':PARTS=HI3D_PARTS
parts=[];anchors=[]
for pid,name,hz,el,bd,mat,shapes in PARTS:
 part=dict(id=pid,name=name,hitzone=dict(zip(['cut','blunt','shot'],hz)),elementZone=el,breakDurability=bd,material=mat,flinch={'threshold':220 if pid.startswith('claw') else 190,'growth':70,'ticks':196 if pid.startswith('claw') else 56,**({'topple':True} if pid.startswith('claw') else {})},shapes=[{'a':vec(pos(aa)),'b':vec(pos(bb)),'r':r} for aa,bb,r in shapes])
 if pid=='head':part['head']=True
 if bd:part['brokenHitzone']=dict(zip(['cut','blunt','shot'],[round(min(.95,x+.13),2) for x in hz]))
 parts.append(part);anchors.extend((pid,i,v) for i,v in enumerate(shapes))
def follow(f,D):
 ts=[min(i*6,D-1) for i in range(math.ceil((D-1)/6)+1)];return {'shapes':[{'part':pid,'i':i,'d':[np.rint(np.r_[pos(aa,f,t)-pos(aa),pos(bb,f,t)-pos(bb)]*100).astype(int).tolist() for t in ts]} for pid,i,(aa,bb,r) in anchors]}
# The long chain is represented by multiple short anatomical hurt capsules. Attack tracks use a fixed length along an explicitly selected segment.
# Attack definition is deliberately not a global whole-body damage aura.
TURN={'turn_l':(90,6,78),'turn_r':(-90,6,78),'pivot_l':(180,6,108),'pivot_r':(-180,6,108)}
AI={'bite':(0,6.5,45,3.4,160),'double_bite':(2.5,7.5,40,2,260),'head_slam':(2,7.0,40,2.6,240),'claw_l':(0,5,115,2.5,210),'claw_r':(0,5,115,2.5,210),'tail_l':(0,7.5,180,2.5,290),'tail_r':(0,7.5,180,2.5,290),'fin_ram':(2,7,40,2,260),'charge':(8,17,25,2,460),'water_jet':(5,14,32,2.4,380),'water_sweep_l':(3,13,65,1.8,440),'water_sweep_r':(3,13,65,1.8,440),'water_burst':(2,9,75,1.3,530),'leap':(5,11,30,1.5,420),'back_splash':(0,7.5,180,1.6,320),'threat':(7,14,60,.5,700),'retreat':(0,3.8,75,.6,470)}
DEEP=set()
# Kari（Claude。v0.100.0）: Hi3D の体は、鼻先が 0.8m 後ろ（4.29m。v0.98.0 までは 5.09m）。頭の技の届く遠さと、近寄って止まる遠さを、同じだけ縮める
STOP_DIST=5.8
if BODY=='hi3d':
 for _k in ('bite','double_bite','head_slam'):_v=AI[_k];AI[_k]=(_v[0],round(_v[1]-.8,2))+_v[2:]
 STOP_DIST=5.0
def bake(out):
 acts=[];tracks=[];curves=[];follows={};op_report=[];frames={};choices=[]
 names=list(ATT)+list(TURN)+['roar','threat','retreat','dive_refill']
 for n in names:
  D=DURS[n];f=world_frames(n);frames[n]=f;wins=ATT[n][1] if n in ATT else [];ph=[{'id':'startup','from':0,'to':wins[0][0]},{'id':'active','from':wins[0][0],'to':wins[-1][1]},{'id':'recovery','from':wins[-1][1],'to':D}] if wins else [{'id':'startup','from':0,'to':D}]
  ac=dict(schemaVersion=1,actionId=BASE+n,clip='av_'+n,tickRate=60,durationTicks=D,phases=ph,rootMotion={'mode':'none'},hitWindows=[],cancelWindows=[],events=[],onFinish='keep')
  if n in TURN:
   deg,s,e=TURN[n];ac['spin']={'from':s,'to':e,'degrees':deg}
  if n=='dive_refill':
   ac['phases']=[{'id':'startup','from':0,'to':30},{'id':'active','from':30,'to':318},{'id':'recovery','from':318,'to':420}]
   # Kari（Claude）: 水の中に居る区間は、技データの burrow（デルヴァスの砂と同じ仕組み = 当たらない・押し合わない。src/game/monster.ts の monsterSubmerged）
   ac['opening']={'partId':'head','from':324,'to':396};ac['burrow']={'from':30,'to':318}
   ac['events']=[{'tick':24,'type':'vfx','id':'water_jet'},{'tick':246,'type':'vfx','id':'water_jet'},{'tick':312,'type':'vfx','id':'water_jet'}]
   # Kari（Claude。v0.92.0）: 水へ入る時と、岸へ上がる時の水音
   ac['events']+=[{'tick':30,'type':'sound','id':'water_plunge'},{'tick':316,'type':'sound','id':'water_plunge'}];ac['events'].sort(key=lambda e:e['tick'])
  if n=='roar':ac['events']=[{'tick':25,'type':'sound','id':'alvoda_roar'}]   # Kari（Claude。v0.92.0）: 専用の声（それまでは galdros_roar）
  if n=='retreat':
   ac['rootMotion']={'mode':'controller','curveId':'av_move_retreat','dirDeg':180};curves.append({'id':'av_move_retreat','keys':[[0,0],[12,0],[70,3.6],[D,3.6]]})
  if wins:
   _,_,mv,dmg,(na,nb),rad=ATT[n];aa,bb=a(na),a(nb);length=np.linalg.norm(pos(bb)-pos(aa));tid='av_track_'+n;keys=[];err=0.
   for t in range(D+1):
    p=pos(aa,f,t);delta=pos(bb,f,t)-p;d=np.linalg.norm(delta);err=max(err,abs(d-length));direction=delta/max(d,1e-8);keys.append({'t':t,'grip':vec(pos(bb,f,t) if n in ('water_jet','water_sweep_l','water_sweep_r') else p),'dir':vec(direction)})
   tracks.append({'id':tid,'radius':rad,'from':0,'to':9.2 if n in ('water_jet','water_sweep_l','water_sweep_r') else round(float(length),5),'keys':keys})
   for i,(s,e) in enumerate(wins):ac['hitWindows'].append({'id':'strike'+str(i+1),'from':s,'to':e,'shapeTrack':tid,'damageType':'cut' if n.startswith('claw') or 'bite' in n else 'blunt','damageCoefficient':1,'maxHitsPerTarget':1,'hitstopTicks':0,'baseDamage':dmg,'guardable':True,'guardCost':dmg+8,'reaction':'knockdown' if dmg>=24 else 'flinch'})
   if mv:
    m,s,e=mv;cid='av_move_'+n;ac['rootMotion']={'mode':'controller','curveId':cid};curves.append({'id':cid,'keys':[[0,0],[s,0],[e,m],[D,m]]})
   if not n.startswith(('tail_','back_splash','water_sweep_')):ac['turning']={'untilTick':wins[0][0]-8,'maxDegreesPerSecond':58}
   # Kari（Claude。v0.92.0）: 専用の音。予告は alvoda_warn、水の技は water_jet（爆水と後ろへの飛沫は water_plunge）
   ac['events']=[{'tick':max(0,wins[0][0]-16),'type':'sound','id':'alvoda_warn'}]+[{'tick':s,'type':'sound','id':'ground_slam' if n in ('head_slam','rear_crash','emerge','sand_rush') else ('water_jet' if n in ('water_jet','water_sweep_l','water_sweep_r') else 'water_plunge' if n in ('water_burst','back_splash') else 'galdros_swing')} for s,e in wins]
   if n.startswith('water_'):ac['events'].append({'tick':wins[0][0],'type':'vfx','id':'water_jet'})
   if n=='water_burst':
    ac['hazards']=[{'tick':78,'count':3,'spread':2.8,'radius':1.35,'warnTicks':36,'activeTicks':8,'baseDamage':17,'reaction':'flinch','look':'mist','pattern':'around','origin':vec(pos(a('nose'),f,78)),'peak':.5}]
   if n=='charge':ac['brake']={'from':48,'to':106}
   ac['events'].sort(key=lambda e:e['tick'])
   st=math.ceil((max(wins[-1][1],122 if n=='water_burst' else 0)+18)/6)*6;en=math.floor((D-12)/6)*6
   pts=np.array([[pos(a('head'),f,t),pos(a('nose'),f,t)] for t in range(st,en+1)]);step=float(np.linalg.norm(np.diff(pts,axis=0),axis=-1).max());low=float(np.max(np.min(pts[:,:,1],axis=1))-.58);assert en-st>=30 and step<.02 and low<=1.3,(n,st,en,step,low)
   ac['opening']={'partId':'head','from':st,'to':en};op_report.append({'clip':'av_'+n,'from':st,'to':en,'ticks':en-st,'maxEndpointMotionMPerTick':round(step,6),'lowestSurfaceM':round(low,4),'attackSegmentMaxLengthDeviationM':round(err,5)})
  acts.append(ac);follows[ac['actionId']]=follow(f,D)
  if n in AI and n not in DEEP:
   lo,hi,ang,wt,cd=AI[n];v=dict(actionId=BASE+n,minDist=lo,maxDist=hi,maxAngleDeg=ang,weight=wt,cooldownTicks=cd)
   if n.endswith(('_l','_r')):v.update(side='left' if n.endswith('_l') else 'right',minAngleDeg=55 if n.startswith(('tail_','body_')) else 10)
   if n=='charge':v['clearAhead']=9.8
   if n=='back_splash':v['minAngleDeg']=100
   choices.append(v)
 mon=dict(schemaVersion=1,id='monster.alvoda',name='瀑鰭獣 アルヴォーダ',rigFamily='quad_aquatic',assetId='model.monster.alvoda',hp=2450,bodyRadius=1.4,turnDegPerSec=58,moveSpeed=2.9,captureAllowed=True,element='water',weak=['thunder','ice'],resist=['water'],lootId='loot.alvoda',lootByRank={'rank.2':'loot.alvoda.r2','rank.3':'loot.alvoda.r3'},capture={'hpRatio':.24,'tranqNeeded':2,'tranqDecayTicks':900},respawnTicks=None,breakStaggerTicks=84,collision=HI3D_COLLISION if BODY=='hi3d' else [{'z':3.5,'r':.85},{'z':1.2,'r':1.5},{'z':-1.1,'r':1.4},{'z':-3.0,'r':.7},{'z':-4.7,'r':.35}],approach={'stopDist':STOP_DIST,'faceDeg':50},turnSteps={'faceDeg':50,'backDeg':130,'left':BASE+'turn_l','right':BASE+'turn_r','backLeft':BASE+'pivot_l','backRight':BASE+'pivot_r'},discover={'range':22,'fovDeg':130,'closeRange':7,'actionId':BASE+'roar'},rage={'threshold':590,'durationTicks':1800,'actionId':BASE+'roar','speedScale':1.14,'damageScale':1.15,'cooldownScale':.83},parts=parts,ai={'aggroRange':200,'cooldownTicks':[36,68],'choices':choices})
 states={k:{'ticks':DURS[cl],**follow(world_frames(cl),DURS[cl])} for k,cl in [('topple','topple'),('flinch','flinch_body'),('stun','stun')]}
 write(out,'monsters/alvoda.json',mon);write(out,'actions/alvoda.json',{'schemaVersion':1,'actions':acts});write(out,'tracks/alvoda.json',{'schemaVersion':1,'tracks':tracks});write(out,'curves_alvoda.json',{'schemaVersion':1,'curves':curves});write(out,'follow/alvoda.json',{'schemaVersion':1,'monsterId':mon['id'],'step':6,'actions':follows,'states':states,'poses':{'sleep':follow(world_frames('sleep'),1)}});write(NOTES,'opening_report.json',op_report)
 # Rank-specific loot / supplies. Six materials per rank; no copied values from another creature.
 keys=['scale','fang','claw','sail','tail_fin','sac'];labels=[[f'瀑鰭獣の{x}' for x in z] for z in [['鱗','牙','水爪','背鰭','尾鰭','貯水嚢'],['上鱗','鋭牙','鋭水爪','上背鰭','上尾鰭','大貯水嚢'],['厚鱗','重牙','剛水爪','剛背鰭','剛尾鰭','高圧水嚢']]];mats=[];loot=[];quests=[]
 for rank in range(1,4):
  def id(k):return 'mat.alvoda.'+k+'.r'+str(rank)
  mats.extend({'id':id(k),'name':v,'rarity':rank+1+(k=='sac')} for k,v in zip(keys,labels[rank-1]))
  def pool(items,weights,count):return {'count':count,'table':[{'itemId':id(k),'weight':w} for k,w in zip(items,weights)]}
  loot.append({'id':'loot.alvoda'+('' if rank==1 else '.r'+str(rank)),'carve':pool(keys,[33,13,16,13,19,6],3),'capture':pool(keys,[26,12,15,16,19,12],4),'breaks':{'head':pool(['fang','scale'],[65,35],1),'claw_l':pool(['claw','scale'],[72,28],1),'claw_r':pool(['claw','scale'],[72,28],1),'fin':pool(['sail','scale'],[75,25],1),'tail':pool(['tail_fin','scale'],[75,25],1),'sac':pool(['sac','scale'],[75,25],1)}})
  quests.append(dict(id=f'quest.alvoda.r{rank}',name=['銅苔に響く水音','滝を割く瀑鰭獣','水鏡を砕く蒼鰭'][rank-1],kind='hunt',summary='銅苔段丘の瀑鰭獣を狩猟せよ。潜水中は攻撃できない。浮上後に貯水嚢と鰭を狙え。',mapId='map.copperterrace.survey',fieldId='field.copperterrace',targetMonsterId='monster.alvoda',rankId=f'rank.{rank}',requires=['quest.delvas.r1'] if rank==1 else [f'quest.basin.r{rank-1}.001' if rank==3 else 'quest.basin.003',f'quest.alvoda.r{rank-1}'],monsterSpawn={'x':900,'z':18,'yaw':math.pi},timeLimitTicks=[90000,126000,162000][rank-1],fieldTimeLimitTicks=[90000,126000,162000][rank-1],maxFaints=3,returnTicks=3600,supplies=[{'itemId':i,'count':c} for i,c in [('item.heal_tonic',5),('item.bind_trap',1),('item.calm_orb',3),('item.whetstone',3)]],rewards={'money':[1450,2900,4400][rank-1],'items':[{'itemId':id('scale'),'count':1}]},monsterAttackScale=[1,1.18,1.36][rank-1]))
 write(out,'items_alvoda.json',{'schemaVersion':1,'items':[],'materials':mats});write(out,'loot_alvoda.json',{'schemaVersion':1,'tables':loot});write(out,'quests_alvoda.json',{'schemaVersion':1,'quests':quests})
 species={'id':'monster.alvoda','title':'瀑鰭獣','name':'アルヴォーダ','class':'large','variant':'base','rank':'rank.1','frame':'frame.quad_heavy','size':11.2,'habitat':'銅苔段丘','elements':['water'],'statuses':[],'weak':['thunder','ice'],'resist':['water'],'look':'青緑と銀の鱗、銅色の大型背鰭、幅広い尾鰭、四足','organ':'左右の貯水嚢と圧縮する筋肉、鰓、伸縮する背鰭と尾鰭。','moves':['噛みつき','爪薙ぎ','尾薙ぎ','高圧水流','水流薙ぎ','潜水・給水','上陸後の反撃'], 'parts':['頭','貯水嚢','左前脚','右前脚','背鰭','尾鰭'],'materials':labels[0],'gear':'水属性武器。水耐性と属性攻撃・スタミナ補助の防具。','armorLook':'青銀鱗と銅色の鰭膜。背・肩に流線形、腰に尾鰭意匠。','ecology':{'diet':'水路の魚類や甲殻類を待ち伏せして捕食する。','behavior':'陸上と深い水辺を行き来し、貯水嚢を圧縮して水を吐く。','territory':'銅苔段丘の銅筋の床、冷泉の縁。','rhythm':'薄明に採餌し、日中は深水域で熱を逃がす。','nest':'滝の陰の乾いた苔棚。','relations':'水源を守り、狩人は縄張りへの侵入者として追い払う。','juvenile':'背鰭が小さく浅瀬を群れで泳ぐ。','signs':'水かきの足跡、銅色の鰭膜片、深水域からの波紋。'}}
 write(NOTES,'bestiary_alvoda.json',{'species':[species]});print('baked:',len(acts),'actions',len(tracks),'tracks',len(op_report),'verified stationary openings',len(mats),'materials',len(quests),'quests')
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=OUT);a0=ap.parse_args();bake(a0.out)
