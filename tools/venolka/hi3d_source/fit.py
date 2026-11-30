#!/usr/bin/env python3
"""一度だけ使う道具: これまでの体（venolka_game.glb）を、骨ごとの回転と、骨の組ごとの大きさで、Hi3D のモデル（venolka_hi3d_review.glb）へ重ねる姿勢を探し、
tools/venolka/hi3d_fit.json へ書く。tools/venolka/hi3d_build.py は、この姿勢を使って、Hi3D のモデルを骨の基準の姿勢へ戻し、重みを写す。

  使い方: python3 tools/venolka/hi3d_source/fit.py   （npm run venolka:build の後。要るもの: numpy・scipy・torch。ゲームを作る時には要らない。2 分ほど）

合わせ方: 目印（口先・左右の翼の先・尾の先・左右の足・毒嚢・翼の親指）を重ね、そのあと、表面どうしの近さ（両方向・外れに強い損失）も足して、Adam で詰める。
Hi3D の大きさは 8.5 倍に決めておく（決めないと、全部が縮んで近さが小さくなる方へ逃げる）。尾の節どうしの回転は、そろうように。
"""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys_path_tools = str(ROOT / 'tools/venolka')
import sys,time,json,numpy as np,torch
sys.path.insert(0,sys_path_tools)
from hi3d_build import Rig as _Rig, read_glb, accessor, SRC, BASE, FIT
from scipy.spatial import cKDTree
torch.set_num_threads(2); dt=torch.float64
r=_Rig(BASE); rng=np.random.default_rng(1); NJ0=len(r.names); I=r.idx
_,_sd,_sb=read_glb(SRC); H=accessor(_sd,_sb,_sd['meshes'][0]['primitives'][0]['attributes']['POSITION']).astype(np.float64); Htree=cKDTree(H)
P=r.P; _MI={'hide':0,'belly':1,'face':2,'leg':3,'feather':4,'wing':5,'sac':6,'claw':7,'beak':8,'mouth':9,'eye':10,'pupil':11}; mat=np.array([_MI[x] for x in r.mat])
armJ=[I[n] for n in r.names if n.startswith(('arm_','hand'))]
arm=np.isin(r.J[:,0],armJ)&(r.W[:,0]>0.5)
keep=np.isin(mat,[0,1,2,3,4,5,6,8])&~arm
oi=rng.choice(np.where(keep)[0],12000,replace=False)
hi=rng.choice(len(H),12000,replace=False)
beak_o=np.where(mat==8)[0][np.argmax(P[mat==8][:,2])]
wingL=np.where((mat==5)&(P[:,0]>0))[0]; wtipL=wingL[np.argmax(P[wingL,0])]
wingR=np.where((mat==5)&(P[:,0]<0))[0]; wtipR=wingR[np.argmin(P[wingR,0])]
tailtip=np.argmin(P[:,2])
Hb=H[np.argmax(H[:,2])]; HwL=H[np.argmax(H[:,0])]; HwR=H[np.argmin(H[:,0])]; Htail=H[np.argmin(H[:,2])]
fL=np.where((P[:,1]<0.25)&(P[:,0]>0)&np.isin(mat,[3,7]))[0]; fR=np.where((P[:,1]<0.25)&(P[:,0]<0)&np.isin(mat,[3,7]))[0]
HfL=H[(H[:,1]<-0.215)&(H[:,0]>0)].mean(0); HfR=H[(H[:,1]<-0.215)&(H[:,0]<0)].mean(0)
LM=[('v',[beak_o],Hb,1.0),('v',[wtipL],HwL,1.0),('v',[wtipR],HwR,1.0),('v',[tailtip],Htail,1.0),('v',fL,HfL,2.0),('v',fR,HfR,2.0),
    ('j','sac_l',[0.05,0.135,0.335],1.0),('j','sac_r',[-0.05,0.135,0.335],1.0),('j','wing_thumb_l',[0.265,0.19,0.255],1.0),('j','wing_thumb_r',[-0.255,0.12,0.255],1.0)]
T_=lambda a:torch.tensor(np.asarray(a),dtype=dt)
rest=T_(r.rest); local=T_(r.local)
def subset(ix): return T_(P[ix]),torch.tensor(r.J[ix]),T_(r.W[ix])
OS=subset(oi); LMS=[(k,subset(np.array(v)) if k=='v' else I[v],T_(h),w) for k,v,h,w in LM]
HS=T_(H[hi])
fitnames=['body','pelvis','chest','neck_01','neck_02','neck_03','head','jaw']+[f'tail_{i:02d}' for i in range(1,15)]
for sd in 'lr': fitnames+=[f'{b}_{sd}' for b in ['hip','knee','hock','ankle','foot','toe1','toe2','toe3','wing_shoulder','wing_elbow','wing_wrist','wing_thumb','wing_digit1_a','wing_digit2_a','wing_digit3_a','wing_digit4_a','wing_digit1_b','wing_digit2_b','wing_digit3_b','wing_digit4_b']]
jid=torch.tensor([I[n] for n in fitnames])
SG=[['tail_01'],['neck_01'],['head'],['hip_l','hip_r'],['wing_shoulder_l','wing_shoulder_r']]
sg_idx=[[I[n] for n in g] for g in SG]
rvp=torch.zeros(len(fitnames),3,dtype=dt,requires_grad=True); root=torch.zeros(3,dtype=dt,requires_grad=True)
lsc=torch.zeros(len(SG),dtype=dt,requires_grad=True)
gs=torch.tensor(np.log(8.5),dtype=dt); gt=torch.tensor([0,-(H[:,1].min()*8.5),3.68-0.44*8.5],dtype=dt,requires_grad=True)
def rodr(v):
    th=torch.sqrt((v*v).sum(-1,keepdim=True)+1e-18); k=v/th; K=torch.zeros(v.shape[0],3,3,dtype=dt)
    K[:,0,1]=-k[:,2];K[:,0,2]=k[:,1];K[:,1,0]=k[:,2];K[:,1,2]=-k[:,0];K[:,2,0]=-k[:,1];K[:,2,1]=k[:,0]
    s=torch.sin(th)[...,None];c=torch.cos(th)[...,None]; return torch.eye(3,dtype=dt)+s*K+(1-c)*(K@K)
def pose():
    rv=torch.zeros(NJ0,3,dtype=dt); rv=rv.index_put((jid,),rvp); rv=torch.cat([root[None],rv[1:]])
    k=torch.ones(NJ0,dtype=dt)
    for g,v in zip(sg_idx,lsc): k=k.index_put((torch.tensor(g),),torch.exp(v).expand(len(g)))
    Rl=rodr(rv)*k[:,None,None]; A=[None]*NJ0; T=[None]*NJ0
    for i in r.order:
        p=r.parent[i]
        if p<0: A[i]=Rl[i]; T[i]=local[i]
        else: A[i]=A[p]@Rl[i]; T[i]=T[p]+A[p]@local[i]
    return torch.stack(A),torch.stack(T)
def skin(A,T,S):
    Pp,J,W=S; out=0
    for c in range(4):
        jj=J[:,c]; out=out+W[:,c:c+1]*(torch.einsum('nij,nj->ni',A[jj],Pp-rest[jj])+T[jj])
    return out
def rob(x,f=0.12): return (torch.sqrt(1+(x/f)**2)-1).sum()*f*f
log=sys.stdout
def run(steps,lam,wc,lr):
    opt=torch.optim.Adam([rvp,root,lsc,gt],lr=lr); t0=time.time()
    for it in range(steps):
        A,T=pose(); s=torch.exp(gs); loss=0
        for k,ref,h,w in LMS:
            p=skin(A,T,ref).mean(0) if k=='v' else T[ref]
            loss=loss+w*9*((p-(h*s+gt))**2).sum()
        if wc>0:
            Q=skin(A,T,OS); Qn=((Q-gt)/s).detach().numpy(); _,ii=Htree.query(Qn)
            loss=loss+wc*rob(Q-(T_(H[ii])*s+gt))/len(ii)*300
            HG=HS*s+gt; tr=cKDTree(Q.detach().numpy()); _,i2=tr.query(HG.detach().numpy())
            loss=loss+wc*rob(HG-Q[i2])/len(i2)*300
        ti=[fitnames.index(f'tail_{i:02d}') for i in range(1,15)]
        loss=loss+lam*(4*((rvp[ti[1:]]-rvp[ti[:-1]])**2).sum()+(rvp**2).sum()+0.5*(lsc**2).sum()+(root**2).sum())
        opt.zero_grad(); loss.backward(); opt.step()
        if it%50==0: print(it,lam,wc,float(loss),float(s),np.round(np.exp(lsc.detach().numpy()),3),round(time.time()-t0,1),file=log,flush=True)
run(400,0.5,0.0,0.02); run(600,0.3,1.0,0.01); run(800,0.15,1.0,0.005)
with torch.no_grad():
    A,T=pose(); s=float(torch.exp(gs))
    for k,ref,h,w in LMS:
        p=skin(A,T,ref).mean(0) if k=='v' else T[ref]; print('lm',np.round((p-(h*s+gt)).numpy(),2),file=log)
    out=dict(s=s,t=gt.numpy().tolist(),root=root.numpy().tolist(),joints={n:v for n,v in zip(fitnames,rvp.numpy().tolist())},scales={','.join(g):float(np.exp(v)) for g,v in zip(SG,lsc.numpy())})
    json.dump(out,open(FIT,'w'),ensure_ascii=False,indent=1)
print('done',file=log,flush=True)
