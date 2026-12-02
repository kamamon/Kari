"""★4 の 4 種と ★5 へ上がる緊急のムルガントの、種ごとの表（Kari（Claude）。v0.118.0）。

体は、利用者が Hi3D で作った静止モデル（_4A1〜_4A4.glb。骨なし・四足）。build_beast.py・bake_beast.py・gen_equipment.py・
field_setup.py は、この表だけを種ごとに読み替える（作りは 4 種で同じ）。

座標: 届いたモデルを Y の回りに yaw 度だけ回し（体の前を +Z へ）、x を dx だけずらした後の座標（+Z が前・Y 上・+X が体の左。
長さは届いたモデルのまま）で、骨の位置を書く。値は、モデルを横・上・正面から 0.05 の格子で撮った絵と、足の裏の点の集まり
（k 平均で 4 つに分けた中心）から読んだもの（手で決めた値）。
脚は、左の骨の並び（fore・hind。肩/腰 → 肘/膝 → 手首/足首 → 手/足 → 指先）を書き、右は左を裏返してから、届いた姿の足の位置
（feet）へ、下の骨ほど大きく寄せる（届いた姿は、左右の足を前後にずらして立っている）。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

SPECIES = {
    # ---------------------------------------------------------------- 轟嚢熊ドゥルガンド（_4A1。茶色の熊・のどに大きな袋が 2 つ）
    'durgand': dict(
        no=17, id='monster.durgand', title='轟嚢熊', name='ドゥルガンド', prefix='dg',
        source=ROOT / 'art-source/monster/durgand/hi3d/durgand_hi3d.glb', sourceName='_4A1.glb',
        sourceSha='6d0cd061077f48fc9ee01628182bafbb79fa92cbc410280069d7b4bb5345532f',
        yaw=10, dx=.03, S=4.4, ground=-.559,
        trunk=dict(pelvis=(0, .12, -.48), body=(0, .15, -.10), chest=(0, .18, .28), neck_1=(0, .24, .46), neck_2=(0, .30, .57),
                   head=(0, .36, .66), snout=(0, .33, .86), jaw=(0, .27, .68), lip=(0, .24, .82)),
        tail=[(0, .12, -.72), (0, .10, -.84)],
        fore=[(.24, .12, .36), (.30, -.18, .40), (.33, -.44, .44), (.335, -.52, .46), (.335, -.555, .56)],
        hind=[(.26, .12, -.45), (.32, -.15, -.38), (.33, -.42, -.55), (.33, -.52, -.53), (.33, -.555, -.44)],
        feet=dict(fore_l=(.335, .454), fore_r=(-.333, .595), hind_l=(.328, -.535), hind_r=(-.329, -.572)),
        girth=dict(pelvis=.40, body=.40, chest=.42, neck=.30, head=.20, tail=[.12, .08], leg=2.2),
        mouth=dict(z0=.70, line=[(.70, .27), (.78, .25), (.86, .27)], below=.07, width=.12),
        # のどの袋（左右 2 つ。中心と半径）。動きで大きさを変える（ふくらませて、咆哮で吐き出す）
        sacs=dict(center=(.10, .05, .66), radius=(.11, .17, .11)),
        element='wind', weak=['fire', 'thunder'], resist=['wind'], status='stun',
        field='ruststar', fieldName='錆星高原', route=dict(start='a4', roam=['a4', 'a3', 'a2', 'a6', 'a7'], nest='a8'),
        hp=[4000, 6000, 9800], speed=[2.8, 3.0, 3.2], money=[2000, 3000, 4800], attackScale=[1.0, 1.2, 1.38],
        color='#8a5a3a', turn=70,
    ),
    # ---------------------------------------------------------------- 噴鼻獣ナズロク（_4A2。橙色の皮・大きな鼻の穴・長い尾）
    'nazrok': dict(
        no=18, id='monster.nazrok', title='噴鼻獣', name='ナズロク', prefix='nz',
        source=ROOT / 'art-source/monster/nazrok/hi3d/nazrok_hi3d.glb', sourceName='_4A2.glb',
        sourceSha='ead46160cab35cb243d2e065d630593b594461e875460504ff19f9ce4a9cd33a',
        yaw=15, dx=0., S=6.0, ground=-.323,
        trunk=dict(pelvis=(.02, .02, -.30), body=(0, .08, -.02), chest=(-.02, .14, .20), neck_1=(-.03, .20, .32), neck_2=(-.04, .24, .39),
                   head=(-.05, .27, .44), snout=(-.06, .26, .54), jaw=(-.05, .20, .44), lip=(-.06, .19, .51)),
        tail=[(.06, .0, -.40), (.17, -.01, -.47), (.29, -.02, -.55), (.40, -.07, -.64), (.48, -.14, -.74)],
        tailTip=(.53, -.22, -.82),
        fore=[(.12, .08, .22), (.14, -.08, .19), (.15, -.22, .24), (.15, -.29, .25), (.15, -.32, .33)],
        hind=[(.13, .0, -.28), (.17, -.10, -.22), (.17, -.22, -.35), (.17, -.29, -.33), (.17, -.32, -.26)],
        feet=dict(fore_l=(.15, .25), fore_r=(-.228, .344), hind_l=(.17, -.34), hind_r=(-.106, -.354)),
        girth=dict(pelvis=.17, body=.20, chest=.20, neck=.15, head=.10, tail=[.12, .09, .07, .05, .035], leg=1.25),
        mouth=dict(z0=.44, line=[(.44, .215), (.50, .21), (.55, .22)], below=.05, width=.10),
        element='water', weak=['thunder', 'ice'], resist=['water', 'fire'], status=None,
        field='raincliff', fieldName='雨裂断崖', route=dict(start='a4', roam=['a4', 'a3', 'a2', 'a6', 'a7'], nest='a8'),
        hp=[3800, 5800, 9500], speed=[2.6, 2.8, 3.0], money=[1900, 2900, 4700], attackScale=[1.0, 1.2, 1.38],
        color='#e0743a', turn=70,
    ),
    # ---------------------------------------------------------------- 毒尾蜥スコルヴァ（_4A3。赤い大蜥蜴・巻き上げた尾の先に針）
    'skorva': dict(
        no=19, id='monster.skorva', title='毒尾蜥', name='スコルヴァ', prefix='sk',
        source=ROOT / 'art-source/monster/skorva/hi3d/skorva_hi3d.glb', sourceName='_4A3.glb',
        sourceSha='3df3c63960aab243c5dfc7b8c74ea6822518c8af77a0b7b7261f5e7a51d3648b',
        yaw=90, dx=0., S=5.4, ground=-.481,
        trunk=dict(pelvis=(0, .05, -.40), body=(0, .06, 0), chest=(0, .07, .36), neck_1=(0, .12, .53), neck_2=(0, .17, .63),
                   head=(0, .20, .72), snout=(0, .06, .92), jaw=(0, .13, .70), lip=(0, .05, .88)),
        tail=[(0, .10, -.55), (0, .15, -.72), (0, .28, -.85), (0, .48, -.86), (0, .61, -.72), (0, .63, -.52), (0, .52, -.36)],
        tailTip=(0, .45, -.30),
        fore=[(.17, .05, .42), (.45, -.05, .38), (.42, -.27, .46), (.40, -.43, .48), (.40, -.475, .58)],
        hind=[(.16, .05, -.42), (.42, .0, -.36), (.40, -.28, -.52), (.37, -.43, -.49), (.37, -.475, -.40)],
        feet=dict(fore_l=(.397, .483), fore_r=(-.399, .481), hind_l=(.366, -.486), hind_r=(-.361, -.485)),
        girth=dict(pelvis=.14, body=.15, chest=.16, neck=.12, head=.11, tail=[.11, .09, .08, .07, .06, .05, .045], leg=1.0),
        mouth=dict(z0=.66, line=[(.66, .115), (.78, .085), (.93, .06)], below=.07, width=.10),
        element=None, weak=['ice', 'thunder'], resist=[], status='poison',
        field='dryriver', fieldName='枯響河床', route=dict(start='a4', roam=['a4', 'a3', 'a2', 'a7'], nest='a9'),
        hp=[3600, 5400, 9000], speed=[3.2, 3.4, 3.6], money=[1900, 2900, 4700], attackScale=[1.0, 1.2, 1.38],
        color='#d0502e', turn=95, tailYaw=.35,
    ),
    # ---------------------------------------------------------------- 熾甲獣バルカドン（_4A4。黒褐色の太い体・肩に赤い甲殻）
    'balkadon': dict(
        no=20, id='monster.balkadon', title='熾甲獣', name='バルカドン', prefix='bk',
        source=ROOT / 'art-source/monster/balkadon/hi3d/balkadon_hi3d.glb', sourceName='_4A4.glb',
        sourceSha='084773e01477c0970235c7e776344823647be08ed57584afb0ebfdddb5ef38c7',
        yaw=28, dx=.06, S=4.8, ground=-.397,
        trunk=dict(pelvis=(.05, .05, -.42), body=(0, .10, -.05), chest=(0, .13, .25), neck_1=(0, .16, .42), neck_2=(-.02, .20, .50),
                   head=(-.03, .24, .56), snout=(-.03, .20, .70), jaw=(-.03, .15, .57), lip=(-.03, .12, .66)),
        tail=[(.06, .04, -.60), (.11, .03, -.72), (.16, .02, -.83), (.20, .01, -.92)],
        tailTip=(.23, 0, -.99),
        fore=[(.25, .12, .22), (.32, -.12, .18), (.30, -.30, .24), (.29, -.37, .24), (.29, -.397, .33)],
        hind=[(.22, .05, -.45), (.28, -.12, -.40), (.24, -.28, -.55), (.20, -.37, -.54), (.20, -.397, -.46)],
        feet=dict(fore_l=(.282, .241), fore_r=(-.289, .503), hind_l=(.19, -.542), hind_r=(-.187, -.496)),
        girth=dict(pelvis=.30, body=.33, chest=.33, neck=.22, head=.14, tail=[.12, .09, .07, .05], leg=1.8),
        mouth=dict(z0=.55, line=[(.55, .155), (.62, .145), (.71, .14)], below=.07, width=.14),
        element='fire', weak=['water', 'ice'], resist=['fire'], status=None,
        field='buriedheat', fieldName='伏熱石原', route=dict(start='a7', roam=['a7', 'a4', 'a2', 'a3', 'a6'], nest='a10'),
        hp=[4000, 6000, 9800], speed=[2.4, 2.6, 2.8], money=[2100, 3100, 5000], attackScale=[1.0, 1.2, 1.38],
        color='#6a4a3e', turn=60,
    ),
    # ---------------------------------------------------------------- 菌甲獣ムルガント（ムルガント_5緊急.glb。白い長い毛・象のような脚の四足・背に段々の茸の甲・低く垂らした首と小さな角）
    # ★4 から ★5 へ上がる緊急の標的（v0.123.0。D-232）。届いた姿は前が +Z、体の真ん中は x = -0.03
    'murgant': dict(
        no=21, id='monster.murgant', title='菌甲獣', name='ムルガント', prefix='mg',
        source=ROOT / 'art-source/monster/murgant/hi3d/murgant_hi3d.glb', sourceName='ムルガント_5緊急.glb',
        sourceSha='1a8a0a4eccb43cf62e07a261f793d6537830ca5f8a81a38046458a847238af64',
        yaw=0, dx=-.03, S=5.2, ground=-.773,
        trunk=dict(pelvis=(0, .02, -.36), body=(0, .05, -.05), chest=(0, .05, .25), neck_1=(0, .10, .42), neck_2=(0, .03, .52),
                   head=(0, -.06, .60), snout=(0, -.25, .70), jaw=(0, -.17, .60), lip=(0, -.24, .66)),
        tail=[(0, .0, -.55), (0, -.02, -.61)],
        fore=[(.34, .05, .32), (.38, -.27, .25), (.38, -.57, .31), (.37, -.70, .34), (.37, -.765, .42)],
        hind=[(.30, .05, -.36), (.20, -.30, -.30), (.19, -.60, -.34), (.19, -.70, -.27), (.19, -.765, -.20)],
        feet=dict(fore_l=(.369, .317), fore_r=(-.376, .318), hind_l=(.185, -.291), hind_r=(-.192, -.289)),
        girth=dict(pelvis=.40, body=.46, chest=.42, neck=.16, head=.11, tail=[.08, .06], leg=2.2),
        mouth=dict(z0=.58, line=[(.58, -.17), (.64, -.21), (.70, -.26)], below=.05, width=.08),
        element=None, weak=['fire', 'thunder'], resist=['water'], status='para',
        field='coldcopper', fieldName='冷銅洞庭', route=dict(start='a4', roam=['a4', 'a5', 'a2', 'a3', 'a7'], nest='a8'),
        hp=[5000, 7200, 11000], speed=[2.8, 3.0, 3.2], money=[3200, 4000, 6000], attackScale=[1.2, 1.3, 1.45],
        color='#b4794a', turn=55, urgent=True,
    ),
}
