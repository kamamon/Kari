"""V2 PBR: actual art patches, per-cell maps, hair-card cutout atlases, separate mineral emissive."""
from pathlib import Path
from PIL import Image
import numpy as np, json, hashlib
from scipy.ndimage import gaussian_filter, maximum_filter
from make_materials import smooth,lum,unit,periodic
P=Path(__file__).parent;S=P/'material_source'
PROFILES={'fur_dark':(1024,.60,.84,.04),'fur_mane':(1024,.57,.82,.045),'rock':(2048,.49,.83,.11),'crystal':(2048,.13,.31,.85),'skin':(2048,.44,.75,.09),'arm_skin':(2048,.40,.72,.16),'claw':(1024,.25,.47,.25),'ivory':(1024,.24,.48,.23),'mouth':(1024,.15,.35,.33),'fur_card_dark':(1024,.60,.82,.03),'fur_card_mane':(1024,.55,.80,.045)}
VERSION='borgam-art-groom-pbr-v2'
def source(name):return 'fur_'+name.split('_')[-1] if name.startswith('fur_card') else name
def rgba_card(rgb,n,seed):
 # Directional fiber opacity: individual wandering strand paths with varied tip lengths.
 # Source image drives pigmentation and fine roughness, analytic geometry drives cutout.
 rng=np.random.default_rng(seed);out=np.zeros((n,n),np.float32);u=(np.arange(n)+.5)/n;v=(np.arange(n)+.5)/n
 for c in range(4):
  h=n//2;loc=np.zeros((h,h),np.float32);U=(np.arange(h)+.5)/h;V=(np.arange(h)+.5)/h
  for k in range(42):
   x=rng.uniform(.045,.955);length=rng.uniform(.55,1.04);amp=rng.uniform(.015,.10);drift=rng.uniform(-.14,.14);phase=rng.uniform(0,2*np.pi);wid=rng.uniform(.004,.016)
   curve=x+drift*V+amp*np.sin(phase+V*4)*V;radius=wid*(.45+.55*np.sqrt(np.clip(1-V/length,0,1)));dist=abs(U[None,:]-curve[:,None]);strand=1-smooth(radius[:,None]*.55,radius[:,None]*1.65,dist);strand*= (1-smooth(length-.035,length+.005,V))[:,None];strand*=smooth(.012,.065,V)[:,None];loc=np.maximum(loc,strand)
  # Feathered sides, dense root. No rectangular alpha borders.
  loc*=smooth(.0,.06,U)[None,:]*(1-smooth(.94,1.,U))[None,:]
  loc=np.maximum(loc,(1-smooth(.07,.23,V))[:,None]*smooth(0,.12,U)[None,:]*(1-smooth(.88,1.,U))[None,:]);loc=gaussian_filter(loc,.35)
  row,col=divmod(c,2);out[row*h:(row+1)*h,col*h:(col+1)*h]=loc
 return np.concatenate([rgb,np.clip(out,0,1)[...,None]],-1)
def bake(out,hd):
 out.mkdir(parents=True,exist_ok=True);meta=json.loads((S/'provenance.json').read_text());maps={}
 for i,(name,(dim,lo,hi,coat)) in enumerate(PROFILES.items()):
  src=source(name);f=S/meta[src]['file'];assert hashlib.sha256(f.read_bytes()).hexdigest()==meta[src]['sha256'];n=dim if hd else dim//2;a=np.asarray(Image.open(f).convert('RGB').resize((n,n),Image.Resampling.LANCZOS),np.float32)/255;result=np.empty_like(a);norm=np.empty_like(a);orm=np.empty_like(a);h0=n//2
  if name=='skin':
   # Use the actual muzzle and eyebrow, softly blend texture boundaries before baking.
   b0=a[:h0,:h0];m0=a[:h0,h0:];a0=.37*b0+.63*m0;Y=lum(a0);local=Y-gaussian_filter(Y,max(1,h0/42),mode='wrap');a0=np.clip(a0*.74+np.array([.030,.022,.018])+local[...,None]*.45,0,1);a0=periodic(a0);a=np.tile(a0,(2,2,1))
  for k in range(4):
   y,x=divmod(k,2);sl=(slice(y*h0,(y+1)*h0),slice(x*h0,(x+1)*h0));v=a[sl].copy();l=lum(v);low=gaussian_filter(l,max(3,h0/9),mode='nearest');v=np.clip(v*np.clip((np.median(low)+.08)/(low+.08),.69,1.38)[...,None]**.44,0,1)
   if src=='fur_dark':v=np.clip(v*1.03+.027,0,1)
   if src=='fur_mane':v=np.clip(v*.94+np.array([.018,.014,.009]),0,1)
   if src=='crystal':v=np.clip(v*np.array([1.13,1.07,.88])+np.array([.06,.038,.018]),0,1)
   if src=='skin':v=np.clip(v*.98+.018,0,1)
   if src=='arm_skin':
    # Preserve the original's dark knuckle scales and remove the bright painted highlights.
    g0=lum(v);v=np.clip(v*.60+g0[...,None]*np.array([.095,.085,.072])+np.array([.029,.024,.019]),0,1)
   if src=='claw':v=np.clip(v*.83+.026,0,1)
   if src=='ivory':v=np.clip(v*.96+.018,0,1)
   # Tiled small patches with metric UVs stay seamless within their cell.
   if name not in ('fur_card_dark','fur_card_mane','crystal','ivory','claw','mouth'):v=periodic(v)
   l=lum(v);detail=l-gaussian_filter(l,max(2,h0/28),mode='nearest');rng=np.random.default_rng(30330+i*5+k);grain=gaussian_filter(rng.standard_normal(l.shape,dtype=np.float32),.6);height=.5+detail*(1.18 if src in ('rock','skin','arm_skin') else .54)+grain*.003
   if src.startswith('fur'):
    # Small longitudinal fibers; no bulky normal-generated scales.
    x0=np.arange(h0,dtype=np.float32)[None,:]/h0;y0=np.arange(h0,dtype=np.float32)[:,None]/h0;height+=.004*np.sin(2*np.pi*(x0*71+.22*np.sin(y0*7)))
   gy,gx=np.gradient(height);strength=h0/(52 if src in ('rock','skin','arm_skin') else 88 if src=='crystal' else 68);N=unit(np.stack([-gx*strength,-gy*strength,np.ones_like(height)],-1));rough=lo+(hi-lo)*np.clip(.68-.44*l-.30*detail,0,1);ao=np.clip(.95+.40*(height-.5),.70,1);result[sl]=v;norm[sl]=N*.5+.5;orm[sl]=np.stack([ao,rough,np.zeros_like(ao)],-1)
  if name.startswith('fur_card'):
   # Keep alpha independent of color and retain color bleed under transparent pixels.
   im=rgba_card(result,n,600+i);Image.fromarray(np.uint8(im*255+.5),'RGBA').save(out/(name+'_basecolor.png'),compress_level=4)
  else:Image.fromarray(np.uint8(result*255+.5)).save(out/(name+'_basecolor.jpg'),quality=95,subsampling=0)
  Image.fromarray(np.uint8(np.clip(norm,0,1)*255+.5)).save(out/(name+'_normal.png'),compress_level=4);Image.fromarray(np.uint8(np.clip(orm,0,1)*255+.5)).save(out/(name+'_orm.png'),compress_level=4);maps[name]={'source':src,'sourceSha256':meta[src]['sha256'],'resolution':n,'layout':'continuous metric' if name=='skin' else '2x2','clearcoat':coat,'alphaCutout':name.startswith('fur_card')}
 # Warm mineral fissures derived from the actual mineral texture; cold blue lightning is a separate game effect.
 a=np.asarray(Image.open(out/'crystal_basecolor.jpg'),np.float32)/255;l=lum(a);detail=l-gaussian_filter(l,max(2,a.shape[0]/83),mode='nearest');cr=smooth(.022,.13,detail)*smooth(.26,.77,l);cr=gaussian_filter(cr,.55);em=np.stack([.91*cr,.50*cr,.11*cr],-1);Image.fromarray(np.uint8(np.clip(em,0,1)*255+.5)).save(out/'crystal_emission.png',compress_level=4)
 return maps
