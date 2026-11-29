from pathlib import Path
import numpy as np,json
from PIL import Image,ImageDraw
from volume import unit,linear
P=Path(__file__).parent
def bake_cards(out,hd):
 tiles=Image.open(P/'reference_tiles.jpg').convert('RGB');N=192
 for name,cell in [('card_dark',0),('card_mane',2)]:
  palette=np.array(tiles.crop((cell%4*N,cell//4*N,(cell%4+1)*N,(cell//4+1)*N))).reshape(-1,3)
  rng=np.random.default_rng(512+cell);W,H=(512,768) if hd else (256,384);im=Image.new('RGBA',(W,H),(45,32,23,0));d=ImageDraw.Draw(im)
  for i in range(490 if hd else 290):
   x=rng.uniform(-.10,1.10);end=rng.uniform(.60,1.04);curl=rng.uniform(-.17,.17);base=palette[rng.integers(len(palette))].astype(float);base=np.clip(base*rng.uniform(.76,1.20)+np.array([13,9,5]),0,255);wid=max(1,round(rng.uniform(.002,.009)*W));points=[]
   for t in np.linspace(0,end,20):
    xx=.5+(x-.5)*(1-.82*t)+curl*np.sin(t*3.4)+.012*np.sin(t*16+i);points.append((round(xx*(W-1)),round(t*(H-1))))
   for j in range(len(points)-1):
    t=j/(len(points)-1);col=np.uint8(np.clip(base*(.66+.55*t),0,255));d.line(points[j:j+2],fill=tuple(col)+(int(255*(1-.22*t)),),width=max(1,round(wid*(1-.78*t))))
  im.save(out/(name+'.png'))
def sculpt_crystal(root,direction,length,width,depth,seed):
 data=json.loads((P/'blender_crystal.json').read_text());q=data[seed%len(data)];a=np.array(q['positions'],float);n=np.array(q['normals'],float);f=np.arange(len(a),dtype=np.uint32).reshape(-1,3);rng=np.random.default_rng(seed)
 N=unit(np.array(direction,float));U=unit(np.cross(N,[0,0,1.]));U=unit(np.cross(N,[0,1.,0])) if np.linalg.norm(U)<.3 else U;V=unit(np.cross(N,U));ang=rng.uniform(-.7,.7);U,V=U*np.cos(ang)+V*np.sin(ang),-U*np.sin(ang)+V*np.cos(ang)
 axes=np.stack([U,V,N]);scale=np.array([width,depth,length]);xyz=np.array(root)+(a*scale)@axes;norm=unit((n/scale)@axes);z=np.clip(a[:,2],0,1);uv=np.stack([np.arctan2(a[:,1],a[:,0])/(2*np.pi)+.5,z],1);c=np.clip(.68+.30*z,0,1);col=linear(np.stack([c,c*.98,c*.93],1));return xyz,norm,uv,f,col
