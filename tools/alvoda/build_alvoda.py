"""Alvoda original mesh, rig, FK animation, embedded PBR. Python generator; Blender import separate."""
import argparse, io, json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation as R, Slerp
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter
P=Path(__file__).resolve().parent
PI=np.pi
rng=np.random.default_rng(291126)
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
B=[]; J={}
def bone(n,parent,p):J[n]=len(B);B.append((n,J[parent] if parent else -1,np.array(p,float)))
# Metres; Y up +Z forward. Length 11.2m, height ~3.9m.
for n,pa,p in [('root',None,(0,0,0)),('body','root',(0,1.42,0)),('chest','body',(0,1.48,1.15)),('neck','chest',(0,1.52,2.25)),('head','neck',(0,1.48,3.05)),('nose','head',(0,1.42,4.98)),('jaw','head',(0,1.19,3.10)),('pelvis','body',(0,1.18,-1.5))]:bone(n,pa,p)
for i,z in enumerate(np.linspace(-1.85,-5.98,17)):
 y=.36+.82*max(0,1-(abs(z)-1.85)/4.18)**.7;bone(f'tail_{i+1:02}','pelvis' if i==0 else f'tail_{i:02}',(0,y,z))
for side,d in [('l',1),('r',-1)]:
 for kind,pa,pts in [('fore','chest',[(.68,1.47,1.33),(1.06,1.21,1.48),(1.68,.80,1.15),(1.87,.36,1.71),(1.9,.20,2.0)]),('hind','pelvis',[(.62,1.16,-1.40),(1.02,1.01,-1.51),(1.57,.66,-1.11),(1.74,.31,-1.68),(1.77,.18,-1.40)])]:
  names=['shoulder','upper','elbow','wrist','palm']
  for i,(nm,p) in enumerate(zip(names,pts)):bone(f'{kind}_{nm}_{side}',pa if i==0 else f'{kind}_{names[i-1]}_{side}',(d*p[0],p[1],p[2]))
  for i in range(4):
   x=d*(pts[-1][0]+(i-1.5)*.21);z=pts[-1][2]+.20-.06*abs(i-1.5);bone(f'{kind}_digit_{i+1}_{side}',f'{kind}_palm_{side}',(x,.16,z));bone(f'{kind}_claw_{i+1}_{side}',f'{kind}_digit_{i+1}_{side}',(x,.095,z+.28))
 for n,pa,p in [('eye','head',(.68,1.71,3.53)),('lid','eye',(.68,1.71,3.53)),('brow','head',(.58,1.89,3.25)),('gill','neck',(.72,1.42,2.28)),('sac','chest',(.66,1.02,1.86))]:bone(n+'_'+side,pa+'_'+side if pa=='eye' else pa,(d*p[0],p[1],p[2]))
bone('tongue','jaw',(0,1.19,3.85));FINZ=np.linspace(1.7,-1.6,11)
for i,z in enumerate(FINZ):bone(f'fin_{i+1:02}','chest' if z>.55 else 'body' if z>-.9 else 'pelvis',(0,2.23-.18*max(0,-z),float(z)))
for i in range(7):bone(f'caudal_{i+1:02}','tail_13',(0,.70,-4.98))
rest=np.array([b[2] for b in B]);parent=np.array([b[1] for b in B]);M={}
# Kari（Claude。v0.100.0。D-210）: 体は、利用者が Hi3D で作ったモデル（hi3d_body.py）。骨の基準の位置を、その体つきへ合わせる（hi3d_rig.py）。
# 骨の名前・数・親子と、動き（pose）は、このファイルのまま。ALVODA_BODY=art で、v0.91.0〜v0.98.0 の体（art_model.py）と、その骨の位置
import os as _os
BODY=_os.environ.get('ALVODA_BODY','hi3d')
if BODY=='hi3d':
    import sys as _sys;_sys.path.insert(0,str(P));import hi3d_rig;rest=hi3d_rig.rest_positions(J,rest)
PROFILE=np.array([[-6.1,.36,.015,.025,.025],[-5.8,.47,.14,.18,.20],[-5.3,.58,.24,.30,.28],[-4.7,.70,.39,.42,.41],[-3.9,.83,.55,.54,.50],[-3.0,1.0,.72,.67,.68],[-2.0,1.2,.98,.80,.83],[-1.1,1.35,1.19,.92,1.0],[0,1.42,1.34,.95,1.06],[1.1,1.48,1.30,.96,1.03],[1.8,1.51,1.03,.77,.78],[2.35,1.53,.82,.60,.52],[2.9,1.49,.82,.57,.33],[3.3,1.48,.83,.52,.23],[3.75,1.45,.72,.42,.15],[4.2,1.42,.56,.29,.13],[4.65,1.40,.40,.19,.09],[4.95,1.40,.19,.075,.065],[5.1,1.40,.025,.025,.025]])
prof=PchipInterpolator(PROFILE[:,0],PROFILE[:,1:],axis=0)
AX=sorted([J[x] for x in ['nose','head','neck','chest','body','pelvis']+[f'tail_{i+1:02}' for i in range(17)]],key=lambda i:rest[i,2]);AZ=rest[AX,2]
def axial(z):
    ix=np.clip(np.searchsorted(AZ,z)-1,0,len(AZ)-2);t=smooth((z-AZ[ix])/(AZ[ix+1]-AZ[ix]));j=np.zeros((np.size(z),4),np.uint16);w=np.zeros_like(j,float);j[:,:2]=np.stack([np.array(AX)[ix],np.array(AX)[ix+1]],-1);w[:,:2]=np.stack([1-t,t],-1);return j,w
def fixed(n,N):j=np.zeros((N,4),np.uint16);j[:,0]=J[n];w=np.zeros((N,4));w[:,0]=1;return j,w
def segment_weight(p,names):
    best=np.full(len(p),np.inf);j=np.zeros((len(p),4),np.uint16);w=np.zeros_like(j,float)
    for na,nb in zip(names[:-1],names[1:]):
        a,b=J[na],J[nb];v=rest[b]-rest[a];t=np.clip((p-rest[a])@v/(v@v),0,1);d=np.sum((p-rest[a]-t[:,None]*v)**2,axis=1);m=d<best;best[m]=d[m];u=smooth(t[m]);j[m,:2]=[a,b];w[m,:2]=np.stack([1-u,u],-1)
    return j,w
def skin(z,a,detail=True):
    z,a=np.broadcast_arrays(z,a);y,wx,up,dn=np.moveaxis(prof(np.clip(z,-6.1,5.1)),-1,0);c=np.cos(a);s=np.sin(a);h=np.where(c>=0,up,dn)
    n=(.012*np.sin(z*28+a*13)+.009*np.sin(z*57-a*21)+.007*np.cos(z*89+a*37)) if detail else 0
    crest=np.maximum(c,0)**14*.035*np.sin(z*13)
    return np.stack([(wx+n)*s,y+(h+n+crest)*c,z],-1)
def add(mat,p,f,uv,j,w,col=None,n=None):
    p=np.asarray(p,np.float32);f=np.asarray(f,np.uint32);uv=np.asarray(uv,np.float32);j=np.asarray(j,np.uint16);w=np.asarray(w,np.float32)
    if n is None:
        n=np.zeros_like(p);tri=p[f];cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);
        for k in range(3):np.add.at(n,f[:,k],cross)
        n=unit(n)
    n=np.asarray(n,np.float32);cross=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]);keep=np.linalg.norm(cross,axis=1)>1e-9;f=f[keep];cross=cross[keep];flip=np.sum(cross*n[f[:,0]],axis=1)<0;f[flip]=f[flip][:,[0,2,1]]
    if col is None:col=np.ones((len(p),3))
    a=M.setdefault(mat,[]);a.append((p,np.asarray(n,np.float32),uv,j,w,f,np.asarray(col,np.float32)))
def grid_faces(n,m,wrap=True):
    i,k=np.meshgrid(np.arange(n-1),np.arange(m if wrap else m-1),indexing='ij');a=i*m+k;b=i*m+(k+1)%m;c=(i+1)*m+k;d=(i+1)*m+(k+1)%m;return np.stack([np.stack([a,c,b],-1),np.stack([b,c,d],-1)],-2).reshape(-1,3)
def skin_color(z,a):
    c=np.cos(a);t=(.6+.4*np.cos(z*3.4+.5*np.sin(a*4)))*.12;d=np.clip((c+.3)*.7,0,1);base=np.stack([.67-.22*d,.86-.17*d,.96-.07*d],-1);return np.clip(base*(1-t[...,None]),.2,1)
def main_skin(quality):
    N,K={'mobile':(260,72),'game':(390,96),'master':(750,168)}[quality];z=np.linspace(-6.1,5.1,N);a=np.linspace(-PI,PI,K+1);zz,aa=np.meshgrid(z,a,indexing='ij');p=skin(zz,aa).reshape(-1,3);eps=.002;n=unit(np.cross((skin(zz+eps,aa)-skin(zz-eps,aa)),(skin(zz,aa+eps)-skin(zz,aa-eps)))).reshape(-1,3); # cross z, angle inward? correct below
    outward=p-np.stack([np.zeros(len(p)),prof(p[:,2])[:,0],p[:,2]],-1);n[np.sum(n*outward,axis=1)<0]*=-1
    j,w=axial(p[:,2]);uv=np.stack([(aa.ravel()+PI)/2/PI*5,zz.ravel()*.65],-1);add('hide',p,grid_faces(N,K+1,False),uv,j,w,skin_color(zz,aa).reshape(-1,3),n)
def tube(mat,centers,rx,ry,names,steps=44,sides=32,color=(.8,.72,.62),rigid=None):
    centers=np.asarray(centers,float);t=np.linspace(0,1,len(centers));u=np.linspace(0,1,steps);c=PchipInterpolator(t,centers,axis=0)(u);r=PchipInterpolator(t,np.stack([rx,ry],-1),axis=0)(u);dir=unit(np.gradient(c,axis=0));ref=np.tile([0.,1,0],(steps,1));ref[np.abs(dir[:,1])>.94]=[1,0,0];x=unit(np.cross(dir,ref));y=unit(np.cross(x,dir));a=np.linspace(0,2*PI,sides+1);p=c[:,None,:]+(x[:,None,:]*np.cos(a)[None,:,None]*r[:,0,None,None]+y[:,None,:]*np.sin(a)[None,:,None]*r[:,1,None,None]);n=unit(p-c[:,None,:]);p=p.reshape(-1,3);n=n.reshape(-1,3);j,w=fixed(rigid,len(p)) if rigid else segment_weight(p,names);uv=np.stack(np.meshgrid(u*2,a/2/PI,indexing='ij'),-1).reshape(-1,2);add(mat,p,grid_faces(steps,sides+1,False),uv,j,w,np.tile(color,(len(p),1)),n)
def sculpt_plate(p,n,j,w,tint):
    # Layered shield geometry with beveled perimeter and a raised irregular ridge.
    n=unit(np.asarray(n,float));p=np.asarray(p,float);center=p.mean(0);v=np.vstack([p-n*.006,center+(p-center)*.72+n*.045,center+n*.080]);f=[]
    for k in range(8):
        k1=(k+1)%8;f.extend([[k,k1,8+k],[k1,8+k1,8+k],[8+k,8+k1,16]])
    nn=np.tile(n,(17,1));colors=np.tile(tint,(17,1));colors[:8]*=.67;colors[16]*=1.11;uv=np.stack([v[:,2]*1.5,v[:,0]*1.5+v[:,1]],-1);add('plate',v,f,uv,j,w,np.clip(colors,.08,1),nn)

def arm_scutes(centers,rx,ry,names):
    t=np.linspace(0,1,len(centers));fn=PchipInterpolator(t,centers,axis=0);rad=PchipInterpolator(t,np.stack([rx,ry],-1),axis=0)
    def surf(u,a):
        c=fn(u);d=unit(fn.derivative()(u));ref=np.array([0.,1,0]) if abs(d[1])<.94 else np.array([1.,0,0]);x=unit(np.cross(d,ref));y=unit(np.cross(x,d));r=rad(u);n=unit(x*np.cos(a)+y*np.sin(a));return c+x*np.cos(a)*r[0]+y*np.sin(a)*r[1],n
    poly=np.array([[-1,0],[-.7,-.8],[0,-1],[.8,-.65],[1,0],[.7,.75],[0,1],[-.8,.65]])
    for k,u in enumerate(np.linspace(.22,.86,12)):
        for h in range(13):
            a=2*PI*(h+.5*(k%2))/13;pc,n=surf(u,a)
            if pc[1]<.12 or n[1]<-.36:continue
            p=np.array([surf(float(np.clip(u+i*.034,.01,.99)),a+j*.23)[0] for i,j in poly]);vv=np.vstack([p,p.mean(0)+(p-p.mean(0))*.72,p.mean(0)]);j,w=segment_weight(vv,names);sculpt_plate(p,n,j,w,np.array([.48,.77,.89])*rng.uniform(.82,1.12))

def ellipsoid(mat,c,r,b,steps=20,sides=32,color=(1,1,1),rot=None):
    th=np.linspace(.001,PI-.001,steps);ph=np.linspace(0,2*PI,sides+1);t,a=np.meshgrid(th,ph,indexing='ij');q=np.stack([np.sin(t)*np.cos(a),np.cos(t),np.sin(t)*np.sin(a)],-1);p=q*np.array(r);n=unit(q/np.array(r));
    if rot is not None:p=rot.apply(p.reshape(-1,3)).reshape(p.shape);n=rot.apply(n.reshape(-1,3)).reshape(n.shape)
    p=(p+c).reshape(-1,3);j,w=fixed(b,len(p));add(mat,p,grid_faces(steps,sides+1,False),np.stack([a.ravel()/2/PI,t.ravel()/PI],-1),j,w,np.tile(color,(len(p),1)),n.reshape(-1,3))
def limbs(quality):
 for side,d in [('l',1),('r',-1)]:
  for kind in ('fore','hind'):
   ns=[f'{kind}_{n}_{side}' for n in ('shoulder','upper','elbow','wrist','palm')];p=rest[[J[n] for n in ns]];centers=[p[0]*[.70,1,1],*p,p[-1]+[0,-.025,.22]];rx=[.26,.55,.61,.45,.33,.34,.09];ry=[.29,.54,.52,.43,.28,.22,.07];tube('hide',centers,rx,ry,ns,66,46,(.65,.84,.90));arm_scutes(np.array(centers),rx,ry,ns)
   for i in range(4):
    b=f'{kind}_digit_{i+1}_{side}';k=f'{kind}_claw_{i+1}_{side}';q=rest[J[b]];v=rest[J[k]];base=p[-1]+[(i-1.5)*.18*d,.035,-.07];tube('hide',[base,q,v],[.16,.15,.075],[.15,.12,.06],[ns[-1],b,k],25,26,(.56,.78,.85));tip=v+[d*.02,-.04,.22];tube('horn',[v+[0,.025,-.06],v+[0,.005,.07],tip],[.12,.085,.004],[.085,.057,.004],None,18,24,(.40,.48,.56),k)
    if i<3:
     v2=rest[J[f'{kind}_digit_{i+2}_{side}']];pts=np.array([base,q,v2,p[-1]+[(i-.5)*.18*d,.02,-.07]]);j,w=fixed(ns[-1],4);add('finblue',pts,[[0,1,2],[0,2,3]],[[0,0],[0,1],[1,1],[1,0]],j,w,np.tile([.65,.76,.83],(4,1)),np.tile([0,1,0],(4,1)))
def head_detail():
 tube('hide',[(0,1.18,3.01),(0,1.12,3.47),(0,1.11,4.05),(0,1.18,4.70),(0,1.32,5.05)],[.36,.68,.56,.32,.015],[.16,.16,.12,.085,.02],None,76,56,(.74,.83,.79),'jaw');ellipsoid('mouth',(0,1.30,3.94),(.58,.075,.90),'head',24,44);ellipsoid('mouth',(0,1.23,3.96),(.51,.065,.84),'jaw',24,44);ellipsoid('mouth',(0,1.28,4.0),(.18,.06,.55),'tongue',22,32,(.95,.68,.65))
 for side,d in [('l',1),('r',-1)]:
  c=rest[J['eye_'+side]];ellipsoid('dark',c,(.095,.20,.24),'head',22,36);ellipsoid('eye',c+[d*.08,0,.015],(.09,.11,.15),'eye_'+side,28,40);ellipsoid('iris',c+[d*.172,0,.025],(.018,.081,.088),'eye_'+side,24,36);ellipsoid('dark',c+[d*.19,0,.03],(.009,.079,.024),'eye_'+side,24,36);ellipsoid('hide',c+[0,.15,-.04],(.13,.10,.28),'lid_'+side,22,36,(.39,.61,.75));ellipsoid('dark',(d*.35,1.55,4.72),(.078,.045,.13),'head',16,24)
  for i,z in enumerate(np.linspace(3.33,4.86,14)):
   x=d*(.65-.42*((z-3.33)/1.53));h=.15+.09*np.sin(i*.56)**2
   for upper in (True,False):
    y=1.38 if upper else 1.23;b='head' if upper else 'jaw';v=-1 if upper else 1;tube('horn',[(x,y,z),(x*.99,y+v*h*.62,z-.04),(x*.95,y+v*h,z-.095)],[.055,.034,.003],[.047,.027,.003],None,12,16,(.89,.85,.70),b)
  for k in range(5):
   z=2.15+k*.12;x=d*(.82-.025*k);tube('dark',[(x,1.65,z),(x+d*.045,1.43,z-.07),(x-d*.03,1.21,z-.09)],[.023,.035,.014],[.024,.028,.012],None,18,12,(.7,.7,.7),'gill_'+side)
  ellipsoid('hide',(d*.67,1.05,1.85),(.34,.38,.62),'sac_'+side,28,48,(.64,.85,.96))
  for k in range(4):
   z=2.75+k*.35;x=d*(.48+.08*np.sin(k));y=float(prof(z)[0]+prof(z)[2]*.70);tube('horn',[(x,y,z),(x+d*.09,y+.16,z-.12),(x+d*.16,y+.21,z-.35)],[.14,.085,.003],[.12,.075,.003],None,18,20,(.44,.62,.78),'brow_'+side)
def scales(quality):
    # Each plate follows the continuous body's rest surface and blends to adjacent spine bones.
    step={'mobile':.25,'game':.176,'master':.115}[quality];ring=0
    for z0 in np.arange(-5.88,4.96,step):
        y,wx,up,dn=prof(z0);rr=(wx+(up+dn)/2)/2;count=max(5,int(2*PI*rr/(step*.87)));ring+=1
        for k in range(count):
            a=-PI+(k+.5*(ring%2))/count*2*PI;co=np.cos(a)
            if co<-.68 or (z0>3.4 and abs(a)>1.05):continue
            dz=step*rng.uniform(.53,.81);da=PI/count*rng.uniform(.82,1.06);h=min(.075,.03+rr*.035)*rng.uniform(.7,1.2);h*=.5+.5*max(0,co);u=rng.uniform(.72,1.17)*(.90+.10*np.sin(z0*2.4+a*.9))
            # shield-shaped layered osteoderm: eight perimeter vertices, inset ridge, top apex
            shape=np.array([[-1,0],[-.80,-.70],[-.13,-1],[.75,-.73],[1,0],[.73,.70],[-.13,1],[-.85,.68]])
            zz=z0+shape[:,0]*dz;aa=a+shape[:,1]*da;q=skin(zz,aa);n=unit(np.stack([np.sin(aa),np.cos(aa),np.zeros_like(aa)],-1));outer=q-n*.006;inner=skin(z0+shape[:,0]*dz*.69,a+shape[:,1]*da*.73)+n*(h*.68);ap=skin(z0+.12*dz,a)+np.array([np.sin(a),np.cos(a),0])*h
            p=np.vstack([outer,inner,ap]);f=[]
            for i in range(8):b=(i+1)%8;f.extend([[i,b,8+i],[b,8+b,8+i],[8+i,8+b,16]])
            n0=unit(np.stack([np.sin(np.r_[aa,aa,a]),np.cos(np.r_[aa,aa,a]),np.zeros(17)],-1));j,w=axial(p[:,2]);col=np.tile(np.array([.48,.78,.92])*u*(.92+.08*max(co,0)),(17,1));col[:8]*=.73;col[16]*=1.08;add('plate',p,f,np.stack([p[:,2]*1.4,p[:,0]*1.2+p[:,1]],-1),j,w,np.clip(col,.08,1),n0)
    # Wide overlapping ventral scutes; visible when rolling or rearing
    for z in np.arange(-5.5,3.0,step*1.2):
        a=np.linspace(PI*.72,PI*1.28,21);zz=np.stack([z+np.zeros(21),z+step*.91+np.zeros(21)]);aa=np.stack([a,a]);p=skin(zz,aa).reshape(-1,3);n=np.stack([np.sin(aa.ravel()),np.cos(aa.ravel()),np.zeros(42)],-1);p+=n*.018;j,w=axial(p[:,2]);add('belly',p,grid_faces(2,21,False),np.stack([aa.ravel(),zz.ravel()],-1),j,w,np.tile([.91,.91,.79],(42,1)),n)
def fins(quality):
 heights=np.array([.25,.66,1.14,1.56,1.73,1.60,1.38,1.11,.81,.47,.16]);tips=[];bases=[]
 for i,z in enumerate(FINZ):
  n=f'fin_{i+1:02}';b=rest[J[n]];h=heights[i];tip=b+[.04*np.sin(i*.8),h,-.44-.25*h];bases.append(b);tips.append(tip);tube('horn',[b,b+[.02,h*.55,-.16],tip],[.077,.043,.002],[.065,.035,.002],None,22,18,(.37,.53,.68),n)
 def panel(base0,base1,tip0,tip1,n0,n1,mat):
  N=24 if quality!='master' else 44;uu,vv=np.meshgrid(np.linspace(0,1,N),np.linspace(0,1,N),indexing='ij');u=uu.ravel();v=vv.ravel();b=base0[None,:]*(1-u[:,None])+base1[None,:]*u[:,None];tip=tip0[None,:]*(1-u[:,None])+tip1[None,:]*u[:,None];p=b*(1-v[:,None])+tip*v[:,None];p[:,0]+=.065*np.sin(PI*u)*np.sin(PI*v)+.014*np.sin(PI*6*u)*np.sin(PI*v);p[:,1]-=.08*np.sin(PI*u)*v**6;js=np.zeros((len(p),4),np.uint16);ws=np.zeros_like(js,float);js[:,:2]=[J[n0],J[n1]];ws[:,:2]=np.stack([1-u,u],-1);col=np.stack([.56+.35*v,.73+.14*np.sin(v*PI),.82-.34*v],-1) if mat=='fin' else np.stack([.45+.35*v,.72+.16*v,.95-.05*v],-1);add(mat,p,grid_faces(N,N,False),np.stack([u*1.8,v*2.8],-1),js,ws,col,np.tile([1.,0,0],(len(p),1)))
 for i in range(10):panel(bases[i],bases[i+1],tips[i],tips[i+1],f'fin_{i+1:02}',f'fin_{i+2:02}','fin' if 1<=i<=7 else 'finblue')
 base=rest[J['caudal_01']];tb=[];tt=[]
 for i,a in enumerate(np.linspace(-1.1,1.1,7)):
  b=base+np.array([0,.19*np.sin(a),0]);tip=np.array([.06*np.sin(i),max(.035,1.05+1.08*np.sin(a)),-6.1+.38*abs(np.sin(a))]);tb.append(b);tt.append(tip);tube('horn',[b,(b+tip)/2,tip],[.057,.035,.002],[.045,.025,.002],None,18,14,(.39,.61,.74),f'caudal_{i+1:02}')
 for i in range(6):panel(tb[i],tb[i+1],tt[i],tt[i+1],f'caudal_{i+1:02}',f'caudal_{i+2:02}','finblue')
def textures():
    # Tileable procedural PBR. Voronoi-ish small scales, granular sand and fine cracks.
    N=512;yy,xx=np.mgrid[:N,:N];x=xx/N*12;y=yy/N*12;d=np.full((N,N),99.);d2=d.copy();r0=np.random.default_rng(1612)
    offsets=r0.uniform(-.27,.27,(12,12,2))
    for i in [-1,0,1]:
        for k in [-1,0,1]:
            ix=np.floor(x).astype(int)+i;iy=np.floor(y).astype(int)+k;o=offsets[iy%12,ix%12];ds=(x-ix-.5-o[:,:,0])**2+(y-iy-.5-o[:,:,1])**2;d2=np.minimum(d2,np.maximum(d,ds));d=np.minimum(d,ds)
    edge=np.sqrt(d2)-np.sqrt(d);grain=r0.normal(0,1,(N,N));noise=gaussian_filter(grain,2,mode='wrap');height=.38*smooth(edge/.19)+.045*grain+.12*noise;gx=(np.roll(height,-1,1)-np.roll(height,1,1))*1.8;gy=(np.roll(height,-1,0)-np.roll(height,1,0))*1.8;normal=(unit(np.stack([-gx,gy,np.ones_like(gx)],-1))*.5+.5)*255
    tex={}
    for mat,base in [('hide',[100,151,173]),('plate',[65,127,170]),('belly',[188,185,164]),('horn',[196,186,155]),('fin',[190,130,82]),('finblue',[56,151,202])]:
        col=np.asarray(base)[None,None,:]*(.76+.23*smooth(edge/.15)+.11*noise+.045*grain)[...,None];rough=np.clip((112 if mat in ('hide','plate','finblue') else 150)+grain*8+20*(1-smooth(edge/.15)),0,255);orm=np.stack([np.clip(183+55*smooth(edge/.16),0,255),rough,np.zeros_like(rough)],-1)
        tex[mat]=[np.uint8(np.clip(col,0,255)),np.uint8(np.clip(normal,0,255)),np.uint8(orm)]
    return tex
# 60Hz simulation / 20Hz exported samples. No horizontal root motion.
ATT={'bite':(144,[(42,55)],(.65,30,52),23,('head','nose'),.45),'double_bite':(186,[(38,49),(86,98)],(1.1,28,95),21,('head','nose'),.45),'head_slam':(174,[(60,73)],(.55,45,70),28,('head','nose'),.55),'claw_l':(150,[(48,62)],(.45,35,60),22,('fore_wrist_l','fore_claw_2_l'),.40),'claw_r':(150,[(48,62)],(.45,35,60),22,('fore_wrist_r','fore_claw_2_r'),.40),'tail_l':(180,[(58,96)],None,28,('tail_09','tail_16'),.55),'tail_r':(180,[(58,96)],None,28,('tail_09','tail_16'),.55),'fin_ram':(168,[(48,68)],(2.2,36,72),25,('body','chest'),.86),'charge':(186,[(48,106)],(9.8,40,108),30,('head','nose'),.72),'water_jet':(192,[(66,84)],None,24,('head','nose'),.72),'water_sweep_l':(204,[(66,96)],None,25,('head','nose'),.70),'water_sweep_r':(204,[(66,96)],None,25,('head','nose'),.70),'water_burst':(216,[(78,94)],None,29,('head','nose'),.65),'leap':(198,[(70,86)],(4.2,45,84),32,('chest','nose'),.72),'back_splash':(168,[(55,72)],None,22,('tail_12','tail_17'),.56)}
OTHER={'idle':180,'walk':90,'run':54,'limp':108,'turn_l':96,'turn_r':96,'pivot_l':132,'pivot_r':132,'roar':120,'threat':132,'retreat':102,'flinch_head':56,'flinch_body':56,'topple':196,'stun':144,'sleep':180,'wake':96,'trap':120,'death':210,'fatigue':180,'capture':140,'paralysis':108,'swim':120,'dive_refill':420,'surface':96,'drink':168}
# Kari（Claude。v0.89.0）: 潜って給水する動き（dive_refill）の、沈む深さ（0〜1。1 = 4.45m）。もとは [(0,0),(30,0),(120,1),(246,1),(282,.40),(318,0)]:
# 当たらなくなる 30 tick から 1.5 秒かけて沈み、上がる時も 1.2 秒かけて浮くので、「見えているのに当たらない」間が長かった。
# 0.6 秒で沈み、岸へ着く直前の 0.47 秒で浮くようにした（水の中に居る区間 30〜318 tick は、もとのまま）
DIVE_DEPTH=[(0,0),(30,0),(66,1),(290,1),(318,0)]
# Kari（Claude。v0.89.0）: 横倒しの時の、体の軸の下げ（m）と、尾の丸め（節ごとの rad）
TOPPLE_DROP=-.45;TOPPLE_TAIL=.012
# Kari（Claude。v0.100.0）: 技の後の隙に、頭を下げる首の曲げ（rad）。Hi3D の体は頭が 0.9m 高いので、深く下げる（狩人の届く高さへ。bake_alvoda.py の後隙の確かめ）
LOW_NECK=.10 if BODY=='art' else .19
DURS={k:v[0] for k,v in ATT.items()}|OTHER;LOOPS={'idle','walk','run','limp','sleep','trap','fatigue','paralysis','swim'}
def interp(t,pts):return float(np.interp(t,[x[0] for x in pts],[x[1] for x in pts]))
def pose(n,t):
 D=DURS[n];u=t/D;ang=np.zeros((len(B),3));tr=rest.copy();tr[1:]-=rest[parent[1:]]
 def r(b,x=0,y=0,z=0):ang[J[b]]+=[x,y,z]
 def shift(b,x=0,y=0,z=0):tr[J[b]]+=[x,y,z]
 def tail(yaw=0,pitch=0,wave=0,phase=0):
  for i in range(1,18):r(f'tail_{i:02}',pitch*(.4+.6*i/17),yaw*(.55+.45*np.sin(i/17*PI))+wave*np.sin(phase-i*.53))
 def sails(fold=0,flutter=0,phase=0):
  for i in range(1,12):r(f'fin_{i:02}',-.40*fold,0,flutter*np.sin(phase-i*.7))
  for i in range(1,8):r(f'caudal_{i:02}',0,flutter*.8*np.sin(phase-i*.3),.13*fold*np.sin(i*.6))
 def gait(power,phase):
  for side,d in [('l',1),('r',-1)]:
   for k,offset in [('fore',0),('hind',PI)]:
    f=phase+(0 if d==1 else PI)+offset;r(f'{k}_upper_{side}',.29*power*np.sin(f),d*.12*power*np.cos(f),d*.10*power*np.cos(f));r(f'{k}_elbow_{side}',-.36*power*np.sin(f),0,d*.12*power*max(0,np.cos(f)));r(f'{k}_wrist_{side}',.23*power*np.sin(f),0,-d*.1*power*max(0,np.cos(f)))
  tail(wave=.075*power,phase=phase);r('neck',.04*power*np.cos(phase));sails(.12,.055*power,phase)
 if n in ATT:
  _,wins,mv,_,_,_=ATT[n];first=wins[0][0];last=wins[-1][1];h0=math.ceil((last+18)/6)*6;h1=math.floor((D-12)/6)*6
  a=interp(t,[(0,0),(max(1,first-32),.1),(first-8,1),(first,1),(last,.8),(h0,0),(h1,0),(D,0)]);b=interp(t,[(0,0),(first-8,0),(first+4,1),(last,1),(h0,0),(D,0)])
  low=interp(t,[(0,0),(last,0),(h0,1),(h1,1),(D,0)]);shift('body',y=-.18*low);r('neck',LOW_NECK*low);r('head',.09*low);side=1 if n.endswith('_l') else -1
  if n in ('bite','double_bite'):
   for f,e in wins:
    p=interp(t,[(0,0),(max(1,f-24),0),(f-5,1),(f+4,.25),(e,0),(D,0)]);r('jaw',.75*p);r('neck',-.23*p);r('head',-.17*p)
  elif n=='head_slam':r('chest',-.42*a+.55*b);r('neck',-.30*a+.40*b);r('jaw',.25*a)
  elif n.startswith('claw_'):
   s=n[-1];r('fore_upper_'+s,-.69*a+.38*b,side*.22*a,-side*.30*a);r('fore_elbow_'+s,-.47*a+.55*b,side*.25*b,side*.30*b);r('fore_wrist_'+s,.22*a-.50*b)
  elif n.startswith('tail_') or n=='back_splash':
   swing=interp(t,[(0,0),(first-12,-.14*side),(first,-.08*side),(last,.17*side),(h0,0),(D,0)]);tail(swing,.012*a);r('body',0,-swing*.9,.11*side*a);sails(.25*a,.15*b,t*.12)
  elif n in ('charge','fin_ram'):gait(a,2*PI*t/28);r('neck',.08*a);r('jaw',.15*b)
  elif n.startswith('water_'):
   r('chest',-.12*a);r('neck',-.18*a+.13*b);r('head',-.13*a+.16*b);r('jaw',.55*a+.20*b);r('gill_l',0,0,-.22*a);r('gill_r',0,0,.22*a);sails(0,.13*b,t*.23)
   if 'sweep' in n:r('neck',0,side*interp(t,[(0,0),(first,-.43),(last,.45),(h0,0),(D,0)]));r('head',0,side*.22*b)
  elif n=='leap':shift('body',y=.95*np.sin(PI*np.clip((t-45)/45,0,1)));r('chest',-.38*a+.24*b);r('neck',-.26*a);gait(a,t*.3);sails(.36*a,.07*b,t*.3)
 elif n in ('walk','run','limp'):gait({'walk':1,'run':1.5,'limp':.55}[n],2*PI*u);shift('body',y=.045*np.sin(4*PI*u))
 elif n in ('swim','dive_refill','surface'):
  depth=1 if n=='swim' else 1-smooth(u) if n=='surface' else interp(t,DIVE_DEPTH+[(D,0)]);shift('root',y=-4.45*depth);tail(wave=.13*depth,phase=t*.16);sails(.55*depth,.16*depth,t*.19);r('neck',.13*depth);r('head',-.06*depth)
  for s,d in [('l',1),('r',-1)]:
   for k in ('fore','hind'):r(f'{k}_upper_{s}',.55*depth,d*.20*depth,-d*.38*depth);r(f'{k}_elbow_{s}',-.49*depth,0,d*.22*depth)
  if n=='dive_refill':
   pause=interp(t,[(0,0),(306,0),(318,1),(396,1),(420,0)]);shift('body',y=-.16*pause);r('head',.12*pause)
 elif n in ('idle','fatigue','sleep','drink'):
  v=np.sin(2*PI*u);r('neck',.026*v);tail(wave=.008,phase=2*PI*u);sails(.07,.03,2*PI*u);shift('body',y=.025*v)
  if n=='fatigue':r('jaw',.2+.08*v);r('head',.16)
  if n=='drink':r('neck',.25*np.sin(PI*u));r('jaw',.3*np.sin(PI*u))
  if n=='sleep':shift('body',y=-.22);r('neck',.18);tail(.04)
  blink=max(0,1-abs(u-.73)/.045);r('lid_l',0,0,-.7*blink);r('lid_r',0,0,.7*blink)
 elif n in ('turn_l','turn_r','pivot_l','pivot_r','retreat'):
  v=np.sin(PI*u);d=1 if n.endswith('_l') else -1;gait(v,4*PI*u);tail(d*.07*v);r('neck',0,d*.2*v)
 elif n in ('roar','threat'):
  v=np.sin(PI*u);r('chest',-.28*v);r('neck',-.35*v);r('head',-.21*v);r('jaw',.75*v);sails(0,.16*v,t*.21)
 elif n in ('flinch_head','flinch_body','stun','trap','wake','paralysis'):
  v=np.sin(PI*u);r('head',-.28*v,.15*np.sin(4*PI*u)*v);r('jaw',.2*v);tail(wave=.035*v,phase=u*12);sails(.2*v,.07*v,t*.25);shift('body',y=-.10*v)
 elif n in ('topple','death','capture'):
  v=smooth(min(1,u*3)) if n in ('death','capture') else interp(u,[(0,0),(.24,1),(.72,1),(1,0)]);r('body',0,0,1.16*v);sails(.85*v,.05*v,t*.1);r('jaw',.26*v)
  # Kari（Claude。v0.89.0）: 横倒しの姿を直した。もとは、体の軸を 0.12m 上げて回すだけで、(1) 胴が地面から 0.5m 浮き、
  # (2) 下になる側（右）の脚が地面の 0.7m 下へ沈み、上になる側（左）の脚が 2.8m の高さへ突き出て固まり、(3) 尾の先が地面の下にあった（転倒・討伐・捕獲のどれも）。
  # 胴の脇が地面に着くまで軸を下げ、下の脚は腹の側へ畳み、上の脚は力を抜いて腹の前へ垂らし、首と頭を地面の側へ落とし、尾は地面に沿わせる
  shift('body',y=TOPPLE_DROP*v);tail(TOPPLE_TAIL*v)
  for k in ('fore','hind'):
   r(k+'_shoulder_r',0,0,1.2*v);r(k+'_elbow_r',0,0,-.25*v)
   r(k+'_shoulder_l',0,0,-.75*v);r(k+'_elbow_l',0,0,-.35*v);r(k+'_wrist_l',.3*v)
  r('neck',.05*v,-.20*v);r('head',.04*v,-.16*v)
 return tr,R.from_euler('xyz',ang).as_quat()
def anim_samples(name):
    D=DURS[name];ts=np.unique(np.r_[np.arange(0,D+1,3),D]).astype(int);v=[pose(name,int(t)) for t in ts];return ts,np.stack([x[0] for x in v]),np.stack([x[1] for x in v])
def world_frames(name):
    ts,tr,q=anim_samples(name);tt=np.arange(DURS[name]+1);p=np.stack([np.stack([np.interp(tt,ts,tr[:,i,k]) for k in range(3)],-1) for i in range(len(B))],1);rot=np.stack([Slerp(ts,R.from_quat(q[:,i]))(tt).as_matrix() for i in range(len(B))],1);w=p.copy();wr=rot.copy()
    for i,b in enumerate(parent):
        if b>=0:w[:,i]=w[:,b]+np.einsum('tij,tj->ti',wr[:,b],p[:,i]);wr[:,i]=wr[:,b]@rot[:,i]
    return w,wr
class GLB:
    def __init__(self):self.bin=bytearray();self.g={'asset':{'version':'2.0','generator':'Kari Alvoda V1 procedural mesh + FK skin'},'buffers':[{}],'bufferViews':[],'accessors':[],'materials':[],'textures':[],'images':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'nodes':[],'skins':[],'meshes':[],'animations':[]}
    def view(self,b,target=None):
        while len(self.bin)%4:self.bin.append(0)
        v={'buffer':0,'byteOffset':len(self.bin),'byteLength':len(b)};self.bin.extend(b)
        if target:v['target']=target
        self.g['bufferViews'].append(v);return len(self.g['bufferViews'])-1
    def acc(self,x,typ,target=None,mm=False):
        x=np.ascontiguousarray(x);ctype={np.dtype('float32'):5126,np.dtype('uint16'):5123,np.dtype('uint32'):5125}[x.dtype];v={'bufferView':self.view(x.tobytes(),target),'componentType':ctype,'count':len(x),'type':typ}
        if mm:v.update(min=np.atleast_1d(x.min(0)).tolist(),max=np.atleast_1d(x.max(0)).tolist())
        self.g['accessors'].append(v);return len(self.g['accessors'])-1
    def tex(self,x,jpeg=0):
        # Kari（Claude。v0.91.0）: jpeg = 品質（0 なら PNG）。原画に合わせた絵は大きいので、JPEG で入れる
        b=io.BytesIO()
        if jpeg:Image.fromarray(x).save(b,format='JPEG',quality=jpeg,subsampling=0)
        else:Image.fromarray(x).save(b,format='PNG',optimize=True)
        self.g['images'].append({'bufferView':self.view(b.getvalue()),'mimeType':'image/jpeg' if jpeg else 'image/png'});self.g['textures'].append({'source':len(self.g['images'])-1,'sampler':0});return len(self.g['textures'])-1
    def write(self,p):
        self.g['buffers'][0]['byteLength']=len(self.bin);j=json.dumps(self.g,separators=(',',':')).encode();j+=b' '*((-len(j))%4);self.bin+=b'\0'*((-len(self.bin))%4);p.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(self.bin))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(self.bin),b'BIN\0')+self.bin)
AO_FLOOR=.42  # Kari（Claude。v0.91.0）: 焼いた陰の、いちばん暗い所の掛け数
def build(quality,out,v1=False):
    M.clear()
    global rng
    rng=np.random.default_rng(291126)
    # Kari（Claude。v0.91.0。D-198）: 皮の形・細部・絵は、原画（D 案）に合わせて作り直したもの（art_model.py・art_textures.py・../sculptkit.py）。
    # 骨（106）と動き（41）は、このファイルのまま。--v1 で、ChatGPT の V1 の形（main_skin・limbs・head_detail・scales・fins・textures）を作る。
    art=None
    if BODY=='hi3d' and not v1:return build_hi3d(out,quality)
    if v1:main_skin(quality);limbs(quality);head_detail();scales(quality);fins(quality);tex=textures()
    else:
        import os,types,art_model
        art=art_model.build(types.SimpleNamespace(J=J,rest=rest,add=add,axial=axial,segment_weight=segment_weight,fixed=fixed));tex={}
        # Blender（Cycles）で焼いた陰（頂点ごと。tools/alvoda/blender_ao.py の出力）を、頂点の色へ掛ける。形を変えたら、焼き直す
        allp=np.concatenate([c[0] for arr in M.values() for c in arr])
        if os.environ.get('ALVODA_DUMP'):np.save(os.environ['ALVODA_DUMP'],allp)
        aof=P/'blender_ao.npz'
        if aof.is_file() and not os.environ.get('ALVODA_NO_AO'):
            ao=np.load(aof)['ao']
            if len(ao)==len(allp):
                off=0
                for mat,arr in M.items():
                    for c in arr:
                        k=len(c[0])
                        if mat not in ('fin','finblue'):c[6][:]=c[6]*(AO_FLOOR+(1-AO_FLOOR)*(ao[off:off+k,None]/255.))
                        off+=k
            else:print(f'blender_ao.npz: 頂点の数が合わない（{len(ao)} / {len(allp)}）。陰を掛けずに作る。tools/alvoda/blender_ao.py で焼き直す')
    g=GLB();total=0;verts=0
    for i,(name,pa,p) in enumerate(B):
        node={'name':name,'translation':(p-(rest[pa] if pa>=0 else 0)).tolist()};kids=[k for k,b in enumerate(parent) if b==i];
        if kids:node['children']=kids
        g.g['nodes'].append(node)
    ib=np.tile(np.eye(4,dtype=np.float32),(len(B),1,1));ib[:,3,:3]=-rest;g.g['skins']=[{'name':'Alvoda_deform','joints':list(range(len(B))),'skeleton':0,'inverseBindMatrices':g.acc(ib.reshape(-1,16),'MAT4')}]
    prim=[]
    colors={'mouth':([.22,.07,.055,1],.78),'dark':([.035,.023,.016,1],.75),'eye':([.15,.10,.055,1],.22),'iris':([.72,.37,.045,1],.30)}
    for mat,arr in M.items():
        p,n,uv,j,w,_,c=[np.concatenate(x,0) for x in zip(*arr)];fs=[];off=0
        for x in arr:fs.append(x[5]+off);off+=len(x[0])
        f=np.concatenate(fs,0);assert np.isfinite(p).all() and np.max(abs(w.sum(1)-1))<1e-5 and j.max()<len(B);total+=len(f);verts+=len(p)
        color,rough=colors.get(mat,([1,1,1,1],.84));m={'name':mat,'pbrMetallicRoughness':{'baseColorFactor':color,'metallicFactor':0.,'roughnessFactor':rough}}
        if art is not None:
            d=art[mat];m['pbrMetallicRoughness'].update(baseColorFactor=d.get('color',[1,1,1,1]),roughnessFactor=d.get('rough',.84),metallicFactor=d.get('metal',0.))
            if 'emissive' in d:m['emissiveFactor']=d['emissive']
            if 'tex' in d:
                a,b,o=g.tex(d['tex'][0],92),g.tex(d['tex'][1],94),g.tex(d['tex'][2],90);m['pbrMetallicRoughness'].update(baseColorTexture={'index':a},metallicRoughnessTexture={'index':o});m['normalTexture']={'index':b,'scale':d.get('nscale',1.)}
                if d.get('ao',0)>0:m['occlusionTexture']={'index':o,'strength':d['ao']}
                if d.get('glow',0)>0:m['emissiveTexture']={'index':a};m['emissiveFactor']=[d['glow']]*3
            if 'iridescence' in d:   # 鱗の干渉色（原画の「干渉光沢」）
                ir=d['iridescence'];m['extensions']={'KHR_materials_iridescence':{'iridescenceFactor':ir['factor'],'iridescenceIor':ir['ior'],'iridescenceThicknessMinimum':ir['tmin'],'iridescenceThicknessMaximum':ir['tmax']}};g.g['extensionsUsed']=['KHR_materials_iridescence']
        elif mat in tex:
            a,b,o=[g.tex(v) for v in tex[mat]];m['pbrMetallicRoughness'].update(baseColorTexture={'index':a},metallicRoughnessTexture={'index':o},roughnessFactor=1);m['normalTexture']={'index':b,'scale':.72 if mat=='plate' else .52};m['occlusionTexture']={'index':o,'strength':.62}
        if mat in ('fin','finblue'):m['doubleSided']=True
        g.g['materials'].append(m);attrs={k:g.acc(np.asarray(a,dtype=d),typ,34962,k=='POSITION') for k,a,d,typ in [('POSITION',p,'float32','VEC3'),('NORMAL',n,'float32','VEC3'),('TEXCOORD_0',uv,'float32','VEC2'),('JOINTS_0',j,'uint16','VEC4'),('WEIGHTS_0',w,'float32','VEC4'),('COLOR_0',c,'float32','VEC3')]};prim.append({'attributes':attrs,'indices':g.acc(f.ravel().astype('uint32'),'SCALAR',34963),'material':len(g.g['materials'])-1})
    g.g['meshes']=[{'name':'Alvoda_surface','primitives':prim}];g.g['nodes'].append({'name':'Alvoda_mesh','mesh':0,'skin':0});g.g['scenes']=[{'nodes':[0,len(B)]}];g.g['scene']=0
    for name in DURS:
        ts,tr,q=anim_samples(name);a={'name':'av_'+name,'channels':[],'samplers':[],'extras':{'durationTicks':DURS[name],'hitWindows':ATT[name][1] if name in ATT else [],'loop':name in LOOPS}};ti=g.acc(np.float32(ts/60),'SCALAR',mm=True)
        for i in range(len(B)):
            for path,v,typ in [('rotation',q[:,i],'VEC4'),('translation',tr[:,i],'VEC3')]:
                base=np.array([0,0,0,1]) if path=='rotation' else rest[i]-(rest[parent[i]] if parent[i]>=0 else 0)
                if np.max(np.abs(v-base))<1e-7:continue
                a['samplers'].append({'input':ti,'output':g.acc(v.astype('float32'),typ),'interpolation':'LINEAR'});a['channels'].append({'sampler':len(a['samplers'])-1,'target':{'node':i,'path':path}})
        if not a['channels']:continue
        g.g['animations'].append(a)
    out.mkdir(parents=True,exist_ok=True);p=out/f'alvoda_{quality}.glb';g.write(p);print(json.dumps({'path':str(p),'vertices':verts,'triangles':total,'bones':len(B),'animations':len(g.g['animations']),'bytes':p.stat().st_size},ensure_ascii=False));return p
def build_hi3d(out,quality):
    """Kari（Claude。v0.100.0。D-210）: 体 = 利用者の Hi3D のモデル（hi3d_body.py）。材質は 4 つ（plate = 体・fin = 背鰭の膜・finblue = 尾鰭の膜・mouth = 開いた口の中）。
    絵は、届いたモデルの色と、金属・粗さ（JPEG のまま入れる）。法線の絵・焼いた陰は無い（Hi3D の色の絵に、陰が描いてある）"""
    import hi3d_body
    groups,cjpg,mjpg,stats=hi3d_body.build(J,rest)
    g=GLB();total=0;verts=0
    for i,(name,pa,p) in enumerate(B):
        node={'name':name,'translation':(rest[i]-(rest[pa] if pa>=0 else 0)).tolist()};kids=[k for k,b in enumerate(parent) if b==i]
        if kids:node['children']=kids
        g.g['nodes'].append(node)
    ib=np.tile(np.eye(4,dtype=np.float32),(len(B),1,1));ib[:,3,:3]=-rest;g.g['skins']=[{'name':'Alvoda_deform','joints':list(range(len(B))),'skeleton':0,'inverseBindMatrices':g.acc(ib.reshape(-1,16),'MAT4')}]
    def raw(b):
        g.g['images'].append({'bufferView':g.view(b),'mimeType':'image/jpeg'});g.g['textures'].append({'source':len(g.g['images'])-1,'sampler':0});return len(g.g['textures'])-1
    ct,mt=raw(cjpg),raw(mjpg);prim=[]
    for mat,(p,f,uv,j,w,col) in groups.items():
        if not len(f):continue
        n=hi3d_body.welded_normals(p,f).astype(np.float32)
        if mat=='mouth':
            m={'name':mat,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0.,'roughnessFactor':.42},'doubleSided':True}   # 口の中（v0.102.0）: 色は頂点の色。ぬれたつや
        else:
            m={'name':mat,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'baseColorTexture':{'index':ct},'metallicRoughnessTexture':{'index':mt},'metallicFactor':HI3D_METAL,'roughnessFactor':1.}}
            if mat in ('fin','finblue'):m['doubleSided']=True
        g.g['materials'].append(m)
        attrs={k:g.acc(np.asarray(a,dtype=d),typ,34962,k=='POSITION') for k,a,d,typ in [('POSITION',p,'float32','VEC3'),('NORMAL',n,'float32','VEC3'),('TEXCOORD_0',uv,'float32','VEC2'),('JOINTS_0',j,'uint16','VEC4'),('WEIGHTS_0',w,'float32','VEC4')]}
        if col is not None:attrs['COLOR_0']=g.acc(np.asarray(col,dtype='float32'),'VEC3',34962)
        prim.append({'attributes':attrs,'indices':g.acc(np.asarray(f).ravel().astype('uint32'),'SCALAR',34963),'material':len(g.g['materials'])-1});total+=len(f);verts+=len(p)
    g.g['meshes']=[{'name':'Alvoda_surface','primitives':prim}];g.g['nodes'].append({'name':'Alvoda_mesh','mesh':0,'skin':0});g.g['scenes']=[{'nodes':[0,len(B)]}];g.g['scene']=0
    g.g['asset']['generator']='Kari Alvoda Hi3D body (user Hi3D model) + FK skin'
    animations(g)
    out.mkdir(parents=True,exist_ok=True);p=out/f'alvoda_{quality}.glb';g.write(p);print(json.dumps({'path':str(p),'vertices':verts,'triangles':total,'bones':len(B),'animations':len(g.g['animations']),'bytes':p.stat().st_size,**{'hi3d':stats}},ensure_ascii=False));return p
HI3D_METAL=1.  # 届いたモデルの金属の度合い（絵の青）に掛ける数
def animations(g):
    for name in DURS:
        ts,tr,q=anim_samples(name);a={'name':'av_'+name,'channels':[],'samplers':[],'extras':{'durationTicks':DURS[name],'hitWindows':ATT[name][1] if name in ATT else [],'loop':name in LOOPS}};ti=g.acc(np.float32(ts/60),'SCALAR',mm=True)
        for i in range(len(B)):
            for path,v,typ in [('rotation',q[:,i],'VEC4'),('translation',tr[:,i],'VEC3')]:
                base=np.array([0,0,0,1]) if path=='rotation' else rest[i]-(rest[parent[i]] if parent[i]>=0 else 0)
                if np.max(np.abs(v-base))<1e-7:continue
                a['samplers'].append({'input':ti,'output':g.acc(v.astype('float32'),typ),'interpolation':'LINEAR'});a['channels'].append({'sampler':len(a['samplers'])-1,'target':{'node':i,'path':path}})
        if not a['channels']:continue
        g.g['animations'].append(a)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--quality',choices=['mobile','game','master'],default='game');ap.add_argument('--out',type=Path,default=P.parent/'models');ap.add_argument('--v1',action='store_true');a=ap.parse_args();build(a.quality,a.out,a.v1)
