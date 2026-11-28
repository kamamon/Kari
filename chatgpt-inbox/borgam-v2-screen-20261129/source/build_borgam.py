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
from v2_materials import PROFILES,bake,VERSION as MAT_VERSION
P=Path(__file__).parent;PI=np.pi;B=[];J={};M={};ID=np.array([0.,0.,0.,1.]);rng=np.random.default_rng(19661129)
def bone(n,pa,p):J[n]=len(B);B.append((n,J[pa] if pa else -1,np.array(p,float)))
for n,pa,p in [('root',None,(0,0,0)),('body','root',(0,2.15,0)),('pelvis','body',(0,1.96,-2.25)),('spine_01','body',(0,2.35,-.96)),('chest','spine_01',(0,2.70,.82)),('neck','chest',(0,2.82,1.77)),('head','neck',(0,2.87,2.43)),('jaw','head',(0,2.50,2.40)),('nose','head',(0,2.87,3.17)),('tongue','jaw',(0,2.32,2.89)),('tail_01','pelvis',(0,1.96,-3.25)),('tail_02','tail_01',(0,1.77,-3.72)),('tail_03','tail_02',(0,1.58,-4.05))]:bone(n,pa,p)
for s,d in [('l',1),('r',-1)]:
 for n,pa,p in [('fore_clavicle','chest',(d*.81,2.63,.94)),('fore_upper','fore_clavicle',(d*1.22,2.48,1.13)),('fore_elbow','fore_upper',(d*1.78,1.52,1.65)),('fore_wrist','fore_elbow',(d*1.82,.48,2.52)),('fore_palm','fore_wrist',(d*1.84,.24,2.80)),('hind_hip','pelvis',(d*.75,1.84,-2.24)),('hind_knee','hind_hip',(d*1.02,1.06,-1.84)),('hind_hock','hind_knee',(d*1.10,.45,-2.80)),('hind_palm','hind_hock',(d*1.13,.21,-2.64))]:bone(n+'_'+s,pa if pa in ('chest','pelvis') else pa+'_'+s,p)
 for limb,xx,zz,y,step in [('fore',1.84,2.94,.24,.285),('hind',1.13,-2.59,.19,.190)]:
  for i in range(4):
   x=d*(xx+(i-1.5)*step);z=zz+.20-.075*abs(i-1.5);bone(f'{limb}_digit{i+1}_{s}',f'{limb}_palm_{s}',(x,y,z));bone(f'{limb}_tip{i+1}_{s}',f'{limb}_digit{i+1}_{s}',(x+d*.022*(i-1.5),y-.075,z+(.34 if limb=='fore' else .27)))
 bone('fore_thumb_'+s,'fore_palm_'+s,(d*1.20,.34,2.86));bone('eye_'+s,'head',(d*.43,2.99,2.99));bone('ear_'+s,'head',(d*.67,3.21,2.24));
 for i in range(4):bone(f'mane_{i+1}_{s}','head' if i<2 else 'neck',(d*(.39+.18*(i%2)),3.02-i*.16,2.46-i*.26))
 for i in range(3):bone(f'arm_crystal_{i+1}_{s}','fore_elbow_'+s,(d*1.88,1.69-.35*i,1.57+.29*i))
 for i in range(2):bone(f'shoulder_crystal_{i+1}_{s}','fore_upper_'+s,(d*(.99+.36*i),3.12-i*.18,.91+i*.22))
for i in range(5):bone(f'back_crystal_{i+1}','chest' if i<2 else 'spine_01',(0,3.04-.11*i,.97-.73*i))
rest=np.array([x[2] for x in B]);
def digest():
 h=hashlib.sha256()
 for f in [P/'build_borgam.py',P/'volume.py',P/'make_materials.py',P/'v2_materials.py']+sorted((P/'material_source').glob('*')):h.update(f.name.encode());h.update(f.read_bytes())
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
   front=limb=='fore';mask=(d*x>.22)&(y<3.05)&((z>.40)&(z<3.70) if front else (z<-.75)&(z>-3.85));ii=np.flatnonzero(mask)
   if len(ii)==0:continue
   q=p[ii];bn=lambda n:limb+'_'+n+'_'+s;prefix=[bn(n) for n in (('clavicle','upper','elbow','wrist','palm') if front else ('hip','knee','hock','palm'))];paths=[prefix+[bn('digit'+str(i)),bn('tip'+str(i))] for i in range(1,5)];jj,ww=chain(q,paths);xx=np.abs(q[:,0]);yy=q[:,1];zz=q[:,2];f0=1-smooth(1.0,2.72,yy);s0=smooth(.77,1.48 if front else 1.10,xx);a=np.maximum(f0,s0)*((smooth(.42,.96,zz)) if front else (1-smooth(-1.20,-.75,zz)));a=np.clip(a,0,1);k=a>blend[ii];i=ii[k];blend[i]=a[k];j2[i]=jj[k];w2[i]=ww[k]
 # Facial tissues never borrow limb bones.
 blend[(z>1.80)&(y>2.10)&(np.abs(x)<.95)]=0
 jj=np.concatenate([j,j2],1);ww=np.concatenate([w*(1-blend[:,None]),w2*blend[:,None]],1)
 # A nail bed is a true finger pad. Its skin and curved nail share exactly the same tip transform.
 for side,d in [('l',1),('r',-1)]:
  for limb in ('fore','hind'):
   fore=limb=='fore';bn=lambda k:limb+'_'+k+'_'+side;palm=rest[J[bn('palm')]];mask=(x*d>.55)&(y<(.68 if fore else .46))&(abs(z-palm[2])<.93);ii=np.flatnonzero(mask)
   if not len(ii):continue
   vv=p[ii];tips=np.array([J[bn('tip'+str(i))] for i in range(1,5)]);digits=np.array([J[bn('digit'+str(i))] for i in range(1,5)]);best=np.argmin(abs(vv[:,0,None]-rest[tips,0]),axis=1);tip=tips[best];dig=digits[best];zz=vv[:,2];u=smooth(palm[2]-.05,rest[dig,2]+.03,zz);v=smooth(rest[dig,2]+.055,rest[tip,2]-.135,zz);wt=np.stack([1-u,u*(1-v),u*v,np.zeros_like(u)],1);bones=np.stack([np.full(len(ii),J[bn('palm')]),dig,tip,np.zeros(len(ii),int)],1)
   # The broad palm still bends softly at the wrist; the nail base itself is rigid to its tip.
   fully=zz>rest[tip,2]-.12;wt[fully]=[0.,0.,1.,0.];mix=1-smooth(.50 if fore else .35,.68 if fore else .46,vv[:,1]);near=mix>.45;idx=ii[near];jj[idx]=bones[near];ww[idx]=wt[near]
   if fore:
    thumb=rest[J['fore_thumb_'+side]];isthumb=(abs(vv[:,0]-thumb[0])<.21)&(abs(vv[:,2]-thumb[2])<.30)&(vv[:,1]<.48);it=ii[isthumb];jj[it]=[J['fore_thumb_'+side],0,0,0];ww[it]=[1.,0.,0.,0.]
 return jj,ww/ww.sum(1,keepdims=True)
def grid(nv,nu):
 a=(np.arange(nv)[:,None]*(nu+1)+np.arange(nu)[None,:]).ravel();b=a+nu+1;return np.stack([np.stack([a,a+1,b],1),np.stack([a+1,b+1,b],1)],1).reshape(-1,3)
def atlas_uv(uv,cell):
 uv=np.asarray(uv,np.float32).copy();uv=np.clip(uv,0,1)*.96+.02;uv[:,0]=(uv[:,0]+cell%2)*.5;uv[:,1]=(uv[:,1]+cell//2)*.5;return uv

def ell_mesh(mat,c,r,bn,hd,uvscale=1.,pigment=None):
 nv,nu=(48,72) if hd else (24,36);t=np.linspace(0,PI,nv+1)[:,None];a=np.linspace(0,2*PI,nu+1)[None,:];d=np.stack(np.broadcast_arrays(np.sin(t)*np.cos(a),np.cos(t),np.sin(t)*np.sin(a)),-1);p=(np.asarray(c)+d*np.asarray(r)).reshape(-1,3);n=unit(d/np.asarray(r)).reshape(-1,3);uv=np.stack(np.broadcast_arrays(a/(2*PI)*uvscale,t/PI*uvscale),-1).reshape(-1,2);j,w=rigid(bn,len(p));col=None if pigment is None else linear(np.broadcast_to(pigment,p.shape).copy());add(mat,p,n,uv,j,w,grid(nv,nu),col)
def curved(mat,a,b,c,width,depth,bn,hd,seed=0):
 a,b,c=map(lambda p:np.array(p,float),(a,b,c));nv,nu=(44,24) if hd else (20,12);t=np.linspace(0,1,nv+1)[:,None];phi=np.linspace(0,2*PI,nu+1)[None,:];p0=(1-t)**2*a+2*t*(1-t)*b+t*t*c;D=unit(2*(1-t)*(b-a)+2*t*(c-b));W=unit(np.cross(D,[0.,0,1.]));bad=np.linalg.norm(W,axis=1)<.2;W[bad]=unit(np.cross(D[bad],[1.,0,0.]));N=unit(np.cross(D,W));f=(1-t)**.65*.98+.015;r=width*f*(1+.045*np.sin(t*14+seed));s=depth*f;rad=W[:,None,:]*np.cos(phi)[...,None]+N[:,None,:]*np.sin(phi)[...,None];p=p0[:,None,:]+W[:,None,:]*(r*np.cos(phi))[...,None]+N[:,None,:]*(s*np.sin(phi))[...,None];n=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)));n*=np.where((n*rad).sum(2,keepdims=True)<0,-1,1);uv=np.stack(np.broadcast_arrays(phi/(2*PI),t),-1).reshape(-1,2);p=p.reshape(-1,3);n=n.reshape(-1,3);j,w=rigid(bn,len(p));f=grid(nv,nu);base=.86+.14*uv[:,1];uv=atlas_uv(uv,seed%4);col=linear(np.tile(base[:,None],(1,3)));add(mat,p,n,uv,j,w,f,col)
def face_mesh(V,hd,jaw=False):
 p,n,f=V.mesh(sub=hd);j,w=rigid('jaw',len(p)) if jaw else weights(p);x,y,z=p.T;cent=p[f].mean(1);fn=n[f].mean(1);a,b,c=cent.T
 # Separate exposed anatomical skin from fur coat, with irregular transition edges.
 face=(c>2.57)&(b>2.19)&(np.abs(a)<.61+.028*np.sin(b*27+c*20))&(fn[:,2]>.01);head=(c>1.33)&(b>1.90)&(np.abs(a)<1.22);mane=head|((b>2.60)&(c>-.62)&(np.abs(a)<1.51));palms=(b<.70)&(np.abs(a)>.68)&((c>2.10)|(c<-1.85));tag=np.zeros(len(f),np.uint8);tag[mane]=1;tag[face]=2;tag[palms]=3
 if jaw:tag[:]=2
 rgb=np.tile((.94+.025*np.sin(z*3.1+y*2.5)+.021*np.cos(x*4.8+z*2.2))[:,None],(1,3))
 for cc,rr in getattr(V,'recesses',[]):rgb*= (.24+.76*smooth(.40,1.50,(((p-cc)/rr)**2).sum(1)))[:,None]
 nasal=(1-smooth(.19,.32,np.abs(x)))*(1-smooth(.10,.18,np.abs(y-2.89)))*smooth(3.05,3.25,z);rgb*= (1-.55*nasal)[:,None]
 if jaw:rgb*=.70
 else:
  # Smaller dark rhinarium and softer grey-brown brow; no hard region tint seams.
  mask=(1-smooth(.17,.28,np.abs(x)))*(1-smooth(.085,.157,np.abs(y-2.875)))*smooth(3.12,3.27,z);rgb*=1-.39*mask[:,None]
  lip=(1-smooth(.0,.13,np.abs(y-2.54)))*smooth(2.72,3.10,z);rgb*=1-.30*lip[:,None]
 color=linear(rgb)
 for i,mat in enumerate(['fur_dark','fur_mane','skin','arm_skin']):
  ff=f[tag==i]
  if not len(ff):continue
  local=cent[tag==i];nn=fn[tag==i]
  if i==2:
   # Same continuous tile on brow, muzzle and jaw. All color transitions are anatomical vertex pigment.
   ids,iv=np.unique(ff.ravel(),return_inverse=True);pv=p[ids];uv=np.stack([pv[:,0]/.36,(pv[:,1]+.30*pv[:,2])/.31],1);add(mat,pv,n[ids],uv,j[ids],w[ids],iv.reshape(-1,3),color[ids]);
  elif i==3:
   dom=np.argmax(abs(nn),axis=1)
   for axis in range(3):
    gg=ff[dom==axis]
    if len(gg):
     ids,iv=np.unique(gg.ravel(),return_inverse=True);uv=p[ids][:,[k for k in range(3) if k!=axis]]/.66;add(mat,p[ids],n[ids],uv,j[ids],w[ids],iv.reshape(-1,3),color[ids])
  else:
   ids,iv=np.unique(ff.ravel(),return_inverse=True);pv=p[ids];uv=np.stack([np.arctan2(pv[:,0],pv[:,1]-2.08)/1.1,-pv[:,2]/1.02],1) if i==0 else np.stack([np.abs(pv[:,0])/.83,-pv[:,1]/1.02],1);add(mat,pv,n[ids],uv,j[ids],w[ids],iv.reshape(-1,3),color[ids]*(.74 if i==1 else .84))
 print('skin',len(f),'jaw' if jaw else 'trunk',flush=True)
 fur(p,n,f,tag,hd,jaw)

def fur(p,n,f,tag,hd,jaw=False):
 """Strand-cutout grooming with broad clumps and varied root/tip curvature.
 Root weights are shared by the whole card; no rigid fur that slides off its parent.
 """
 cr=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]);areas=np.linalg.norm(cr,axis=1)*.5;cent=p[f].mean(1)
 groups=[(2,'fur_card_mane',1600 if hd else 540)] if jaw else [(0,'fur_card_dark',18000 if hd else 5200),(1,'fur_card_mane',12500 if hd else 3700),(2,'fur_card_mane',4200 if hd else 1400)]
 for kind,mat,count in groups:
  ids=np.flatnonzero(tag==kind)
  if kind==2:
   a,b,c=cent[ids].T
   if jaw:keep=(b<2.28)&(n[f[ids]].mean(1)[:,1]<.43)
   else:keep=(b>2.48)&((abs(a)>.44)|(b>3.17)|(b<2.72))&~((abs(a)<.41)&(b>2.61)&(b<3.15))
   ids=ids[keep]
  if not len(ids):continue
  prob=areas[ids];prob/=prob.sum();tri=f[rng.choice(ids,size=count,p=prob)];a=np.sqrt(rng.random(count));b=rng.random(count);bw=np.stack([1-a,a*(1-b),a*b],1);root=(p[tri]*bw[...,None]).sum(1);N=unit((n[tri]*bw[...,None]).sum(1));x,y,z=root.T;side=np.where(x>=0,1.,-1.)
  # Coherent regional flow rather than thousands of unrelated uniform needles.
  clump=.5+.5*np.sin(x*11.7+z*8.3+y*5.2)*np.cos(z*9.8-y*8.5)
  if jaw:
   D=np.stack([side*.22,-.95*np.ones(count),.10*np.ones(count)],1);L=rng.uniform(.08,.25,count);width=rng.uniform(.026,.055,count)
  elif kind==2:
   D=np.stack([side*.76,-.56+.22*(y>3.05),-.40*np.ones(count)],1);L=rng.uniform(.05,.15,count);width=rng.uniform(.013,.032,count)
  elif kind==1:
   crown=smooth(2.94,3.40,y);face=smooth(1.85,2.63,z);D=np.stack([side*(.38+.38*face),-.72+1.13*crown,-.88+.20*face],1);L=rng.uniform(.24,.53,count)*(1+.36*clump)*(1+.28*crown);L*=np.where((z>2.66)&(y>3.03),.53,1.);width=rng.uniform(.037,.080,count)
  else:
   fore=(abs(x)>1.1)&(z>.65);D=np.stack([side*(.20+.17*fore),-.94+.72*smooth(2.8,3.35,y),-.61+.34*fore],1);L=rng.uniform(.14,.31,count)*(1+.36*clump)*(1+.25*fore);width=rng.uniform(.029,.068,count)
  D+=rng.normal(0,.13,(count,3));D=unit(D-N*(D*N).sum(1,keepdims=True)+N*.045);S=unit(np.cross(N,D));N=unit(np.cross(D,S));root-=N*.004;length=L[:,None];curl=rng.uniform(-.21,.21,(count,1));tip=root+D*length+N*length*(.17+.22*clump[:,None])+S*length*curl;mid=root+D*length*.42+N*length*(.29+.24*clump[:,None])-S*length*curl*.20
  nv=6 if hd else 4;nu=2;t=np.linspace(0,1,nv+1)[None,:,None];u=np.linspace(-1,1,nu+1)[None,None,:];A=root[:,None,:]*(1-t)**2+2*mid[:,None,:]*(1-t)*t+tip[:,None,:]*t*t;D0=unit(2*(1-t)*(mid-root)[:,None,:]+2*t*(tip-mid)[:,None,:]);W=unit(S[:,None,:]-D0*(S[:,None,:]*D0).sum(2,keepdims=True));NN=unit(np.cross(D0,W));# Cross-section is bent rather than a flat rectangular card.
  R0=width[:,None,None]*(.60+.42*np.sin(PI*t))*(1-t*.48);basej,basew=rigid('jaw',len(root)) if jaw else weights(root);j=np.broadcast_to(basej[:,None,None,:],(count,nv+1,nu+1,4)).reshape(-1,4);w=np.broadcast_to(basew[:,None,None,:],(count,nv+1,nu+1,4)).reshape(-1,4);uu,vv=np.broadcast_arrays((u+1)*.5,t[...,0,None]);uu=np.broadcast_to(uu,(count,nv+1,nu+1));vv=np.broadcast_to(vv,(count,nv+1,nu+1));cell=rng.integers(0,4,count);uv=np.stack([(.02+.96*uu+cell[:,None,None]%2)*.5,(.02+.96*vv+cell[:,None,None]//2)*.5],-1);tone=rng.uniform(.64,.97,(count,1,1)) if mat=='fur_card_mane' else rng.uniform(.78,1.06,(count,1,1));shade=np.clip(tone*(.66+.34*t),0,1);shade=np.broadcast_to(shade,(count,nv+1,nu+1));col=linear(np.stack([shade,shade*.99,shade*.975],-1)).reshape(-1,3);per=(nv+1)*(nu+1);faces=(grid(nv,nu)[None]+np.arange(count,dtype=np.uint32)[:,None,None]*per).reshape(-1,3)
  # Two different surfaces in close range prevent disappearance edge-on; lower density LOD uses one bent card.
  for angle in ([0.,.95] if hd else [0.]):
   ww=W*np.cos(angle)+NN*np.sin(angle);nn=unit(np.cross(D0,ww));p0=A[:,:,None,:]+ww[:,:,None,:]*(R0*u)[...,None]+nn[:,:,None,:]*(R0*(1-u*u)*.23)[...,None];# Approximate diffuse smooth normal of coat plus the local card curvature.
   normal=unit(np.broadcast_to(N[:,None,None,:],p0.shape)*.62+nn[:,:,None,:]*.38+ww[:,:,None,:]*u[...,None]*.17);p0[...,1]=np.maximum(p0[...,1],.018);add(mat,p0.reshape(-1,3),normal.reshape(-1,3),uv.reshape(-1,2),j,w,faces,col)
  print('groom',mat,count,'clumps',len(faces)*(2 if hd else 1),'triangles',flush=True)
def mineral(mat,root,direction,length,width,depth,bn,seed):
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
 xyz=pts[np.array(f)].reshape(-1,3);faces=np.arange(len(xyz),dtype=np.uint32).reshape(-1,3);normal=unit(np.cross(xyz[faces[:,1]]-xyz[faces[:,0]],xyz[faces[:,2]]-xyz[faces[:,0]]));mid=xyz[faces].mean(1);out=mid-root-N*((mid-root)@N)[:,None];normal*=np.where((normal*out).sum(1,keepdims=True)<0,-1,1);normal=np.repeat(normal,3,0);long=np.clip(((xyz-root)@N)/length,0,1);side=np.clip(.5+(xyz-root)@U/(max(width,.03)*2.1),.02,.98);uv=atlas_uv(np.stack([side,long],1),seed%4);shade=((.82+.18*long) if mat=='crystal' else (.79+.21*long))*np.repeat(r.uniform(.91,1.07,len(f)),3);shade=np.clip(shade,0,1);col=linear(np.stack([shade,shade*(.98 if mat=='crystal' else 1.),shade*(.91 if mat=='crystal' else 1.)],1));j,w=rigid(bn,len(xyz));add(mat,xyz,normal,uv,j,w,faces,col)

def geometry(hd):
 h=.027 if hd else .036;V=Volume(([-3.08,-.25,-4.65],[3.08,4.35,4.00]),h);V.recesses=[]
 # Animal anatomy: large shoulder girdle, tapered abdomen and low pelvis; all fused before triangulation.
 for c,r,k in [((0,2.22,-.15),(1.24,.98,1.86),.24),((0,2.79,.46),(1.44,.96,1.41),.23),((0,1.98,-1.58),(1.16,.86,1.39),.21),((0,1.90,-2.78),(1.00,.85,.89),.19),((0,2.74,1.48),(1.09,.82,.93),.20),((0,2.91,2.16),(.70,.64,.74),.15),((0,2.83,2.61),(.62,.49,.55),.14),((0,2.74,2.98),(.46,.245,.315),.09),((0,2.95,2.96),(.31,.24,.25),.075),((0,2.88,3.185),(.255,.132,.162),.039)]:V.ell(c,r,k)
 for s,d in [('l',1),('r',-1)]:
  q=lambda x:rest[J[x+'_'+s]]
  # Gorilla-like forearms: deep shoulder, prominent triceps, narrowing wrist, wide palm and four distinct digits.
  V.ell((d*1.10,2.63,.82),(.74,.83,.86),.22);V.segment(q('fore_upper'),q('fore_elbow'),.64,.65,.20,.23);V.ell((d*1.77,1.54,1.62),(.61,.61,.59),.15);V.segment(q('fore_elbow'),q('fore_wrist'),.65,.59,.19,.24);V.ell((d*1.81,.73,2.43),(.60,.57,.55),.16);V.ell(q('fore_palm'),(.67,.23,.48),.12)
  for i in range(1,5):V.segment(q('fore_digit'+str(i)),q('fore_tip'+str(i)),.154,.169,.060,.10);V.ell(q('fore_tip'+str(i))+[0,.095,-.12],(.168,.185,.237),.065);V.ell(q('fore_tip'+str(i))+[0,-.035,-.025],(.153,.111,.178),.055)
  V.ell(q('fore_thumb'),(.20,.22,.25),.09)
  V.ell((d*.71,1.75,-2.29),(.65,.70,.77),.17);V.segment(q('hind_hip'),q('hind_knee'),.51,.52,.17,.22);V.ell(q('hind_knee'),(.40,.43,.43),.11);V.segment(q('hind_knee'),q('hind_hock'),.35,.38,.13,.17);V.ell(q('hind_palm'),(.49,.20,.48),.11)
  for i in range(1,5):V.segment(q('hind_digit'+str(i)),q('hind_tip'+str(i)),.112,.119,.055,.085);V.ell(q('hind_tip'+str(i))+[0,.048,-.075],(.12,.12,.15),.045)
  # Zygomatic arch, heavy brow, real auricle (recessed concha).
  V.ell((d*.47,2.66,2.66),(.32,.41,.37),.11);V.ell((d*.30,3.105,2.98),(.30,.158,.255),.06);V.ell((d*.63,3.18,2.27),(.15,.17,.13),.055);V.ell((d*.70,3.20,2.36),(.085,.12,.085),.025,cut=True)
 # Short naturally tapered tail under the coat.
 V.segment(rest[J['tail_01']],rest[J['tail_02']],.25,.26,.10,.10);V.segment(rest[J['tail_02']],rest[J['tail_03']],.18,.18,.07,.08)
 # Flat sole relief is a physical surface cut, not a screen-space shadow trick.
 for iy,yy in enumerate(V.axes[1]):
  if yy<.035:V.f[:,iy,:]=np.maximum(V.f[:,iy,:],.035-yy)
 # Oral cavity: cut a continuous mouth space in the skull; lower jaw is a separate hinge mesh.
 V.ell((0,2.39,3.04),(.46,.25,.48),.045,cut=True)
 # Remove low-front skull material so the actual mouth opens without a second immobile lower jaw.
 for i,z in enumerate(V.axes[2]):
  if z<2.62:continue
  cut=(2.49-V.axes[1])[None,:]-.57*(1-smooth(2.62,2.87,z));cut=np.minimum(cut,.84-np.abs(V.axes[0])[:,None]);cut=np.minimum(cut,(V.axes[1]-1.84)[None,:]);a=V.f[:,:,i];k=.032;t=np.maximum(k-abs(a-cut),0)/k;a[:]=np.maximum(a,cut)+t*t*k*.25
 eyes=[]
 for s,d in [('l',1),('r',-1)]:
  view=unit(np.array([d*.43,.005,.90]));origin=np.array([d*.32,3.012,2.66]);p=V.surface(origin,view);assert p is not None;p=p+view*.008;U=unit(np.cross([0.,1.,0.],view));H=unit(np.cross(view,U));rr=np.array([.104,.043,.067]);V.ell(p,rr,.012,np.stack([U,H,view],1),cut=True);V.recesses.append((p,np.array([.100,.051,.10])));eyes.append((s,d,p,view))
  p=np.array([d*.105,2.868,3.306]);rr=np.array([.075,.048,.083]);V.ell(p,rr,.022,cut=True);V.recesses.append((p,rr))
 # Fit actual armour clusters to the SDF surface. No floating stones. Distinct groups for destruction.
 count=0
 for i,z in enumerate(np.linspace(1.20,-3.0,8)):
  cy=np.interp(z,[-3.0,-1.6,0,1.20],[1.90,2.08,2.62,2.79]);h0=np.interp(z,[-3.0,-1.6,0,1.20],[.37,.58,.96,.77]);bn=f'back_crystal_{min(5,i//2+1)}'
  for side in (-1,1):
   ang=side*rng.uniform(.13,.61);n=np.array([np.sin(ang),np.cos(ang),0]);p=V.surface([0,cy,z],n)
   if p is None:continue
   p=p-n*.10;axis=unit(n+np.array([side*.10,.05,-.48]));mineral('rock',p,axis,.24+rng.uniform(0,.16),.31,.32,bn,100+count);mineral('crystal',p+n*.11,axis,h0*rng.uniform(.82,1.18),rng.uniform(.13,.24),rng.uniform(.15,.24),bn,300+count);count+=1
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
    if (i+k)%3!=2:mineral('crystal',p+n*.11,ax,rng.uniform(.42,.88),rng.uniform(.14,.25),.20,bn,900+count);count+=1
  # Oversized mineral bracers along forearm surface. Fan outward/backwards; one large main plate per group.
  a=rest[J['fore_elbow_'+s]];b=rest[J['fore_wrist_'+s]]
  for i,t in enumerate(np.linspace(.04,.83,5)):
   center=a*(1-t)+b*t;bn=f'arm_crystal_{min(3,i//2+1)}_{s}'
   for k,theta in enumerate([.03,.48,.93]):
    n=unit(np.array([d*np.cos(theta),.20,np.sin(theta)*.78]));p=V.surface(center,n)
    if p is None:continue
    p-=n*.115;ax=unit(n+np.array([d*.04,.48,-.36]));mineral('rock',p,ax,rng.uniform(.21,.35),.26,.27,bn,1100+count);count+=1
    if k<2 or i%2==0:mineral('crystal',p+n*.11,ax,rng.uniform(.48,.98)*(1.12 if i<2 else .83),rng.uniform(.16,.27),rng.uniform(.15,.25),bn,1300+count);count+=1
  for i,z in enumerate([-1.92,-2.35,-2.74,-3.08]):
   n=unit(np.array([d*.88,.54,-.10]));p=V.surface([0,2.0,z],n)
   if p is not None:mineral('rock',p-n*.10,unit(n+[0,.12,-.35]),rng.uniform(.16,.29),.29,.26,'pelvis',1600+count);count+=1
 print('mineral clusters',count,flush=True)
 face_mesh(V,hd);del V
 # Lower jaw volume is articulated around the jaw hinge. Lips are not simply painted onto an orb.
 Q=Volume(([-.66,1.88,2.19],[.66,2.53,3.45]),h*.66);Q.recesses=[];Q.ell((0,2.24,2.65),(.46,.255,.40),.12);Q.ell((0,2.255,2.96),(.40,.18,.36),.10);Q.ell((0,2.27,3.10),(.34,.13,.22),.065)
 for i,y in enumerate(Q.axes[1]):
  if y>2.39:Q.f[:,i,:]=np.maximum(Q.f[:,i,:],y-2.405)
 face_mesh(Q,hd,True);del Q
 ell_mesh('mouth',(0,2.49,2.68),(.32,.17,.18),'head',hd,pigment=(.28,.20,.20));ell_mesh('mouth',(0,2.572,2.94),(.345,.075,.20),'head',hd,pigment=(.53,.41,.40));ell_mesh('mouth',(0,2.377,2.92),(.345,.055,.28),'jaw',hd,pigment=(.61,.47,.48));ell_mesh('mouth',(0,2.415,2.89),(.17,.051,.23),'tongue',hd,pigment=(.91,.85,.83))
 # Flexible oral commissures join upper cheek and lower jaw even when animated open.
 for d in (-1,1):
  nv,nu=(24,24) if hd else (12,12);t=np.linspace(0,1,nv+1)[:,None];u=np.linspace(0,1,nu+1)[None,:];z=2.46+.46*u;y=2.56-.31*t+.025*np.sin(PI*u);x=d*(.37+.065*np.sin(PI*t)*np.sin(PI*u)-.045*u);x,y,z=np.broadcast_arrays(x,y,z);p=np.stack([x,y,z],-1);n=unit(np.cross(np.gradient(p,axis=0),np.gradient(p,axis=1)));n*=np.where(n[...,0,None]*d<0,-1,1);uv=np.stack(np.broadcast_arrays(u,t),-1);j=np.tile([J['head'],J['jaw'],0,0],((nv+1)*(nu+1),1));ww=np.broadcast_to(t,(nv+1,nu+1)).ravel();w=np.stack([1-ww,ww,np.zeros_like(ww),np.zeros_like(ww)],1);pig=np.tile([.41,.34,.32],(len(w),1));add('mouth',p.reshape(-1,3),n.reshape(-1,3),uv.reshape(-1,2),j,w,grid(nv,nu),linear(pig))
 # Recessed eyes, with iris and pupil on the globe surface rather than two hovering spheres.
 for s,d,p,view in eyes:
  # The visible eye is an almond-shaped curved corneal mesh, not a protruding ball.
  # Its entire perimeter is embedded beneath the sculpted upper/lower eyelid.
  U=unit(np.cross([0.,1.,0.],view));H=unit(np.cross(view,U));nr,na=(22,76) if hd else (14,48);r=np.linspace(0,1,nr+1)[:,None];a=np.linspace(0,2*PI,na+1)[None,:];x=.094*r*np.cos(a);y=.036*r*np.sin(a)*(1-.24*abs(np.cos(a)));z=.042*(1-r*r)-.045;z=np.broadcast_to(z,x.shape);v=p[None,None,:]+U*x[...,None]+H*y[...,None]+view*z[...,None];normal=unit(view[None,None,:]+U*x[...,None]*3.2+H*y[...,None]*5.);uv=np.stack(np.broadcast_arrays((np.cos(a)*r+1)*.5,(np.sin(a)*r+1)*.5),-1);iris_r=np.sqrt((x/.046)**2+(y/.047)**2);theta=np.arctan2(y,x);iris=np.stack([.45+.07*np.sin(theta*31),.285+.055*np.sin(theta*31),.10+.018*np.sin(theta*31)],-1);rim=smooth(.78,1.08,iris_r);base=iris*(1-rim[...,None])+np.array([.078,.051,.032])*rim[...,None];pup=1-smooth(.34,.44,iris_r);base=base*(1-pup[...,None])+np.array([.016,.013,.010])*pup[...,None];j,w=rigid('eye_'+s,v.size//3);add('eye',v.reshape(-1,3),normal.reshape(-1,3),uv.reshape(-1,2),j,w,grid(nr,na),linear(base.reshape(-1,3)))
  # Curved saber canines, rooted into the side of the upper jaw. Slight left/right asymmetry.
  x=d*.331;L=.80 if d==1 else .76;curved('ivory',(x,2.65,3.00),(d*.43,2.27,3.20),(d*.365,2.57-L,3.19),.125,.119,'head',hd,2+d)
  for i in range(1,5):
   p=rest[J[f'fore_tip{i}_{s}']];curved('claw',p+[0,.10,-.145],p+[d*.015,.125,.16],p+[d*.028,-.112,.345],.135,.119,f'fore_tip{i}_{s}',hd,50+i+d)
   p=rest[J[f'hind_tip{i}_{s}']];curved('claw',p+[0,.067,-.13],p+[d*.012,.091,.11],p+[d*.021,-.071,.24],.10,.091,f'hind_tip{i}_{s}',hd,60+i+d)
  p=rest[J['fore_thumb_'+s]];curved('claw',p+[0,.04,-.10],p+[d*-.045,.06,.12],p+[d*-.075,-.12,.22],.107,.092,'fore_thumb_'+s,hd,75+d)
 # Varied incisors, lower small canines and rear teeth; all anchored in their gums.
 for i,x in enumerate(np.linspace(-.245,.245,8)):
  z=3.18-.19*(abs(x)/.25)**1.5;L=.084+rng.uniform(.0,.038);curved('ivory',(x,2.543,z),(x,2.49,z+.02),(x,2.543-L,z+.029),.035,.039,'head',hd,90+i);curved('ivory',(x*.91,2.392,z-.015),(x*.91,2.442,z),(x*.91,2.392+L*.64,z+.003),.027,.031,'jaw',hd,110+i)
 for s,d in [('l',1),('r',-1)]:
  for i,z in enumerate([2.88,2.76,2.66]):
   curved('ivory',(d*.29,2.52,z),(d*.29,2.47,z),(d*.26,2.42,z+.01),.045,.049,'head',hd,130+i+d)
 print('geometry complete',flush=True)
# Offline 60-Hz motion timing; action binding/collision will be integrated after art approval.
ATT={'charge':(194,[(48,108)]),'slam':(178,[(68,88)]),'hook_l':(146,[(42,62)]),'hook_r':(146,[(42,62)]),'double_slam':(224,[(56,76),(115,135)]),'thunder_burst':(232,[(85,105)]),'jump':(212,[(87,108)])}
CLIPS={'idle':180,'walk':84,'trot':58,'sprint':44,'turn_l':84,'turn_r':84,'roar':144,'thunder_charge':210,'rear_up':130,'land':94,'exhausted':180,**{n:d for n,(d,_) in ATT.items()},'fall_l':136,'fall_r':136,'rise':136,'flinch_head':60,'flinch_body':56,'sleep_enter':144,'sleep':180,'sleep_exit':144,'stun':144,'paralysis':144,'trap':180,'capture':140,'death':198,'break_arm_l':80,'break_arm_r':80,'break_back':84,'break_fang':78}
LOOP={'idle','walk','trot','sprint','exhausted','sleep','stun','paralysis','trap'}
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
 gait=0.;yaw=0.;roll=0.;pitch=.015*np.sin(ph);head=.021*np.sin(ph);jaw=.060;raise0=0.;crouch=0.;lifts={'l':0.,'r':0.};forward={'l':0.,'r':0.};flight=0.
 if name in ('walk','trot','sprint','turn_l','turn_r'):
  gait={'walk':.72,'trot':1.,'sprint':1.36,'turn_l':.52,'turn_r':.52}[name];pitch=.034*np.sin(ph*2);roll=.035*np.sin(ph);yaw=.05*np.sin(ph);head=-pitch*.7
 if name in ('roar','thunder_charge','rear_up'):
  v=env(0,D*.22,D*.73,D);raise0=-.055*v;pitch=.016*v;head=-.055*v;jaw=.40*v+.035;roll=.025*v*np.sin(ph)
  if name=='rear_up':raise0=.72*v;pitch=-.58*v;lifts={'l':.54*v,'r':.54*v}
 if name in ATT:
  wins=ATT[name][1];s=wins[0][0];e=wins[-1][1];v=max(env(max(0,a-18),a,b,b+16) for a,b in wins);prep=env(0,15,s-10,s);recovery=env(e+10,min(D-14,e+28),D-12,D-1);jaw=.23*prep+.27*v+.04
  if name=='charge':pitch=.23*v;head=.23*v;gait=1.35*env(10,35,105,128);crouch=.23*v
  elif name in ('slam','double_slam','thunder_burst'):
   raise0=.42*prep;pitch=-.30*prep+.18*v;head=-.17*prep+.22*v;lifts={'l':.80*prep,'r':.80*prep};forward={'l':.35*v,'r':.35*v}
  elif name.startswith('hook'):
   a=name[-1];d=1 if a=='l' else -1;roll=-d*.13*prep+d*.18*v;yaw=d*.19*prep-d*.30*v;lifts[a]=.75*prep+.26*v;forward[a]=.32*v;head=.15*v
  elif name=='jump':flight=.94*env(32,62,90,123);pitch=-.22*prep+.16*v;lifts={'l':.26*flight,'r':.26*flight};forward={'l':.30*v,'r':.30*v}
  crouch=max(crouch,.32*recovery);pitch=(1-recovery)*pitch+.16*recovery;head=(1-recovery)*head+.18*recovery;gait*=1-recovery;roll*=1-recovery;yaw*=1-recovery;jaw*=1-recovery
 if name in ('exhausted','sleep_enter','sleep','sleep_exit','fall_l','fall_r','rise','stun','death','capture'):
  v=1. if name in ('sleep','stun') else 1-smooth(0,D*.80,t) if name in ('rise','sleep_exit') else env(0,D*.24,D*.80,D) if name=='exhausted' else smooth(0,D*.45,t);crouch=(.53 if name=='exhausted' else .92)*v;pitch=.15*v;head=.31*v;jaw=.10*v;roll=(.60 if name=='fall_l' else -.60 if name=='fall_r' else .20 if name in ('death','stun','rise') else .06)*v
 if name.startswith(('flinch','break')):
  v=np.sin(PI*p);head=-.18*v;roll=.12*v*np.sin(ph);crouch=.16*v
 if name in ('paralysis','trap'):head=.035*np.sin(ph*8);roll=.025*np.sin(ph*8);jaw=.12
 if name=='land':flight=.75*(1-smooth(0,D*.5,t));crouch=.27*env(10,30,D*.65,D)
 height=raise0-crouch+flight+.015*np.sin(ph)+.035*abs(gait)*np.sin(ph*2);tr[J['body'],1]+=height;put('body',pitch,yaw*.22,roll);put('spine_01',-.04*pitch);put('chest',pitch*.19,yaw*.55,roll*.20);put('neck',head*.48,-yaw*.12);put('head',head*.52,-yaw*.10);put('jaw',jaw);put('tongue',jaw*.12);put('pelvis',-.05*pitch,-yaw*.22);put('tail_01',.07*np.sin(ph)*(.4+gait),.08*np.sin(ph));put('tail_02',.04*np.sin(ph-.3),.10*np.sin(ph-.3));put('tail_03',.03*np.sin(ph-.6),.07*np.sin(ph-.6))
 def worlds():
  out=[]
  for i,(_,pa,_) in enumerate(B):
   m=np.eye(4);m[:3,:3]=R.from_quat(q[i]).as_matrix();m[:3,3]=tr[i];out.append(out[pa]@m if pa>=0 else m)
  return out
 for s,d in [('l',1),('r',-1)]:
  for limb in ('fore','hind'):
   fore=limb=='fore';names=('fore_upper','fore_elbow','fore_wrist') if fore else ('hind_hip','hind_knee','hind_hock');a,k,e=[J[n+'_'+s] for n in names];pa=B[a][1];wp=worlds()[pa];phi=ph+(0 if s=='l' else PI)+(0 if fore else PI*.77);lift=max(0,np.sin(phi))*.24*abs(gait)+(lifts[s] if fore else 0);stride=(.47 if fore else .40)*gait*np.cos(phi)+(forward[s] if fore else 0);target=rest[e]+np.array([0,lift+flight,stride]);target=rest[pa]+wp[:3,:3].T@(target-wp[:3,3]);hip=rest[a];knee=rest[k];end=rest[e];v=target-hip;L1=np.linalg.norm(knee-hip);L2=np.linalg.norm(end-knee);length=np.clip(np.linalg.norm(v),abs(L1-L2)+.004,L1+L2-.003);axis=unit(v);pole=unit(knee-hip-axis*((knee-hip)@axis));X=(L1*L1-L2*L2+length*length)/(2*length);K=hip+axis*X+pole*np.sqrt(max(0,L1*L1-X*X));E=hip+axis*length;q[a]=align(knee-hip,K-hip);wr=align(end-knee,E-K);q[k]=mul(inv(q[a]),wr);q[e]=inv(mul(R.from_matrix(wp[:3,:3]).as_quat(),wr));put(limb+'_palm_'+s,.055*lift)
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
 M.clear();geometry(hd);out.mkdir(parents=True,exist_ok=True);tex=out/('textures_hd' if hd else 'textures_game');maps=bake(tex,hd);g=GLB();mats=[];images=[];textures=[];prims=[];stats={}
 def texture(path):images.append({'bufferView':g.view(path.read_bytes()),'mimeType':'image/jpeg' if path.suffix=='.jpg' else 'image/png','name':path.stem});textures.append({'source':len(images)-1,'sampler':0});return len(textures)-1
 for name in [*PROFILES,'eye']:
  parts=M.pop(name);m={'name':name,'doubleSided':name.startswith('fur'),'pbrMetallicRoughness':{'metallicFactor':0,'roughnessFactor':.6}};pm=m['pbrMetallicRoughness']
  if name in PROFILES:
   pm.update(baseColorTexture={'index':texture(tex/f'{name}_basecolor.png' if name.startswith('fur_card') else tex/f'{name}_basecolor.jpg')},metallicRoughnessTexture={'index':texture(tex/f'{name}_orm.png')},roughnessFactor=1);m['normalTexture']={'index':texture(tex/f'{name}_normal.png'),'scale':.34 if name.startswith('fur') else .82 if name=='skin' else .60 if name in ('rock','arm_skin') else .24};m['occlusionTexture']={'index':pm['metallicRoughnessTexture']['index'],'strength':.58};m['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':PROFILES[name][3],'clearcoatRoughnessFactor':.23 if name=='crystal' else .40}};m['extras']=maps[name]
   if name.startswith('fur_card'):m['alphaMode']='MASK';m['alphaCutoff']=.39;m['doubleSided']=True
   if name=='crystal':m['emissiveTexture']={'index':texture(tex/'crystal_emission.png')};m['emissiveFactor']=[.80,.80,.80];m['extensions']['KHR_materials_ior']={'ior':1.55};m['extensions']['KHR_materials_clearcoat']['clearcoatRoughnessFactor']=.11
  else:pm.update(baseColorFactor=[1,1,1,1],roughnessFactor=.20);m['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':.43,'clearcoatRoughnessFactor':.16}}
  mi=len(mats);mats.append(m);a={k:np.concatenate(v) for k,v in parts.items()};del parts;stats[name]={'vertices':len(a['p']),'triangles':len(a['f'])};at={'POSITION':g.accessor(a['p'],'VEC3',target=34962,bounds=True),'NORMAL':g.accessor(a['n'],'VEC3',target=34962),'TEXCOORD_0':g.accessor(a['uv'],'VEC2',target=34962),'JOINTS_0':g.accessor(a['j'],'VEC4',5123,target=34962),'WEIGHTS_0':g.accessor(a['w'],'VEC4',target=34962),'COLOR_0':g.accessor(a['c'],'VEC3',target=34962)};prims.append({'attributes':at,'indices':g.accessor(a['f'].ravel(),'SCALAR',5125,target=34963),'material':mi});del a
 nodes=[];ib=[]
 for i,(n,pa,p) in enumerate(B):
  node={'name':n,'translation':(p-(rest[pa] if pa>=0 else 0)).tolist()};ch=[j for j,x in enumerate(B) if x[1]==i]
  if ch:node['children']=ch
  nodes.append(node);m=np.eye(4);m[:3,3]=-p;ib.append(m.T.ravel())
 nodes.append({'name':'Borgam_mesh','mesh':0,'skin':0});skin={'name':'Borgam_rig','joints':list(range(len(B))),'skeleton':0,'inverseBindMatrices':g.accessor(ib,'MAT4')};animations=[]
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
 doc={'asset':{'version':'2.0','generator':'Kari Borgam V2 anatomical sculpt, strand cutouts and art PBR'},'extensionsUsed':['KHR_materials_clearcoat','KHR_materials_ior'],'scene':0,'scenes':[{'nodes':[0,len(B)]}],'nodes':nodes,'skins':[skin],'meshes':[{'name':'Borgam','primitives':prims}],'materials':mats,'textures':textures,'images':images,'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'animations':animations,'bufferViews':g.views,'accessors':g.acc,'buffers':[{'byteLength':len(g.buf)}],'extras':{'monsterId':'monster.borgam','sculptDesign':'borgam-anatomy-groom-v2','materialDesign':MAT_VERSION,'quality':'master' if hd else 'game','sourceSha256':digest(),'stats':stats,'materialMaps':maps,'chargeMaterials':['crystal'],'breakNodes':[n for n in J if 'crystal' in n],'coordinates':'Y up, +Z forward, metres'}}
 j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*((-len(j))%4);g.buf.extend(b'\0'*((-len(g.buf))%4));name='master' if hd else 'game';f=out/('borgam_'+name+'.glb')
 with f.open('wb') as h:h.write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(g.buf)));h.write(struct.pack('<I4s',len(j),b'JSON'));h.write(j);h.write(struct.pack('<I4s',len(g.buf),b'BIN\0'));h.write(g.buf)
 result={'quality':name,'triangles':sum(x['triangles'] for x in stats.values()),'vertices':sum(x['vertices'] for x in stats.values()),'joints':len(B),'clips':len(animations),'bytes':f.stat().st_size,'stats':stats,'materials':list(PROFILES),'motion':[{'name':a['name'],**a['extras']} for a in animations]};(out/('manifest_'+name+'.json')).write_text(json.dumps(result,indent=2));print(json.dumps({k:result[k] for k in ('quality','triangles','vertices','joints','clips','bytes')}),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--quality',choices=['game','master'],default='game');a.add_argument('--out',type=Path,default=P.parent/'models');x=a.parse_args();build(x.quality=='master',x.out)
