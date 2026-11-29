"""Check GLB buffer bounds, normalized weights, animation names/durations, FK tracks & cross-references."""
import argparse,hashlib,json,struct
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from build_alvoda import ATT,J,B,DURS,world_frames,rest,P

def main(root):
 results={};data=root/'data';acts=json.loads((data/'actions/alvoda.json').read_text())['actions'];tracks={x['id']:x for x in json.loads((data/'tracks/alvoda.json').read_text())['tracks']};follows=json.loads((data/'follow/alvoda.json').read_text());mon=json.loads((data/'monsters/alvoda.json').read_text());curves={x['id']:x for x in json.loads((data/'curves_alvoda.json').read_text())['curves']};aid={x['actionId'] for x in acts};assert all(x['actionId'] in aid for x in mon['ai']['choices']);assert 'monster.alvoda.dive_refill' not in {x['actionId'] for x in mon['ai']['choices']};assert set(follows['actions'])==aid
 for path in sorted((root/'models').glob('*.glb')):
  raw=path.read_bytes();magic,v,size=struct.unpack_from('<4sII',raw);assert magic==b'glTF' and v==2 and size==len(raw);n,typ=struct.unpack_from('<I4s',raw,12);assert typ==b'JSON';g=json.loads(raw[20:20+n]);bn,typ=struct.unpack_from('<I4s',raw,20+n);assert typ==b'BIN\0';buf=memoryview(raw)[28+n:];assert len(buf)==bn;assert g['buffers'][0]['byteLength']<=bn
  def acc(i):
   x=g['accessors'][i];v=g['bufferViews'][x['bufferView']];k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[x['type']];dt={5126:'<f4',5123:'<u2',5125:'<u4'}[x['componentType']];o=v.get('byteOffset',0)+x.get('byteOffset',0);assert o+x['count']*k*np.dtype(dt).itemsize<=v.get('byteOffset',0)+v['byteLength']<=len(buf);return np.frombuffer(buf,dtype=dt,count=x['count']*k,offset=o).reshape(x['count'],k)
  for i in range(len(g['accessors'])):assert np.isfinite(acc(i)).all()
  count=vertices=0;mins=[];maxs=[];wj=0;assert len(g['skins'][0]['joints'])==len(B)
  for pr in g['meshes'][0]['primitives']:
   at=pr['attributes'];pos=acc(at['POSITION']);ind=acc(pr['indices']).ravel();weights=acc(at['WEIGHTS_0']);j=acc(at['JOINTS_0']);assert len(ind)%3==0 and ind.max()<len(pos);assert np.min(weights)>=0 and np.max(j)<len(B);wj=max(wj,float(np.max(abs(weights.sum(1)-1))));assert wj<1e-5;norm=acc(at['NORMAL']);assert np.max(abs(np.linalg.norm(norm,axis=1)-1))<.01;count+=len(ind)//3;vertices+=len(pos);mins.append(pos.min(0));maxs.append(pos.max(0))
  low=np.min(mins,0);high=np.max(maxs,0);assert abs(float(high[2]-low[2])-11.2)<.003 and low[1]>=-.05
  animations={x['name']:x for x in g['animations']};assert set(animations)=={'av_'+x for x in DURS}
  # Reconstruct selected animation frames directly from exported GLB, not source pose functions.
  err=0.;max_track=0.;max_dir=0.
  for a in acts:
   clip=animations[a['clip']];D=a['durationTicks'];assert D==clip['extras']['durationTicks'];ts=np.arange(D+1)/60;K=len(B);tr=np.tile(np.array([x['translation'] for x in g['nodes'][:K]]),(D+1,1,1));q=np.zeros((D+1,K,4));q[:,:,3]=1
   for c in clip['channels']:
    sa=clip['samplers'][c['sampler']];x=acc(sa['input']).ravel().astype(float);y=acc(sa['output']).astype(float);assert abs(x[-1]-D/60)<1e-5 and np.all(np.diff(x)>0);u=np.clip(ts,x[0],x[-1]);i=c['target']['node']
    if c['target']['path']=='rotation':q[:,i]=Slerp(x,Rotation.from_quat(y))(u).as_quat()
    else:tr[:,i]=np.stack([np.interp(u,x,y[:,k]) for k in range(3)],-1)
   wr=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(D+1,K,3,3);w=tr.copy()
   for i,(_,pa,_) in enumerate(B):
    if pa>=0:w[:,i]=w[:,pa]+np.einsum('tij,tj->ti',wr[:,pa],tr[:,i]);wr[:,i]=wr[:,pa]@wr[:,i]
   err=max(err,float(np.max(np.linalg.norm(w-world_frames(a['clip'][3:])[0],axis=-1))))
   if a['rootMotion']['mode']=='controller':assert a['rootMotion']['curveId'] in curves
   if a['hitWindows']:
    na,nb=ATT[a['clip'][3:]][4];d=w[:,J[nb]]-w[:,J[na]];d/=np.linalg.norm(d,axis=-1,keepdims=True)
    for h in a['hitWindows']:
     assert 0<=h['from']<h['to']<=D;tr=tracks[h['shapeTrack']];gr=np.array([x['grip'] for x in tr['keys']]);dr=np.array([x['dir'] for x in tr['keys']]);max_track=max(max_track,float(np.max(np.linalg.norm(gr-w[:,J[nb if a['clip'] in ('av_water_jet','av_water_sweep_l','av_water_sweep_r') else na]],axis=-1))));max_dir=max(max_dir,float(np.max(np.linalg.norm(dr-d,axis=-1))));assert len(gr)==D+1
   assert err<.00005 and max_track<.00005 and max_dir<.00005
  results[path.name]={'vertices':vertices,'triangles':count,'bones':len(B),'clips':len(animations),'primitives':len(g['meshes'][0]['primitives']),'embedded_textures':len(g['images']),'length_m':round(float(high[2]-low[2]),3),'bounds_min':low.tolist(),'bounds_max':high.tolist(),'weight_error':wj,'max_fk_error_m':err,'max_track_grip_error_m':max_track,'max_track_dir_error':max_dir,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
 assert results
 items={x['id'] for x in json.loads((data/'items_alvoda.json').read_text())['materials']};loot=json.loads((data/'loot_alvoda.json').read_text())['tables'];quests=json.loads((data/'quests_alvoda.json').read_text())['quests'];assert len(items)==18 and len(quests)==3
 for l in loot:
  for p in [l['carve'],l['capture'],*l['breaks'].values()]:assert all(x['itemId'] in items for x in p['table']) and sum(x['weight'] for x in p['table'])==100
 for q in quests:assert all(x['itemId'] in items for x in q['rewards']['items'])
 o=json.loads((data/'opening_report.json').read_text());assert len(o)==15 and all(x['ticks']>=30 and x['maxEndpointMotionMPerTick']<.02 for x in o)
 report={'result':'PASS_LOCAL_STRUCTURAL_AND_FK','models':results,'actions':len(acts),'attack_tracks':len(tracks),'openings':len(o),'materials':len(items),'quests':len(quests),'unverified':['Blender import, .blend creation, actual Kari build/typecheck, gameplay, iPhone performance, deep-pool behavior, physical foot contact and VFX, visual match to approved art']};(root/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=P.parent);a=p.parse_args();main(a.root)
