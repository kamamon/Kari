"""★6 の大型 = 雷套竜ラメルザード（monster.lamelzard）の、種の表（Kari（Claude）。v0.124.0）。

体は、利用者が Hi3D で作った静止モデル（「リアルな幻想恐竜」の 4 面の立体のうち、左向きの 1 体。骨なし）。
長い首から背へ、青紫の鱗の板が何枚も重なって垂れる外套（マント）を持ち、尾の先に、扇のような鰭が立つ。足は水かきのある 5 本指。
build.py・bake.py・gen_equipment.py・field_setup.py は、この表を読む（tools/beast6/README.md）。

座標: 骨の位置は「前へ回した後の座標」（+Z が前・Y 上・+X が体の左・地面が y = 0。長さは届いたモデルのまま）。
値は、モデルを輪切りにして測った値（prepare.py が切り出した art-source の GLB）。
届いた姿は、首を高く上げ、尾を右（-X）へ曲げてから上へ立て、尾扇を高く掲げている（そのまま基準の姿にする）。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent

SP = dict(
    key='lamelzard', no=22, id='monster.lamelzard', title='雷套竜', name='ラメルザード', prefix='lz',
    source=ROOT / 'art-source/monster/lamelzard/hi3d/lamelzard_hi3d.glb',
    sourceSha='d2453f4166d2ef4962b82d12053b6039506099b0cdbe979a4c799c84cb77df34',
    sourceName='Hi3D_リアルな幻想恐竜_3Dクリーチャーモデル_allparts_20261202_082905.glb',
    S=11.0, ground=0.0,
    trunk=dict(pelvis=(.0, .29, -.17), body=(0, .31, -.01), chest=(0, .30, .13),
               neck=[(0, .40, .20), (-.005, .46, .265), (-.015, .515, .29)],
               head=(-.02, .56, .325), snout=(.005, .555, .415), jaw=(-.015, .54, .33), lip=(.0, .54, .40)),
    # 頭の上の鱗の冠（頭と一緒に動かす）。無ければ None
    crest=None,
    tail=[(-.027, .255, -.237), (-.103, .233, -.31), (-.218, .236, -.338), (-.291, .297, -.347), (-.335, .377, -.368)],
    fluke=(-.372, .44, -.372), flukeEnd=-2.2,   # 尾扇の骨（扇の付け根）と、扇の先（尾扇の骨から、尾の先と反対へ）
    fore=[(.15, .24, .16), (.155, .15, .11), (.18, .085, .128), (.197, .04, .14), (.21, .0, .22)],
    hind=[(.12, .24, -.14), (.125, .16, -.125), (.111, .085, -.17), (.122, .04, -.17), (.14, .0, -.09)],
    fore_r=[(.145, .24, .17), (.147, .15, .115), (.179, .085, .136), (.189, .04, .143), (.198, .0, .23)],
    hind_r=[(.15, .24, -.15), (.145, .16, -.13), (.171, .085, -.16), (.178, .04, -.154), (.19, .0, -.08)],
    girth=dict(pelvis=.13, body=.14, chest=.14, neck=.075, head=.05, crest=.05, tail=[.07, .055, .045, .04, .035], fluke=.09,
               leg=[.07, .055, .05, .05]),
    # 脚の線が届く高さ（背より下）と、前の限り（首の前に垂れる鱗の外套を、前脚へ付けない）
    legTop=.27, legFrontZ=.215,
    # 口: 頭の前（z0 より前）で、口の線（z, y）より下が、あご
    mouth=dict(z0=.33, x0=-.01, line=[(.33, .548), (.38, .547), (.42, .55)], below=.035, width=.04), jawOpen=.9,
    element='thunder', weak=['ice', 'water'], resist=['thunder', 'wind'], status=None,
    field='glassplain', fieldName='玻璃裂原',
    # 級 1（初級 ★6）が初めての狩り、級 2（中級）・級 3（上級）
    hp=[4600, 7400, 11200], speed=[2.5, 2.7, 2.9], money=[2400, 4000, 5800], attackScale=[1.0, 1.2, 1.4],
    color='#7d86b8',
    # 歩幅（narvarg の値に掛ける。脚が長い）
    gaitScale=1.3,
)

# 技（動き）: 名前 → (形, 長さ tick, 判定の区間)。形は build.py の動きの作り（bite・sweep・shoulder・charge・spit・backspit・tail_slam・burst・press）
ATT = {
    'bite': ('bite', 130, [(42, 54)]),
    'fan_sweep': ('sweep', 180, [(60, 96)]),
    'shoulder_l': ('shoulder', 140, [(46, 58)]), 'shoulder_r': ('shoulder', 140, [(46, 58)]),
    'charge': ('charge', 270, [(52, 176)]),
    'bolt': ('spit', 170, [(72, 80)]),
    'bolt_triple': ('spit', 296, [(70, 76), (104, 110), (138, 144)]),
    'backstep_bolt': ('backspit', 200, [(118, 126)]),
    'fan_slam': ('tail_slam', 240, [(116, 126)]),
    'discharge': ('burst', 230, [(124, 136)]),
    'body_press': ('press', 190, [(76, 88)]),
}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = {'bite': (2.2, 0, 32, 48), 'charge': (18.0, 0, 52, 176), 'backstep_bolt': (7.0, 180, 18, 56), 'retreat': (7.0, 180, 20, 56), 'body_press': (1.6, 0, 66, 80)}
# 後隙の構え: 長い首を深く下ろし、頭を地面の近くへ（狩人の刃が頭へ届く）
REC = dict(dy=-.55, pitch=.14, neck=1.2, head=.35, jaw=.10)
TRAVEL = {'charge': (44, 'sprint', .6), 'bite': (36, 'walk', .35), 'body_press': (30, 'walk', .35)}


def combat(B, between, R):
    """戦闘の表（bake.py が呼ぶ）。B(骨, x, y, z) = 骨に付けた点、between(a, b, u)、R = 太さ（m）"""
    FAN_END = between('fluke', 'tail_5', SP['flukeEnd'])
    SN = B('snout')
    BODY = (B('pelvis'), B('chest'))
    parts = [
        ('head', '頭', [.70, .72, .62], .30, 320, 'hide', [(B('head'), B('snout'), R['head'])]),
        ('mantle', '鱗の外套', [.46, .44, .42], .24, 380, 'shell', [(B('neck_1', 0, -.4, .3), B('neck_3'), R['neck'] * 1.9)]),
        ('fan', '尾扇', [.62, .44, .64], .30, 260, 'hide', [(B('fluke'), FAN_END, R['fluke'])]),
        ('tail', '尾', [.50, .40, .46], .22, None, 'hide', [(B('tail_1'), B('tail_3'), R['tail'] * 1.2), (B('tail_3'), B('tail_5'), R['tail'])]),
        *[(f'arm_{s}', f'{nm}前脚', [.44, .48, .40], .20, None, 'hide', [
            (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), R['leg'] * 1.15), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R['leg'])]) for s, nm in (('l', '左'), ('r', '右'))],
        ('hind', '後脚', [.42, .48, .38], .20, None, 'hide', [
            *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), R['leg'] * 1.15) for s in 'lr'],
            *[(B(f'hind_knee_{s}'), B(f'hind_foot_{s}'), R['leg']) for s in 'lr']]),
        ('body', '胴', [.36, .44, .36], .18, None, 'hide', [(B('pelvis'), B('chest'), R['body'])]),
    ]
    attacks = {
        'bite': (25, 'cut', B('head'), B('snout', 0, -.2, .5), R['head'] * 1.3, None),
        'fan_sweep': (25, 'blunt', B('tail_2'), FAN_END, R['tail'] * 1.3, None),
        'charge': (30, 'blunt', *BODY, R['body'] * 1.15, None),
        'bolt': (16, 'blunt', SN, B('snout', 0, -.6, 2.2), .8, None),
        'bolt_triple': (13, 'blunt', SN, B('snout', 0, -.6, 2.2), .95, None),
        'backstep_bolt': (14, 'blunt', SN, B('snout', 0, -.6, 2.2), .7, None),
        'fan_slam': (32, 'blunt', B('tail_4'), FAN_END, R['fluke'] * 1.3, None),
        'discharge': (28, 'blunt', B('chest', 0, .3, -.6), B('neck_2'), R['body'] * 1.45, None),
        'body_press': (28, 'blunt', B('fore_hand_l'), B('fore_hand_r'), R['leg'] * 1.7, None),
    }
    for s in 'lr':
        side = 1 if s == 'l' else -1
        attacks[f'shoulder_{s}'] = (24, 'blunt', B('chest'), B(f'fore_shoulder_{s}', side * 1.4, 0, 0), R['body'] * .9, None)
    return dict(
        parts=parts, attacks=attacks, look='spark', crack='zap',
        # 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)]
        hazards={
            'bolt': [(0, 19, 4, 1.4, 1.7, 'line', SN)],
            'bolt_triple': [(i, 15, 3, 1.3, 1.5, 'line', SN) for i in range(3)],
            'backstep_bolt': [(0, 14, 3, 1.3, 1.5, 'line', SN)],
            'fan_slam': [(0, 17, 6, 1.5, 7.0, 'around', None)],
            'discharge': [(0, 20, 8, 1.6, 8.5, 'around', None)],
        },
        spins={'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'fan_sweep': (360, 56, 100)},
        brake={'charge': (52, 176)},
        heavy=('charge', 'fan_slam', 'discharge', 'body_press'),
        noTurn=('fan_sweep', 'body_press', 'fan_slam', 'discharge'),
        openParts={'fan_sweep': ['head', 'tail', 'body'], 'fan_slam': ['fan', 'tail', 'head', 'body'], 'discharge': ['head', 'mantle', 'body']},
        sound={'bite': 'galdros_swing', 'shoulder_l': 'galdros_swing', 'shoulder_r': 'galdros_swing', 'fan_sweep': 'galdros_swing',
               'bolt': 'zap', 'bolt_triple': 'zap', 'backstep_bolt': 'zap'},
        vfx={'bolt': 'spark_breath', 'bolt_triple': 'spark_breath', 'backstep_bolt': 'spark_breath', 'fan_slam': 'spark_ring', 'discharge': 'spark_ring', 'body_press': 'dust_ring'},
        # 属性の技（public/data/element_attacks.json へ書く技）
        elementAttacks=['bolt', 'bolt_triple', 'backstep_bolt', 'fan_slam', 'discharge'],
        # (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)。長い首の噛みつきと、離れると雷の吐き出し、近くで外套の放電
        choices=[
            ('bite', 0, 8.5, 35, 2.2, 180, None, 0, 0),
            ('fan_sweep', 0, 10.5, 180, 1.2, 720, None, 0, 0),
            ('shoulder_l', 0, 8.0, 115, 2.0, 220, 'left', 0, 25), ('shoulder_r', 0, 8.0, 115, 2.0, 220, 'right', 0, 25),
            ('charge', 10, 28, 25, 1.5, 520, None, 16, 0),
            ('bolt', 8, 24, 30, 2.4, 300, None, 0, 0),
            ('bolt_triple', 10, 26, 35, 1.6, 620, None, 0, 0),
            ('fan_slam', 0, 11, 180, 1.2, 900, None, 0, 70),
            ('discharge', 0, 9.0, 180, 1.0, 1080, None, 0, 0),
            ('body_press', 0, 7.5, 50, .9, 900, None, 0, 0),
            ('backstep_bolt', 0, 6.5, 40, .5, 1200, None, 0, 0),
            ('threat', 8, 18, 65, .5, 800, None, 0, 0),
            ('retreat', 0, 4.5, 60, .7, 480, None, 0, 0),
        ],
        # 壊すと出さなくなる技（src/game/monster.ts の BREAK_LOCKS と同じ。検査で照合する）
        locks={'discharge': 'mantle', 'fan_slam': 'fan'},
    )


TEXT = dict(
    keys=['hide', 'claw', 'scale', 'fan', 'tail', 'gland'],
    labels={1: ['雷套竜の皮', '雷套竜の爪', '雷套竜の套鱗', '雷套竜の尾扇', '雷套竜の尾', '雷套竜の蓄電袋'],
            2: ['雷套竜の厚皮', '雷套竜の重爪', '雷套竜の雷套鱗', '雷套竜の厚尾扇', '雷套竜の剛尾', '雷套竜の蓄雷袋'],
            3: ['雷套竜の天皮', '雷套竜の天爪', '雷套竜の天雷鱗', '雷套竜の天尾扇', '雷套竜の極尾', '雷套竜の極蓄雷袋']},
    breaks={'head': ['scale', 'hide'], 'mantle': ['scale', 'gland'], 'fan': ['fan', 'tail']},
    questNames={1: '裂原に鳴る鱗の外套', 2: '玻璃を焼く雷套', 3: '雷雲を纏う古竜'},
    summary='玻璃裂原に雷套竜が現れた。首から垂れる鱗の外套に雷を溜め、放電と尾扇の叩きつけで辺りを焼く。外套と尾扇を壊せば、その技を封じられる。',
    weaponNames={
        1: ['雷套断剣', '雷套護刃', '双雷爪', '雷鱗流刀', '雷扇砕槌', '雷套尖槍', '雷扇環弓', '雷鳴響笛', '雷套銃槍', '雷鱗軽弩', '雷扇重弩'],
        2: ['鳴套断剣', '鳴套護刃', '双鳴爪', '鳴鱗流刀', '鳴扇重槌', '鳴套穿槍', '鳴扇環弓', '鳴雷奏笛', '鳴套砲槍', '鳴鱗速弩', '鳴扇重砲'],
        3: ['玻璃絶断', '玻璃護刃', '玻璃双牙', '玻璃閃刀', '玻璃轟槌', '玻璃天槍', '玻璃天弓', '玻璃響奏', '玻璃轟槍', '玻璃閃弩', '玻璃轟弩'],
    },
    armorNames={1: ['雷套兜', '雷套胴衣', '雷套腕甲', '雷扇腰帯', '雷套脚装'], 2: ['鳴套兜', '鳴套鱗鎧', '鳴套腕甲', '鳴扇腰甲', '鳴套脚装'],
                3: ['玻璃雷冠', '玻璃鱗鎧', '玻璃剛腕', '玻璃扇甲', '玻璃踏脚']},
    second=dict(heavy_blade='scale', guard_blade='claw', twin_blades='claw', long_blade='scale', war_maul='fan', long_lance='scale',
                ring_bow='fan', hunting_horn='fan', gunlance='tail', light_bowgun='claw', heavy_bowgun='tail'),
    armorMat=dict(head='scale', chest='scale', arms='claw', waist='fan', legs='tail'),
    resist={'thunder': 3, 'wind': 1, 'ice': -2, 'water': -1},
    skill=dict(head={'id': 'element_resistance', 'element': 'thunder', 'points': 1}, chest={'id': 'element_tuning', 'element': 'thunder', 'points': 1},
               arms={'id': 'element_tuning', 'element': 'thunder', 'points': 1}, waist={'id': 'element_resistance', 'element': 'thunder', 'points': 1},
               legs={'id': 'stamina_recovery', 'points': 1}),
    weaponStatus=None, weaponElement={1: 26, 2: 35, 3: 48},
    eco=dict(
        look='砂色の皺の多い皮の、首の長い重い四足の竜。首の付け根から背へ、青紫に光る鱗の板が何枚も重なって垂れ、外套のように体を包む。'
             '尾は横へ曲がってから高く立ち、先に青緑の扇のような鰭を掲げる。足は水かきのある 5 本指。',
        organ='鱗の外套の付け根の蓄電袋で、体を揺すって擦れ合う鱗から雷を溜める。溜まると外套が逆立ち、口と尾扇から放つ。',
        moves=['長い首の噛みつき', '尾扇の薙ぎ払い', '肩からの体当たり', '突進', '雷の吐き出し・三連・跳び退きながら', '尾扇の叩きつけ', '外套の放電', 'のしかかり'],
        gear='雷属性の武器と、雷と風に強い防具。', armorLook='青紫の鱗の板を肩から重ねて垂らし、腰に青緑の尾扇の垂れを付ける。',
        ecology={'diet': '裂け目に溜まる雨水と、玻璃の砂の下に根を張る苔を、長い首で掘って食む。',
                 'behavior': '雷雲の下で外套を広げ、落ちる雷を鱗に受けて溜める。群れずに裂原を渡る。',
                 'territory': '雷で焼けて玻璃になった砂地と、裂け目の縁。', 'rhythm': '雷雲の来る夕方に動き、晴れた昼は巣で外套を畳んで眠る。',
                 'nest': '裂け目の底の、玻璃の欠片を敷き詰めた窪み。', 'relations': 'ほかの大型が近づくと、外套を逆立てて放電で追い払う。',
                 'juvenile': '幼体の外套は短く、まだ雷を溜められない。', 'signs': '砂が溶けて固まった玻璃の筋と、扇で掃いた跡。'}),
    parts=['頭', '鱗の外套', '尾', '尾扇'],
)
