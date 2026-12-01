"""★3 の緊急の 2 種（霧翼竜ヴェイラーン・焔殻竜イグナヴォルグ）の、種ごとの表（Kari（Claude）。v0.110.0）。

体は、利用者が Hi3D で作った静止モデル（翼と 4 本の脚を持つ竜。骨なし）。build_wyvern.py・bake_wyvern.py・gen_equipment.py・
field_setup.py は、この表だけを種ごとに読み替える（作りは 2 種で同じ）。

座標: 届いたモデルは -X が前。ここでは、骨の位置を「前へ回した後の座標」（+Z が前・Y 上・+X が体の左。長さは届いたモデルのまま）で書く。
値は、モデルを横・上・正面から 0.05 の格子で撮った絵から読んだもの（手で決めた値）。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# 脚・翼の骨の位置（左 = +X。右は X を裏返す）
SPECIES = {
    'veilarn': dict(
        no=11, id='monster.veilarn', title='霧翼竜', name='ヴェイラーン', prefix='vl',
        source=ROOT / 'art-source/monster/veilarn/hi3d/veilarn_hi3d.glb',
        sourceSha='47d6c2aafbbb535583bdedcb0f39605ff7108dc884f422e1db5ae17e34e61863', sourceName='Hi3D_9.glb',
        S=5.6, ground=-0.552,
        trunk=dict(pelvis=(0, -.20, -.02), body=(0, -.15, .20), chest=(0, -.10, .42), neck_1=(0, -.02, .60), neck_2=(0, .12, .645),
                   head=(0, .215, .68), snout=(0, .065, .85), jaw=(0, .175, .70), lip=(0, .09, .82)),
        tail=[(0, -.24, -.15), (0, -.31, -.35), (0, -.36, -.55), (0, -.39, -.75), (0, -.38, -.95)],
        fore=[(.15, -.15, .42), (.17, -.32, .38), (.18, -.46, .49), (.19, -.53, .52), (.19, -.552, .60)],
        hind=[(.13, -.20, .02), (.16, -.33, .04), (.16, -.38, -.14), (.16, -.53, -.12), (.15, -.552, -.04)],
        # 届いた姿は、右の脚を前へ踏み出している（右の後脚は 0.15・前脚は 0.1 前）
        fore_r=[(.15, -.15, .44), (.17, -.32, .42), (.18, -.46, .58), (.19, -.53, .62), (.19, -.552, .70)],
        hind_r=[(.13, -.20, .06), (.16, -.32, .06), (.16, -.41, .0), (.16, -.53, .04), (.16, -.552, .13)],
        wing=dict(root=(.08, .0, .30), elbow=(.17, .13, .24), wrist=(.24, .29, .20),
                  tips=[(.52, .48, -.60), (.47, .15, -.55), (.36, -.10, -.42), (.24, -.17, -.18)]),
        girth=dict(pelvis=.15, body=.17, chest=.16, neck=.085, head=.09, tail=[.10, .075, .055, .045, .04]),
        # 口: 頭の前で、上くちばしと下くちばしの境（z, y）の線より下が、あご
        mouth=dict(z0=.70, line=[(.70, .17), (.78, .125), (.86, .06)], below=.06, width=.08),
        element='mist', weak=['fire', 'wind'], resist=['mist', 'ice'], status='sleep',
        field='heavyfog', fieldName='重霧環谷',
        hp=[3200, 5900, 9600], speed=[3.0, 3.2, 3.4], money=[2600, 3300, 4900], attackScale=[1.0, 1.18, 1.36],
        color='#c9d6e0',
    ),
    'ignavorg': dict(
        no=12, id='monster.ignavorg', title='焔殻竜', name='イグナヴォルグ', prefix='ig',
        source=ROOT / 'art-source/monster/ignavorg/hi3d/ignavorg_hi3d.glb',
        sourceSha='b969d840c7773f636c3b578ebb5468ddddb82461f291dd1d373ac9013b68c091', sourceName='Hi3D_10.glb',
        S=5.7, ground=-0.492,
        trunk=dict(pelvis=(0, -.12, -.20), body=(0, -.12, .02), chest=(0, -.09, .25), neck_1=(0, -.04, .40), neck_2=(0, .0, .50),
                   head=(0, .03, .58), snout=(0, .03, .76), jaw=(0, .0, .58), lip=(0, -.035, .74)),
        tail=[(0, -.13, -.36), (0, -.16, -.55), (0, -.19, -.72), (0, -.21, -.86), (0, -.18, -.96)],
        fore=[(.20, -.12, .33), (.27, -.25, .30), (.28, -.40, .38), (.29, -.47, .40), (.30, -.492, .48)],
        hind=[(.17, -.15, -.17), (.24, -.30, -.15), (.25, -.40, -.27), (.25, -.47, -.24), (.25, -.492, -.15)],
        wing=dict(root=(.12, .02, .20), elbow=(.25, .17, .22), wrist=(.38, .32, .25),
                  tips=[(.72, .47, -.43), (.63, .30, -.42), (.52, .02, -.28), (.40, -.05, -.05)]),
        girth=dict(pelvis=.20, body=.22, chest=.20, neck=.11, head=.10, tail=[.13, .10, .075, .06, .05]),
        mouth=dict(z0=.60, line=[(.60, .0), (.68, .005), (.77, .005)], below=.09, width=.10),
        element='fire', weak=['water', 'ice'], resist=['fire'], status=None,
        field='emberplateau', fieldName='燠脈台地',
        hp=[3400, 6200, 10000], speed=[2.6, 2.8, 3.0], money=[2700, 3400, 5000], attackScale=[1.0, 1.18, 1.36],
        color='#b4623a',
    ),
}
