"""Delvas original skinned game model. Python 3 + numpy/scipy/Pillow. metres, Y up/+Z forward.
Run python build_delvas.py --out ../models --quality game (or master/mobile)."""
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
bone('root',None,(0,0,0));bone('body','root',(0,1.05,.8));bone('chest','body',(0,1.05,2.0));bone('neck','chest',(0,.91,2.9));bone('head','neck',(0,.73,3.66));bone('nose','head',(0,.54,5.28));bone('jaw','head',(0,.55,3.60))
for i,z in enumerate(np.linspace(.25,-7.95,25)):
    y=.23+.78*max(0,1-abs(z)/8.2)**.76
    bone(f'tail_{i+1:02}', 'body' if i==0 else f'tail_{i:02}',(0,y,z))
for s,d in [('l',1),('r',-1)]:
    for n,pa,p in [('shoulder','chest',(d*.69,1.06,2.0)),('upper','shoulder',(d*.94,.91,2.03)),('elbow','upper',(d*1.42,.62,1.68)),('wrist','elbow',(d*1.62,.33,2.12)),('palm','wrist',(d*1.73,.21,2.48))]:bone(n+'_'+s,pa if pa=='chest' else pa+'_'+s,p)
    for i in range(4):
        x=d*(1.42+i*.19);z=2.64+.1*(1-abs(i-1.5)/1.5)
        bone(f'digit_{i+1}_{s}','palm_'+s,(x,.18,z));bone(f'claw_{i+1}_{s}',f'digit_{i+1}_{s}',(x+d*.03,.12,z+.27))
    bone('eye_'+s,'head',(d*.62,.94,4.18));bone('lid_'+s,'eye_'+s,(d*.62,.94,4.18))
    bone('brow_'+s,'head',(d*.52,1.15,3.95))
    bone('cheek_'+s,'head',(d*.69,.66,3.85))
bone('tongue','jaw',(0,.43,4.07))
rest=np.array([b[2] for b in B]);parent=np.array([b[1] for b in B]);M={}
# z, center height, half width, upper height, lower height
PROFILE=np.array([[-8.10,.18,.025,.027,.024],[-7.8,.20,.10,.11,.10],[-7.2,.31,.24,.24,.24],[-6.4,.45,.39,.38,.36],[-5.4,.63,.56,.53,.51],[-4.2,.82,.73,.69,.68],[-3,.97,.91,.81,.81],[-1.7,1.03,1.01,.87,.88],[-.4,1.06,1.08,.89,.92],[.8,1.06,1.10,.91,.92],[1.75,1.06,1.04,.83,.85],[2.4,.98,.86,.65,.69],[2.9,.88,.75,.55,.48],[3.35,.80,.76,.51,.35],[3.75,.74,.76,.46,.25],[4.15,.66,.67,.40,.18],[4.62,.57,.53,.28,.14],[5.0,.50,.36,.15,.10],[5.24,.48,.15,.075,.07],[5.30,.48,.025,.025,.025]])
prof=PchipInterpolator(PROFILE[:,0],PROFILE[:,1:],axis=0)
AX=sorted([J[x] for x in ['nose','head','neck','chest','body']+[f'tail_{i+1:02}' for i in range(25)]],key=lambda i:rest[i,2]);AZ=rest[AX,2]
def axial(z):
    ix=np.clip(np.searchsorted(AZ,z)-1,0,len(AZ)-2);t=smooth((z-AZ[ix])/(AZ[ix+1]-AZ[ix]));j=np.zeros((np.size(z),4),np.uint16);w=np.zeros_like(j,float);j[:,:2]=np.stack([np.array(AX)[ix],np.array(AX)[ix+1]],-1);w[:,:2]=np.stack([1-t,t],-1);return j,w
def fixed(n,N):j=np.zeros((N,4),np.uint16);j[:,0]=J[n];w=np.zeros((N,4));w[:,0]=1;return j,w
def segment_weight(p,names):
    best=np.full(len(p),np.inf);j=np.zeros((len(p),4),np.uint16);w=np.zeros_like(j,float)
    for na,nb in zip(names[:-1],names[1:]):
        a,b=J[na],J[nb];v=rest[b]-rest[a];t=np.clip((p-rest[a])@v/(v@v),0,1);d=np.sum((p-rest[a]-t[:,None]*v)**2,axis=1);m=d<best;best[m]=d[m];u=smooth(t[m]);j[m,:2]=[a,b];w[m,:2]=np.stack([1-u,u],-1)
    return j,w
def skin(z,a,detail=True):
    z,a=np.broadcast_arrays(z,a);y,wx,up,dn=np.moveaxis(prof(np.clip(z,-8.1,5.3)),-1,0);c=np.cos(a);s=np.sin(a);h=np.where(c>=0,up,dn)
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
    c=np.cos(a);t=(.6+.4*np.cos(z*3.4+.5*np.sin(a*4)))*.12;d=np.clip((c+.3)*.7,0,1);base=np.stack([.93-.25*d,.84-.26*d,.70-.25*d],-1);return np.clip(base*(1-t[...,None]),.2,1)
def main_skin(quality):
    N,K={'mobile':(260,72),'game':(390,96),'master':(750,168)}[quality];z=np.linspace(-8.1,5.3,N);a=np.linspace(-PI,PI,K+1);zz,aa=np.meshgrid(z,a,indexing='ij');p=skin(zz,aa).reshape(-1,3);eps=.002;n=unit(np.cross((skin(zz+eps,aa)-skin(zz-eps,aa)),(skin(zz,aa+eps)-skin(zz,aa-eps)))).reshape(-1,3); # cross z, angle inward? correct below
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
            p=np.array([surf(float(np.clip(u+i*.034,.01,.99)),a+j*.23)[0] for i,j in poly]);vv=np.vstack([p,p.mean(0)+(p-p.mean(0))*.72,p.mean(0)]);j,w=segment_weight(vv,names);sculpt_plate(p,n,j,w,np.array([.80,.65,.45])*rng.uniform(.82,1.12))

def ellipsoid(mat,c,r,b,steps=20,sides=32,color=(1,1,1),rot=None):
    th=np.linspace(.001,PI-.001,steps);ph=np.linspace(0,2*PI,sides+1);t,a=np.meshgrid(th,ph,indexing='ij');q=np.stack([np.sin(t)*np.cos(a),np.cos(t),np.sin(t)*np.sin(a)],-1);p=q*np.array(r);n=unit(q/np.array(r));
    if rot is not None:p=rot.apply(p.reshape(-1,3)).reshape(p.shape);n=rot.apply(n.reshape(-1,3)).reshape(n.shape)
    p=(p+c).reshape(-1,3);j,w=fixed(b,len(p));add(mat,p,grid_faces(steps,sides+1,False),np.stack([a.ravel()/2/PI,t.ravel()/PI],-1),j,w,np.tile(color,(len(p),1)),n.reshape(-1,3))
def limbs(quality):
    for s,d in [('l',1),('r',-1)]:
        ns=[n+'_'+s for n in ['shoulder','upper','elbow','wrist','palm']];centers=[(d*.55,1.08,2.06),*rest[[J[n] for n in ns]],(d*1.73,.18,2.69)];tube('hide',centers,[.25,.52,.54,.44,.32,.32,.10],[.28,.53,.50,.42,.28,.21,.08],ns,68,48,(.75,.64,.49))
        for i in range(4):
            b=f'digit_{i+1}_{s}';k=f'claw_{i+1}_{s}';q=rest[J[b]];v=rest[J[k]];base=np.array([d*(1.49+i*.15),.24,2.43]);tube('hide',[base,q,v], [.15,.15,.065],[.14,.13,.06],['palm_'+s,b,k],23,24,(.72,.60,.45));tip=v+[d*.035,-.075,.24-.026*abs(i-1.5)];tube('horn',[v-[0,-.03,.07],v+[0,.015,.06],tip],[.10,.085,.003],[.10,.065,.003],None,18,20,(.8,.71,.54),k)
        arm_scutes(np.array(centers),[.25,.52,.54,.44,.32,.32,.10],[.28,.53,.50,.42,.28,.21,.08],ns)
def head_detail():
    # Lower jaw aligned just under upper skull. Inner mouth is separate dark tissue.
    ns='jaw';tube('hide',[(0,.52,3.50),(0,.40,3.90),(0,.37,4.50),(0,.40,5.02),(0,.44,5.27)],[.31,.63,.49,.28,.015],[.11,.15,.12,.075,.015],None,70,56,(.71,.57,.40),ns)
    ellipsoid('mouth',(0,.52,4.23),(.56,.045,.78),'head',22,40,(.65,.43,.36));ellipsoid('mouth',(0,.48,4.27),(.46,.035,.72),'jaw',18,36,(.71,.45,.37));ellipsoid('mouth',(0,.52,4.36),(.16,.05,.49),'tongue',20,28,(.95,.63,.56))
    for s,d in [('l',1),('r',-1)]:
        # sockets, eyeballs, iris and slit pupil: side-facing, tucked under brow
        c=rest[J['eye_'+s]];ellipsoid('dark',c+[d*.014,0,0],(.075,.154,.21),'head',24,40,(.6,.54,.44));ellipsoid('eye',c+[d*.063,.004,.025],(.063,.091,.132),'eye_'+s,24,36);ellipsoid('iris',c+[d*.132,.005,.032],(.015,.062,.067),'eye_'+s,24,36);ellipsoid('dark',c+[d*.145,.005,.035],(.008,.059,.019),'eye_'+s,20,32);ellipsoid('hide',c+[-d*.015,.120,-.025],(.115,.085,.245),'lid_'+s,18,32,(.48,.39,.31));ellipsoid('hide',c+[-d*.006,-.112,-.035],(.105,.050,.19),'head',18,30,(.65,.49,.36));ellipsoid('dark',(d*.28,.565,5.045),(.065,.039,.10),'head',14,22,(.4,.34,.28))
        # Angular skull shield plates fused visually into the existing skin, not separate oval rocks.
        shape=np.array([[-1,0],[-.75,-.8],[-.15,-1],[.8,-.68],[1,0],[.75,.7],[-.1,1],[-.8,.65]])
        for i in range(5):
            z=3.38+i*.36;ac=d*(.67-.075*i);dz=.25-.019*i;da=.19-.009*i
            zz=z+shape[:,0]*dz;aa=ac+shape[:,1]*da;p=skin(zz,aa);n=np.array([np.sin(ac),np.cos(ac),.03]);j,w=fixed('brow_'+s if i<2 else 'head',17);sculpt_plate(p,n,j,w,np.array([.88,.72,.52])*(1-.025*i))
        for i,z in enumerate(np.linspace(3.87,5.1,12)):
            x=d*(.54-.28*((z-3.87)/1.23)**1.3);h=.10+.07*np.sin(i*.47)**2
            for upper in [True,False]:
                y=.56 if upper else .44;b='head' if upper else 'jaw';dr=-1 if upper else 1;zz=z-(.025 if upper else 0);tube('horn',[(x,y,zz),(x*.99,y+dr*h*.6,zz-.025),(x*.97,y+dr*h,zz-.055)],[.047,.034,.002],[.042,.028,.002],None,10,12,(.86,.76,.57),b)
def scales(quality):
    # Each plate follows the continuous body's rest surface and blends to adjacent spine bones.
    step={'mobile':.25,'game':.176,'master':.115}[quality];ring=0
    for z0 in np.arange(-7.85,5.14,step):
        y,wx,up,dn=prof(z0);rr=(wx+(up+dn)/2)/2;count=max(5,int(2*PI*rr/(step*.87)));ring+=1
        for k in range(count):
            a=-PI+(k+.5*(ring%2))/count*2*PI;co=np.cos(a)
            if co<-.68 or (z0>3.65 and abs(a)>1.05):continue
            dz=step*rng.uniform(.53,.81);da=PI/count*rng.uniform(.82,1.06);h=min(.075,.03+rr*.035)*rng.uniform(.7,1.2);h*=.5+.5*max(0,co);u=rng.uniform(.72,1.17)*(.90+.10*np.sin(z0*2.4+a*.9))
            # shield-shaped layered osteoderm: eight perimeter vertices, inset ridge, top apex
            shape=np.array([[-1,0],[-.80,-.70],[-.13,-1],[.75,-.73],[1,0],[.73,.70],[-.13,1],[-.85,.68]])
            zz=z0+shape[:,0]*dz;aa=a+shape[:,1]*da;q=skin(zz,aa);n=unit(np.stack([np.sin(aa),np.cos(aa),np.zeros_like(aa)],-1));outer=q-n*.006;inner=skin(z0+shape[:,0]*dz*.69,a+shape[:,1]*da*.73)+n*(h*.68);ap=skin(z0+.12*dz,a)+np.array([np.sin(a),np.cos(a),0])*h
            p=np.vstack([outer,inner,ap]);f=[]
            for i in range(8):b=(i+1)%8;f.extend([[i,b,8+i],[b,8+b,8+i],[8+i,8+b,16]])
            n0=unit(np.stack([np.sin(np.r_[aa,aa,a]),np.cos(np.r_[aa,aa,a]),np.zeros(17)],-1));j,w=axial(p[:,2]);col=np.tile(np.array([.84,.73,.57])*u*(.92+.08*max(co,0)),(17,1));col[:8]*=.73;col[16]*=1.08;add('plate',p,f,np.stack([p[:,2]*1.4,p[:,0]*1.2+p[:,1]],-1),j,w,np.clip(col,.08,1),n0)
    # Wide overlapping ventral scutes; visible when rolling or rearing
    for z in np.arange(-6.9,3.4,step*1.2):
        a=np.linspace(PI*.72,PI*1.28,21);zz=np.stack([z+np.zeros(21),z+step*.91+np.zeros(21)]);aa=np.stack([a,a]);p=skin(zz,aa).reshape(-1,3);n=np.stack([np.sin(aa.ravel()),np.cos(aa.ravel()),np.zeros(42)],-1);p+=n*.018;j,w=axial(p[:,2]);add('belly',p,grid_faces(2,21,False),np.stack([aa.ravel(),zz.ravel()],-1),j,w,np.tile([.79,.68,.52],(42,1)),n)
def textures():
    # Tileable procedural PBR. Voronoi-ish small scales, granular sand and fine cracks.
    N=512;yy,xx=np.mgrid[:N,:N];x=xx/N*12;y=yy/N*12;d=np.full((N,N),99.);d2=d.copy();r0=np.random.default_rng(1612)
    offsets=r0.uniform(-.27,.27,(12,12,2))
    for i in [-1,0,1]:
        for k in [-1,0,1]:
            ix=np.floor(x).astype(int)+i;iy=np.floor(y).astype(int)+k;o=offsets[iy%12,ix%12];ds=(x-ix-.5-o[:,:,0])**2+(y-iy-.5-o[:,:,1])**2;d2=np.minimum(d2,np.maximum(d,ds));d=np.minimum(d,ds)
    edge=np.sqrt(d2)-np.sqrt(d);grain=r0.normal(0,1,(N,N));noise=gaussian_filter(grain,2,mode='wrap');height=.38*smooth(edge/.19)+.045*grain+.12*noise;gx=(np.roll(height,-1,1)-np.roll(height,1,1))*1.8;gy=(np.roll(height,-1,0)-np.roll(height,1,0))*1.8;normal=(unit(np.stack([-gx,gy,np.ones_like(gx)],-1))*.5+.5)*255
    tex={}
    for mat,base in [('hide',[163,128,89]),('plate',[185,145,102]),('belly',[184,157,117]),('horn',[202,173,124])]:
        col=np.asarray(base)[None,None,:]*(.76+.23*smooth(edge/.15)+.11*noise+.045*grain)[...,None];rough=np.clip(184+grain*8+20*(1-smooth(edge/.15)),0,255);orm=np.stack([np.clip(183+55*smooth(edge/.16),0,255),rough,np.zeros_like(rough)],-1)
        tex[mat]=[np.uint8(np.clip(col,0,255)),np.uint8(np.clip(normal,0,255)),np.uint8(orm)]
    return tex
# Animation: explicit independent motion curves, local FK; all controller displacement is external.
# name: ticks, attack windows, movement [metres,start,end], damage, bone pair, radius
ATT={
 'bite':(132,[(36,48)],(.65,24,45),23,('head','nose'),.37), 'double_bite':(180,[(36,46),(80,91)],(1.2,25,90),20,('head','nose'),.38),
 'head_slam':(156,[(55,68)],(.45,43,66),28,('head','nose'),.48), 'shovel':(150,[(51,70)],(1.5,38,72),24,('head','nose'),.52),
 'claw_l':(142,[(47,62)],(.35,38,60),22,('wrist_l','claw_2_l'),.30),'claw_r':(142,[(47,62)],(.35,38,60),22,('wrist_r','claw_2_r'),.30),
 'tail_l':(168,[(54,90)],None,25,('tail_18','tail_24'),.45),'tail_r':(168,[(54,90)],None,25,('tail_18','tail_24'),.45),
 'body_l':(174,[(55,91)],None,25,('tail_04','tail_10'),.78),'body_r':(174,[(55,91)],None,25,('tail_04','tail_10'),.78),
 'charge':(174,[(44,100)],(10.5,38,104),29,('head','nose'),.67),'sand_rush':(396,[(105,124)],(7.8,42,112),33,('head','nose'),.68),
 'emerge':(368,[(77,96)],(1.3,65,92),30,('head','nose'),.68),'rear_crash':(190,[(72,88)],(.6,61,84),31,('head','nose'),.60),
 'sand_throw':(162,[(54,68)],None,21,('head','nose'),.45), 'coil_snap':(186,[(67,88)],None,27,('head','nose'),.54),
}
OTHER={'idle':180,'walk':90,'run':54,'limp':108,'turn_l':96,'turn_r':96,'pivot_l':132,'pivot_r':132,'roar':120,'threat':132,'dig':108,'burrow':90,'tunnel':96,'surface':96,'retreat':102,'flinch_head':56,'flinch_body':56,'topple':196,'stun':144,'sleep':180,'wake':96,'trap':120,'death':210,'fatigue':180,'capture':140,'paralysis':108}
DURS={k:v[0] for k,v in ATT.items()}|OTHER
# Kari（Claude。v0.107.0。D-216）: 砂に潜る 2 つの技（砂中突進・突き上げ）の後に、砂へ体を沈めて、背中だけを出して休む（隙）。
# 長さは、届いた 216・192 tick から 396・368 tick へ（休む 3 秒と、沈む・出る間）。値は、沈み始め・休む始め・休む終わり・出終わりの tick
REST={'sand_rush':(138,164,344,380),'emerge':(110,136,316,352)}
REST_DEPTH=.5     # 休む間の沈み（2.25m の何割 = 1.125m）。背の鱗板が出て、頭・前脚・尾は砂の下
def rest_weight(n,t):
    if n not in REST:return 0.
    s0,s1,r1,u=REST[n];return interp(t,[(0,0),(s0,0),(s1,1),(r1,1),(u,0),(DURS[n],0)])
TAIL_DROOP=-.034  # Kari（Claude。v0.88.0）: 横倒しの時の、尾の付け根の下げ（rad）
LOOPS={'idle','walk','run','limp','tunnel','sleep','trap','fatigue','paralysis'}
def interp(t,pts):return float(np.interp(t,[x[0] for x in pts],[x[1] for x in pts]))
def pose(n,t):
    D=DURS[n];u=t/D;ang=np.zeros((len(B),3));tr=rest.copy();tr[1:]-=rest[parent[1:]]
    def r(b,x=0,y=0,z=0):ang[J[b]]+=[x,y,z]
    def shift(b,x=0,y=0,z=0):tr[J[b]]+=[x,y,z]
    def tail(yaw=0,pitch=0,wave=0,phase=0):
        for i in range(1,26):r(f'tail_{i:02}',pitch*(.4+.6*i/25),yaw*(.65+.35*np.sin(i/25*PI))+wave*np.sin(phase-i*.52),0)
    def gait(power,phase):
        for s,d in [('l',1),('r',-1)]:
            f=phase+(0 if d==1 else PI);r('upper_'+s,.22*power*np.sin(f),d*.13*power*np.cos(f),d*.09*power*np.cos(f));r('elbow_'+s,-.22*power*np.sin(f),0,d*.18*power*max(0,np.cos(f)));r('wrist_'+s,.13*power*np.sin(f),0,-d*.12*power*max(0,np.cos(f)))
        tail(wave=.085*power,phase=phase);r('neck',.035*power*np.cos(phase))
    if n in ATT:
        _,wins,mv,_,_,_=ATT[n];first=wins[0][0];last=wins[-1][1];start=max(0,first-30);hold0=math.ceil((last+18)/6)*6;hold1=math.floor((D-12)/6)*6
        # prepare, attack, recover to absolutely stationary low target, then return
        a=interp(t,[(0,0),(start,.1),(first-7,1),(first,1),(last,.8),(hold0,0),(hold1,0),(D,0)])
        b=interp(t,[(0,0),(first-8,0),(first+4,1),(last,1),(hold0,0),(hold1,0),(D,0)])
        low=interp(t,[(0,0),(last,0),(hold0,1),(hold1,1),(D,0)])
        shift('body',y=-.10*low);r('neck',.09*low);r('head',.10*low)
        side=1 if n.endswith('_l') else -1
        if n in ('bite','double_bite'):
            for f,e in wins:
                p=interp(t,[(0,0),(max(0,f-20),0),(f-4,1),(f+4,.2),(e,0),(D,0)]);r('jaw',.62*p);r('neck',-.18*p);r('head',-.16*p)
        elif n in ('head_slam','shovel','sand_throw','rear_crash'):
            power={'head_slam':.53,'shovel':.30,'sand_throw':.26,'rear_crash':.83}[n];r('chest',-power*a+power*b*.72);r('neck',-.28*a+.45*b);r('head',-.20*a+.22*b);r('jaw',.22*a);tail(0,.025*a)
        elif n.startswith('claw_'):
            s=n[-1];r('upper_'+s,-.65*a+.28*b,side*.31*a,-side*.40*a);r('elbow_'+s,-.50*a+.50*b,side*.25*b,side*.35*b);r('wrist_'+s,.24*a-.55*b);r('neck',0,-side*.14*a)
        elif n.startswith('tail_') or n.startswith('body_'):
            swing=interp(t,[(0,0),(first-12,-.12*side),(first,-.08*side),(last,.13*side),(hold0,0),(D,0)]);tail(swing,.008*a);r('body',0,-swing*.9,.14*side*a)
        elif n=='charge':gait(a,2*PI*t/30);r('head',.07*a);r('jaw',.16*b)
        elif n in ('sand_rush','emerge'):
            if n=='sand_rush':depth=interp(t,[(0,0),(28,.25),(50,1),(85,1),(105,.1),(120,0),(D,0)])
            else:depth=interp(t,[(0,0),(34,.72),(58,.72),(77,0),(D,0)])
            # Kari（Claude。v0.107.0）: 休む間（sunk）は、根元を沈めて、頭を下げ（鼻先から砂へ）、尾も少し沈める。背は、ゆっくり息をする（1.6 秒で 3cm）
            sunk=rest_weight(n,t)
            shift('root',y=-2.25*(depth+REST_DEPTH*sunk));r('chest',.36*depth-.36*b+.12*sunk);r('neck',.35*depth-.38*b+.32*sunk);r('head',.24*depth-.18*b+.28*sunk);r('jaw',.45*b);tail(wave=.075*depth,phase=t*.19);gait(depth*.7,t*.26)
            tail(0,-.006*sunk);shift('body',y=.03*sunk*np.sin(2*PI*t/96))
        elif n=='coil_snap':tail(.09*a-.10*b);r('neck',0,-.42*a+.36*b);r('head',0,-.25*a+.30*b);r('jaw',.5*a-.2*b)
    elif n in ('walk','run','limp','tunnel'):
        gait({'walk':1,'run':1.6,'limp':.52,'tunnel':1.2}[n],2*PI*u);shift('body',y=.035*np.sin(4*PI*u));
        if n=='tunnel':shift('root',y=-2.25)
    elif n in ('idle','fatigue','sleep'):
        v=np.sin(2*PI*u);r('neck',.025*v);tail(wave=.008,phase=2*PI*u);shift('body',y=.024*v)
        if n=='fatigue':r('jaw',.17+.07*v);r('head',.17)
        if n in ('idle','fatigue'):
            blink=max(0,1-abs(u-.73)/.045);r('lid_l',0,0,-.7*blink);r('lid_r',0,0,.7*blink)
        if n=='sleep':shift('body',y=-.16);r('neck',.22);r('head',.12);tail(.04)
    elif n in ('turn_l','turn_r','pivot_l','pivot_r','retreat'):
        v=np.sin(PI*u);d=1 if n.endswith('_l') else -1;gait(v,4*PI*u);tail(d*.055*v);r('neck',0,d*.18*v)
    elif n in ('dig','burrow','surface'):
        depth= smooth(u) if n=='burrow' else 1-smooth(u) if n=='surface' else .24*np.sin(PI*u);shift('root',y=-2.25*depth);r('neck',.46*np.sin(PI*u));gait(np.sin(PI*u),6*PI*u)
    elif n in ('roar','threat'):
        v=np.sin(PI*u);r('chest',-.25*v);r('neck',-.32*v);r('head',-.20*v);r('jaw',.62*v);tail(.015*v)
    elif n in ('flinch_head','flinch_body','stun','trap','wake','paralysis'):
        v=np.sin(PI*u);r('head',-.25*v, .14*np.sin(4*PI*u)*v);r('jaw',.20*v);tail(wave=.025*v,phase=u*12);shift('body',y=-.07*v)
    elif n in ('topple','death','capture'):
        v=smooth(min(1,u*3)) if n in ('death','capture') else interp(u,[(0,0),(.25,1),(.72,1),(1,0)]);r('body',0,0,1.25*v);shift('body',y=.14*v);tail(.055*v);r('jaw',.28*v)
        # Kari（Claude。v0.88.0）: 尾（胴の後ろ 25 節）の、体のひねりを戻す。もとは、横倒しの体の向きのまま尾を横へ丸めていたので、
        # 丸まりが下を向き、尾の先が地面の 3.2m 下へ沈んでいた（転倒・討伐・捕獲のどれも）。尾の初めの 8 節で、ひねりを少しずつ戻し、
        # その間は丸めない（丸まりは、平らに戻った 9 節目から）。前半身（胸・前脚・頭）の横倒しは、もとのまま
        for i in range(1,9):
            k=f'tail_{i:02}';ang[J[k]]=[0,0,-1.25*v/8]
        # 体を 0.14m 持ち上げた分、尾が浮くので、尾の付け根で少し下げる（尾の先が、立っている時と同じ高さで地面に着く）
        ang[J['tail_09']][0]+=TAIL_DROOP*v
    return tr,R.from_euler('xyz',ang).as_quat()
def anim_samples(name):
    D=DURS[name];ts=np.unique(np.r_[np.arange(0,D+1,3),D]).astype(int);v=[pose(name,int(t)) for t in ts];return ts,np.stack([x[0] for x in v]),np.stack([x[1] for x in v])
def world_frames(name):
    ts,tr,q=anim_samples(name);tt=np.arange(DURS[name]+1);p=np.stack([np.stack([np.interp(tt,ts,tr[:,i,k]) for k in range(3)],-1) for i in range(len(B))],1);rot=np.stack([Slerp(ts,R.from_quat(q[:,i]))(tt).as_matrix() for i in range(len(B))],1);w=p.copy();wr=rot.copy()
    for i,b in enumerate(parent):
        if b>=0:w[:,i]=w[:,b]+np.einsum('tij,tj->ti',wr[:,b],p[:,i]);wr[:,i]=wr[:,b]@rot[:,i]
    return w,wr
class GLB:
    def __init__(self):self.bin=bytearray();self.g={'asset':{'version':'2.0','generator':'Kari Delvas V1 procedural mesh + FK skin'},'buffers':[{}],'bufferViews':[],'accessors':[],'materials':[],'textures':[],'images':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'nodes':[],'skins':[],'meshes':[],'animations':[]}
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
        # Kari（Claude。v0.90.0）: jpeg = 品質（0 なら PNG）。原画に合わせた絵は大きいので、JPEG で入れる
        b=io.BytesIO()
        if jpeg:Image.fromarray(x).save(b,format='JPEG',quality=jpeg,subsampling=0)
        else:Image.fromarray(x).save(b,format='PNG',optimize=True)
        self.g['images'].append({'bufferView':self.view(b.getvalue()),'mimeType':'image/jpeg' if jpeg else 'image/png'});self.g['textures'].append({'source':len(self.g['images'])-1,'sampler':0});return len(self.g['textures'])-1
    def write(self,p):
        self.g['buffers'][0]['byteLength']=len(self.bin);j=json.dumps(self.g,separators=(',',':')).encode();j+=b' '*((-len(j))%4);self.bin+=b'\0'*((-len(self.bin))%4);p.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(self.bin))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(self.bin),b'BIN\0')+self.bin)
AO_FLOOR=.42  # Kari（Claude。v0.90.0）: 焼いた陰の、いちばん暗い所の掛け数
def build(quality,out,v1=False):
    M.clear()
    global rng
    rng=np.random.default_rng(291126)
    # Kari（Claude。v0.90.0。D-196）: 皮の形・細部・絵は、原画（D 案）に合わせて作り直したもの（art_model.py・art_textures.py）。
    # 骨（67）と動き（42）は、このファイルのまま。--v1 で、ChatGPT の V1 の形（main_skin・limbs・head_detail・scales・textures）を作る。
    art=None
    if v1:main_skin(quality);limbs(quality);head_detail();scales(quality);tex=textures()
    else:
        import types,art_model
        art=art_model.build(types.SimpleNamespace(J=J,rest=rest,add=add,axial=axial,segment_weight=segment_weight,fixed=fixed));tex={}
        # Blender（Cycles）で焼いた陰（頂点ごと。tools/delvas/blender_ao.py の出力）を、頂点の色へ掛ける。形を変えたら、焼き直す
        import os
        allp=np.concatenate([c[0] for arr in M.values() for c in arr])
        if os.environ.get('DELVAS_DUMP'):np.save(os.environ['DELVAS_DUMP'],allp)
        aof=P/'blender_ao.npz'
        if aof.is_file() and not os.environ.get('DELVAS_NO_AO'):
            ao=np.load(aof)['ao']
            if len(ao)==len(allp):
                off=0
                for arr in M.values():
                    for c in arr:
                        k=len(c[0]);c[6][:]=c[6]*(AO_FLOOR+(1-AO_FLOOR)*(ao[off:off+k,None]/255.));off+=k
            else:print(f'blender_ao.npz: 頂点の数が合わない（{len(ao)} / {len(allp)}）。陰を掛けずに作る。tools/delvas/blender_ao.py で焼き直す')
    g=GLB();total=0;verts=0;shared={}
    for i,(name,pa,p) in enumerate(B):
        node={'name':name,'translation':(p-(rest[pa] if pa>=0 else 0)).tolist()};kids=[k for k,b in enumerate(parent) if b==i];
        if kids:node['children']=kids
        g.g['nodes'].append(node)
    ib=np.tile(np.eye(4,dtype=np.float32),(len(B),1,1));ib[:,3,:3]=-rest;g.g['skins']=[{'name':'Delvas_deform','joints':list(range(len(B))),'skeleton':0,'inverseBindMatrices':g.acc(ib.reshape(-1,16),'MAT4')}]
    prim=[]
    colors={'mouth':([.22,.07,.055,1],.78),'dark':([.035,.023,.016,1],.75),'eye':([.15,.10,.055,1],.22),'iris':([.72,.37,.045,1],.30)}
    for mat,arr in M.items():
        p,n,uv,j,w,_,c=[np.concatenate(x,0) for x in zip(*arr)];fs=[];off=0
        for x in arr:fs.append(x[5]+off);off+=len(x[0])
        f=np.concatenate(fs,0);assert np.isfinite(p).all() and np.max(abs(w.sum(1)-1))<1e-5 and j.max()<len(B);total+=len(f);verts+=len(p)
        color,rough=colors.get(mat,([1,1,1,1],.84));m={'name':mat,'pbrMetallicRoughness':{'baseColorFactor':color,'metallicFactor':0.,'roughnessFactor':rough}}
        if art is not None:
            d=art[mat];m['pbrMetallicRoughness'].update(baseColorFactor=d.get('color',[1,1,1,1]),roughnessFactor=d.get('rough',.84))
            if 'emissive' in d:m['emissiveFactor']=d['emissive']
            if 'tex' in d:
                key=id(d['tex'])
                if key not in shared:shared[key]=(g.tex(d['tex'][0],92),g.tex(d['tex'][1],94),g.tex(d['tex'][2],90))   # 同じ絵は、1 度だけ入れる（crest は plate と同じ絵）
                a,b,o=shared[key];m['pbrMetallicRoughness'].update(baseColorTexture={'index':a},metallicRoughnessTexture={'index':o});m['normalTexture']={'index':b,'scale':d.get('nscale',1.)}
                if d.get('ao',0)>0:m['occlusionTexture']={'index':o,'strength':d['ao']}
                if d.get('glow',0)>0:m['emissiveTexture']={'index':a};m['emissiveFactor']=[d['glow']]*3
        elif mat in tex:
            a,b,o=[g.tex(v) for v in tex[mat]];m['pbrMetallicRoughness'].update(baseColorTexture={'index':a},metallicRoughnessTexture={'index':o},roughnessFactor=1);m['normalTexture']={'index':b,'scale':.72 if mat=='plate' else .52};m['occlusionTexture']={'index':o,'strength':.62}
        g.g['materials'].append(m);attrs={k:g.acc(np.asarray(a,dtype=d),typ,34962,k=='POSITION') for k,a,d,typ in [('POSITION',p,'float32','VEC3'),('NORMAL',n,'float32','VEC3'),('TEXCOORD_0',uv,'float32','VEC2'),('JOINTS_0',j,'uint16','VEC4'),('WEIGHTS_0',w,'float32','VEC4'),('COLOR_0',c,'float32','VEC3')]};prim.append({'attributes':attrs,'indices':g.acc(f.ravel().astype('uint32'),'SCALAR',34963),'material':len(g.g['materials'])-1})
    g.g['meshes']=[{'name':'Delvas_surface','primitives':prim}];g.g['nodes'].append({'name':'Delvas_mesh','mesh':0,'skin':0});g.g['scenes']=[{'nodes':[0,len(B)]}];g.g['scene']=0
    for name in DURS:
        ts,tr,q=anim_samples(name);a={'name':'dv_'+name,'channels':[],'samplers':[],'extras':{'durationTicks':DURS[name],'hitWindows':ATT[name][1] if name in ATT else [],'loop':name in LOOPS}};ti=g.acc(np.float32(ts/60),'SCALAR',mm=True)
        for i in range(len(B)):
            for path,v,typ in [('rotation',q[:,i],'VEC4'),('translation',tr[:,i],'VEC3')]:
                base=np.array([0,0,0,1]) if path=='rotation' else rest[i]-(rest[parent[i]] if parent[i]>=0 else 0)
                if np.max(np.abs(v-base))<1e-7:continue
                a['samplers'].append({'input':ti,'output':g.acc(v.astype('float32'),typ),'interpolation':'LINEAR'});a['channels'].append({'sampler':len(a['samplers'])-1,'target':{'node':i,'path':path}})
        if not a['channels']:continue
        g.g['animations'].append(a)
    out.mkdir(parents=True,exist_ok=True);p=out/f'delvas_{quality}.glb';g.write(p);print(json.dumps({'path':str(p),'vertices':verts,'triangles':total,'bones':len(B),'animations':len(g.g['animations']),'bytes':p.stat().st_size},ensure_ascii=False));return p
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--quality',choices=['mobile','game','master'],default='game');ap.add_argument('--out',type=Path,default=P.parent/'models');ap.add_argument('--v1',action='store_true');a=ap.parse_args();build(a.quality,a.out,a.v1)
