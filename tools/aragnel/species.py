"""★4 の大型 = 紡嵐蛛（ぼうらんちゅう）アラグネル（monster.aragnel）の表（Kari（Claude）。v0.112.0）。

体は、利用者が Hi3D で作った静止モデル（A3.glb。10 本の脚と、上へ立てた毛の腹、腹の先にひだの付いた漏斗を持つ蜘蛛。骨なし）。
build_aragnel.py・bake_aragnel.py・gen_equipment.py・field_setup.py は、この表を読む。

座標: 届いたモデルのまま（+Z が前・Y 上・+X が体の左。長さは届いたモデルのまま。ゲームでは S 倍）。
脚の位置は、モデルの面を脚の先から面の上の距離でたどった中心の線から読んだ値（左。右は X を裏返す）。
膝 = 中心の線のいちばん高い所、付け根 = 線が胴へ入る所、足 = 膝から先へ 8 割の所。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

SP = dict(
    key='aragnel', id='monster.aragnel', title='紡嵐蛛', name='アラグネル', prefix='ag', no=13,
    source=ROOT / 'art-source/monster/aragnel/hi3d/aragnel_hi3d.glb',
    sourceSha='09336dc7e10c32a22912161b9f76fb37f5846596c10ebd606b6f1f130233d612', sourceName='A3.glb',
    originalSha='fdbbf439807a9e6c2711279041f85f32f1eba313cf2020de783c3875198590dc',
    S=6.2, ground=-0.567,
    # 頭胸部（body）・頭・あご（左右の牙）・腹柄・腹 3 節（腹の先 abd_3 が、ひだの漏斗）
    trunk=dict(body=(0, -.20, .25), head=(0, -.18, .50), fang=(.045, -.215, .56), pedicel=(0, -.08, .02),
               abd_1=(0, .05, -.06), abd_2=(0, .22, -.14), abd_3=(0, .38, -.28), abd_end=(0, .52, -.36)),
    # 脚 5 本（前から 1〜5）: 付け根・膝・足・先
    legs=[
        [(.120, -.235, .380), (.214, -.142, .546), (.291, -.482, .718), (.310, -.567, .760)],
        [(.155, -.246, .285), (.336, -.118, .402), (.531, -.477, .495), (.580, -.567, .518)],
        [(.159, -.255, .157), (.410, -.104, .140), (.640, -.474, .114), (.697, -.567, .107)],
        [(.138, -.255, .060), (.323, -.114, -.085), (.518, -.476, -.191), (.567, -.567, -.218)],
        [(.077, -.265, -.035), (.200, -.147, -.226), (.360, -.483, -.357), (.400, -.567, -.390)],
    ],
    girth=dict(body=.13, head=.09, pedicel=.07, abd=[.20, .23, .22], leg=[.04, .032, .022]),
    # あご: 頭の前で、この高さより下・この幅より内の皮が、左右の牙
    mouth=dict(z0=.50, y=-.205, width=.13),
    element='wind', weak=['fire', 'thunder'], resist=['wind'], status='poison',
    field='ashcocoon', fieldName='灰繭窪地',
    # ★4（中級）から出る種。依頼は ★4（中級）と ★6（上級）の 2 つ（D-221）
    hp=[None, 5600, 9200], speed=[None, 3.2, 3.4], money=[None, 3600, 5200], attackScale=[None, 1.18, 1.36],
    color='#b88a52',
)
