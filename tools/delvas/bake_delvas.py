"""Generate Kari-compatible data from the exact exported 60Hz GLB transforms.
Baked files are candidate inputs. Never edit generated files by hand."""
import json, math, argparse
from pathlib import Path
import numpy as np
from build_delvas import B,J,rest,ATT,OTHER,DURS,REST,world_frames,P
# Kari（Claude。v0.88.0）: ゲームのデータは public/data へ、図鑑の案と後隙の測った値は tools/delvas/data へ（ゲームが読まない物を public に置かない）
ROOT=P.parent.parent; OUT=ROOT/'public/data'; NOTES=P/'data'; BASE='monster.delvas.'
def write(out,rel,obj):
 p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
def a(n,x=0,y=0,z=0):return (n,np.array([x,y,z],float))
def pos(a,f=None,t=0):i=J[a[0]];return rest[i]+a[1] if f is None else f[0][t,i]+f[1][t,i]@a[1]
def vec(x):return np.round(x,5).tolist()
def span(a0,b,r):return (a(a0),a(b),r)
PARTS=[
 ('head','頭部',(.65,.73,.58),.27,280,'shell',[span('head','nose',.44)]),
 ('claw_l','左前脚',(.48,.53,.42),.25,220,'hide',[span('upper_l','elbow_l',.40),span('elbow_l','palm_l',.32),span('palm_l','claw_2_l',.24)]),
 ('claw_r','右前脚',(.48,.53,.42),.25,220,'hide',[span('upper_r','elbow_r',.40),span('elbow_r','palm_r',.32),span('palm_r','claw_2_r',.24)]),
 ('back','背殻',(.27,.46,.25),.15,360,'shell',[(a('chest',y=.52),a('body',y=.57),.40),(a('tail_01',y=.58),a('tail_05',y=.51),.38)]),
 ('body','胴',(.46,.46,.42),.28,None,'hide',[span('chest','body',.85),span('body','tail_05',.89),span('tail_05','tail_10',.74),span('tail_10','tail_15',.60)]),
 ('tail','尾',(.51,.41,.46),.25,None,'hide',[span('tail_15','tail_18',.45),span('tail_18','tail_21',.29),span('tail_21','tail_25',.19)])]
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
AI={
 'bite':(0,6.5,45,3.4,170),'double_bite':(2.5,7.5,40,2,280),'head_slam':(2,7.2,40,2.6,240),'shovel':(3,8,40,2,290),
 'claw_l':(0,5,115,2.5,210),'claw_r':(0,5,115,2.5,210),'tail_l':(0,8.5,180,2.5,290),'tail_r':(0,8.5,180,2.5,290),'body_l':(0,6.5,165,2.1,300),'body_r':(0,6.5,165,2.1,300),
 'charge':(8,19,25,2.1,470),'sand_rush':(10,14.5,30,1.4,750),'emerge':(4,7.5,40,1.3,620),'rear_crash':(2,7.5,40,1.5,480),'sand_throw':(4,10,40,1.5,390),'coil_snap':(1.5,7,70,1.6,410),'threat':(7,14,60,.5,700),'retreat':(0,3.8,75,.6,470)}
# Kari（Claude。v0.88.0）: 押し合いの円は、尾の先（z −6.3・半径 0.33）を外した（尾を振る技で、尾の無い所に見えない壁が残るため。円は体の軸の上で動かない）。
# Kari（Claude。v0.88.0）: 砂に潜る 2 つの技を、AI の表へ入れた（ChatGPT の届け物では、仕組みができるまで外してあった）。
# 潜っている tick の区間と、出る前の予告の始まりは、ChatGPT の integration/burrow_contract.json の値（docs/source/delvas-20261129/）。
# 仕組みは src/game/monster.ts（monsterSubmerged・burrowOk）: 潜っている間は当たらない・押し合わない。砂地（BURROW_GROUNDS）でだけ選ぶ。掘爪を壊すと出ない
# exposed = 半分だけ潜る（突き上げは、体が 1.6m しか沈まず、背が出たまま。当たりと押し合いを残す）
BURROW={'sand_rush':dict(submerged=(50,91),warn=85,clear=8),'emerge':dict(submerged=(34,58),warn=58,clear=2.5,exposed=True)}
# 潜ってよい所: 硝砂海岸の砂のエリア（洞の床 a6・岩棚 a7 では潜らない = 地上の技だけ）と、1 つの狩場の地図
# Kari（Claude。v0.88.0）: 技の威力は、ChatGPT の値（tools/delvas/build_delvas.py の ATT。20〜33）の 0.9 倍（18〜30）。
# ChatGPT は試遊していない。狩りの通しの検査（tests/huntBot.ts の狩人）で、正面に立ち続ける近接が 3 度力尽きたため、ボルガム（17〜29）のすぐ上へ下げた
DAMAGE_SCALE=.9
# Kari（Claude。v0.107.0。D-216）: 砂に潜る 2 つの技の後に、砂へ体を沈めて休む（build_delvas.py の REST）。その間は、背殻だけが砂から出ていて、攻撃を受ける形は背殻だけ。
# 区間（buried）は、頭が砂に入ってから（沈み始めと休む始めの間の半ば）、頭が砂から出るまで（休む終わりと出終わりの半ば）。
# 押し合いの円は、砂から出ている背の 2 つ（胸の上・胴の上）。後隙の反撃（opening）は、休む間の背殻（頭の区間の代わり）
BURIED_PARTS=['back']
BURIED_COLLISION=[{'z':1.6,'r':1.0},{'z':-.5,'r':.9}]
BURROW_GROUNDS=['field.coast/a2','field.coast/a3','field.coast/a4','field.coast/a8','field.coast/a9','map.coast.survey']
def bake(out):
 acts=[];tracks=[];curves=[];follows={};op_report=[];frames={};choices=[]
 names=list(ATT)+list(TURN)+['roar','threat','retreat']
 for n in names:
  D=DURS[n];f=world_frames(n);frames[n]=f;wins=ATT[n][1] if n in ATT else [];ph=[{'id':'startup','from':0,'to':wins[0][0]},{'id':'active','from':wins[0][0],'to':wins[-1][1]},{'id':'recovery','from':wins[-1][1],'to':D}] if wins else [{'id':'startup','from':0,'to':D}]
  ac=dict(schemaVersion=1,actionId=BASE+n,clip='dv_'+n,tickRate=60,durationTicks=D,phases=ph,rootMotion={'mode':'none'},hitWindows=[],cancelWindows=[],events=[],onFinish='keep')
  if n in TURN:
   deg,s,e=TURN[n];ac['spin']={'from':s,'to':e,'degrees':deg}
  if n=='roar':ac['events']=[{'tick':25,'type':'sound','id':'delvas_roar'}]   # Kari（Claude。v0.92.0）: 専用の声（それまでは galdros_roar）
  if n=='retreat':
   ac['rootMotion']={'mode':'controller','curveId':'dv_move_retreat','dirDeg':180};curves.append({'id':'dv_move_retreat','keys':[[0,0],[12,0],[70,3.6],[D,3.6]]})
  if wins:
   _,_,mv,dmg,(na,nb),rad=ATT[n];aa,bb=a(na),a(nb);length=np.linalg.norm(pos(bb)-pos(aa));tid='dv_track_'+n;keys=[];err=0.
   for t in range(D+1):
    p=pos(aa,f,t);delta=pos(bb,f,t)-p;d=np.linalg.norm(delta);err=max(err,abs(d-length));keys.append({'t':t,'grip':vec(p),'dir':vec(delta/max(d,1e-8))})
   tracks.append({'id':tid,'radius':rad,'from':0,'to':round(float(length),5),'keys':keys})
   for i,(s,e) in enumerate(wins):ac['hitWindows'].append({'id':'strike'+str(i+1),'from':s,'to':e,'shapeTrack':tid,'damageType':'cut' if n.startswith('claw') or 'bite' in n else 'blunt','damageCoefficient':1,'maxHitsPerTarget':1,'hitstopTicks':0,'baseDamage':round(dmg*DAMAGE_SCALE),'guardable':True,'guardCost':round(dmg*DAMAGE_SCALE)+8,'reaction':'knockdown' if dmg>=24 else 'flinch'})
   if mv:
    m,s,e=mv;cid='dv_move_'+n;ac['rootMotion']={'mode':'controller','curveId':cid};curves.append({'id':cid,'keys':[[0,0],[s,0],[e,m],[D,m]]})
   if not n.startswith(('tail_','body_')):ac['turning']={'untilTick':BURROW[n]['warn'] if n in BURROW else wins[0][0]-8,'maxDegreesPerSecond':58}
   # 潜る技: 潜っている区間。向きを合わせるのは、出る前の予告の始まりまで（その後は追わない）
   if n in BURROW:ac['burrow']={'from':BURROW[n]['submerged'][0],'to':BURROW[n]['submerged'][1],**({'exposed':True} if BURROW[n].get('exposed') else {})}
   # Kari（Claude。v0.92.0）: 専用の音。潜る時と出る時に sand_burst、砂の下を進む間に sand_slide（1 秒ごと）、予告は delvas_warn
   ac['events']=([{'tick':BURROW[n]['submerged'][0],'type':'sound','id':'sand_burst'},{'tick':BURROW[n]['submerged'][1],'type':'sound','id':'sand_burst'}]+[{'tick':t,'type':'sound','id':'sand_slide'} for t in range(BURROW[n]['submerged'][0]+4,BURROW[n]['submerged'][1]-20,54)] if n in BURROW else [])+[{'tick':max(0,wins[0][0]-16),'type':'sound','id':'delvas_warn'}]+[{'tick':s,'type':'sound','id':'ground_slam' if n in ('head_slam','rear_crash','emerge','sand_rush') else 'galdros_swing'} for s,e in wins]
   if n in REST:
    # 砂に沈めて休む: 背殻（2 つの形）が、休む始めから終わりまで、ほとんど動かずに低い所にある
    s0,s1,r1,u=REST[n];ac['buried']={'from':round((s0+s1)/2),'to':round((r1+u)/2),'parts':BURIED_PARTS,'collision':BURIED_COLLISION}
    ac['events']+=[{'tick':s0,'type':'sound','id':'sand_burst'},{'tick':r1,'type':'sound','id':'sand_burst'}];ac['events'].sort(key=lambda e:e['tick'])
    st=math.ceil((s1+6)/6)*6;en=math.floor((r1-6)/6)*6
    back=[sh for sh in next(p for p in PARTS if p[0]=='back')[6]]
    pts=np.array([[pos(sh[0],f,t),pos(sh[1],f,t)] for t in range(st,en+1) for sh in back]).reshape(en-st+1,len(back)*2,3);step=float(np.linalg.norm(np.diff(pts,axis=0),axis=-1).max());low=float(np.max(np.min(pts[:,:,1],axis=1))-.40)
    assert en-st>=150 and step<.02 and low<=1.6,(n,st,en,step,low)
   else:
    st=math.ceil((wins[-1][1]+18)/6)*6;en=math.floor((D-12)/6)*6
    pts=np.array([[pos(a('head'),f,t),pos(a('nose'),f,t)] for t in range(st,en+1)]);step=float(np.linalg.norm(np.diff(pts,axis=0),axis=-1).max());low=float(np.max(np.min(pts[:,:,1],axis=1))-.44);assert en-st>=30 and step<.02 and low<=1.6,(n,st,en,step,low)
   # Kari（Claude。v0.88.0）: 尾と体の横薙ぎの後は、薙いだ側の前脚（掘爪）が狙える部位。頭は、避けた狩人から遠い（右へ薙ぐ 2 つは、区間の内に届かない。
   # tests/creature-openings.test.ts）。区間の間は、体の全部が止まっている（前脚も動かない）
   ac['opening']={'partId':'back' if n in REST else 'claw_'+n[-1] if n.startswith(('tail_','body_')) else 'head','from':st,'to':en};op_report.append({'clip':'dv_'+n,'from':st,'to':en,'ticks':en-st,'maxEndpointMotionMPerTick':round(step,6),'lowestSurfaceM':round(low,4),'attackSegmentMaxLengthDeviationM':round(err,5)})
  acts.append(ac);follows[ac['actionId']]=follow(f,D)
  if n in AI:
   lo,hi,ang,wt,cd=AI[n];v=dict(actionId=BASE+n,minDist=lo,maxDist=hi,maxAngleDeg=ang,weight=wt,cooldownTicks=cd)
   if n.endswith(('_l','_r')):v.update(side='left' if n.endswith('_l') else 'right',minAngleDeg=55 if n.startswith(('tail_','body_')) else 10)
   if n=='charge':v['clearAhead']=10.5
   if n in BURROW:v['clearAhead']=BURROW[n]['clear']
   choices.append(v)
 mon=dict(schemaVersion=1,id='monster.delvas',name='砂潜蛇 デルヴァス',rigFamily='long_delvas',assetId='model.monster.delvas',hp=2350,bodyRadius=1.1,turnDegPerSec=52,moveSpeed=2.7,captureAllowed=True,weak=['water','ice'],resist=[],burrowGrounds=BURROW_GROUNDS,lootId='loot.delvas',lootByRank={'rank.2':'loot.delvas.r2','rank.3':'loot.delvas.r3'},capture={'hpRatio':.24,'tranqNeeded':2,'tranqDecayTicks':900},respawnTicks=None,breakStaggerTicks=84,collision=[{'z':3.9,'r':.85},{'z':1.6,'r':1.2},{'z':-.5,'r':1.05},{'z':-2.5,'r':.85},{'z':-4.4,'r':.60}],approach={'stopDist':5.8,'faceDeg':50},turnSteps={'faceDeg':50,'backDeg':130,'left':BASE+'turn_l','right':BASE+'turn_r','backLeft':BASE+'pivot_l','backRight':BASE+'pivot_r'},discover={'range':22,'fovDeg':130,'closeRange':7,'actionId':BASE+'roar'},rage={'threshold':590,'durationTicks':1800,'actionId':BASE+'roar','speedScale':1.14,'damageScale':1.15,'cooldownScale':.83},parts=parts,ai={'aggroRange':200,'cooldownTicks':[36,68],'choices':choices})
 states={k:{'ticks':DURS[cl],**follow(world_frames(cl),DURS[cl])} for k,cl in [('topple','topple'),('flinch','flinch_body'),('stun','stun')]}
 write(out,'monsters/delvas.json',mon);write(out,'actions/delvas.json',{'schemaVersion':1,'actions':acts});write(out,'tracks/delvas.json',{'schemaVersion':1,'tracks':tracks});write(out,'curves_delvas.json',{'schemaVersion':1,'curves':curves});write(out,'follow/delvas.json',{'schemaVersion':1,'monsterId':mon['id'],'step':6,'actions':follows,'states':states,'poses':{'sleep':follow(world_frames('sleep'),1)}});write(NOTES,'opening_report.json',op_report)
 # Rank-specific loot / supplies. Six materials per rank; no copied values from another creature.
 keys=['scale','fang','claw','crest','belly','sand_gland'];labels=[['砂潜蛇の鱗','砂潜蛇の牙','砂潜蛇の掘爪','砂潜蛇の頭甲','砂潜蛇の腹皮','砂潜蛇の砂嚢'],['砂潜蛇の上鱗','砂潜蛇の鋭牙','砂潜蛇の鋭掘爪','砂潜蛇の堅頭甲','砂潜蛇の上腹皮','砂潜蛇の上砂嚢'],['砂潜蛇の厚鱗','砂潜蛇の重牙','砂潜蛇の剛掘爪','砂潜蛇の重頭甲','砂潜蛇の厚腹皮','砂潜蛇の濃砂嚢']];mats=[];loot=[];quests=[]
 for rank in range(1,4):
  def id(k):return 'mat.delvas.'+k+'.r'+str(rank)
  mats.extend({'id':id(k),'name':v,'rarity':rank+1+(k=='sand_gland')} for k,v in zip(keys,labels[rank-1]))
  def pool(items,weights,count):return {'count':count,'table':[{'itemId':id(k),'weight':w} for k,w in zip(items,weights)]}
  loot.append({'id':'loot.delvas'+('' if rank==1 else '.r'+str(rank)),'carve':pool(keys,[33,13,16,13,19,6],3),'capture':pool(keys,[26,12,15,16,19,12],4),'breaks':{'head':pool(['crest','fang'],[65,35],1),'claw_l':pool(['claw','scale'],[72,28],1),'claw_r':pool(['claw','scale'],[72,28],1),'back':pool(['scale','crest'],[65,35],1)}})
  quests.append(dict(id=f'quest.delvas.r{rank}',name=['砂の下に走る影','硝砂を裂く砂潜蛇','海岸を飲む砂のうねり'][rank-1],kind='hunt',summary='硝砂海岸の砂潜蛇を狩猟せよ。頭の予備動作と長い尾を見極め、前脚の掘爪を狙え。',mapId='map.coast.survey',fieldId='field.coast',targetMonsterId='monster.delvas',rankId=f'rank.{rank}',requires=['quest.borgam.r1'] if rank==1 else [f'quest.basin.r{rank-1}.001' if rank==3 else 'quest.basin.003',f'quest.delvas.r{rank-1}'],monsterSpawn={'x':900,'z':16,'yaw':math.pi},timeLimitTicks=[90000,126000,162000][rank-1],fieldTimeLimitTicks=[90000,126000,162000][rank-1],maxFaints=3,returnTicks=3600,supplies=[{'itemId':i,'count':c} for i,c in [('item.heal_tonic',5),('item.bind_trap',1),('item.calm_orb',3),('item.whetstone',3)]],rewards={'money':[1250,2500,4000][rank-1],'items':[{'itemId':id('scale'),'count':1}]},monsterAttackScale=[1,1.18,1.36][rank-1]))
 write(out,'items_delvas.json',{'schemaVersion':1,'items':[],'materials':mats});write(out,'loot_delvas.json',{'schemaVersion':1,'tables':loot});write(out,'quests_delvas.json',{'schemaVersion':1,'quests':quests})
 species={'id':'monster.delvas','title':'砂潜蛇','name':'デルヴァス','class':'large','variant':'base','rank':'rank.1','frame':'frame.long','size':13.4,'habitat':'硝砂海岸','elements':['none'],'statuses':[],'weak':['water','ice'],'resist':[],'look':'砂褐色の長胴、平たい鋤状頭部、二本の掘削前脚','organ':'砂嚢と筋肉性の連続した長胴。前脚で砂を掻き、鋤状の頭で浅い砂を押し分ける。','moves':['噛みつき','掘爪薙ぎ','尾薙ぎ','胴薙ぎ','砂中潜行','砂中からの飛び出し'],'parts':['頭','左前脚','右前脚','背殻'],'materials':labels[0],'gear':'高物理・会心寄りの無属性武器。抜刀と回避の装備候補。','armorLook':'砂色の鱗板と腹皮、頭の楔型意匠。','ecology':{'diet':'浜の甲殻類と小型生物を掘り出して捕食する。','behavior':'警戒時は砂に潜り、頭と尾を使って敵を遠ざける。','territory':'白砂の浜、潮溝の広場、奥の砂床。','rhythm':'干潮付近に採餌し、昼は砂の浅い層で休む。','nest':'潮の届かない乾いた砂床に浅い寝床を掘る。','relations':'単独で餌場を守る。人は捕食対象ではない。','juvenile':'掘爪と頭甲が薄く、親の近くの柔らかな砂を掘る。','signs':'蛇行した溝、二本の掘爪の跡、脱落した砂色の鱗。'}}
 write(NOTES,'bestiary_delvas.json',{'species':[species]});print('baked:',len(acts),'actions',len(tracks),'tracks',len(op_report),'verified stationary openings',len(mats),'materials',len(quests),'quests')
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=OUT);a0=ap.parse_args();bake(a0.out)
