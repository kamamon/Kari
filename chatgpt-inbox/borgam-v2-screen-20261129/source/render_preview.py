"""Deterministic preview of the actual exported GLB, with skinning and PBR maps.
Studio lighting only; not the Kari renderer. CPU orthographic rasterizer.
"""
from pathlib import Path
import sys,struct,json,io,math
import numpy as np
from PIL import Image
from numba import njit
from scipy.spatial.transform import Rotation,Slerp
from scipy.ndimage import gaussian_filter
f=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True);tag=sys.argv[3];raw=f.read_bytes();n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);buf=memoryview(raw)[28+n:];C={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16};DT={5126:'<f4',5123:'<u2',5125:'<u4'}
def A(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];return np.frombuffer(buf,dtype=DT[a['componentType']],count=a['count']*C[a['type']],offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,C[a['type']])
def texture(i,alpha=False):
 v=g['bufferViews'][g['images'][g['textures'][i]['source']]['bufferView']];return np.array(Image.open(io.BytesIO(buf[v['byteOffset']:v['byteOffset']+v['byteLength']])).convert('RGBA' if alpha else 'RGB'))
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-8)
def linear(t):return np.where(t<=.04045,t/12.92,((t+.055)/1.055)**2.4)
def srgb(t):
 t=np.clip(t,0,1);return np.where(t<=.0031308,t*12.92,1.055*t**(1/2.4)-.055)
@njit(cache=True)
def raster(sc,fs,z,ids,wa,wb,uv,alpha,cut):
 H,W=z.shape
 for it in range(len(fs)):
  i,j,k=fs[it];ax,ay,az=sc[i];bx,by,bz=sc[j];cx,cy,cz=sc[k];x0=max(0,int(math.floor(min(ax,bx,cx))));x1=min(W-1,int(math.ceil(max(ax,bx,cx))));y0=max(0,int(math.floor(min(ay,by,cy))));y1=min(H-1,int(math.ceil(max(ay,by,cy))))
  if x0>x1 or y0>y1:continue
  den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
  if abs(den)<1e-10:continue
  for y in range(y0,y1+1):
   for x in range(x0,x1+1):
    a=((by-cy)*(x+.5-cx)+(cx-bx)*(y+.5-cy))/den;b=((cy-ay)*(x+.5-cx)+(ax-cx)*(y+.5-cy))/den;c=1-a-b
    if min(a,b,c)<-1e-5:continue
    zz=a*az+b*bz+c*cz
    if zz<z[y,x]:
     if cut>0:
      U=(a*uv[i,0]+b*uv[j,0]+c*uv[k,0])%1;V=(a*uv[i,1]+b*uv[j,1]+c*uv[k,1])%1
      if alpha[int(V*alpha.shape[0])%alpha.shape[0],int(U*alpha.shape[1])%alpha.shape[1]]<cut*255:continue
     z[y,x]=zz;ids[y,x]=it;wa[y,x]=a;wb[y,x]=b

def sample(tex,uv):
 h,w=tex.shape[:2];x=(uv[:,0]%1)*w-.5;y=(uv[:,1]%1)*h-.5;ix=np.floor(x).astype(int);iy=np.floor(y).astype(int);a=(x-ix)[:,None];b=(y-iy)[:,None];x0=ix%w;x1=(ix+1)%w;y0=iy%h;y1=(iy+1)%h
 return (tex[y0,x0]*(1-a)*(1-b)+tex[y0,x1]*a*(1-b)+tex[y1,x0]*(1-a)*b+tex[y1,x1]*a*b)/255
clip=sys.argv[4] if len(sys.argv)>4 else 'bg_roar';t=float(sys.argv[5]) if len(sys.argv)>5 else .95
nodes=g['nodes'];J=g['skins'][0]['joints'];parent={j:i for i,n in enumerate(nodes) for j in n.get('children',[])};T=np.array([n.get('translation',[0,0,0]) for n in nodes],float);Q=np.array([n.get('rotation',[0,0,0,1]) for n in nodes],float);S=np.array([n.get('scale',[1,1,1]) for n in nodes],float)
a=next(x for x in g['animations'] if x['name']==clip)
for ch in a['channels']:
 sm=a['samplers'][ch['sampler']];ts=A(sm['input']).ravel();vs=A(sm['output']);tt=np.clip(t,ts[0],ts[-1]);node=ch['target']['node'];p=ch['target']['path']
 if p=='rotation':Q[node]=Slerp(ts,Rotation.from_quat(vs))(tt).as_quat() if len(ts)>1 else vs[0]
 elif p=='translation':T[node]=[np.interp(tt,ts,vs[:,j]) for j in range(3)]
 elif p=='scale':S[node]=[np.interp(tt,ts,vs[:,j]) for j in range(3)]
W=[]
for i in range(len(nodes)):
 m=np.eye(4);m[:3,:3]=Rotation.from_quat(Q[i]).as_matrix()*S[i][None,:];m[:3,3]=T[i];W.append(W[parent[i]]@m if i in parent else m)
ib=A(g['skins'][0]['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);skin=np.array([W[i] for i in J])@ib
prims=[]
for p in g['meshes'][0]['primitives']:
 at=p['attributes'];v=A(at['POSITION']);nn=A(at['NORMAL']);j=A(at['JOINTS_0']);w=A(at['WEIGHTS_0']);v2=np.empty_like(v);n2=np.empty_like(nn)
 for k in range(0,len(v),50000):
  sl=slice(k,k+50000);m=(skin[j[sl]]*w[sl,:,None,None]).sum(1);v2[sl]=np.einsum('nij,nj->ni',m[:,:3,:3],v[sl])+m[:,:3,3];n2[sl]=unit(np.einsum('nij,nj->ni',m[:,:3,:3],nn[sl]))
 mat=g['materials'][p['material']];pm=mat['pbrMetallicRoughness'];base=texture(pm['baseColorTexture']['index'],mat.get('alphaMode')=='MASK') if 'baseColorTexture' in pm else np.full((1,1,3),255,np.uint8);norm=texture(mat['normalTexture']['index']) if 'normalTexture' in mat else np.array([[[128,128,255]]],np.uint8);orm=texture(pm['metallicRoughnessTexture']['index']) if 'metallicRoughnessTexture' in pm else np.array([[[255,255,0]]],np.uint8);prims.append((v2,n2,A(at['TEXCOORD_0']),A(at['COLOR_0']),A(p['indices']).reshape(-1,3),base,norm,orm,mat))
print('loaded',sum(len(p[4]) for p in prims),'triangles',clip,t,flush=True)
# Directional self-shadow map from the actual mesh. PCF keeps fur roots from looking like flat plastic.
L=unit(np.array([.65,.93,.72]));lr=unit(np.cross([0,1,0],L));lu=np.cross(L,lr);shw=1600;shspan=11.;shscale=shw/shspan;shfocus=np.array([0,2.,0]);scx=shfocus@lr;scy=shfocus@lu;sz=np.full((shw,shw),1e7,np.float32);sid=np.empty((shw,shw),np.int32);swa=np.empty((shw,shw),np.float32);swb=np.empty_like(swa)
for v,n,uv,col,faces,base,nmap,orm,mat in prims:
 sc=np.stack([shw/2+(v@lr-scx)*shscale,shw/2-(v@lu-scy)*shscale,-v@L],1).astype(np.float32);raster(sc,faces,sz,sid,swa,swb,uv,base[...,3] if base.shape[2]==4 else np.full((1,1),255,np.uint8),mat.get('alphaCutoff',0.))
def shadows(p,bias=.04):
 x=np.round(shw/2+(p@lr-scx)*shscale).astype(int);y=np.round(shw/2-(p@lu-scy)*shscale).astype(int);z=-p@L;val=np.zeros(len(p))
 for dy in [-2,0,2]:
  for dx in [-2,0,2]:val+=(z-bias<=sz[np.clip(y+dy,0,shw-1),np.clip(x+dx,0,shw-1)])
 return val/9

def render(name,yaw,el,dim,head=False):
 Wd,H=dim;eye=unit(np.array([np.sin(yaw)*np.cos(el),np.sin(el),np.cos(yaw)*np.cos(el)]));right=unit(np.cross([0,1,0],eye));up=np.cross(eye,right)
 if head:
  focus=W[next(i for i,n in enumerate(nodes) if n['name']=='head')][:3,3]+np.array([0,.00,.15]);span=2.45;scale=Wd/span;cy=focus@up;cx=focus@right
 else:
  xr=[(p[0]@right).min() for p in prims]+[(p[0]@right).max() for p in prims];yr=[(p[0]@up).min() for p in prims]+[(p[0]@up).max() for p in prims];cx=(min(xr)+max(xr))/2;cy=(min(yr)+max(yr))/2;scale=min(Wd*.92/(max(xr)-min(xr)),H*.85/(max(yr)-min(yr)))
 yy,xx=np.mgrid[:H,:Wd];bg=np.clip(.91-.095*yy/H+.022*np.cos((xx-Wd*.4)/Wd*np.pi),0,1);img=np.stack([bg*1.00,bg*.989,bg*.971],-1).astype(np.float32);z=np.full((H,Wd),1e8,np.float32)
 if not head:
  # Project actual caster shadows to the floor, plus diffuse contact shadows.
  floorY=min(float(p[0][:,1].min()) for p in prims)-.008;world=right[None,None,:]*((xx+.5-Wd/2)/scale+cx)[...,None]+up[None,None,:]*((H/2-yy-.5)/scale+cy)[...,None];floor=world+eye[None,None,:]*((floorY-world[...,1])/eye[1])[...,None];near=(np.abs(floor[...,0])<5.2)&(np.abs(floor[...,2])<7);shade=np.zeros((H,Wd),np.float32);ids=np.where(near);pts=floor[ids];s=1-shadows(pts,.04);shade[ids]=s;shade=gaussian_filter(shade,8);shadow=.21*shade+.12*np.exp(-(floor[...,0]/1.7)**2-(floor[...,2]/3.1)**2);img*=1-shadow[...,None]
 for v,n,uv,col,faces,base,nmap,orm,mat in prims:
  sc=np.stack([Wd/2+(v@right-cx)*scale,H/2-(v@up-cy)*scale,-v@eye],1).astype(np.float32);ids=np.full((H,Wd),-1,np.int32);wa=np.empty((H,Wd),np.float32);wb=np.empty_like(wa);raster(sc,faces,z,ids,wa,wb,uv,base[...,3] if base.shape[2]==4 else np.full((1,1),255,np.uint8),mat.get('alphaCutoff',0.));ys,xs=np.where(ids>=0)
  for start in range(0,len(xs),75000):
   y=ys[start:start+75000];x=xs[start:start+75000];f=faces[ids[y,x]];weights=np.stack([wa[y,x],wb[y,x],1-wa[y,x]-wb[y,x]],1);u=(uv[f]*weights[...,None]).sum(1);N=unit((n[f]*weights[...,None]).sum(1));N=np.where(((N@eye)<0)[:,None],-N,N);p=v[f];pos=(p*weights[...,None]).sum(1);tx=uv[f];e1=p[:,1]-p[:,0];e2=p[:,2]-p[:,0];d1=tx[:,1]-tx[:,0];d2=tx[:,2]-tx[:,0];den=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0];ok=abs(den)>1e-7;iv=1/np.where(ok,den,1);T=(e1*d2[:,1,None]-e2*d1[:,1,None])*iv[:,None];B=(e2*d1[:,0,None]-e1*d2[:,0,None])*iv[:,None];T=unit(T-N*(T*N).sum(1,keepdims=True));B0=unit(np.cross(N,T));B0*=np.where((B0*B).sum(1,keepdims=True)<0,-1,1);nm=sample(nmap,u)*2-1;ns=mat.get('normalTexture',{}).get('scale',0);N2=unit(N*nm[:,2,None]+ns*(T*nm[:,0,None]+B0*nm[:,1,None]));N=np.where(ok[:,None],N2,N)
   mr=sample(orm,u);pm=mat['pbrMetallicRoughness'];rough=np.maximum(.12,mr[:,1]*pm.get('roughnessFactor',1));ao=1-mat.get('occlusionTexture',{}).get('strength',0)*(1-mr[:,0]);color=linear(sample(base[...,:3],u))*(col[f]*weights[...,None]).sum(1)*np.array(pm.get('baseColorFactor',[1,1,1,1])[:3]);hemi=.44+.20*np.clip(N[:,1],-1,1);rgb=color*(hemi*ao)[:,None];nv=np.maximum(.001,N@eye);sh=shadows(pos,.05 if mat['name'].startswith('fur') else .028);sh=.27+.73*sh
   for direction,light,intensity,shadow in [(L,(1.,.96,.87),1.33,sh),((.7,.35,-.85),(.83,.91,1.),.48,1.),((-.75,.7,.35),(.96,.94,1.),.42,1.)]:
    D=unit(np.asarray(direction));nl=np.maximum(0,N@D);hh=unit(D+eye);nh=np.maximum(0,N@hh);vh=max(0,eye@hh);aa=np.maximum(.003,rough**4);d=aa/(np.pi*(nh*nh*(aa-1)+1)**2);F=.035+.965*(1-vh)**5;k=(rough+1)**2/8;G=nl/(nl*(1-k)+k+1e-8)*nv/(nv*(1-k)+k+1e-8);spec=d*F*G/np.maximum(.001,4*nl*nv);cc=mat.get('extensions',{}).get('KHR_materials_clearcoat',{}).get('clearcoatFactor',0)*.04*nh**60;rgb+=(color*(nl*intensity*shadow)[:,None]+((spec+cc)*nl*intensity*.68*shadow)[:,None])*np.array(light)
   if 'emissiveTexture' in mat:rgb+=linear(sample(texture(mat['emissiveTexture']['index']),u))*np.array(mat.get('emissiveFactor',[1,1,1]))
   img[y,x]=srgb(rgb)
 Image.fromarray(np.uint8(np.clip(img,0,1)*255+.5)).save(out/(tag+'_'+name+'.png'));print(name,'saved',flush=True)
render('full',.92,.115,(1500,920));render('head',.52,.02,(1400,1000),True)
