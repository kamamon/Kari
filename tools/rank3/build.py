"""Original Kari rank-3 V1 model and combat generator. Python 3 + numpy."""
import json, math, struct, sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.interpolate import PchipInterpolator

def build(id):
 f=id=='dormeya'; px='dm_' if f else 'gv_'; mid='monster.'+id
 B=[]; J={}; rng=np.random.default_rng(291129+(not f))
 def bone(n,p,v):
  J[n]=len(B); B.append((n,J[p] if p else -1,np.array(v,float)))
 for n,p,v in [('root',None,(0,0,0)),('body','root',(0,1.8 if f else 2.35,0)),('chest','body',(0,2.05 if f else 2.6,1.2)),('pelvis','body',(0,1.55 if f else 2.2,-1.35 if f else -1.7)),('head','chest',(0,2.3 if f else 2.5,2.0 if f else 2.8)),('jaw','head',(0,1.97 if f else 2.2,2.35 if f else 3.1))]:bone(n,p,v)
 if f:
  bone('sac','chest',(0,1.43,2.35));bone('tongue','jaw',(0,2.07,2.92));bone('tongue_tip','tongue',(0,2.07,3.55))
 else:
  bone('horn','head',(0,2.65,3.70))
  for i in range(5):bone('tail'+str(i),'tail'+str(i-1) if i else 'pelvis',(0,1.85-i*.22,-2.6-i*.6))
 for s,d in [('l',1),('r',-1)]:
  bone('eye_'+s,'head',(d*(1.03 if f else .76),3.03 if f else 2.87,2.4 if f else 3.3));bone('lid_'+s,'eye_'+s,B[J['eye_'+s]][2])
  for k in ['fore','hind']:
   fore=k=='fore'; p=([(.96,1.97,1.25),(1.65,1.35,1.18),(1.72,.4,2.23),(1.72,.2,2.48)] if fore else [(1.03,1.62,-1.15),(2.05,1.20,-.62),(2.08,.36,-2.24),(1.9,.2,-2.55)]) if f else ([(1.2,2.72,1.45),(1.45,1.54,1.62),(1.53,.47,1.47),(1.53,.23,1.79)] if fore else [(1.11,2.34,-1.55),(1.4,1.36,-1.82),(1.42,.43,-2.02),(1.42,.23,-1.76)])
   ns=[k+'_'+n+'_'+s for n in ['upper','elbow','wrist','foot']]
   for i,v in enumerate(p):bone(ns[i],ns[i-1] if i else ('chest' if fore else 'pelvis'),(d*v[0],v[1],v[2]))
   c=B[J[ns[-1]]][2]; count=(4 if fore else 5) if f else 3
   for i in range(count):bone(k+'_toe'+str(i)+'_'+s,ns[-1],(c[0]+(i-(count-1)/2)*(.23 if f else .3),.11,c[2]+(.55 if f else .42)-abs(i-(count-1)/2)*.08))
 F=7.8/6.90936 if f else 1.;rest=np.array([b[2] for b in B]); par=[b[1] for b in B]; local=np.array([p-rest[pa] if pa>=0 else p for _,pa,p in B]); M={}
 palette={'skin':((.24,.36,.12) if f else (.32,.255,.20),.51 if f else .85),'belly':((.59,.52,.31) if f else (.30,.245,.19),.73),'sac':((.76,.64,.43),.33),'mouth':((.105,.025,.025),.5),'tongue':((.5,.19,.19),.38),'eye':((.76,.43,.07),.19),'pupil':((.012,.016,.012),.15),'horn':((.53,.345,.16),.8),'back':((.23,.3,.11) if f else (.38,.285,.21),.85),'claw':((.32,.245,.18),.75),'web':((.30,.22,.17),.52),'glint':((.85,.8,.62),.1)}
 def unit(a):return a/np.maximum(1e-10,np.linalg.norm(a,axis=-1,keepdims=True))
 def noise(p):
  x,y,z=np.moveaxis(p,-1,0);return .57*np.sin(x*12+z*5)*np.sin(y*13-z*8)+.24*np.sin(x*43+y*21+z*37)+.12*np.cos(x*87-z*75+y*31)
 def weights(p,names):
  n=len(p);j=np.zeros((n,4),np.uint16);w=np.zeros((n,4));w[:,0]=1;j[:,0]=J[names[0]]
  if len(names)>1:
   best=np.full(n,np.inf)
   for na,nb in zip(names[:-1],names[1:]):
    a,b=rest[J[na]],rest[J[nb]];d=b-a;t=np.clip((p-a)@d/(d@d),0,1);dist=np.sum((p-a-t[:,None]*d)**2,1);hit=dist<best;best[hit]=dist[hit];q=t[hit]**2*(3-2*t[hit]);j[hit,:2]=[J[na],J[nb]];w[hit,:2]=np.stack((1-q,q),1)
  return j,w
 def surface(mat,p,n,ns):
  rows,cols=p.shape[:2];p=p.reshape(-1,3);n=unit(n.reshape(-1,3));i,k=np.meshgrid(np.arange(rows-1),np.arange(cols-1),indexing='ij');a=(i*cols+k).ravel();b=a+cols;faces=np.stack((np.stack((a,b,a+1),1),np.stack((a+1,b,b+1),1)),1).reshape(-1,3);q=p[faces];cr=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0]);faces=faces[np.linalg.norm(cr,axis=1)>1e-9];q=p[faces];flip=np.sum(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])*n[faces[:,0]],1)<0;faces[flip]=faces[flip][:,[0,2,1]]
  p[:,1]=np.maximum(.012,p[:,1]);j,w=weights(p,ns);x,y,z=p.T;t=.94+.3*noise(p)
  if mat=='skin':t*=.86+.24*np.sin(x*3.6+np.cos(z*3))*np.sin(z*4+y*3) if f else .90+.11*np.cos(y*39+np.sin(z*11))
  if mat=='sac':t*=.98-.08*np.maximum(0,np.sin(x*17+np.sin(y*9))*np.cos(z*14))**5
  col=np.clip(np.array(palette[mat][0])*t[:,None],.008,.99);M.setdefault(mat,[]).append((p,n,col,j,w,faces))
 def ell(mat,c,r,b,rows=40,cols=60,detail=.024):
  t,a=np.meshgrid(np.linspace(.0001,np.pi-.0001,rows),np.linspace(0,2*np.pi,cols),indexing='ij');q=np.stack([np.sin(t)*np.cos(a),np.cos(t),np.sin(t)*np.sin(a)],-1);r=np.array(r);n=unit(q/r);p=q*r+c;p+=n*noise(p)[...,None]*detail;surface(mat,p,n,[b])
 def tube(mat,pts,rad,ns,rows=50,cols=40,detail=.025):
  t=np.linspace(0,1,len(pts));u=np.linspace(0,1,rows);c=PchipInterpolator(t,pts,axis=0)(u);r=PchipInterpolator(t,rad,axis=0)(u);d=unit(np.gradient(c,axis=0));ref=np.tile([0.,1.,0.],(rows,1));ref[np.abs(d[:,1])>.94]=[1,0,0];x=unit(np.cross(ref,d));y=unit(np.cross(d,x));a=np.linspace(0,2*np.pi,cols);n=x[:,None,:]*np.cos(a)[None,:,None]+y[:,None,:]*np.sin(a)[None,:,None];p=c[:,None,:]+x[:,None,:]*np.cos(a)[None,:,None]*r[:,0,None,None]+y[:,None,:]*np.sin(a)[None,:,None]*r[:,1,None,None];p+=n*noise(p)[...,None]*detail;surface(mat,p,n,ns)
 ax=np.array([[-3.1,1.43,.025,.03],[-2.7,1.5,.85,.85],[-2.1,1.65,1.48,1.22],[-1.1,1.78,1.65,1.48],[0,1.94,1.53,1.32],[1.2,2.09,1.29,1.06],[2.,2.28,1.17,.72],[2.65,2.34,1.22,.54],[3.2,2.32,.99,.38],[3.68,2.29,.5,.16],[3.8,2.28,.025,.025]] if f else [[-3.55,1.79,.025,.025],[-3.,1.99,.94,.85],[-2.25,2.22,1.52,1.48],[-1.15,2.36,1.78,1.72],[0,2.45,1.78,1.73],[1.25,2.59,1.65,1.77],[2.1,2.62,1.2,1.25],[2.78,2.52,.96,.83],[3.45,2.44,.76,.62],[3.9,2.42,.5,.34],[4.15,2.41,.025,.025]])
 prof=PchipInterpolator(ax[:,0],ax[:,1:],axis=0);z,a=np.meshgrid(np.linspace(ax[0,0],ax[-1,0],180),np.linspace(0,2*np.pi,144),indexing='ij');cy,rx,ry=np.moveaxis(prof(z),-1,0);p=np.stack([rx*np.cos(a),cy+ry*np.sin(a),z],-1);n=unit(np.stack([np.cos(a)/rx,np.sin(a)/ry,np.zeros_like(a)],-1));p+=n*noise(p)[...,None]*(.06 if f else .074);surface('skin',p,n,['pelvis','body','chest','head'])
 ell('belly',np.array([0,1.14 if f else 1.39,-.25]),[1.18 if f else 1.3,.77 if f else .73,1.7],'body',46,65)
 if f:
  ell('sac',np.array([0,1.39,2.38]),[1.15,1.22,1.02],'sac',96,108,.02);ell('mouth',np.array([0,2.15,3.03]),[1.02,.15,.78],'head',28,56,.006);ell('skin',np.array([0,1.99,3.05]),[1.04,.22,.73],'jaw',38,62,.016);ell('tongue',np.array([0,2.08,3.13]),[.54,.095,.53],'tongue',27,44,.006);tube('tongue',[[0,2.07,3],[0,2.07,3.31],[0,2.07,3.56]],[[.29,.11],[.21,.10],[.09,.06]],['tongue','tongue_tip'],28,32,.004)
 else:
  ell('mouth',np.array([0,2.23,3.51]),[.65,.14,.45],'head',25,48,.005);ell('skin',np.array([0,2.13,3.40]),[.72,.28,.66],'jaw',32,56)
  tube('horn',[[0,2.55,3.42],[0,2.73,4.03],[0,3.15,4.65],[0,3.74,5.17],[0,4.45,5.52],[0,4.81,5.58]],[[.69,.61],[.63,.54],[.48,.42],[.30,.26],[.12,.11],[.009,.009]],['horn'],110,74,.038)
  tube('skin',[*[rest[J['tail'+str(i)]] for i in range(5)],[0,.72,-5.87]],[[.8,.72],[.65,.58],[.48,.4],[.34,.29],[.16,.14],[.012,.012]],['tail'+str(i) for i in range(5)],85,56,.035)
 for s,d in [('l',1),('r',-1)]:
  c=rest[J['eye_'+s]];ell('skin',c+[0,-.055,-.08],[.47,.43,.49] if f else [.32,.29,.33],'head',34,46);ell('eye',c+[d*.17,.02,.11],[.27,.27,.28] if f else [.16,.16,.17],'eye_'+s,35,48,.001);ell('pupil',c+[d*(.37 if f else .29),.045,.20],[.092,.135,.21] if f else [.066,.115,.078],'eye_'+s,22,34,.001);ell('glint',c+[d*(.44 if f else .34),.11,.21],[.027,.028,.027],'eye_'+s,10,16,0);ell('skin',c+[0,.23,-.015],[.42,.14,.42] if f else [.33,.17,.32],'lid_'+s,24,36,.017)
  ell('mouth',np.array([d*(.4 if f else .35),2.61 if f else 2.59,3.40 if f else 3.81]),[.09,.05,.13],'head',13,24,.004)
  for k in ['fore','hind']:
   fore=k=='fore';ns=[k+'_'+v+'_'+s for v in ['upper','elbow','wrist','foot']];p=rest[[J[n] for n in ns]];c=p[-1];r=([.48,.52,.34,.3] if fore else [.82,.86,.4,.34]) if f else ([.79,.68,.55,.57] if fore else [.75,.66,.5,.56]);rr=[r[0]*.7,*r,r[-1]*.7];tube('skin',[p[0]+[-d*.35,.03,0],*p,c+[0,-.02,.20]],[[x,x*(1.06 if f and not fore else .94)] for x in rr],ns,80,56,.045);ell('skin',c,[r[-1]*1.21,.22,r[-1]*1.15],ns[-1],24,37)
   count=(4 if fore else 5) if f else 3
   for i in range(count):
    bn=k+'_toe'+str(i)+'_'+s;q=rest[J[bn]];b=np.array([q[0],c[1],c[2]+.06]);tube('skin',[b,(b+q)/2,q],[[.13 if f else .20,.13],[.12 if f else .18,.12],[.10 if f else .15,.09]],[ns[-1],bn],22,22,.013);tube('claw',[q,q+[0,-.025,.25 if f else .13]],[[.11 if f else .18,.085],[.018,.018]],[bn],11,18,.006)
    if f and i<count-1:
     q2=rest[J[k+'_toe'+str(i+1)+'_'+s]];b2=np.array([q2[0],c[1],c[2]+.06]);u,v=np.meshgrid(np.linspace(0,1,10),np.linspace(0,1,12),indexing='ij');a=b+(q-b)*u[...,None];bb=b2+(q2-b2)*u[...,None];pts=a+(bb-a)*v[...,None];surface('web',pts,np.broadcast_to([0,1,0],pts.shape),[ns[-1]])
 for i in range(130 if f else 84):
  z=rng.uniform(-2.2 if f else -2.75,1.6 if f else 2.7);x=rng.uniform(-1.15 if f else -1.42,1.15 if f else 1.42);cy,rx,ry=prof(z);y=cy+ry*np.sqrt(max(.03,1-(x/rx)**2))-.04;b='pelvis' if z<-1 else 'chest' if z>.85 else 'body'
  if f:
   r=rng.uniform(.06,.21);ell('back',np.array([x,y,z]),[r*1.1,r*.48,r],b,12,18,.009)
  else:
   r=rng.uniform(.26,.62);h=rng.uniform(.16,.48);c=np.array([x,y,z]);tube('back',[c+[0,-.13,.09],c+[0,.035,-.06],c+[0,h,-.22]],[[r,r*.75],[r*.79,r*.59],[.018,.018]],[b],17,20,.034)
 # attack spec: name,duration,active start/end,damage,opening part,track bone,track vector,radius,root move,min/max range,angle,cooldown
 specs=([('bite',150,42,60,20,'head','head',(0,0,1.7),.7,.6,0,5.5,55,180),('tongue',180,54,72,22,'head','tongue_tip',(0,0,.85),.42,0,3,10,38,270),('fore_l',144,42,60,21,'fore_l','fore_foot_l',(0,0,.7),.61,0,0,5.2,110,200),('fore_r',144,42,60,21,'fore_r','fore_foot_r',(0,0,.7),.61,0,0,5.2,110,200),('leap',204,78,102,32,'head','body',(0,-.65,1.3),1.25,5.3,4,12,32,470),('belly_ram',186,60,84,28,'sac','sac',(0,0,.9),1.03,2.4,1,7,42,320),('sleep_mist',222,78,96,8,'sac','jaw',(0,-.65,5.5),.86,0,2.5,10,45,540),('back_hop',168,54,72,25,'hind','hind_foot_l',(0,0,-1.1),.65,-2,0,5,180,300)] if f else [('horn_upper',174,54,72,30,'fore_l','horn',(0,1.45,1.9),.66,1,0,7.3,48,230),('horn_sweep_l',180,54,84,26,'fore_l','horn',(0,.85,1.9),.65,0,0,6.5,95,250),('horn_sweep_r',180,54,84,26,'fore_l','horn',(0,.85,1.9),.65,0,0,6.5,95,250),('charge',222,66,132,36,'fore_l','chest',(0,-.65,2.15),1.10,10,7,18,26,510),('stomp_l',174,60,78,29,'fore_l','fore_foot_l',(0,0,.4),.92,0,0,5,100,310),('stomp_r',174,60,78,29,'fore_r','fore_foot_r',(0,0,.4),.92,0,0,5,100,310),('kick_l',162,48,66,25,'hind','hind_foot_l',(0,0,-1.1),.76,0,0,5.5,180,260),('kick_r',162,48,66,25,'hind','hind_foot_r',(0,0,-1.1),.76,0,0,5.5,180,260),('shoulder_ram',180,60,90,28,'head','chest',(0,0,1.6),1.1,3.8,2,9,42,350)])
 attacks={s[0]:s for s in specs};DURS=dict(idle=180,walk=78,run=54,limp=108,turn_l=84,turn_r=84,pivot_l=120,pivot_r=120,roar=126,flinch_body=60,topple=196,stun=144,sleep=180,trap=120,paralysis=90,death=180,capture=140,fatigue=144);DURS.update({s[0]:s[1] for s in specs})
 def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
 def pose(n,t):
  D=DURS[n];u=t/D;wave=math.sin(2*math.pi*u);T=local.copy();E=np.zeros_like(T);S=np.ones_like(T)
  def rot(b,x=0,y=0,z=0):E[J[b]]=[x,y,z]
  def shift(b,y):T[J[b],1]+=y
  if n in attacks:
   _,_,a,b,*_=attacks[n];stop=b+12;pre=smooth(t/a);power=-.5*pre if t<a else smooth((t-a)/((b-a)*.43))*(1-smooth((t-b)/12))
   if t<stop:
    if n=='bite':rot('head',-.35*power);rot('jaw',.50*abs(power));T[J['head'],2]+=.24*power
    if n=='tongue':rot('jaw',.4*abs(power));T[J['tongue'],2]+=2.2*max(0,power);S[J['tongue']]=[1,1,1+4.8*max(0,power)]
    if n.startswith(('fore_','stomp_')):
     s=n[-1];rot('fore_upper_'+s,-.68*power,0,(1 if s=='l' else -1)*.16*power);rot('fore_elbow_'+s,.42*abs(power));rot('chest',.12*power)
    if n=='leap':
     v=pre if t<a else max(0,1-smooth((t-a)/(b-a)));shift('body',-.34*v if t<a else 1.1*v);rot('body',.12*power)
     for s in ['l','r']:rot('hind_upper_'+s,.55*v);rot('fore_upper_'+s,-.42*v)
    if n=='belly_ram':S[J['sac']]=1+.24*abs(power);rot('body',.19*power)
    if n=='sleep_mist':v=pre if t<a else max(0,1-smooth((t-b)/12));S[J['sac']]=[1+.35*v,1+.35*v,1+.26*v];rot('jaw',.36*v);shift('chest',.12*v)
    if n=='back_hop' or n.startswith('kick_'):
     s='r' if n.endswith('_r') else 'l';rot('hind_upper_'+s,.58*power);rot('hind_elbow_'+s,-.68*power);shift('body',.14*abs(power))
    if n=='horn_upper':rot('head',-.64*power);rot('chest',-.13*power)
    if n.startswith('horn_sweep'):s=1 if n.endswith('_l') else -1;rot('head',.08,s*(-.40*pre if t<a else .92*power));rot('chest',0,s*.2*power)
    if n in ('charge','shoulder_ram'):
     v=pre if t<a else 1-smooth((t-b)/12);rot('head',.28*v);shift('body',-.16*v)
     for k in ['fore','hind']:
      for s in ['l','r']:
       w=math.sin(t*.27+(math.pi if s=='l' else 0)+(math.pi if k=='hind' else 0))*v;rot(k+'_upper_'+s,.31*w);rot(k+'_elbow_'+s,-.17*w)
  elif n in ('walk','run','limp','turn_l','turn_r','pivot_l','pivot_r'):
   amp=.46 if n=='run' else .16 if n=='limp' else .26;shift('body',.045*math.sin(4*math.pi*u))
   for k in ['fore','hind']:
    for s in ['l','r']:
     w=math.sin(2*math.pi*u+(math.pi if s=='l' else 0)+(math.pi if k=='hind' else 0));a=amp*(.45 if n=='limp' and s=='r' else 1);rot(k+'_upper_'+s,a*w);rot(k+'_elbow_'+s,-.25*a*max(0,w))
   rot('head',.04*wave)
  elif n in ('death','capture','sleep','topple'):
   v=1 if n=='sleep' else math.sin(math.pi*u)**2 if n=='topple' else smooth(u*2.3);shift('body',-(.32 if f else .50)*v);rot('body',0,0,.29*v if n in ('death','topple') else 0)
   for k in ['fore','hind']:
    for s in ['l','r']:rot(k+'_upper_'+s,0,0,(-1 if s=='l' else 1)*.28*v);rot(k+'_elbow_'+s,-.16*v)
   rot('head',.15*v)
  elif n=='roar':
   v=math.sin(math.pi*u)**2;rot('head',-.25*v);rot('jaw',.48*v)
   if f:S[J['sac']]=1+.22*v
  elif n=='flinch_body':rot('body',-.09*math.sin(math.pi*u));rot('head',.19*math.sin(math.pi*u))
  else:
   shift('body',.024*wave);rot('head',.023*wave)
   if f:S[J['sac']]=[1+.03*wave,1+.04*wave,1+.03*wave]
   if n in ('stun','trap','paralysis'):rot('body',0,0,.038*math.sin(8*math.pi*u));rot('head',.1*math.sin(4*math.pi*u))
  Q=Rotation.from_euler('XYZ',E).as_quat();R=Rotation.from_quat(Q).as_matrix();W=np.zeros((len(B),4,4));
  for i,pa in enumerate(par):
   h=np.eye(4);h[:3,:3]=R[i]*S[i];h[:3,3]=T[i];W[i]=W[pa]@h if pa>=0 else h
  return T,Q,S,W
 def at(w,a):n,v=a;h=w[J[n]];return h[:3,:3]@np.array(v)+h[:3,3]
 def vec(x):return np.round(x,5).tolist()
 def A(n,x=0,y=0,z=0):return (n,(x,y,z))
 def span(a,b,r):return (A(a),A(b),r)
 bind=pose('idle',0)[3];parts=[];anchors=[]
 def part(pid,name,hz,bd,mat,shapes,head=False,topple=False):
  p=dict(id=pid,name=name,hitzone=dict(zip(('cut','blunt','shot'),hz)),elementZone=.27,breakDurability=bd,material=mat,flinch=dict(threshold=235 if topple else 185,growth=75,ticks=196 if topple else 60,**({'topple':True} if topple else {})),shapes=[dict(a=vec(at(bind,a)),b=vec(at(bind,b)),r=r) for a,b,r in shapes]);anchors.extend((pid,i,a,b) for i,(a,b,r) in enumerate(shapes))
  if head:p['head']=True
  if bd:p['brokenHitzone']=dict(zip(('cut','blunt','shot'),[round(x+.12,2) for x in hz]))
  parts.append(p)
 part('head','頭部',(.61,.72,.60),300,'hide',[(A('head'),A('head',0,0,1.4 if f else 1.25),.78 if f else .70)],True)
 if f:part('sac','眠嚢',(.77,.69,.73),300,'hide',[(A('sac',0,-.25,.18),A('sac',0,.36,.36),.90)])
 else:
  part('horn','断角',(.33,.48,.40),380,'shell',[(A('horn'),A('horn',0,1,1.5),.55),(A('horn',0,1,1.5),A('horn',0,2.15,1.9),.33)]);part('back','背甲',(.38,.45,.37),340,'shell',[(A('body',0,1.35,-1.2),A('chest',0,1.25,.05),.66)])
 for s in ['l','r']:part('fore_'+s,'左前脚' if s=='l' else '右前脚',(.51,.57,.48),280,'hide',[span('fore_upper_'+s,'fore_elbow_'+s,.47 if f else .64),span('fore_elbow_'+s,'fore_foot_'+s,.36 if f else .50)],topple=True)
 part('hind','後脚',(.54,.58,.46),None,'hide',[v for s in ['l','r'] for v in [span('hind_upper_'+s,'hind_elbow_'+s,.68 if f else .62),span('hind_elbow_'+s,'hind_foot_'+s,.43)]],topple=True);part('body','胴',(.44,.47,.41),None,'hide',[span('pelvis','body',1.13 if f else 1.42),span('body','chest',1.08 if f else 1.36)])
 actions=[];tracks=[];curves=[];choices=[];follow=dict(schemaVersion=1,monsterId=mid,step=6,actions={},states={},poses={})
 def fol(n,D,one=False):
  ts=[0] if one else [min(D-1,t*6) for t in range(math.ceil((D-1)/6)+1)];ws=[pose(n,t)[3] for t in ts];out=[]
  for pid,i,a,b in anchors:
   d=np.rint(np.array([np.r_[at(w,a)-at(bind,a),at(w,b)-at(bind,b)] for w in ws])*100).astype(int)
   if np.abs(d).max()>=5:out.append(dict(part=pid,i=i,d=d.tolist()))
  return dict(shapes=out)
 for n,D,a,b,dmg,pid,bn,off,r,mv,mi,ma,ang,cool in specs:
  tid=px+'track_'+n;keys=[];length=np.linalg.norm(off)
  for t in range(D+1):
   w=pose(n,t)[3];g=at(w,A(bn,0,0,.7 if n=='sleep_mist' else 0));direction=unit(w[J[bn],:3,:3]@off);keys.append(dict(t=t,grip=vec(g),dir=vec(direction)))
  tracks.append(dict(id=tid,radius=r,**{'from':0,'to':round(float(length),5)},keys=keys));rm=dict(mode='none')
  if mv:
   cid=px+'move_'+n;curves.append(dict(id=cid,keys=[[0,0],[a-12,0],[b,abs(mv)],[D,abs(mv)]]));rm=dict(mode='controller',curveId=cid,**({'dirDeg':180} if mv<0 else {}))
  hit=dict(id='strike',**{'from':a,'to':b},shapeTrack=tid,damageType='blunt',damageCoefficient=1,maxHitsPerTarget=1,hitstopTicks=0,baseDamage=dmg,guardable=True,guardCost=dmg+8,reaction='knockdown' if dmg>=25 else 'flinch');ac=dict(schemaVersion=1,actionId=mid+'.'+n,clip=px+n,tickRate=60,durationTicks=D,phases=[dict(id='startup',**{'from':0,'to':a}),dict(id='active',**{'from':a,'to':b}),dict(id='recovery',**{'from':b,'to':D})],rootMotion=rm,hitWindows=[hit],cancelWindows=[],events=[dict(tick=a-18,type='sound',id='galdros_warn'),dict(tick=a,type='sound',id='ground_slam' if dmg>=25 else 'galdros_swing')],onFinish='keep',opening=dict(partId=pid,**{'from':b+12,'to':D-12}))
  if not n.endswith(('_l','_r')) and n!='back_hop':ac['turning']=dict(untilTick=a-12,maxDegreesPerSecond=72 if f else 44)
  if n=='charge':ac['brake']={'from':a,'to':b}
  if n=='sleep_mist':
   hit['status']=dict(kind='sleep',power=42);ac['hazards']=[dict(tick=a,count=4,spread=3.4,radius=1.5,warnTicks=48,activeTicks=30,baseDamage=5,reaction='flinch',look='mist',pattern='line',origin=[0,2,3.5],peak=.2,status=dict(kind='sleep',power=68))]
  actions.append(ac);follow['actions'][ac['actionId']]=fol(n,D);choice=dict(actionId=ac['actionId'],minDist=mi,maxDist=ma,maxAngleDeg=ang,weight=2.3,cooldownTicks=cool)
  if n.endswith(('_l','_r')):choice.update(side='left' if n.endswith('_l') else 'right',minAngleDeg=95 if n.startswith('kick') else 8)
  if n=='back_hop':choice['minAngleDeg']=100
  if n in ('charge','leap'):choice['clearAhead']=9.5 if n=='charge' else 4
  choices.append(choice)
 for n in ['turn_l','turn_r','pivot_l','pivot_r','roar']:
  D=DURS[n];ac=dict(schemaVersion=1,actionId=mid+'.'+n,clip=px+n,tickRate=60,durationTicks=D,phases=[dict(id='startup',**{'from':0,'to':D})],rootMotion=dict(mode='none'),hitWindows=[],cancelWindows=[],events=[dict(tick=25,type='sound',id='galdros_roar')] if n=='roar' else [],onFinish='keep')
  if n!='roar':ac['spin']={'from':6,'to':D-6,'degrees':(180 if n.startswith('pivot') else 90)*(1 if n.endswith('_l') else -1)}
  actions.append(ac);follow['actions'][ac['actionId']]=fol(n,D)
 for n,c in [('topple','topple'),('flinch','flinch_body'),('stun','stun')]:follow['states'][n]=dict(ticks=DURS[c],**fol(c,DURS[c]))
 follow['poses']['sleep']=fol('sleep',1,True)
 monster=dict(schemaVersion=1,id=mid,name='眠嚢蛙 ドルメイア' if f else '断角獣 グラバンツ',rigFamily='amphibian' if f else 'quad_heavy',assetId='model.'+mid,hp=2750 if f else 3150,bodyRadius=1.5 if f else 1.75,turnDegPerSec=73 if f else 48,moveSpeed=2.65 if f else 2.45,captureAllowed=True,weak=['thunder','fire'] if f else ['ice','water'],resist=['water'] if f else [],lootId='loot.'+id,capture=dict(hpRatio=.24,tranqNeeded=2,tranqDecayTicks=900),respawnTicks=None,breakStaggerTicks=84,collision=[dict(z=z,r=r) for z,r in ([(1.5,1.2),(0,1.45),(-1.4,1.4)] if f else [(2.4,1.1),(.8,1.65),(-1.4,1.55)])],approach=dict(stopDist=4.6 if f else 5.1,faceDeg=50),turnSteps=dict(faceDeg=50,backDeg=130,left=mid+'.turn_l',right=mid+'.turn_r',backLeft=mid+'.pivot_l',backRight=mid+'.pivot_r'),discover=dict(range=23,fovDeg=130,closeRange=7,actionId=mid+'.roar'),rage=dict(threshold=650 if f else 740,durationTicks=1800,actionId=mid+'.roar',speedScale=1.1,damageScale=1.13,cooldownScale=.85),parts=parts,ai=dict(aggroRange=200,cooldownTicks=[40,80],choices=choices))
 # Uniform scale in all model/track/hurt coordinates, preserving the model-data contract.
 for partdef in parts:
  for sh in partdef['shapes']:
   sh['a']=vec(np.array(sh['a'])*F);sh['b']=vec(np.array(sh['b'])*F);sh['r']=round(sh['r']*F,5)
 for tr in tracks:
  tr['radius']=round(tr['radius']*F,5);tr['to']=round(tr['to']*F,5)
  for key in tr['keys']:key['grip']=vec(np.array(key['grip'])*F)
 for group in [follow['actions'],follow['states'],follow['poses']]:
  for v in group.values():
   for sh in v['shapes']:sh['d']=np.rint(np.array(sh['d'])*F).astype(int).tolist()
 for cu in curves:
  for key in cu['keys']:key[1]=round(key[1]*F,5)
 for sh in monster['collision']:sh['z']=round(sh['z']*F,5);sh['r']=round(sh['r']*F,5)
 monster['bodyRadius']*=F;monster['approach']['stopDist']*=F
 for ch in choices:
  for key in ['minDist','maxDist','clearAhead']:
   if key in ch:ch[key]=round(ch[key]*F,5)
 for ac in actions:
  for h in ac.get('hazards',[]):h['origin']=vec(np.array(h['origin'])*F)
 # GLB serialization: one skinned mesh, PBR vertex colors, FK clips, shared baked collision data.
 g=dict(asset=dict(version='2.0',generator='Kari rank3 V1'),scene=0,scenes=[dict(nodes=[0,len(B)])],nodes=[dict(name=n,translation=vec(local[i]*F),**({'children':[j for j,p in enumerate(par) if p==i]} if i in par else {})) for i,(n,pa,p) in enumerate(B)]+[dict(name=id+'_skin',mesh=0,skin=0)],meshes=[dict(name=id,primitives=[])],skins=[],animations=[],materials=[],bufferViews=[],accessors=[],buffers=[dict(byteLength=0)]);buf=bytearray()
 def acc(a,typ,dtype,target=None,mm=False):
  a=np.ascontiguousarray(a,dtype=dtype);buf.extend(b'\0'*((-len(buf))%4));v=len(g['bufferViews']);g['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=a.nbytes,**({'target':target} if target else {})));buf.extend(a.tobytes());d=dict(bufferView=v,componentType={'<f4':5126,'<u2':5123,'<u4':5125}[dtype],count=len(a),type=typ)
  if mm:d.update(min=np.atleast_1d(a.min(0)).tolist(),max=np.atleast_1d(a.max(0)).tolist())
  g['accessors'].append(d);return len(g['accessors'])-1
 triangles=vertices=0;bb=[]
 for mat,group in M.items():
  p,n,c,j,w,ff=[],[],[],[],[],[];off=0
  for pp,nn,cc,jj,ww,faces in group:p.append(pp);n.append(nn);c.append(cc);j.append(jj);w.append(ww);ff.append(faces+off);off+=len(pp)
  p,n,c,j,w,ff=map(np.concatenate,(p,n,c,j,w,ff));p*=F;assert np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(w).all() and np.max(abs(w.sum(1)-1))<1e-6 and j.max()<len(B) and ff.max()<len(p)
  mi=len(g['materials']);g['materials'].append(dict(name=mat,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[1,1,1,1],metallicFactor=0,roughnessFactor=palette[mat][1])));g['meshes'][0]['primitives'].append(dict(attributes=dict(POSITION=acc(p,'VEC3','<f4',34962,True),NORMAL=acc(n,'VEC3','<f4',34962),COLOR_0=acc(c,'VEC3','<f4',34962),JOINTS_0=acc(j,'VEC4','<u2',34962),WEIGHTS_0=acc(w,'VEC4','<f4',34962)),indices=acc(ff.ravel(),'SCALAR','<u4',34963),material=mi));triangles+=len(ff);vertices+=len(p);bb.append(p)
 ib=np.tile(np.eye(4),(len(B),1,1));ib[:,:3,3]=-rest*F;g['skins']=[dict(inverseBindMatrices=acc(ib.transpose(0,2,1).reshape(-1,16),'MAT4','<f4'),joints=list(range(len(B))),skeleton=0)]
 for n,D in DURS.items():
  ts=np.array([min(D,i*3) for i in range(math.ceil(D/3)+1)]);frames=[pose(n,t) for t in ts];inp=acc(ts/60,'SCALAR','<f4',mm=True);an=dict(name=px+n,extras=dict(durationTicks=D),samplers=[],channels=[])
  for i in range(len(B)):
   for k,path,typ,base in [(0,'translation','VEC3',local[i]),(1,'rotation','VEC4',[0,0,0,1]),(2,'scale','VEC3',[1,1,1])]:
    vals=np.array([a[k][i] for a in frames]);
    if np.max(abs(vals-base))<1e-6:continue
    if k==0:vals*=F
    an['channels'].append(dict(sampler=len(an['samplers']),target=dict(node=i,path=path)));an['samplers'].append(dict(input=inp,output=acc(vals,typ,'<f4'),interpolation='LINEAR'))
  if not an['channels']:an['channels']=[dict(sampler=0,target=dict(node=0,path='translation'))];an['samplers']=[dict(input=inp,output=acc(np.zeros((len(ts),3)),'VEC3','<f4'),interpolation='LINEAR')]
  g['animations'].append(an)
 buf.extend(b'\0'*((-len(buf))%4));g['buffers'][0]['byteLength']=len(buf);js=json.dumps(g,separators=(',',':')).encode();js+=b' '*((-len(js))%4);glb=struct.pack('<4sII',b'glTF',2,28+len(js)+len(buf))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(buf),b'BIN\0')+buf
 assert len(glb)==struct.unpack_from('<I',glb,8)[0];assert all(next(c['extras']['durationTicks'] for c in g['animations'] if c['name']==a['clip'])==a['durationTicks'] for a in actions)
 bb=np.concatenate(bb);stats=dict(id=id,triangles=triangles,vertices=vertices,joints=len(B),clips=len(DURS),actions=len(actions),bytes=len(glb),bounds=[vec(bb.min(0)),vec(bb.max(0))],clipNames=[a['name'] for a in g['animations']]);return glb,stats,{'monsters/'+id+'.json':monster,'actions/'+id+'.json':dict(schemaVersion=1,actions=actions),'tracks/'+id+'.json':dict(schemaVersion=1,tracks=tracks),'curves_'+id+'.json':dict(schemaVersion=1,curves=curves),'follow/'+id+'.json':follow}
if __name__=='__main__':
 root=Path(next((x for x in sys.argv[1:] if not x.startswith('--')),Path(__file__).resolve().parents[2]));out=root/'public/assets/models/monsters';out.mkdir(parents=True,exist_ok=True);stats=[]
 for id in ('dormeya','gravants'):
  glb,s,files=build(id);(out/(id+'_game.glb')).write_bytes(glb);stats.append(s)
  if '--bake' in sys.argv:
   for p,v in files.items():q=root/'public/data'/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
  print(json.dumps(s,ensure_ascii=False),flush=True)
 (root/'rank3-model-stats.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
