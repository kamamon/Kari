"""★6 の大型 = 轟管獣オルガノス（monster.organos）の、種の表（Kari（Claude）。v0.124.0）。

体は、利用者が Hi3D で作った静止モデル（「リアルな神話生物」の 4 面の立体のうち、左向きの 1 体。骨なし）。
黒褐色の、棘の毛が逆立つ重い四足の獣。頭に、骨のような白い管が 5 本、パイプオルガンのように立ち並び、
喉に、赤い畝の入った大きな喉袋を持つ。尾は節の多い短い尾。
build.py・bake.py・gen_equipment.py・field_setup.py は、この表を読む（tools/beast6/README.md）。

座標: 骨の位置は「前へ回した後の座標」（+Z が前・Y 上・+X が体の左・地面が y = 0。長さは届いたモデルのまま）。
届いた姿は、頭を少し左（+X）へ向け、尾を右（-X）の横へ長く伸ばし、左右の脚を前後にずらした歩きの途中の姿（そのまま基準の姿にする）。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent

SP = dict(
    key='organos', no=23, id='monster.organos', title='轟管獣', name='オルガノス', prefix='og',
    source=ROOT / 'art-source/monster/organos/hi3d/organos_hi3d.glb',
    sourceSha='d3fd2e606c2ea3e65cb6778a1b02e1e179ba1354d3cac467e9299d8597eda528',
    sourceName='Hi3D_リアルな神話生物3Dモデル_allparts_20261202_082828.glb',
    S=10.0, ground=0.0,
    trunk=dict(pelvis=(0, .26, -.19), body=(0, .28, -.02), chest=(.02, .28, .14),
               neck=[(.04, .30, .23), (.08, .31, .29)],
               head=(.13, .333, .345), snout=(.13, .305, .39), jaw=(.13, .30, .35), lip=(.13, .295, .385)),
    # 頭の管（頭と一緒に動かす）: 頭から、管の束の中ほどへ
    crest=(.09, .52, .23),
    tail=[(-.03, .263, -.286), (-.124, .25, -.30), (-.225, .23, -.337), (-.329, .224, -.365), (-.432, .23, -.37)],
    fluke=(-.492, .229, -.376), flukeEnd=-.3,   # 尾の先（尾扇は無い。尾の先の骨）
    fore=[(.17, .25, .13), (.19, .15, .11), (.23, .08, .10), (.25, .035, .11), (.26, .0, .17)],
    hind=[(.14, .24, -.17), (.14, .15, -.20), (.11, .08, -.26), (.127, .035, -.26), (.13, .0, -.19)],
    fore_r=[(.17, .25, .17), (.17, .15, .16), (.175, .08, .19), (.183, .035, .235), (.19, .0, .29)],
    hind_r=[(.16, .24, -.14), (.17, .15, -.13), (.195, .085, -.16), (.209, .035, -.16), (.21, .0, -.10)],
    girth=dict(pelvis=.17, body=.19, chest=.17, neck=.09, head=.06, crest=.11, tail=[.05, .045, .04, .035, .03], fluke=.03,
               leg=[.065, .06, .06, .055]),
    legTop=.27, legFrontZ=.32, legInner=.10,
    mouth=dict(z0=.34, x0=.13, line=[(.34, .306), (.37, .30), (.40, .30)], below=.035, width=.05), jawOpen=.8,
    element='wind', weak=['fire', 'ice'], resist=['wind', 'water'], status='stun',
    field='echohall', fieldName='響礫回廊',
    hp=[4900, 7800, 11800], speed=[2.3, 2.5, 2.7], money=[2500, 4100, 6000], attackScale=[1.0, 1.2, 1.4],
    color='#6b5446',
    gaitScale=1.2,
    # 転倒・討伐で倒れる向き（-1 = 体の左へ。頭が左へ寄っているので、頭の側へ倒れる）
    toppleSide=-1,
)

ATT = {
    'bite': ('bite', 130, [(42, 54)]),
    'tail_sweep': ('sweep', 180, [(60, 96)]),
    'shoulder_l': ('shoulder', 140, [(46, 58)]), 'shoulder_r': ('shoulder', 140, [(46, 58)]),
    'charge': ('charge', 270, [(52, 176)]),
    'blast': ('spit', 170, [(72, 80)]),
    'blast_triple': ('spit', 296, [(70, 76), (104, 110), (138, 144)]),
    'backstep_blast': ('backspit', 200, [(118, 126)]),
    'resonance': ('burst', 240, [(126, 140)]),
    'head_slam': ('head_slam', 200, [(84, 94)]),
    'body_press': ('press', 190, [(76, 88)]),
}
MOVES = {'bite': (2.0, 0, 32, 48), 'charge': (17.0, 0, 52, 176), 'backstep_blast': (6.5, 180, 18, 56), 'retreat': (6.5, 180, 20, 56),
         'body_press': (1.5, 0, 66, 80), 'head_slam': (1.6, 0, 76, 88)}
TRAVEL = {'charge': (42, 'sprint', .55), 'bite': (36, 'walk', .32), 'body_press': (30, 'walk', .32)}


def combat(B, between, R):
    SN = B('snout')
    BODY = (B('pelvis'), B('chest'))
    TIP = between('fluke', 'tail_5', SP['flukeEnd'])
    parts = [
        ('head', '頭', [.68, .72, .60], .30, None, 'hide', [(B('head'), B('snout'), R['head'] * 1.1)]),
        ('crest', '頭の管', [.58, .66, .52], .26, 340, 'shell', [(B('head'), B('head', -.4, 2.0, -1.2), R['crest'])]),
        ('sac', '喉袋', [.74, .60, .70], .32, 280, 'hide', [(B('chest', .5, -.6, .8), B('chest', .7, .2, 1.3), R['body'] * .55)]),
        ('tail', '尾', [.52, .44, .48], .22, None, 'hide', [(B('tail_1'), B('tail_3'), R['tail'] * 1.3), (B('tail_3'), TIP, R['tail'] * 1.1)]),
        *[(f'arm_{s}', f'{nm}前脚', [.42, .48, .40], .20, None, 'hide', [
            (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), R['leg'] * 1.2), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R['leg'])]) for s, nm in (('l', '左'), ('r', '右'))],
        ('hind', '後脚', [.40, .46, .36], .20, None, 'hide', [
            *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), R['leg'] * 1.2) for s in 'lr'],
            *[(B(f'hind_knee_{s}'), B(f'hind_foot_{s}'), R['leg']) for s in 'lr']]),
        ('body', '背の棘毛', [.34, .42, .34], .18, None, 'hide', [(B('pelvis'), B('chest'), R['body'])]),
    ]
    STUN = {'kind': 'stun', 'power': 30}
    attacks = {
        'bite': (25, 'cut', B('head'), B('snout', 0, -.2, .5), R['head'] * 1.4, None),
        'tail_sweep': (24, 'blunt', B('tail_1'), TIP, R['tail'] * 1.6, None),
        'charge': (31, 'blunt', *BODY, R['body'] * 1.15, None),
        'blast': (16, 'blunt', SN, B('snout', 0, -.4, 2.4), .95, STUN),
        'blast_triple': (12, 'blunt', SN, B('snout', 0, -.4, 2.4), 1.05, {'kind': 'stun', 'power': 22}),
        'backstep_blast': (14, 'blunt', SN, B('snout', 0, -.4, 2.4), .85, STUN),
        'resonance': (26, 'blunt', B('chest', 0, .3, -.6), B('neck_2'), R['body'] * 1.5, {'kind': 'stun', 'power': 40}),
        'head_slam': (27, 'blunt', B('head'), B('head', -.4, 1.2, -.6), R['crest'] * 1.05, None),
        'body_press': (28, 'blunt', B('fore_hand_l'), B('fore_hand_r'), R['leg'] * 1.8, None),
    }
    for s in 'lr':
        side = 1 if s == 'l' else -1
        attacks[f'shoulder_{s}'] = (24, 'blunt', B('chest'), B(f'fore_shoulder_{s}', side * 1.4, 0, 0), R['body'] * .9, None)
    return dict(
        parts=parts, attacks=attacks, look='rock', crack='rock_impact',
        hazards={
            'blast': [(0, 18, 4, 1.4, 1.7, 'line', SN, {'kind': 'stun', 'power': 24})],
            'blast_triple': [(i, 13, 3, 1.3, 1.5, 'line', SN, None) for i in range(3)],
            'backstep_blast': [(0, 14, 3, 1.3, 1.5, 'line', SN, None)],
            'resonance': [(0, 18, 8, 1.6, 8.0, 'around', None, {'kind': 'stun', 'power': 26})],
        },
        spins={'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'tail_sweep': (360, 56, 100)},
        brake={'charge': (52, 176)},
        heavy=('charge', 'head_slam', 'body_press', 'resonance'),
        noTurn=('tail_sweep', 'body_press', 'resonance'),
        openParts={'tail_sweep': ['head', 'tail', 'body'], 'resonance': ['head', 'crest', 'body'], 'head_slam': ['crest', 'head', 'body']},
        sound={'bite': 'galdros_swing', 'shoulder_l': 'galdros_swing', 'shoulder_r': 'galdros_swing', 'tail_sweep': 'galdros_swing',
               'blast': 'bell_boom', 'blast_triple': 'bell_boom', 'backstep_blast': 'bell_boom', 'resonance': 'bell_boom'},
        vfx={'blast': 'sound_wave', 'blast_triple': 'sound_wave', 'backstep_blast': 'sound_wave', 'resonance': 'sound_ring', 'head_slam': 'quake_ring', 'body_press': 'dust_ring'},
        elementAttacks=['blast', 'blast_triple', 'backstep_blast', 'resonance'],
        choices=[
            ('bite', 0, 7.5, 35, 2.2, 180, None, 0, 0),
            ('tail_sweep', 0, 9.0, 180, 1.1, 720, None, 0, 0),
            ('shoulder_l', 0, 7.5, 115, 2.0, 220, 'left', 0, 25), ('shoulder_r', 0, 7.5, 115, 2.0, 220, 'right', 0, 25),
            ('charge', 9, 26, 25, 1.6, 520, None, 15, 0),
            ('blast', 8, 22, 30, 2.4, 300, None, 0, 0),
            ('blast_triple', 10, 24, 35, 1.6, 620, None, 0, 0),
            ('resonance', 0, 9.5, 180, 1.0, 1080, None, 0, 0),
            ('head_slam', 0, 8.5, 40, 1.0, 660, None, 0, 0),
            ('body_press', 0, 7.0, 50, .9, 900, None, 0, 0),
            ('backstep_blast', 0, 6.0, 40, .5, 1200, None, 0, 0),
            ('threat', 7, 16, 65, .5, 800, None, 0, 0),
            ('retreat', 0, 4.0, 60, .7, 480, None, 0, 0),
        ],
        locks={'resonance': 'crest', 'blast_triple': 'sac'},
    )


TEXT = dict(
    keys=['hide', 'claw', 'pipe', 'sac', 'quill', 'marrow'],
    labels={1: ['轟管獣の皮', '轟管獣の爪', '轟管獣の管角', '轟管獣の喉袋', '轟管獣の棘毛', '轟管獣の響髄'],
            2: ['轟管獣の厚皮', '轟管獣の重爪', '轟管獣の響管角', '轟管獣の厚喉袋', '轟管獣の剛棘毛', '轟管獣の轟響髄'],
            3: ['轟管獣の天皮', '轟管獣の天爪', '轟管獣の天管角', '轟管獣の天喉袋', '轟管獣の極棘毛', '轟管獣の極響髄']},
    breaks={'crest': ['pipe', 'marrow'], 'sac': ['sac', 'hide']},
    questNames={1: '回廊に響く管の声', 2: '礫を砕く轟管', 3: '響きの底の主'},
    summary='響礫回廊に轟管獣が現れた。喉袋で吸った風を頭の管から吹き鳴らし、音の衝撃で狩人の気を遠くさせる。頭の管と喉袋を壊せば、その技を封じられる。',
    weaponNames={
        1: ['轟管断剣', '轟管護刃', '双轟爪', '轟管流刀', '轟管砕槌', '轟管尖槍', '轟管環弓', '轟鳴響笛', '轟管銃槍', '轟管軽弩', '轟管重弩'],
        2: ['響管断剣', '響管護刃', '双響爪', '響管流刀', '響管重槌', '響管穿槍', '響管環弓', '響鳴奏笛', '響管砲槍', '響管速弩', '響管重砲'],
        3: ['回廊絶断', '回廊護刃', '回廊双牙', '回廊閃刀', '回廊轟槌', '回廊天槍', '回廊天弓', '回廊響奏', '回廊轟槍', '回廊閃弩', '回廊轟弩'],
    },
    armorNames={1: ['轟管兜', '轟管毛衣', '轟管腕甲', '轟管腰帯', '轟管脚装'], 2: ['響管兜', '響管毛鎧', '響管腕甲', '響管腰甲', '響管脚装'],
                3: ['回廊管冠', '回廊毛鎧', '回廊剛腕', '回廊腰甲', '回廊踏脚']},
    second=dict(heavy_blade='pipe', guard_blade='claw', twin_blades='claw', long_blade='quill', war_maul='pipe', long_lance='quill',
                ring_bow='quill', hunting_horn='pipe', gunlance='sac', light_bowgun='claw', heavy_bowgun='sac'),
    armorMat=dict(head='pipe', chest='quill', arms='claw', waist='sac', legs='quill'),
    resist={'wind': 3, 'water': 1, 'fire': -2, 'ice': -1},
    skill=dict(head={'id': 'status_resistance', 'status': 'stun', 'points': 1}, chest={'id': 'element_tuning', 'element': 'wind', 'points': 1},
               arms={'id': 'element_tuning', 'element': 'wind', 'points': 1}, waist={'id': 'element_resistance', 'element': 'wind', 'points': 1},
               legs={'id': 'stamina_recovery', 'points': 1}),
    weaponStatus=None, weaponElement={1: 26, 2: 35, 3: 48},
    eco=dict(
        look='黒褐色の、棘のような硬い毛が背一面に逆立つ、重く低い四足の獣。頭の上に、骨のような白い管が 5 本、パイプオルガンのように立ち並ぶ。'
             '喉には赤い畝の入った大きな喉袋が垂れ、尾は節の多い短い尾。足は丸い爪の並ぶ太い足。',
        organ='喉袋で吸い込んだ風を、頭の管へ押し出して吹き鳴らす。管ごとに高さの違う音が重なり、近くで聞くと気が遠くなる。',
        moves=['噛みつき', '尾と体の回し打ち', '肩からの体当たり', '突進', '管の轟き・三連・跳び退きながら', '共鳴の大轟き', '頭の管の叩きつけ', 'のしかかり'],
        gear='風属性の武器と、風と水に強い防具。', armorLook='黒褐色の棘毛の毛皮を重ね、兜に白い管の飾りを立て、胸に赤い喉袋の革を張る。',
        ecology={'diet': '回廊の壁の礫を、音で崩して落とし、その下の地虫と根を食べる。',
                 'behavior': '回廊の響く所で管を鳴らし、跳ね返る音で、獲物と縄張りの広さを測る。',
                 'territory': '音のよく響く、天井の高い礫の回廊。', 'rhythm': '風の強い日に動き、凪いだ日は巣で喉袋をしぼませて眠る。',
                 'nest': '崩した礫を積んだ、回廊の行き止まり。', 'relations': 'ほかの大型が近づくと、管を一斉に鳴らして追い払う。',
                 'juvenile': '幼体の管は短く、まだ 1 本しか鳴らない。', 'signs': '細かく砕けた礫の山と、壁に残る放射状のひび。'}),
    parts=['頭', '頭の管', '喉袋', '尾', '背の棘毛'],
)
