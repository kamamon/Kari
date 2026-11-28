from pathlib import Path
from PIL import Image
import numpy as np,json,hashlib
P=Path(__file__).parent;S=P/'material_source';tile=Image.open(P/'reference_tiles.jpg').convert('RGB');N=192;meta=json.loads((S/'provenance.json').read_text());ref=json.loads((P/'reference_regions.json').read_text())
def crop(i):return np.array(tile.crop((i%4*N,i//4*N,(i%4+1)*N,(i//4+1)*N)).resize((256,256)),np.float32)/255
def save(name,a,regions):
 f=S/(name+'.webp');Image.fromarray(np.uint8(np.clip(a,0,1)*255+.5)).save(f,lossless=True,method=4);meta[name]={'file':f.name,'source':'retrieved approved Borgam full/head artwork; ref crop atlas','referenceRegions':regions,'reference_sha256':ref['full_sha256']+' / '+ref['head_sha256'],'working_size':[a.shape[1],a.shape[0]],'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
for name,i,factor in [('fur_dark',0,.70),('fur_mane',2,.78),('arm_skin',6,.42),('crystal',8,.82),('claw',9,.36),('ivory',10,.55),('mouth',11,.70)]:
 p=S/(name+'.webp');old=np.array(Image.open(p).convert('RGB').resize((256,256)),np.float32)/255;new=crop(i);save(name,old*(1-factor)+new*factor,[i])
p=S/'skin.webp';a=np.array(Image.open(p).convert('RGB'),np.float32)/255;h,w=a.shape[:2];from scipy.ndimage import gaussian_filter
for i,(x0,x1) in enumerate([(0,w//2),(w//2,w)]):
 u=np.linspace(0,1,h)[:,None,None];brow=np.array(Image.fromarray(np.uint8(crop(3)*255)).resize((x1-x0,h)),np.float32)/255;muzzle=np.array(Image.fromarray(np.uint8(crop(4)*255)).resize((x1-x0,h)),np.float32)/255;v=(brow*(1-u)+muzzle*u);detail=v-gaussian_filter(v,(8,8,0));a[:,x0:x1]=np.clip(a[:,x0:x1]*.82+v*.18+detail*.45,0,1)
save('skin',a,[3,4,5]);(S/'provenance.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
