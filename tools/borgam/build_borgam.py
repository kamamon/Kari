"""Borgam / Kari. Original skinned GLB creature from approved art. Y up, +Z forward, metres.
Run: python build_borgam.py --quality game|master --out ../models
"""
from pathlib import Path
import argparse,math,json,struct,hashlib,sys
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import map_coordinates,gaussian_filter
from PIL import Image
from volume import Volume,unit,smooth,linear
from make_materials import PROFILES,bake
from groom_v2 import bake_cards, sculpt_crystal
P=Path(__file__).parent;PI=np.pi;B=[];J={};M={};ID=np.array([0.,0.,0.,1.]);rng=np.random.default_rng(19661129)
def bone(n,pa,p):J[n]=len(B);B.append((n,J[pa] if pa else -1,np.array(p,float)))
for n,pa,p in [('root',None,(0,0,0)),('body','root',(0,2.15,0)),('pelvis','body',(0,1.96,-1.83)),('spine_01','body',(0,2.30,-.80)),('chest','spine_01',(0,2.63,.82)),('neck','chest',(0,2.82,1.77)),('head','neck',(0,2.87,2.43)),('jaw','head',(0,2.50,2.40)),('nose','head',(0,2.87,3.17)),('tongue','jaw',(0,2.32,2.89)),('tail_01','pelvis',(0,1.96,-2.77)),('tail_02','tail_01',(0,1.77,-3.22)),('tail_03','tail_02',(0,1.58,-3.54))]:bone(n,pa,p)
for s,d in [('l',1),('r',-1)]:
 for n,pa,p in [('fore_clavicle','chest',(d*.81,2.63,.94)),('fore_upper','fore_clavicle',(d*1.14,2.46,1.14)),('fore_elbow','fore_upper',(d*1.79,1.52,1.57)),('fore_wrist','fore_elbow',(d*1.85,.53,2.53)),('fore_palm','fore_wrist',(d*1.85,.24,2.79)),('hind_hip','pelvis',(d*.69,1.84,-1.83)),('hind_knee','hind_hip',(d*.92,1.06,-1.40)),('hind_hock','hind_knee',(d*1.04,.45,-2.39)),('hind_palm','hind_hock',(d*1.07,.21,-2.23))]:bone(n+'_'+s,pa if pa in ('chest','pelvis') else pa+'_'+s,p)
 for limb,xx,zz,y,step in [('fore',1.85,2.87,.23,.263),('hind',1.07,-2.18,.17,.166)]:
  for i in range(4):
   x=d*(xx+(i-1.5)*step);z=zz+.20-.075*abs(i-1.5);bone(f'{limb}_digit{i+1}_{s}',f'{limb}_palm_{s}',(x,y,z));bone(f'{limb}_tip{i+1}_{s}',f'{limb}_digit{i+1}_{s}',(x+d*.022*(i-1.5),y-.075,z+(.34 if limb=='fore' else .27)))
 bone('fore_thumb_'+s,'fore_palm_'+s,(d*1.26,.38,2.80));bone('eye_'+s,'head',(d*.43,2.99,2.99));bone('ear_'+s,'head',(d*.67,3.21,2.24));
 for i in range(4):bone(f'mane_{i+1}_{s}','head' if i<2 else 'neck',(d*(.39+.18*(i%2)),3.02-i*.16,2.46-i*.26))
 for i in range(3):bone(f'arm_crystal_{i+1}_{s}','fore_elbow_'+s,(d*1.88,1.69-.35*i,1.57+.29*i))
 for i in range(2):bone(f'shoulder_crystal_{i+1}_{s}','fore_upper_'+s,(d*(.99+.36*i),3.12-i*.18,.91+i*.22))
for i in range(5):bone(f'back_crystal_{i+1}','chest' if i<2 else 'spine_01',(0,3.04-.11*i,.97-.73*i))
rest=np.array([x[2] for x in B]);
def digest():
 h=hashlib.sha256()
 for f in [P/n for n in ('build_borgam.py','groom_v2.py','make_materials.py','volume.py')]+sorted((P/'material_source').glob('*'))+[P/'blender_crystal.json',P/'reference_tiles.jpg']:h.update(f.name.encode());h.update(f.read_bytes())
 return h.hexdigest()
def add(mat,p,n,uv,j,w,f,c=None):
 p=np.ascontiguousarray(p,np.float32);n=unit(np.asarray(n,np.float32));f=np.asarray(f,np.uint32);j=np.asarray(j,np.uint16);w=np.asarray(w,np.float32);c=np.ones_like(p) if c is None else np.asarray(c,np.float32);cr=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]);good=np.linalg.norm(cr,axis=1)>1e-11;f=f[good];cr=cr[good];flip=(cr*n[f[:,0]]).sum(1)<0;f[flip]=f[flip][:,[0,2,1]];a=M.setdefault(mat,{k:[] for k in ('p','n','uv','j','w','f','c')});off=sum(len(x) for x in a['p']);assert np.isfinite(p).all() and np.isfinite(n).all() and np.max(abs(w.sum(1)-1))<1e-5
 for k,v in zip(('p','n','uv','j','w','f','c'),(p,n,np.asarray(uv,np.float32),j,w,f+off,c)):a[k].append(v)
def rigid(b,N):return np.tile([J[b],0,0,0],(N,1)),np.tile([1.,0,0,0],(N,1))
def chain(p,paths):
 dist=np.full(len(p),1e8);j=np.zeros((len(p),2),np.uint16);w=np.tile([1.,0],(len(p),1))
 for names in paths:
  for na,nb in zip(names[:-1],names[1:]):
   a,b=J[na],J[nb];q=rest[a];v=rest[b]-q;t=np.clip((p-q)@v/(v@v),0,1);d=((p-q-t[:,None]*v)**2).sum(1);m=d<dist;tt=smooth(0.,1.,t[m]);dist[m]=d[m];j[m]=[a,b];w[m]=np.stack([1-tt,tt],1)
 return j,w
AX=['nose','head','neck','chest','spine_01','body','pelvis','tail_01','tail_02','tail_03']
def weights(p):
 x,y,z=p.T;j,w=chain(p,[AX]);j2=np.zeros_like(j);w2=np.tile([1.,0],(len(p),1));blend=np.zeros(len(p))
 for s,d in [('l',1),('r',-1)]:
  for limb in ('fore','hind'):
   front=limb=='fore';mask=(d*x>.22)&(y<3.05)&((z>.40)&(z<3.70) if front else (z<-.75)&(z>-3.3));ii=np.flatnonzero(mask)
   if len(ii)==0:continue
   q=p[ii];bn=lambda n:limb+'_'+n+'_'+s;prefix=[bn(n) for n in (('clavicle','upper','elbow','wrist','palm') if front else ('hip','knee','hock','palm'))];paths=[prefix+[bn('digit'+str(i)),bn('tip'+str(i))] for i in range(1,5)];jj,ww=chain(q,paths);xx=np.abs(q[:,0]);yy=q[:,1];zz=q[:,2];f0=1-smooth(1.0,2.72,yy);s0=smooth(.77,1.48 if front else 1.10,xx);a=np.maximum(f0,s0)*((smooth(.42,.96,zz)) if front else (1-smooth(-1.20,-.75,zz)));a=np.clip(a,0,1);k=a>blend[ii];i=ii[k];blend[i]=a[k];j2[i]=jj[k];w2[i]=ww[k]
 # Facial tissues never borrow limb bones.
 blend[(z>1.80)&(y>2.10)&(np.abs(x)<.95)]=0
 jj=np.concatenate([j,j2],1);ww=np.concatenate([w*(1-blend[:,None]),w2*blend[:,None]],1);return jj,ww/ww.sum(1,keepdims=True)
def grid(nv,nu):
 a=(np.arange(nv)[:,None]*(nu+1)+np.arange(nu)[None,:]).ravel();b=a+nu+1;return np.stack([np.stack([a,a+1,b],1),np.stack([a+1,b+1,b],1)],1).reshape(-1,3)
def ell_mesh(mat,c,r,bn,hd,uvscale=1.,pigment=None):
 nv,nu=(48,72) if hd else (24,36);t=np.linspace(0,PI,nv+1)[:,None];a=np.linspace(0,2*PI,nu+1)[None,:];d=np.stack(np.broadcast_arrays(np.sin(t)*np.cos(a),np.cos(t),np.sin(t)*np.sin(a)),-1);p=(np.asarray(c)+d*np.asarray(r)).reshape(-1,3);n=unit(d/np.asarray(r)).reshape(-1,3);uv=np.stack(np.broadcast_arrays(a/(2*PI)*uvscale,t/PI*uvscale),-1).reshape(-1,2);j,w=rigid(bn,len(p));col=None if pigment is None else linear(np.broadcast_to(pigment,p.shape).copy());add(mat,p,n,uv,j,w,grid(nv,nu),col)
def curved(mat,a,b,c,width,depth,bn,hd,seed=0):
 a,b,c=map(lambda p:np.array(p,float),(a,b,c));nv,nu=(44,24) if hd else (20,12);t=np.linspace(0,1,nv+1)[:,None];phi=np.linspace(0,2*PI,nu+1)[None,:];p0=(1-t)**2*a+2*t*(1-t)*b+t*t*c;D=unit(2*(1-t)*(b-a)+2*t*(c-b));W=unit(np.cross(D,[0.,0,1.]));bad=np.linalg.norm(W,axis=1)<.2;W[bad]=unit(np.cross(D[bad],[1.,0,0.]));N=unit(np.cross(D,W));f=(1-t)**.65*.98+.015;r=width*f*(1+.045*np.sin(t*14+seed));s=depth*f;rad=W[:,None,:]*np.cos(phi)[...,None]+N[:,None,:]*np.sin(phi)[...,None];p=p0[:,None,:]+W[:,None,:]*(r*np.cos(phi))[...,None]+N[:,None,:]*(s*np.sin(phi))[...,None];n=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)));n*=np.where((n*rad).sum(2,keepdims=True)<0,-1,1);uv=np.stack(np.broadcast_arrays(phi/(2*PI),t),-1).reshape(-1,2);p=p.reshape(-1,3);n=n.reshape(-1,3);j,w=rigid(bn,len(p));f=grid(nv,nu);base=.86+.14*uv[:,1];uv=uv*.24+np.array([.34,.38]) if mat=='ivory' and width<.06 else uv;col=linear(np.tile(base[:,None],(1,3)));add(mat,p,n,uv,j,w,f,col)
def face_mesh(V,hd,jaw=False):
 p,n,f=V.mesh(sub=hd);j,w=rigid('jaw',len(p)) if jaw else weights(p);x,y,z=p.T;cent=p[f].mean(1);fn=n[f].mean(1);a,b,c=cent.T
 # Fur flows down/back over trunk. Exposed skin only where the muzzle, brows, hands and toes really are.
 face=(c>2.66)&(b>2.21)&(np.abs(a)<.57);head=(c>1.55)&(b>1.88)&(np.abs(a)<1.04);mane=head|((b>2.55)&(c>-.68)&(np.abs(a)<1.37));palms=(b<.72)&(np.abs(a)>.71)&((c>1.95)|(c<-1.30));
 tag=np.zeros(len(f),np.uint8);tag[mane]=1;tag[face]=2;tag[palms]=3
 if jaw:tag[:]=2
 # color mask inside true cavities. Actual surface displacement is small and image-derived.
 uv0=np.stack([np.arctan2(x,y-2.08)/.65,-z/.76],1);uvm=np.stack([np.abs(x)/.60,-y/.73],1);uvf=np.stack([np.clip((x+.76)/1.52,0,1),np.clip((3.34-y)/.85,0,1)],1);uvf=.025+.95*uvf;uvf[:,0]*=.5
 if jaw:
  uvf=np.stack([.5+.5*(.025+.95*np.clip((x+.48)/.96,0,1)),.025+.95*np.clip((2.43-y)/.45,0,1)],1)
 uvp=np.stack([x/.50,z/.52-y*.58],1);maps=[uv0,uvm,uvf,uvp];rgb=np.tile((.91+.055*np.sin(z*2.81+y*3.5)+.035*np.cos(x*4.8+z*2.2))[:,None],(1,3))
 for cc,rr in getattr(V,'recesses',[]):rgb*= (.20+.80*smooth(.38,1.6,(((p-cc)/rr)**2).sum(1)))[:,None]
 # Real source face pigment and dark recessed nose; undercoat is darker than the guard hairs.
 if jaw:rgb*=.80
 else:
  nasal=(1-smooth(.16,.31,np.abs(x)))*(1-smooth(.10,.20,np.abs(y-2.89)))*smooth(3.12,3.29,z);rgb*= (1-.43*nasal)[:,None]
 color=linear(rgb)
 for i,mat in enumerate(['fur_dark','fur_mane','skin','arm_skin']):
  ff=f[tag==i]
  if len(ff):
   if i==3:
    # Metric projection per dominant surface normal: separate UV seams, no vertically stretched paw textures.
    dominant=np.argmax(abs(fn[tag==i]),axis=1)
    for axis in range(3):
     ff0=ff[dominant==axis]
     if not len(ff0):continue
     ids,inv=np.unique(ff0.ravel(),return_inverse=True);uv0=p[ids][:,[k for k in range(3) if k!=axis]]/.50;add(mat,p[ids],n[ids],uv0,j[ids],w[ids],inv.reshape(-1,3),color[ids])
   else:
    ids,inv=np.unique(ff.ravel(),return_inverse=True);add(mat,p[ids],n[ids],maps[i][ids],j[ids],w[ids],inv.reshape(-1,3),color[ids]*(.64 if i==1 else .77 if i==0 else 1.))
 print('skin',len(f),'jaw' if jaw else 'trunk',flush=True)
 fur(p,n,f,tag,hd,jaw)

def fur(p,n,f,tag,hd,jaw=False):
 # Real skinned layered cards; alpha-cut source-derived strand atlas instead of opaque spikes.
 areas=np.linalg.norm(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]),axis=1)*.5;cent=p[f].mean(1)
 groups=[(2,'card_dark',1600 if hd else 600)] if jaw else [(0,'card_dark',18000 if hd else 7500),(1,'card_mane',11000 if hd else 4800),(2,'card_mane',6000 if hd else 2200)]
 for kind,mat,count in groups:
  ids=np.flatnonzero(tag==kind)
  if kind==2:
   x,y,z=cent[ids].T
   mask=((y<2.32)&(n[f[ids]].mean(1)[:,1]<.35)) if jaw else (((abs(x)>.37)|(y>3.08))&(y>2.52)&((abs(x)>.48)|(y>3.10)|(y<2.83)))
   ids=ids[mask]
  if not len(ids):continue
  prob=areas[ids];prob/=prob.sum();tri=f[rng.choice(ids,count,p=prob)];a=np.sqrt(rng.random(count));b=rng.random(count);bw=np.stack([1-a,a*(1-b),a*b],1);root=(p[tri]*bw[...,None]).sum(1);N=unit((n[tri]*bw[...,None]).sum(1));x,y,z=root.T;sg=np.sign(x)
  if kind==0:
   D=np.stack([sg*.16,-.83+.66*smooth(2.65,3.3,y),-.68*np.ones(count)],1);L=rng.uniform(.13,.30,count);width=rng.uniform(.042,.085,count)
  elif kind==1:
   face=z>1.9;D=np.stack([sg*(.54+.25*face),-.68+1.24*smooth(2.9,3.4,y),-.74*np.ones(count)],1);L=rng.uniform(.26,.61,count)*(1+.18*smooth(2.9,3.4,y));width=rng.uniform(.048,.102,count);L*=np.where((z>2.65)&(y>3.07),.56,1.)
  else:
   D=np.stack([sg*.76,-.6+.55*(y>3.05),-.47*np.ones(count)],1);L=rng.uniform(.07,.16,count) if not jaw else rng.uniform(.10,.25,count);width=rng.uniform(.018,.036,count)
  D+=rng.normal(0,.18,(count,3));D=unit(D-N*(D*N).sum(1,keepdims=True)+N*.03);W=unit(np.cross(N,D));root-=N*.012
  nv=7 if hd else 5;t=np.linspace(0,1,nv+1)[None,:,None];le=L[:,None];mid=root+D*le*.43+N*le*.43;tip=root+D*le+N*le*.24;A=root[:,None]*(1-t)**2+2*mid[:,None]*(1-t)*t+tip[:,None]*t*t;d0=unit(2*(1-t)*(mid-root)[:,None]+2*t*(tip-mid)[:,None]);w0=unit(W[:,None]-d0*(W[:,None]*d0).sum(2,keepdims=True));a0=rng.uniform(-.44,.44,(count,1,1));w0=unit(w0*np.cos(a0)+np.cross(d0,w0)*np.sin(a0));rr=width[:,None,None]*(.64+.34*np.sin(PI*t))*(1-.30*t)
  xyz=A[:,:,None,:]+w0[:,:,None,:]*rr[...,None]*np.array([-1.,1.])[None,None,:,None]
  norm=unit(np.cross(d0,w0));norm*=np.where((norm*N[:,None]).sum(2,keepdims=True)<0,-1,1);norm=np.broadcast_to(norm[:,:,None,:],xyz.shape)
  u=np.broadcast_to(np.array([0.,1.])[None,None,:],(count,nv+1,2));v=np.broadcast_to(t,(count,nv+1,2));uv=np.stack([u,v],-1)
  j,w=rigid('jaw',len(root)) if jaw else weights(root);j=np.broadcast_to(j[:,None,None,:],(count,nv+1,2,4)).reshape(-1,4);w=np.broadcast_to(w[:,None,None,:],(count,nv+1,2,4)).reshape(-1,4)
  shade=np.broadcast_to(rng.uniform(.76,1.14,(count,1,1))*(.71+.29*t),(count,nv+1,2));col=linear(np.stack([shade,shade*.98,shade*.96],-1)).reshape(-1,3);per=(nv+1)*2;faces=(grid(nv,1)[None]+np.arange(count,dtype=np.uint32)[:,None,None]*per).reshape(-1,3);add(mat,xyz.reshape(-1,3),norm.reshape(-1,3),uv.reshape(-1,2),j,w,faces,col)
  print('groom',mat,count,'cards',flush=True)


def mineral(mat,root,direction,length,width,depth,bn,seed):
 if mat=='crystal':
  xyz,norm,uv,faces,col=sculpt_crystal(root,direction,length,width,depth,seed);j,w=rigid(bn,len(xyz));add(mat,xyz,norm,uv,j,w,faces,col);return
 r=np.random.default_rng(seed);N=unit(np.array(direction,float));U=unit(np.cross(N,[0,0,1.]));U=unit(np.cross(N,[0,1.,0])) if np.linalg.norm(U)<.3 else U;V=unit(np.cross(N,U));angle=r.uniform(-.6,.6);U,V=U*np.cos(angle)+V*np.sin(angle),-U*np.sin(angle)+V*np.cos(angle);sides=int(r.integers(5,8));theta=np.linspace(0,2*PI,sides,endpoint=False)+r.uniform(-.17,.17,sides);skew=U*r.uniform(-.22,.22)*width+V*r.uniform(-.18,.18)*depth;root=np.asarray(root,float);amp=r.uniform(.80,1.18,sides)
 heights=[-.12,.12,.60,.90] if mat=='crystal' else [-.16,.19,.53,.86];radius=[.64,1.0,.72,.25] if mat=='crystal' else [.70,1.,.94,.39];pts=[]
 for k,(h,rad) in enumerate(zip(heights,radius)):
  for i,a in enumerate(theta):pts.append(root+N*length*(h+r.uniform(-.045,.045))+skew*h+(U*width*np.cos(a)+V*depth*np.sin(a))*rad*amp[i])
 pts.append(root+N*length+skew);pts.append(root-N*length*.15);pts=np.array(pts);f=[]
 for k in range(3):
  for i in range(sides):
   a=k*sides+i;b=k*sides+(i+1)%sides;c=a+sides;d=b+sides;f.extend([[a,b,c],[b,d,c]])
 for i in range(sides):f.extend([[3*sides+i,3*sides+(i+1)%sides,4*sides],[i,4*sides+1,(i+1)%sides]])
 # Flat facets and texture coordinates for actual mineral texture. Dark roots and lighter tips.
 xyz=pts[np.array(f)].reshape(-1,3);faces=np.arange(len(xyz),dtype=np.uint32).reshape(-1,3);normal=unit(np.cross(xyz[faces[:,1]]-xyz[faces[:,0]],xyz[faces[:,2]]-xyz[faces[:,0]]));mid=xyz[faces].mean(1);out=mid-root-N*((mid-root)@N)[:,None];normal*=np.where((normal*out).sum(1,keepdims=True)<0,-1,1);normal=np.repeat(normal,3,0);long=np.clip(((xyz-root)@N)/length,0,1);side=np.arctan2((xyz-root)@V/depth,(xyz-root)@U/width)/(2*PI)+.5;uv=np.stack([side*.70+r.uniform(0,.28),long*.83+r.uniform(0,.15)],1);shade=((.52+.43*long) if mat=='crystal' else (.72+.25*long))*np.repeat(r.uniform(.83,1.12,len(f)),3);shade=np.clip(shade,0,1);col=linear(np.stack([shade,shade*(.98 if mat=='crystal' else 1.),shade*(.91 if mat=='crystal' else 1.)],1));j,w=rigid(bn,len(xyz));add(mat,xyz,normal,uv,j,w,faces,col)

def geometry(hd):
 h=.027 if hd else .036;V=Volume(([-3.20,-.25,-4.05],[3.20,4.50,3.88]),h);V.recesses=[]
 # Animal anatomy: large shoulder girdle, tapered abdomen and low pelvis; all fused before triangulation.
 for c,r,k in [((0,2.18,.02),(1.12,.99,1.64),.21),((0,2.76,.53),(1.44,.95,1.34),.24),((0,1.94,-1.23),(1.04,.83,1.27),.18),((0,1.88,-2.38),(.91,.79,.87),.17),((0,2.79,1.48),(1.05,.81,.94),.20),((0,2.89,2.23),(.76,.72,.75),.16),((0,2.89,2.64),(.65,.48,.53),.12),((0,2.75,3.02),(.51,.24,.29),.105),((0,2.96,3.02),(.32,.22,.26),.08),((0,2.89,3.22),(.29,.147,.165),.046)]:V.ell(c,r,k)
 for s,d in [('l',1),('r',-1)]:
  q=lambda x:rest[J[x+'_'+s]]
  # Gorilla-like forearms: deep shoulder, prominent triceps, narrowing wrist, wide palm and four distinct digits.
  V.ell((d*1.08,2.66,.83),(.73,.85,.87),.23);V.segment(q('fore_upper'),q('fore_elbow'),.65,.64,.22,.23);V.ell((d*1.79,1.54,1.52),(.64,.62,.62),.18);V.segment(q('fore_elbow'),q('fore_wrist'),.68,.64,.21,.23);V.ell((d*1.84,.73,2.45),(.62,.56,.60),.15);V.ell(q('fore_palm'),(.67,.25,.51),.13)
  for i in range(1,5):V.segment(q('fore_digit'+str(i)),q('fore_tip'+str(i)),.128,.147,.045,.085);V.ell(q('fore_tip'+str(i))+[0,.075,-.10],(.155,.179,.236),.038);V.ell(q('fore_tip'+str(i))+[0,-.045,-.06],(.122,.108,.145),.04)
  V.ell(q('fore_thumb'),(.16,.20,.21),.075)
  V.ell((d*.63,1.74,-1.91),(.57,.66,.70),.16);V.segment(q('hind_hip'),q('hind_knee'),.45,.47,.16,.20);V.ell(q('hind_knee'),(.40,.43,.43),.11);V.segment(q('hind_knee'),q('hind_hock'),.35,.38,.13,.17);V.ell(q('hind_palm'),(.44,.23,.47),.11)
  for i in range(1,5):V.segment(q('hind_digit'+str(i)),q('hind_tip'+str(i)),.092,.095,.045,.065)
  # Zygomatic arch, heavy brow, real auricle (recessed concha).
  V.ell((d*.46,2.71,2.70),(.34,.39,.36),.13);V.ell((d*.29,3.115,2.94),(.36,.155,.25),.085);V.ell((d*.10,3.055,3.04),(.19,.105,.15),.055);V.ell((d*.63,3.18,2.27),(.17,.21,.14),.06);V.ell((d*.70,3.20,2.36),(.105,.139,.095),.025,cut=True)
 # Short naturally tapered tail under the coat.
 V.segment(rest[J['tail_01']],rest[J['tail_02']],.25,.26,.10,.10);V.segment(rest[J['tail_02']],rest[J['tail_03']],.18,.18,.07,.08)
 # Oral cavity: cut a continuous mouth space in the skull; lower jaw is a separate hinge mesh.
 V.ell((0,2.40,3.02),(.48,.29,.50),.045,cut=True)
 # Remove low-front skull material so the actual mouth opens without a second immobile lower jaw.
 for i,z in enumerate(V.axes[2]):
  if z<2.62:continue
  cut=(2.49-V.axes[1])[None,:]-.57*(1-smooth(2.62,2.87,z));a=V.f[:,:,i];k=.032;t=np.maximum(k-abs(a-cut),0)/k;a[:]=np.maximum(a,cut)+t*t*k*.25
 eyes=[]
 for s,d in [('l',1),('r',-1)]:
  view=unit(np.array([d*.36,.025,.93]));origin=np.array([d*.33,3.015,2.68]);p=V.surface(origin,view);assert p is not None;p=p+view*.009;U=unit(np.cross([0.,1.,0.],view));H=unit(np.cross(view,U));rr=np.array([.111,.056,.085]);V.ell(p,rr,.012,np.stack([U,H,view],1),cut=True);V.recesses.append((p,np.array([.105,.065,.11])));eyes.append((s,d,p,view))
  p=np.array([d*.125,2.87,3.353]);rr=np.array([.093,.062,.10]);V.ell(p,rr,.022,cut=True);V.recesses.append((p,rr))
 # Fit actual armour clusters to the SDF surface. No floating stones. Distinct groups for destruction.
 count=0
 for i,z in enumerate(np.linspace(1.18,-2.63,8)):
  cy=np.interp(z,[-2.63,-1.3,0,1.18],[1.88,2.06,2.55,2.73]);h0=np.interp(z,[-2.63,-1.3,0,1.18],[.35,.52,.72,.58]);bn=f'back_crystal_{min(5,i//2+1)}'
  for side in (-1,1):
   ang=side*rng.uniform(.13,.61);n=np.array([np.sin(ang),np.cos(ang),0]);p=V.surface([0,cy,z],n)
   if p is None:continue
   p=p-n*.10;axis=unit(n+np.array([side*.10,.05,-.48]));mineral('rock',p,axis,.24+rng.uniform(0,.16),.31,.32,bn,100+count);mineral('crystal',p+n*.11,axis,h0*rng.uniform(1.18,1.65),rng.uniform(.17,.30),rng.uniform(.15,.23),bn,300+count);count+=1
   # Smaller natural shards seated between main crest crystals.
   if i<6:
    aa=side*rng.uniform(.72,1.04);nn=np.array([np.sin(aa),np.cos(aa),.03]);pp=V.surface([0,cy,z-.15],unit(nn))
    if pp is not None:mineral('crystal',pp-nn*.05,unit(nn+[0,.08,-.38]),rng.uniform(.24,.45),.115,.13,bn,500+count);count+=1
 for s,d in [('l',1),('r',-1)]:
  # Scapular cluster: overlapping dark plate roots and irregular gold mineral growths.
  for i,(z,y) in enumerate([(1.02,2.62),(.60,2.66),(.10,2.57),(-.28,2.50)]):
   for k,ang in enumerate([.58,.88,1.18]):
    n=unit(np.array([d*np.sin(ang),np.cos(ang),-.06]));p=V.surface([0,y,z],n)
    if p is None:continue
    bn=f'shoulder_crystal_{1 if z>.45 else 2}_{s}';p-=n*.13;ax=unit(n+np.array([d*.08,.16,-.38]));mineral('rock',p,ax,rng.uniform(.20,.35),rng.uniform(.20,.32),.27,bn,700+count);count+=1
    if (i+k)%3!=2:mineral('crystal',p+n*.11,ax,rng.uniform(.34,.66),rng.uniform(.105,.19),.17,bn,900+count);count+=1
  # Oversized mineral bracers along forearm surface. Fan outward/backwards; one large main plate per group.
  a=rest[J['fore_elbow_'+s]];b=rest[J['fore_wrist_'+s]]
  for i,t in enumerate(np.linspace(.04,.83,5)):
   center=a*(1-t)+b*t;bn=f'arm_crystal_{min(3,i//2+1)}_{s}'
   for k,theta in enumerate([.03,.48,.93]):
    n=unit(np.array([d*np.cos(theta),.20,np.sin(theta)*.78]));p=V.surface(center,n)
    if p is None:continue
    p-=n*.115;ax=unit(n+np.array([d*.04,.48,-.36]));mineral('rock',p,ax,rng.uniform(.21,.35),.26,.27,bn,1100+count);count+=1
    if k<2 or i%2==0:mineral('crystal',p+n*.11,ax,rng.uniform(.60,1.02)*(1.14 if i<2 else .83),rng.uniform(.22,.36),rng.uniform(.14,.24),bn,1300+count);count+=1
  for i,z in enumerate([-1.55,-1.98,-2.35,-2.67]):
   n=unit(np.array([d*.88,.54,-.10]));p=V.surface([0,2.0,z],n)
   if p is not None:mineral('rock',p-n*.10,unit(n+[0,.12,-.35]),rng.uniform(.16,.29),.29,.26,'pelvis',1600+count);count+=1
 print('mineral clusters',count,flush=True)
 face_mesh(V,hd);del V
 # Lower jaw volume is articulated around the jaw hinge. Lips are not simply painted onto an orb.
 Q=Volume(([-.66,1.88,2.19],[.66,2.53,3.45]),h*.66);Q.recesses=[];Q.ell((0,2.23,2.65),(.48,.25,.39),.12);Q.ell((0,2.26,2.96),(.39,.16,.33),.09);Q.ell((0,2.28,3.12),(.31,.12,.19),.058)
 for i,y in enumerate(Q.axes[1]):
  if y>2.39:Q.f[:,i,:]=np.maximum(Q.f[:,i,:],y-2.405)
 face_mesh(Q,hd,True);del Q
 ell_mesh('mouth',(0,2.49,2.68),(.32,.17,.18),'head',hd,pigment=(.28,.20,.20));ell_mesh('mouth',(0,2.572,2.94),(.349,.061,.19),'head',hd,pigment=(.45,.34,.35));ell_mesh('mouth',(0,2.377,2.92),(.32,.039,.27),'jaw',hd,pigment=(.68,.55,.57));ell_mesh('mouth',(0,2.415,2.89),(.17,.051,.23),'tongue',hd,pigment=(.91,.85,.83))
 # Flexible oral commissures join upper cheek and lower jaw even when animated open.
 for d in (-1,1):
  nv,nu=(24,24) if hd else (12,12);t=np.linspace(0,1,nv+1)[:,None];u=np.linspace(0,1,nu+1)[None,:];z=2.46+.46*u;y=2.56-.31*t+.025*np.sin(PI*u);x=d*(.37+.065*np.sin(PI*t)*np.sin(PI*u)-.045*u);x,y,z=np.broadcast_arrays(x,y,z);p=np.stack([x,y,z],-1);n=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)));n*=np.where(n[...,0,None]*d<0,-1,1);uv=np.stack(np.broadcast_arrays(u,t),-1);j=np.tile([J['head'],J['jaw'],0,0],((nv+1)*(nu+1),1));ww=np.broadcast_to(t,(nv+1,nu+1)).ravel();w=np.stack([1-ww,ww,np.zeros_like(ww),np.zeros_like(ww)],1);pig=np.tile([.41,.34,.32],(len(w),1));add('mouth',p.reshape(-1,3),n.reshape(-1,3),uv.reshape(-1,2),j,w,grid(nv,nu),linear(pig))
 # Recessed eyes, with iris and pupil on the globe surface rather than two hovering spheres.
 for s,d,p,view in eyes:
  # The visible eye is an almond-shaped curved corneal mesh, not a protruding ball.
  # Its entire perimeter is embedded beneath the sculpted upper/lower eyelid.
  U=unit(np.cross([0.,1.,0.],view));H=unit(np.cross(view,U));nr,na=(22,76) if hd else (14,48);r=np.linspace(0,1,nr+1)[:,None];a=np.linspace(0,2*PI,na+1)[None,:];x=.108*r*np.cos(a);y=.051*r*np.sin(a)*(1-.24*abs(np.cos(a)));z=.048*(1-r*r)-.050;z=np.broadcast_to(z,x.shape);v=p[None,None,:]+U*x[...,None]+H*y[...,None]+view*z[...,None];normal=unit(view[None,None,:]+U*x[...,None]*3.2+H*y[...,None]*5.);uv=np.stack(np.broadcast_arrays((np.cos(a)*r+1)*.5,(np.sin(a)*r+1)*.5),-1);iris_r=np.sqrt((x/.067)**2+(y/.062)**2);theta=np.arctan2(y,x);iris=np.stack([.47+.09*np.sin(theta*31),.30+.07*np.sin(theta*31),.12+.025*np.sin(theta*31)],-1);rim=smooth(.78,1.08,iris_r);base=iris*(1-rim[...,None])+np.array([.078,.051,.032])*rim[...,None];pup=1-smooth(.34,.44,iris_r);base=base*(1-pup[...,None])+np.array([.016,.013,.010])*pup[...,None];j,w=rigid('eye_'+s,v.size//3);add('eye',v.reshape(-1,3),normal.reshape(-1,3),uv.reshape(-1,2),j,w,grid(nr,na),linear(base.reshape(-1,3)))
  # Curved saber canines, rooted into the side of the upper jaw. Slight left/right asymmetry.
  x=d*.342;L=.91 if d==1 else .86;curved('ivory',(x,2.57,3.035),(d*.46,2.24,3.23),(d*.365,2.57-L,3.26),.121,.116,'head',hd,2+d)
  for i in range(1,5):
   p=rest[J[f'fore_tip{i}_{s}']];curved('claw',p+[0,.095,-.17],p+[d*.015,.13,.12],p+[d*.035,-.143,.25],.118,.109,f'fore_tip{i}_{s}',hd,50+i+d)
   p=rest[J[f'hind_tip{i}_{s}']];curved('claw',p+[0,.058,-.14],p+[d*.012,.095,.10],p+[d*.025,-.075,.23],.081,.078,f'hind_tip{i}_{s}',hd,60+i+d)
  p=rest[J['fore_thumb_'+s]];curved('claw',p+[0,.02,-.08],p+[d*-.08,.03,.12],p+[d*-.12,-.12,.27],.096,.085,'fore_thumb_'+s,hd,75+d)
 # Varied incisors, lower small canines and rear teeth; all anchored in their gums.
 for i,x in enumerate(np.linspace(-.245,.245,8)):
  z=3.18-.19*(abs(x)/.25)**1.5;L=.097+rng.uniform(.0,.045);curved('ivory',(x,2.543,z),(x,2.49,z+.02),(x,2.543-L,z+.029),.035,.039,'head',hd,90+i);curved('ivory',(x*.91,2.392,z-.015),(x*.91,2.442,z),(x*.91,2.392+L*.64,z+.003),.027,.031,'jaw',hd,110+i)
 for s,d in [('l',1),('r',-1)]:
  for i,z in enumerate([2.88,2.76,2.66]):
   curved('ivory',(d*.29,2.52,z),(d*.29,2.47,z),(d*.26,2.42,z+.01),.045,.049,'head',hd,130+i+d)
 print('geometry complete',flush=True)
# Offline 60-Hz motion timing; action binding/collision will be integrated after art approval.
ATT={'charge':(194,[(48,108)]),'slam':(178,[(68,88)]),'hook_l':(146,[(42,62)]),'hook_r':(146,[(42,62)]),'double_slam':(224,[(56,76),(115,135)]),'thunder_burst':(232,[(85,105)]),'jump':(212,[(87,108)])}
CLIPS={'idle':180,'walk':84,'trot':58,'sprint':44,'turn_l':84,'turn_r':84,'roar':144,'thunder_charge':210,'rear_up':130,'land':94,'exhausted':180,**{n:d for n,(d,_) in ATT.items()},'fall_l':136,'fall_r':136,'rise':136,'flinch_head':60,'flinch_body':56,'sleep_enter':144,'sleep':180,'sleep_exit':144,'stun':144,'paralysis':144,'trap':180,'capture':140,'death':198,'break_arm_l':80,'break_arm_r':80,'break_back':84,'break_fang':78}
# Kari v0.86.0（Claude）: 戦闘へつなぐために足した動き。形・絵・骨・これまでの 35 の動きは変えない
ATT.update({'pound_l':(152,[(46,62)]),'pound_r':(152,[(46,62)]),'backhand_l':(156,[(40,60)]),'backhand_r':(156,[(40,60)]),'bite':(130,[(34,48)]),'tackle':(176,[(46,84)]),'thunder_slam':(236,[(78,98)]),'shock_l':(184,[(62,82)]),'shock_r':(184,[(62,82)])})
CLIPS.update({n:d for n,(d,_) in ATT.items()});CLIPS.update(limp=96,pivot_l=108,pivot_r=108,retreat=100,topple=196)
LOOP={'idle','walk','trot','sprint','exhausted','sleep','stun','paralysis','trap','limp'}
def rot(x=0,y=0,z=0):return R.from_euler('xyz',[x,y,z]).as_quat()
def align(a,b):
 a=unit(a);b=unit(b);v=np.cross(a,b);c=np.clip(a@b,-1,1)
 if np.linalg.norm(v)<1e-8:
  if c>0:return ID.copy()
  axis=unit(np.cross(a,[1,0,0]));axis=unit(np.cross(a,[0,1,0])) if np.linalg.norm(axis)<.3 else axis;return R.from_rotvec(axis*PI).as_quat()
 return R.from_rotvec(unit(v)*np.arccos(c)).as_quat()
def mul(a,b):return (R.from_quat(a)*R.from_quat(b)).as_quat()
def inv(a):return R.from_quat(a).inv().as_quat()
def pose(name,t,D):
 p=t/D;ph=2*PI*p;q=np.tile(ID,(len(B),1));tr=np.array([v-(rest[pa] if pa>=0 else 0) for _,pa,v in B]);
 def put(n,x=0,y=0,z=0):q[J[n]]=rot(x,y,z)
 def env(a,b,c,d):return float(smooth(a,b,t)*(1-smooth(c,d,t)))
 gait=0.;yaw=0.;roll=0.;pitch=.015*np.sin(ph);head=.021*np.sin(ph);jaw=.060;raise0=0.;crouch=0.;lifts={'l':0.,'r':0.};forward={'l':0.,'r':0.};side={'l':0.,'r':0.};lunge=0.;flight=0.
 if name in ('walk','trot','sprint','turn_l','turn_r','limp','pivot_l','pivot_r'):
  gait={'walk':.72,'trot':1.,'sprint':1.36,'turn_l':.52,'turn_r':.52,'limp':.50,'pivot_l':.60,'pivot_r':.60}[name];pitch=.034*np.sin(ph*2);roll=.035*np.sin(ph);yaw=.05*np.sin(ph);head=-pitch*.7
  if name=='limp':dip=max(0.,np.sin(ph+PI*.77));crouch=.10+.09*dip;roll=.035*np.sin(ph)-.07*dip;head=.16+.05*dip;jaw=.14
 if name in ('roar','thunder_charge','rear_up'):
  v=env(0,D*.22,D*.73,D);raise0=.045*v;pitch=-.025*v;head=-.09*v;jaw=.43*v+.06;roll=.025*v*np.sin(ph)
  if name=='rear_up':raise0=.72*v;pitch=-.58*v;lifts={'l':.54*v,'r':.54*v}
 if name in ATT:
  wins=ATT[name][1];s=wins[0][0];e=wins[-1][1];v=max(env(max(0,a-18),a,b,b+16) for a,b in wins);prep=env(0,15,s-10,s);recovery=env(e+10,min(D-14,e+28),D-12,D-1);jaw=.23*prep+.27*v+.04
  if name=='charge':pitch=.23*v;head=.23*v;gait=1.35*env(10,35,105,128);crouch=.23*v
  elif name in ('slam','double_slam','thunder_burst','thunder_slam'):
   hi=1.5 if name=='thunder_slam' else 1.;raise0=.42*hi*prep;pitch=-.30*hi*prep+.18*v;head=-.17*prep+.22*v;lifts={'l':.80*prep,'r':.80*prep};forward={'l':.35*v,'r':.35*v}
  elif name.startswith('hook'):
   a=name[-1];d=1 if a=='l' else -1;roll=-d*.13*prep+d*.18*v;yaw=d*.19*prep-d*.30*v;lifts[a]=.75*prep+.26*v;forward[a]=.32*v;head=.15*v
  elif name.startswith(('pound','shock')):
   a=name[-1];d=1 if a=='l' else -1;big=name.startswith('shock');raise0=(.26 if big else .14)*prep;roll=-d*.10*prep+d*.13*v;yaw=d*.09*prep-d*.12*v;pitch=-(.20 if big else .12)*prep+.21*v;lifts[a]=(1.25 if big else 1.0)*prep;forward[a]=.08*prep+(.42 if big else .58)*v;side[a]=-.10*v;head=-.07*prep+.20*v
  elif name.startswith('backhand'):
   a=name[-1];d=1 if a=='l' else -1;roll=d*.10*prep-d*.14*v;yaw=-d*.22*prep+d*.62*v;pitch=.05*v;lifts[a]=.55*prep+.78*v;forward[a]=.25*prep-1.55*v;side[a]=-.30*prep+.95*v;head=.10*v
  elif name=='bite':lunge=-.22*prep+.78*v;pitch=-.05*prep+.13*v;head=-.20*prep+.16*v;crouch=.06*prep+.20*v;jaw=.52*prep*(1-v)+.05
  elif name=='tackle':gait=1.25*env(8,26,80,98);roll=-.17*v;yaw=.26*v;pitch=.15*v;head=.12*v;crouch=.24*v;lunge=.20*v;jaw=.10
  elif name=='jump':flight=.94*env(32,62,90,123);pitch=-.22*prep+.16*v;lifts={'l':.26*flight,'r':.26*flight};forward={'l':.30*v,'r':.30*v}
  crouch=max(crouch,.32*recovery);pitch=(1-recovery)*pitch+.16*recovery;head=(1-recovery)*head+.18*recovery;gait*=1-recovery;roll*=1-recovery;yaw*=1-recovery;jaw*=1-recovery
 if name in ('exhausted','sleep_enter','sleep','sleep_exit','fall_l','fall_r','rise','stun','death','capture','topple'):
  v=env(0,D*.20,D*.74,D*.97) if name=='topple' else 1. if name in ('sleep','stun') else 1-smooth(0,D*.80,t) if name in ('rise','sleep_exit') else env(0,D*.24,D*.80,D) if name=='exhausted' else smooth(0,D*.45,t);crouch=(.53 if name=='exhausted' else .92)*v;pitch=.15*v;head=.31*v;jaw=.10*v;roll=(.60 if name in ('fall_l','topple') else -.60 if name=='fall_r' else .20 if name in ('death','stun','rise') else .06)*v
 if name.startswith(('flinch','break')):
  v=np.sin(PI*p);head=-.18*v;roll=.12*v*np.sin(ph);crouch=.16*v
 if name in ('paralysis','trap'):head=.035*np.sin(ph*8);roll=.025*np.sin(ph*8);jaw=.12
 if name=='retreat':flight=.46*env(12,28,36,58);crouch=.24*env(0,9,13,24)+.30*env(52,62,78,98);pitch=-.10*env(10,26,34,56)+.08*env(54,64,80,98);lifts={'l':.20*env(12,28,36,58),'r':.20*env(12,28,36,58)};head=.06
 if name=='land':flight=.75*(1-smooth(0,D*.5,t));crouch=.27*env(10,30,D*.65,D)
 height=raise0-crouch+flight+.015*np.sin(ph)+.035*abs(gait)*np.sin(ph*2);tr[J['body'],1]+=height;tr[J['body'],2]+=lunge;put('body',pitch,yaw*.22,roll);put('spine_01',-.04*pitch);put('chest',pitch*.19,yaw*.55,roll*.20);put('neck',head*.48,-yaw*.12);put('head',head*.52,-yaw*.10);put('jaw',jaw);put('tongue',jaw*.12);put('pelvis',-.05*pitch,-yaw*.22);put('tail_01',.07*np.sin(ph)*(.4+gait),.08*np.sin(ph));put('tail_02',.04*np.sin(ph-.3),.10*np.sin(ph-.3));put('tail_03',.03*np.sin(ph-.6),.07*np.sin(ph-.6))
 def worlds():
  out=[]
  for i,(_,pa,_) in enumerate(B):
   m=np.eye(4);m[:3,:3]=R.from_quat(q[i]).as_matrix();m[:3,3]=tr[i];out.append(out[pa]@m if pa>=0 else m)
  return out
 for s,d in [('l',1),('r',-1)]:
  for limb in ('fore','hind'):
   fore=limb=='fore';names=('fore_upper','fore_elbow','fore_wrist') if fore else ('hind_hip','hind_knee','hind_hock');a,k,e=[J[n+'_'+s] for n in names];pa=B[a][1];wp=worlds()[pa];phi=ph+(0 if s=='l' else PI)+(0 if fore else PI*.77);lift=max(0,np.sin(phi))*.24*abs(gait)+(lifts[s] if fore else 0);stride=(.47 if fore else .40)*gait*np.cos(phi)+(forward[s] if fore else 0);target=rest[e]+np.array([d*side[s] if fore else 0,lift+flight,stride]);target=rest[pa]+wp[:3,:3].T@(target-wp[:3,3]);hip=rest[a];knee=rest[k];end=rest[e];v=target-hip;L1=np.linalg.norm(knee-hip);L2=np.linalg.norm(end-knee);length=np.clip(np.linalg.norm(v),abs(L1-L2)+.004,L1+L2-.003);axis=unit(v);pole=unit(knee-hip-axis*((knee-hip)@axis));X=(L1*L1-L2*L2+length*length)/(2*length);K=hip+axis*X+pole*np.sqrt(max(0,L1*L1-X*X));E=hip+axis*length;q[a]=align(knee-hip,K-hip);wr=align(end-knee,E-K);q[k]=mul(inv(q[a]),wr);q[e]=inv(mul(R.from_matrix(wp[:3,:3]).as_quat(),wr));put(limb+'_palm_'+s,.12*lift)
   for i in range(1,5):put(f'{limb}_digit{i}_{s}',-.10*lift);put(f'{limb}_tip{i}_{s}',.13*lift)
  for i in range(1,5):put(f'mane_{i}_{s}',.02*np.sin(ph-i*.3),0,d*.027*np.sin(ph+i*.2))
  put('ear_'+s,0,0,d*.018*np.sin(ph))
 return q,tr
class GLB:
 def __init__(self):self.buf=bytearray();self.views=[];self.acc=[]
 def view(self,x,target=None):
  self.buf.extend(b'\0'*((-len(self.buf))%4));x=x if isinstance(x,bytes) else np.ascontiguousarray(x).tobytes();v={'buffer':0,'byteOffset':len(self.buf),'byteLength':len(x)};self.buf.extend(x)
  if target:v['target']=target
  self.views.append(v);return len(self.views)-1
 def accessor(self,x,typ,ctype=5126,target=None,bounds=False):
  x=np.asarray(x,dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[ctype]);a={'bufferView':self.view(x,target),'componentType':ctype,'count':len(x),'type':typ}
  if bounds:a.update(min=np.min(x,axis=0).reshape(-1).tolist(),max=np.max(x,axis=0).reshape(-1).tolist())
  self.acc.append(a);return len(self.acc)-1
def build(hd,out):
 M.clear();geometry(hd);out.mkdir(parents=True,exist_ok=True);tex=out/('textures_hd' if hd else 'textures_game');maps=bake(tex,hd);bake_cards(tex,hd);g=GLB();mats=[];images=[];textures=[];prims=[];stats={}
 def texture(path):images.append({'bufferView':g.view(path.read_bytes()),'mimeType':'image/jpeg' if path.suffix=='.jpg' else 'image/png','name':path.stem});textures.append({'source':len(images)-1,'sampler':0});return len(textures)-1
 for name in [*PROFILES,'eye','card_dark','card_mane']:
  parts=M.pop(name);m={'name':name,'doubleSided':name.startswith(('fur','card_')),'pbrMetallicRoughness':{'metallicFactor':0,'roughnessFactor':.6}};pm=m['pbrMetallicRoughness']
  if name in PROFILES:
   pm.update(baseColorTexture={'index':texture(tex/f'{name}_basecolor.jpg')},metallicRoughnessTexture={'index':texture(tex/f'{name}_orm.png')},roughnessFactor=1);m['normalTexture']={'index':texture(tex/f'{name}_normal.png'),'scale':.45 if name.startswith('fur') else .68 if name in ('rock','skin','arm_skin') else .32};m['occlusionTexture']={'index':pm['metallicRoughnessTexture']['index'],'strength':.58};m['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':PROFILES[name][3],'clearcoatRoughnessFactor':.23 if name=='crystal' else .40}};m['extras']=maps[name]
   if name=='crystal':
    m['emissiveTexture']={'index':texture(tex/'crystal_emission.png')};m['emissiveFactor']=[.42,.28,.12];m['extensions'].update({'KHR_materials_transmission':{'transmissionFactor':.35},'KHR_materials_ior':{'ior':1.53},'KHR_materials_volume':{'thicknessFactor':.23,'attenuationColor':[1.,.63,.24],'attenuationDistance':.9}})
  elif name.startswith('card_'):
   pm.update(baseColorTexture={'index':texture(tex/(name+'.png'))},roughnessFactor=.83);m.update(alphaMode='MASK',alphaCutoff=.20,doubleSided=True)
  else:pm.update(baseColorFactor=[1,1,1,1],roughnessFactor=.20);m['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':.43,'clearcoatRoughnessFactor':.16}}
  mi=len(mats);mats.append(m);a={k:np.concatenate(v) for k,v in parts.items()};del parts;stats[name]={'vertices':len(a['p']),'triangles':len(a['f'])};at={'POSITION':g.accessor(a['p'],'VEC3',target=34962,bounds=True),'NORMAL':g.accessor(a['n'],'VEC3',target=34962),'TEXCOORD_0':g.accessor(a['uv'],'VEC2',target=34962),'JOINTS_0':g.accessor(a['j'],'VEC4',5123,target=34962),'WEIGHTS_0':g.accessor(a['w'],'VEC4',target=34962),'COLOR_0':g.accessor(a['c'],'VEC3',target=34962)};prims.append({'attributes':at,'indices':g.accessor(a['f'].ravel(),'SCALAR',5125,target=34963),'material':mi});del a
 nodes=[];ib=[]
 for i,(n,pa,p) in enumerate(B):
  node={'name':n,'translation':(p-(rest[pa] if pa>=0 else 0)).tolist()};ch=[j for j,x in enumerate(B) if x[1]==i]
  if ch:node['children']=ch
  nodes.append(node);m=np.eye(4);m[:3,3]=-p;ib.append(m.T.ravel())
 nodes.append({'name':'Borgam_mesh','mesh':0,'skin':0});nodes.append({'name':'Borgam_size','children':[0,len(B)],'scale':[1.04,1.04,1.12]});skin={'name':'Borgam_rig','joints':list(range(len(B))),'skeleton':0,'inverseBindMatrices':g.accessor(ib,'MAT4')};animations=[]
 for name,D in CLIPS.items():
  ts=np.unique(np.r_[np.arange(0,D,6),D,[v for x in ATT.get(name,(0,[]))[1] for v in x]]);pp=[pose(name,t,D) for t in ts];q=np.array([x[0] for x in pp]);tr=np.array([x[1] for x in pp]);ti=g.accessor(ts/60,'SCALAR',bounds=True);sam=[];ch=[]
  if name in LOOP:q[-1]=q[0];tr[-1]=tr[0]
  def channel(i,path,a,typ):sam.append({'input':ti,'output':g.accessor(a,typ),'interpolation':'LINEAR'});ch.append({'sampler':len(sam)-1,'target':{'node':i,'path':path}})
  for i in range(len(B)):
   a=q[:,i].copy()
   if np.max(abs(a-ID))>1e-7:
    for k in range(1,len(a)):
     if a[k]@a[k-1]<0:a[k]*=-1
    channel(i,'rotation',a,'VEC4')
   bind=np.array(nodes[i]['translation']);v=tr[:,i]
   if np.max(abs(v-bind))>1e-7:channel(i,'translation',v,'VEC3')
  animations.append({'name':'bg_'+name,'samplers':sam,'channels':ch,'extras':{'durationTicks':D,'loop':name in LOOP,'hitWindows':ATT.get(name,(0,[]))[1]}})
 doc={'asset':{'version':'2.0','generator':'Kari Borgam V2 Blender-cut mineral and layered groom'},'extensionsUsed':['KHR_materials_clearcoat','KHR_materials_transmission','KHR_materials_ior','KHR_materials_volume'],'scene':0,'scenes':[{'nodes':[len(B)+1]}],'nodes':nodes,'skins':[skin],'meshes':[{'name':'Borgam','primitives':prims}],'materials':mats,'textures':textures,'images':images,'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'animations':animations,'bufferViews':g.views,'accessors':g.acc,'buffers':[{'byteLength':len(g.buf)}],'extras':{'monsterId':'monster.borgam','sculptDesign':'borgam-blender-groom-v2','materialDesign':'borgam-reference-projection-v2','quality':'master' if hd else 'game','sourceSha256':digest(),'stats':stats,'materialMaps':maps,'chargeMaterials':['crystal'],'breakNodes':[n for n in J if 'crystal' in n],'coordinates':'Y up, +Z forward, metres'}}
 j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);g.buf.extend(b'\0'*((-len(g.buf))%4));name='master' if hd else 'game';f=out/('borgam_'+name+'.glb')
 with f.open('wb') as h:h.write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(g.buf)));h.write(struct.pack('<I4s',len(j),b'JSON'));h.write(j);h.write(struct.pack('<I4s',len(g.buf),b'BIN\0'));h.write(g.buf)
 result={'quality':name,'triangles':sum(x['triangles'] for x in stats.values()),'vertices':sum(x['vertices'] for x in stats.values()),'joints':len(B),'clips':len(animations),'bytes':f.stat().st_size,'stats':stats,'materials':list(PROFILES),'motion':[{'name':a['name'],**a['extras']} for a in animations]};(out/('manifest_'+name+'.json')).write_text(json.dumps(result,indent=2));print(json.dumps({k:result[k] for k in ('quality','triangles','vertices','joints','clips','bytes')}),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--quality',choices=['game','master'],default='game');a.add_argument('--out',type=Path,default=P.parent/'models');x=a.parse_args();build(x.quality=='master',x.out)
