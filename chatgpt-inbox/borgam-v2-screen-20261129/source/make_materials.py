"""Extract the approved Borgam board swatches, then derive game PBR maps.
The source images are original Kari concept art; maps are estimated, not scans.
"""
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np,json,hashlib
from scipy.ndimage import gaussian_filter
P=Path(__file__).parent;S=P/'material_source'
# coordinates in the approved design-board reference viewport (1408 x 1056).
REGIONS={'fur_dark':[(1069,350,1228,435),(1122,359,1225,434)],'fur_mane':[(1241,345,1392,436),(1243,367,1390,434)],'rock':[(903,347,1059,436),(869,529,990,619)],'crystal':[(817,359,886,432),(850,350,887,409)],'skin':[(737,529,855,615)],'arm_skin':[(870,528,990,618)],'claw':[(1040,558,1090,604)],'ivory':[(1184,558,1217,609)],'mouth':[(1274,529,1390,618)]}
# Fur swatches in the board flow diagonally upward-right; rotate so v is root-to-tip.
PROFILES={'fur_dark':(1024,.73,.90,.035),'fur_mane':(1024,.72,.88,.04),'rock':(2048,.60,.86,.035),'crystal':(2048,.22,.45,.43),'skin':(1024,.42,.74,.12),'arm_skin':(1024,.50,.76,.08),'claw':(1024,.26,.50,.22),'ivory':(1024,.31,.54,.18),'mouth':(1024,.17,.35,.30)}
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def lum(x):return x@np.array([.2126,.7152,.0722],np.float32)
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def crop_sources(path):
 S.mkdir(parents=True,exist_ok=True);im=Image.open(path).convert('RGB');W,H=im.size;meta={}
 for name,boxes in REGIONS.items():
  parts=[];coords=[]
  for box in boxes:
   b=tuple(round(v*(W/1408 if i%2==0 else H/1056)) for i,v in enumerate(box));a=im.crop(b);coords.append(b)
   if name.startswith('fur'):
    # Align strands vertically, using a center crop after rotation.
    a=a.rotate(42,resample=Image.Resampling.BICUBIC,expand=True);cx,cy=a.width/2,a.height/2;side=min(b[2]-b[0],b[3]-b[1])*.69;a=a.crop((cx-side/2,cy-side/2,cx+side/2,cy+side/2))
   parts.append(np.asarray(a.resize((256,256),Image.Resampling.LANCZOS),np.float32)/255)
  a=parts[0]
  if len(parts)>1:
   # Two alternate actual source regions, without a visible hard seam.
   u=np.arange(256,dtype=np.float32)[None,:]/255;w=smooth(.38,.62,u)[...,None];a=a*(1-w)+parts[1]*w
  if name=='crystal':
   # Remove blue discharge from the pigment; lightning will be a separate game effect.
   blue=(a[...,2]>a[...,0]*1.15)&(a[...,2]>.42);gold=np.stack([lum(a)*1.15,lum(a)*.85,lum(a)*.38],-1);a[blue]=gold[blue]
  f=S/(name+'.webp');Image.fromarray(np.uint8(np.clip(a,0,1)*255+.5)).save(f,lossless=True,method=5);meta[name]={'file':f.name,'source':Path(path).name,'source_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'source_boxes':coords,'working_size':[256,256],'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 (S/'provenance.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
def periodic(a):
 a=a.copy()
 for axis in (0,1):
  n=a.shape[axis];u=(np.arange(n,dtype=np.float32)+.5)/n;w=(1-smooth(.0,.13,np.minimum(u,1-u))).reshape([n if i==axis else 1 for i in range(a.ndim)]);a=a*(1-w)+np.roll(a,n//2,axis=axis)*w
 return a
def bake(out,hd):
 out.mkdir(parents=True,exist_ok=True);meta=json.loads((S/'provenance.json').read_text());maps={}
 for i,(name,(dim,lo,hi,coat)) in enumerate(PROFILES.items()):
  f=S/meta[name]['file'];assert hashlib.sha256(f.read_bytes()).hexdigest()==meta[name]['sha256'];n=dim if hd else dim//2;a=np.asarray(Image.open(f).convert('RGB').resize((n,n//2) if name=='skin' else (n,n),Image.Resampling.LANCZOS),np.float32)/255;a=periodic(a) if name!='skin' else a;l=lum(a);b=gaussian_filter(l,max(4,n/24),mode='wrap');a=np.clip(a*np.clip((np.median(b)+.10)/(b+.10),.65,1.45)[...,None]**.55,0,1)
  # Preserve board pigmentation, add only small lighting correction.
  if name=='fur_dark':a=np.clip(a*1.08+.015,0,1)
  if name=='fur_mane':a=np.clip(a*1.03+.012,0,1)
  if name=='crystal':a=np.clip(a*np.array([1.04,1.01,.91]),0,1)
  if name=='skin':a=np.clip(a*.93+.016,0,1)
  if name=='claw':a=np.clip(a*.67+.016,0,1)
  if name=='ivory':a=np.clip(a*.89+.015,0,1)
  l=lum(a);detail=l-gaussian_filter(l,max(3,n/36),mode='wrap');rng=np.random.default_rng(30129+i);grain=gaussian_filter(rng.standard_normal(l.shape,dtype=np.float32),.7,mode='wrap');h=.5+detail*(1.15 if name in ('rock','skin','arm_skin') else .7)+grain*.006
  # Actual source microdetail generates normal relief. Fibers are aligned to v.
  if name.startswith('fur'):
   x=np.arange(n,dtype=np.float32)[None,:]/n;y=np.arange(n,dtype=np.float32)[:,None]/n;h+=.007*np.sin(2*np.pi*(x*95+.20*np.sin(y*8)))
  gy,gx=np.gradient(h);strength=n/(58 if name=='skin' else 36 if name in ('rock','arm_skin') else 65);norm=unit(np.stack([-gx*strength,-gy*strength,np.ones_like(h)],-1));rough=lo+(hi-lo)*np.clip(.72-.42*l-.32*detail,0,1);ao=np.clip(.94+.60*(h-.5),.65,1);orm=np.stack([ao,rough,np.zeros_like(ao)],-1)
  Image.fromarray(np.uint8(a*255+.5)).save(out/(name+'_basecolor.jpg'),quality=94,subsampling=0);Image.fromarray(np.uint8(np.clip(norm*.5+.5,0,1)*255+.5)).save(out/(name+'_normal.png'),compress_level=4);Image.fromarray(np.uint8(orm*255+.5)).save(out/(name+'_orm.png'),compress_level=4)
  maps[name]={'source':name,'sourceSha256':meta[name]['sha256'],'resolution':n,'clearcoat':coat,'roughnessRange':[float(rough.min()),float(rough.max())]}
 # Emission mask derives from amber mineral fractures. Charge is controlled in runtime, not painted arcs.
 a=np.asarray(Image.open(out/'crystal_basecolor.jpg'),np.float32)/255;l=lum(a);cr=smooth(.015,.09,np.abs(l-gaussian_filter(l,max(4,a.shape[0]/50),mode='wrap')))*smooth(.22,.75,l);em=np.stack([.32*cr,.63*cr,cr],-1);Image.fromarray(np.uint8(em*255+.5)).save(out/'crystal_emission.png',compress_level=4)
 return maps
if __name__=='__main__':
 import sys
 crop_sources(Path(sys.argv[1]));bake(P/'maps_preview',True)
