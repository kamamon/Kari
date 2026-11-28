from pathlib import Path
import sys
P=Path(sys.argv[1]);f=P/'build_borgam.py';s=f.read_text()
def change(a,b):
 global s
 if s.count(a)!=1: raise RuntimeError('anchor '+a[:100]+' count '+str(s.count(a)))
 s=s.replace(a,b)
for a,b in [
("from make_materials import PROFILES,bake","from make_materials import PROFILES,bake\nfrom groom_v2 import bake_cards, sculpt_crystal"),
("('fore_palm','fore_wrist',(d*1.75,.24,2.79))","('fore_palm','fore_wrist',(d*1.85,.24,2.79))"),
("('fore_wrist','fore_elbow',(d*1.73,.53,2.53))","('fore_wrist','fore_elbow',(d*1.85,.53,2.53))"),
("('fore_elbow','fore_upper',(d*1.68,1.52,1.57))","('fore_elbow','fore_upper',(d*1.79,1.52,1.57))"),
("('fore',1.75,2.87,.23,.225)","('fore',1.85,2.87,.23,.263)"),
("V=Volume(([-2.85,-.25,-4.05],[2.85,4.08,3.88]),h)","V=Volume(([-3.20,-.25,-4.05],[3.20,4.50,3.88]),h)"),
("((0,2.65,.53),(1.27,.84,1.30),.20)","((0,2.76,.53),(1.44,.95,1.34),.24)"),
("((0,2.71,1.53),(.96,.76,.88),.17)","((0,2.79,1.48),(1.05,.81,.94),.20)"),
("((0,2.87,2.23),(.68,.68,.75),.13)","((0,2.89,2.23),(.76,.72,.75),.16)"),
("((0,2.85,2.66),(.59,.47,.53),.12)","((0,2.89,2.64),(.65,.48,.53),.12)"),
("((0,2.75,3.02),(.47,.24,.31),.095)","((0,2.75,3.02),(.51,.24,.29),.105)"),
("V.ell((d*1.00,2.56,.83),(.61,.72,.78),.20);V.segment(q('fore_upper'),q('fore_elbow'),.55,.55,.19,.22);V.ell((d*1.68,1.54,1.52),(.51,.53,.50),.13);V.segment(q('fore_elbow'),q('fore_wrist'),.54,.53,.16,.22);V.ell((d*1.71,.72,2.45),(.48,.52,.50),.13);V.ell(q('fore_palm'),(.56,.25,.43),.11)","V.ell((d*1.08,2.66,.83),(.73,.85,.87),.23);V.segment(q('fore_upper'),q('fore_elbow'),.65,.64,.22,.23);V.ell((d*1.79,1.54,1.52),(.64,.62,.62),.18);V.segment(q('fore_elbow'),q('fore_wrist'),.68,.64,.21,.23);V.ell((d*1.84,.73,2.45),(.62,.56,.60),.15);V.ell(q('fore_palm'),(.67,.25,.51),.13)"),
("V.ell((d*.43,2.68,2.70),(.29,.39,.35),.10);V.ell((d*.29,3.105,2.94),(.33,.137,.22),.062)","V.ell((d*.46,2.71,2.70),(.34,.39,.36),.13);V.ell((d*.29,3.115,2.94),(.36,.155,.25),.085);V.ell((d*.10,3.055,3.04),(.19,.105,.15),.055)"),
("rr=np.array([.112,.058,.074]);V.ell(p,rr,.012","rr=np.array([.111,.056,.085]);V.ell(p,rr,.012"),
("z=.050*(1-r*r)-.043","z=.048*(1-r*r)-.050"),
("V.ell((0,2.39,3.04),(.46,.25,.48),.045,cut=True)","V.ell((0,2.40,3.02),(.48,.29,.50),.045,cut=True)"),
("Q.ell((0,2.24,2.65),(.45,.23,.37),.11)","Q.ell((0,2.23,2.65),(.48,.25,.39),.12)"),
("L=.79 if d==1 else .74","L=.91 if d==1 else .86"),
("jaw=.26*v+.06","jaw=.43*v+.06"),
("h0*rng.uniform(.82,1.18),rng.uniform(.13,.24),rng.uniform(.15,.24)","h0*rng.uniform(1.18,1.65),rng.uniform(.17,.30),rng.uniform(.15,.23)"),
("rng.uniform(.42,.76)*(1.17 if i<2 else .83),rng.uniform(.14,.23),rng.uniform(.13,.22)","rng.uniform(.60,1.02)*(1.14 if i<2 else .83),rng.uniform(.22,.36),rng.uniform(.14,.24)"),
("V.ell(q('fore_tip'+str(i))+[0,.075,-.10],(.145,.165,.211),.042)","V.ell(q('fore_tip'+str(i))+[0,.075,-.10],(.155,.179,.236),.038)"),
("face=(c>2.60)&(b>2.19)&(np.abs(a)<.64)","face=(c>2.66)&(b>2.21)&(np.abs(a)<.57)"),
("if jaw:rgb*=.91","if jaw:rgb*=.80")]:change(a,b)
start=s.index('def fur(');end=s.index('def mineral(',start)
s=s[:start]+(Path(__file__).with_name('fur_v2.txt')).read_text()+'\n\n'+s[end:]
change("def mineral(mat,root,direction,length,width,depth,bn,seed):","def mineral(mat,root,direction,length,width,depth,bn,seed):\n if mat=='crystal':\n  xyz,norm,uv,faces,col=sculpt_crystal(root,direction,length,width,depth,seed);j,w=rigid(bn,len(xyz));add(mat,xyz,norm,uv,j,w,faces,col);return")
change('maps=bake(tex,hd);g=GLB()','maps=bake(tex,hd);bake_cards(tex,hd);g=GLB()')
change("for name in [*PROFILES,'eye']:","for name in [*PROFILES,'eye','card_dark','card_mane']:")
change("m={'name':name,'doubleSided':name.startswith('fur')","m={'name':name,'doubleSided':name.startswith(('fur','card_'))")
change("if name=='crystal':m['emissiveTexture']={'index':texture(tex/'crystal_emission.png')};m['emissiveFactor']=[.02,.035,.065]","if name=='crystal':\n    m['emissiveTexture']={'index':texture(tex/'crystal_emission.png')};m['emissiveFactor']=[.42,.28,.12];m['extensions'].update({'KHR_materials_transmission':{'transmissionFactor':.35},'KHR_materials_ior':{'ior':1.53},'KHR_materials_volume':{'thicknessFactor':.23,'attenuationColor':[1.,.63,.24],'attenuationDistance':.9}})")
change("  else:pm.update(baseColorFactor=[1,1,1,1],roughnessFactor=.20);","  elif name.startswith('card_'):\n   pm.update(baseColorTexture={'index':texture(tex/(name+'.png'))},roughnessFactor=.83);m.update(alphaMode='MASK',alphaCutoff=.20,doubleSided=True)\n  else:pm.update(baseColorFactor=[1,1,1,1],roughnessFactor=.20);")
change("'extensionsUsed':['KHR_materials_clearcoat']","'extensionsUsed':['KHR_materials_clearcoat','KHR_materials_transmission','KHR_materials_ior','KHR_materials_volume']")
change('Kari Borgam V1 organic sculpt & reference PBR','Kari Borgam V2 Blender-cut mineral and layered groom')
change('borgam-connected-fur-v1','borgam-blender-groom-v2');change('borgam-original-art-pbr-v1','borgam-reference-projection-v2')
# Uniform coordinate hierarchy, scale length as well as the rig (do not scale mesh alone).
change("'scenes':[{'nodes':[0,len(B)]}]","'scenes':[{'nodes':[len(B)+1]}]")
change("nodes.append({'name':'Borgam_mesh','mesh':0,'skin':0});skin=","nodes.append({'name':'Borgam_mesh','mesh':0,'skin':0});nodes.append({'name':'Borgam_size','children':[0,len(B)],'scale':[1.04,1.04,1.12]});skin=")
change("sorted((P/'material_source').glob('*')):","sorted((P/'material_source').glob('*'))+[P/'blender_crystal.json',P/'reference_tiles.jpg']:")
compile(s,str(f),'exec');f.write_text(s);print('V2_PATCH_OK',flush=True)
