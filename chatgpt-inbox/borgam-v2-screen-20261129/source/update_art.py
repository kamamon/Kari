"""Rectify local surface patches from the approved V2 concept artwork.
The two input images are original Kari designs. No painted eyes, teeth or silhouettes
are used as substitutes for geometry. Maps estimate reflectance from art.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, json, hashlib, argparse
from scipy.ndimage import gaussian_filter, map_coordinates
P=Path(__file__).parent; S=P/'material_source'
ap=argparse.ArgumentParser();ap.add_argument('full',type=Path);ap.add_argument('head',type=Path);args=ap.parse_args()
F=np.asarray(Image.open(args.full).convert('RGB').resize((1408,1056)),np.float32)/255
H=np.asarray(Image.open(args.head).convert('RGB').resize((1408,1056)),np.float32)/255
meta=json.loads((S/'provenance.json').read_text())
def crop(a,box,N=256,angle=0):
 im=Image.fromarray(np.uint8(a*255+.5)).crop(box)
 if angle:
  im=im.rotate(angle,resample=Image.Resampling.BICUBIC,expand=True);w,h=im.size;side=min(box[2]-box[0],box[3]-box[1])*.68;im=im.crop((w/2-side/2,h/2-side/2,w/2+side/2,h/2+side/2))
 return np.asarray(im.resize((N,N),Image.Resampling.LANCZOS),np.float32)/255
def pack(tiles):
 return np.concatenate([np.concatenate(tiles[:2],1),np.concatenate(tiles[2:],1)],0)
def save(name,a,src,boxes,layout):
 f=S/(name+'.webp');Image.fromarray(np.uint8(np.clip(a,0,1)*255+.5)).save(f,lossless=True,method=4);meta[name]={'file':f.name,'source':src.name,'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_boxes':boxes,'reference_viewport':[1408,1056],'working_size':[a.shape[1],a.shape[0]],'layout':layout,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
# Four real directional clumps. Strand image coordinates point root -> tip (+v).
for name,boxes in [('fur_dark',[(1150,590,1260,755),(310,495,391,590),(1190,555,1280,645),(1155,639,1233,722)]),('fur_mane',[(603,171,750,249),(507,278,592,337),(604,590,691,657),(583,140,646,202)])]:
 tiles=[crop(F,b,256,angle=(-28 if i in [0,2] else -40)) for i,b in enumerate(boxes)];save(name,pack(tiles),args.full,boxes,'2x2 individual directional fur patches')
# Replace old low-res heavily stretched face with anatomically distinct patches from the new close-up.
# Brow, muzzle, cheek and chin. Actual pupils / nostrils / teeth excluded. Nose is separately sculpted.
boxes=[(440,308,478,334),(428,389,483,449),(478,398,526,452),(395,752,443,777)]
a=pack([crop(H,b,256) for b in boxes]);save('skin',a,args.head,boxes,'2x2 brow / muzzle / cheek / chin')
boxes=[(488,815,543,861),(565,814,620,862),(679,826,738,870),(722,866,776,904)];save('arm_skin',pack([crop(F,b,256) for b in boxes]),args.full,boxes,'knuckle scales')
boxes=[(1095,347,1160,403),(1013,636,1045,677),(1207,427,1246,469),(1116,335,1153,370)];save('rock',pack([crop(F,b,256) for b in boxes]),args.full,boxes,'mineral crust')
# Actual crystalline facet interiors. Decontaminate blue lightning so charge is separate.
boxes=[(896,52,932,117),(872,478,923,532),(1021,384,1051,428),(770,78,797,108)]
a=pack([crop(F,b,256) for b in boxes]);blue=(a[...,2]>a[...,0]*1.12)&(a[...,2]>.39);L=a.mean(-1);gold=np.stack([np.clip(L*1.34,0,1),L*.93,L*.48],-1);a[blue]=gold[blue];save('crystal',a,args.full,boxes,'amber facet patches, blue arcs removed')
boxes=[(466,905,489,945),(705,907,727,950),(423,915,437,945),(1222,845,1239,868)];save('claw',pack([crop(F,b,192) for b in boxes]),args.full,boxes,'four ivory-brown claw patches')
boxes=[(333,609,356,680),(346,680,366,733),(516,620,540,680),(533,706,549,756)];save('ivory',pack([crop(H,b,192) for b in boxes]),args.head,boxes,'four real longitudinal saber ivory patches')
boxes=[(456,593,490,641),(442,638,478,681),(441,584,470,613),(450,657,473,681)];save('mouth',pack([crop(H,b,192) for b in boxes]),args.head,boxes,'wet tongue and gum')
(S/'provenance.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
# actual extracted source image contact sheet
canvas=Image.new('RGB',(1280,720),(240,236,227));d=ImageDraw.Draw(canvas)
for i,k in enumerate(meta):
 a=Image.open(S/(k+'.webp'));a.thumbnail((240,310));x=i%5*256;y=i//5*360;d.text((x+7,y+8),k,fill=(35,30,25));canvas.paste(a,(x+(256-a.width)//2,y+32))
canvas.save(P.parent/'previews/source_atlas.jpg',quality=93)
