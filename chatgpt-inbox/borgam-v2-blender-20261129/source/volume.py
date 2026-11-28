"""Smooth implicit organic surface with local subtractive sculpting, metre coordinates."""
import numpy as np
from scipy.ndimage import map_coordinates
from skimage.measure import marching_cubes

def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def linear(c):
 c=np.clip(c,0,1);return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4).astype(np.float32)
class Volume:
 def __init__(self,bounds,h):
  self.h=h;self.lo=np.array(bounds[0],np.float32);self.hi=np.array(bounds[1],np.float32);self.shape=tuple(np.ceil((self.hi-self.lo)/h).astype(int)+1);self.axes=[self.lo[i]+np.arange(n,dtype=np.float32)*h for i,n in enumerate(self.shape)];self.f=np.full(self.shape,1.,np.float32)
 def ell(self,c,r,k=.08,A=None,cut=False):
  c=np.array(c,np.float32);r=np.array(r,np.float32);A=np.eye(3,dtype=np.float32) if A is None else np.array(A,np.float32);extent=np.sqrt((A*A)@(r*r))+.14+2*k;lo=np.maximum(0,np.floor((c-extent-self.lo)/self.h).astype(int));hi=np.minimum(self.shape,np.ceil((c+extent-self.lo)/self.h).astype(int)+1)
  if np.any(hi<=lo):return
  sl=tuple(slice(int(x),int(y)) for x,y in zip(lo,hi));x,y,z=np.ix_(*[self.axes[i][sl[i]]-c[i] for i in range(3)]);a=(x*A[0,0]+y*A[1,0]+z*A[2,0])/r[0];b=(x*A[0,1]+y*A[1,1]+z*A[2,1])/r[1];d=(x*A[0,2]+y*A[1,2]+z*A[2,2])/r[2];q=np.sqrt(a*a+b*b+d*d);q2=np.sqrt((a/r[0])**2+(b/r[1])**2+(d/r[2])**2);s=np.where(q2>1e-8,q*(q-1)/np.maximum(q2,1e-8),-min(r)).astype(np.float32);old=self.f[sl]
  if cut:
   s=-s;t=np.maximum(k-abs(old-s),0)/max(k,1e-6);old[:]=np.maximum(old,s)+t*t*k*.25
  else:
   t=np.maximum(k-abs(old-s),0)/max(k,1e-6);old[:]=np.minimum(old,s)-t*t*k*.25
 def segment(self,a,b,rx,rz,k=.12,overlap=.16):
  a,b=np.array(a,float),np.array(b,float);v=unit(b-a);x=unit(np.array([1.,0,0])-v*v[0]);x=unit(np.cross(v,[0,0,1.])) if np.linalg.norm(x)<.3 else x;z=unit(np.cross(x,v));self.ell((a+b)*.5,[rx,np.linalg.norm(b-a)*.5+overlap,rz],k,np.stack([x,v,z],1))
 def value(self,p):return map_coordinates(self.f,((np.asarray(p)-self.lo)/self.h).T,order=1,mode='constant',cval=1.)
 def normal(self,p):
  a=[];d=self.h*.65
  for i in range(3):
   delta=np.zeros(3,np.float32);delta[i]=d;a.append((self.value(p+delta)-self.value(p-delta))/(2*d))
  return unit(np.stack(a,1)).astype(np.float32)
 def surface(self,origin,n):
  ts=np.linspace(0,2.7,190,dtype=np.float32);p=np.asarray(origin)+ts[:,None]*n;ok=np.flatnonzero(self.value(p)<0)
  if len(ok)==0:return None
  i=ok[-1];a,b=ts[i],ts[min(i+1,len(ts)-1)]
  for _ in range(10):
   m=(a+b)*.5
   if self.value(np.asarray(origin)[None,:]+m*np.asarray(n)[None,:])[0]<0:a=m
   else:b=m
  return np.asarray(origin)+a*np.asarray(n)
 def mesh(self,sub=False):
  p,f,_,_=marching_cubes(self.f,level=0,spacing=(self.h,)*3,allow_degenerate=False);p=(p+self.lo).astype(np.float32);f=f.astype(np.uint32)
  if sub:
   edges=np.stack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]],1).reshape(-1,2);edges.sort(axis=1);code=edges[:,0].astype(np.uint64)*len(p)+edges[:,1];u,iv=np.unique(code,return_inverse=True);mid=(p[(u//len(p)).astype(int)]+p[(u%len(p)).astype(int)])*.5
   for _ in range(2):mid-=self.normal(mid)*self.value(mid)[:,None]
   ab,bc,ca=(iv.reshape(-1,3)+len(p)).astype(np.uint32).T;a,b,c=f.T;f=np.concatenate([np.stack([a,ab,ca],1),np.stack([ab,b,bc],1),np.stack([ca,bc,c],1),np.stack([ab,bc,ca],1)]);p=np.concatenate([p,mid])
  n=self.normal(p);cross=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]);flip=(cross*n[f[:,0]]).sum(1)<0;f[flip]=f[flip][:,[0,2,1]];return p,n,f
