#!/usr/bin/env python3
"""Hi3D（Hitem3D）へ入れる画像を、1 つの形にまとめる（v0.94.0。docs/spec.md の 38 章）。

tools/hi3d-shots.mjs が撮った 4 方向の画像（tools/out/hi3d）と、art-source の設定図・原画を、
tools/out/hi3d_pack/ へ「Hi3D の枠の順（1 正面・2 背面・3 左・4 右）」の名前で並べ、見本の一覧と ZIP を作る。
  model = いまのゲームの 3D モデル・武器の形を撮ったもの（平行投影・同じ縮尺・白い背景）
  art   = 設定図・原画（ゲームの形の元になった絵。そのままの写し）
使い方: python3 tools/hi3d-pack.py   （出力は tools/out。リポジトリに入れない）
"""
import json
import shutil
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / 'tools/out/hi3d'
PACK = ROOT / 'tools/out/hi3d_pack'
ART = ROOT / 'art-source'
SLOTS = [('front', '1_front'), ('back', '2_back'), ('left', '3_left'), ('right', '4_right'), ('quarter', '5_quarter')]

# 種: (フォルダ, 撮った名前, 表示名, 原画・設定図 [(元, 名前)])
C = ART / 'monster/concepts'
MONSTERS = [
    ('01_galdros', 'galdros', '岩殻獣ガルドロス', [(ART / f'monster/galdros/galdros_{v}_v1.png', n) for v, n in (('front', '1_front'), ('back', '2_back'), ('left', '3_left'), ('right', '4_right'))]),
    ('02_spinegale', 'spinegale', '疾棘竜スパインゲイル', [(ART / 'spinegale_concept_v1.webp', 'concept_sheet')]),
    ('03_frostald', 'frostald', '氷冠獣フロストアルド', [(C / 'frostald_concept.webp', 'concept')]),
    ('04_venolka', 'venolka', '毒羽竜ヴェノルカ', [(ROOT / 'tools/venolka/venolka_concept.webp', 'concept')]),
    ('05_borgam', 'borgam', '雷腕獣ボルガム', [(C / 'borgam_model_v2.png', 'chatgpt_model_v2')]),
    ('06_delvas', 'delvas', '砂潜蛇デルヴァス', [(C / 'delvas_concept_d.png', 'concept_d'), (C / 'delvas_model_sheet.png', 'model_sheet')]),
    ('07_alvoda', 'alvoda', '瀑鰭獣アルヴォーダ', [(C / 'alvoda_concept_d.png', 'concept_d'), (C / 'alvoda_model_sheet.png', 'model_sheet')]),
    ('08_gravants', 'gravants', '石鎧獣グラバンツ', [(C / 'gravants_hi3d_model.png', 'hi3d_model')]),  # v0.106.0: 体はもう Hi3D のモデル（原画は無い）
    ('10_grabog', 'grabog', '沼呑蛙グラボッグ', [(C / 'grabog_model_v1.png', 'model_v1')]),
]
# 系統: (フォルダ, 表示名, [(撮った名前, 部品のフォルダ)], 設定図 [(元, 名前)], 仮の形か)
W = ART / 'weapon'
WEAPONS = [
    ('01_heavy_blade', '断岳剣', [('heavy_blade', '')], [(W / 'weapon_dangaku_front_v1.png', '1_front'), (W / 'weapon_dangaku_side_v1.png', '3_left'), (W / 'weapon_dangaku_galdros_t2_front_v1.png', 'tier2_rock_1_front'), (W / 'weapon_dangaku_galdros_t2_back_v1.png', 'tier2_rock_2_back')], False),
    ('02_guard_blade', '護刃（剣と盾）', [('guard_blade_sword', 'sword'), ('guard_blade_shield', 'shield')], [(W / 'weapon_gojin_sword_front_v1.png', 'sword_1_front'), (W / 'weapon_gojin_sword_side_v1.png', 'sword_3_left'), (W / 'weapon_gojin_shield_front_v1.png', 'shield_1_front'), (W / 'weapon_gojin_shield_back_v1.png', 'shield_2_back'), (W / 'weapon_gojin_shield_side_v1.png', 'shield_3_left')], False),
    ('03_war_maul', '大槌', [('war_maul', '')], [(W / 'weapon_otsuchi_front_v2.png', '1_front'), (W / 'weapon_otsuchi_side_v2.png', '3_left')], False),
    ('04_twin_blades', '双剣（1 本ぶん。2 本とも同じ形）', [('twin_blades', '')], [(W / 'weapon_soken_front_v1.png', '1_front'), (W / 'weapon_soken_side_v1.png', '3_left')], False),
    ('05_long_blade', '太刀', [('long_blade', '')], [(W / 'weapon_tachi_front_v2.png', '1_front'), (W / 'weapon_tachi_side_v2.png', '3_left')], False),
    ('06_long_lance', '長尖槍（槍と大盾）', [('long_lance', 'lance'), ('long_lance_shield', 'shield')], [(W / 'weapon_chosenso_lance_front_v1.png', 'lance_1_front'), (W / 'weapon_chosenso_lance_side_v1.png', 'lance_3_left'), (W / 'weapon_chosenso_shield_front_v1.png', 'shield_1_front'), (W / 'weapon_chosenso_shield_back_v1.png', 'shield_2_back'), (W / 'weapon_chosenso_shield_side_v1.png', 'shield_3_left')], False),
    ('07_ring_bow', '環弓（弓・矢・矢筒）', [('ring_bow', 'bow'), ('ring_bow_arrow', 'arrow'), ('ring_bow_quiver', 'quiver')], [(W / 'weapon_kankyu_bow_front_v1.png', 'bow_1_front'), (W / 'weapon_kankyu_bow_side_v1.png', 'bow_3_left'), (W / 'weapon_kankyu_arrow_quiver_v1.png', 'arrow_quiver')], False),
    ('08_hunting_horn', '響笛', [('hunting_horn', '')], [], True),
    ('09_gunlance', '銃槍', [('gunlance', '')], [], True),
    ('10_light_bowgun', '軽弩', [('light_bowgun', '')], [], True),
    ('11_heavy_bowgun', '重弩', [('heavy_bowgun', '')], [], True),
]
P = ART / 'player'
A = ART / 'armor/galdros'
HUNTER = [
    ('body', '基準ハンター A の全身（腕を開いた立ち姿）', [(P / 'hunter_base_front_v1.png', '1_front'), (P / 'hunter_base_back_v1.png', '2_back'), (P / 'hunter_base_left_v1.png', '3_left'), (P / 'hunter_base_right_v1.png', '4_right')]),
    ('body_side_arms_forward', '真横（腕を前へ伸ばした姿。腕の太さと手の形の資料）', [(P / 'hunter_base_tpose_left_v1.png', '3_left'), (P / 'hunter_base_tpose_right_v1.png', '4_right')]),
    ('face', '顔と髪', [(P / 'hunter_face_front_v1.png', '1_front'), (P / 'hunter_face_back_v1.png', '2_back'), (P / 'hunter_face_left_v1.png', '3_left'), (P / 'hunter_face_right_v1.png', '4_right'), (P / 'hunter_face_quarter_v1.png', '5_quarter'), (P / 'hunter_face_top_v1.png', 'top')]),
    ('armor_galdros_rock', '防具: 岩殻（ガルドロスの素材の一式。兜は作り直した版）', [(A / f'armor_galdros_t2_{v}_v2.png', n) for v, n in (('front', '1_front'), ('back', '2_back'), ('left', '3_left'), ('right', '4_right'))]),
]


def flat(src: Path, dst: Path) -> None:
    """白の上へ重ねて、RGB の PNG で書く"""
    im = Image.open(src)
    if im.mode != 'RGB':
        bg = Image.new('RGB', im.size, (255, 255, 255))
        bg.paste(im.convert('RGBA'), mask=im.convert('RGBA').split()[3])
        im = bg
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, optimize=True)


def sheet(rows, out: Path, cell=300) -> None:
    """見本の一覧: 1 行 = 1 つの物（正面・背面・左・右・斜め前）"""
    pad = 22
    img = Image.new('RGB', (5 * cell, len(rows) * (cell + pad)), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for j, (label, files) in enumerate(rows):
        for i, f in enumerate(files):
            if not f or not f.exists():
                continue
            im = Image.open(f).convert('RGB')
            im.thumbnail((cell - 4, cell - 4))
            img.paste(im, (i * cell + (cell - im.size[0]) // 2, j * (cell + pad) + pad + (cell - im.size[1]) // 2))
        d.rectangle((0, j * (cell + pad), 5 * cell, j * (cell + pad) + pad - 2), fill=(40, 44, 40))
        d.text((6, j * (cell + pad) + 4), label, fill=(255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=88)


def main() -> None:
    if PACK.exists():
        shutil.rmtree(PACK)
    lines = []
    sizes = {}
    rows = {'monsters': [], 'weapons': [], 'hunter': []}
    for folder, key, name, art in MONSTERS:
        src = SHOTS / 'monsters' / key
        for a, b in SLOTS:
            if (src / f'{a}.png').exists():
                flat(src / f'{a}.png', PACK / 'monsters' / folder / 'model' / f'{b}.png')
        meta = json.loads((src / 'size.json').read_text())
        sizes[folder] = meta
        for f, n in art:
            flat(f, PACK / 'monsters' / folder / 'art' / f'{n}.png')
        rows['monsters'].append((f'{folder}  L {meta["length"]}m  W {meta["width"]}m  H {meta["height"]}m', [PACK / 'monsters' / folder / 'model' / f'{b}.png' for _, b in SLOTS]))
        lines.append(f'  monsters/{folder}  {name}  全長 {meta["length"]}m・幅 {meta["width"]}m・高さ {meta["height"]}m' + ('' if art else '  （原画なし）'))
    for folder, name, parts, art, rough in WEAPONS:
        for key, sub in parts:
            src = SHOTS / 'weapons' / key
            base = PACK / 'weapons' / folder / 'model' / sub
            for a, b in SLOTS:
                if (src / f'{a}.png').exists():
                    flat(src / f'{a}.png', base / f'{b}.png')
            meta = json.loads((src / 'size.json').read_text())
            sizes[f'{folder}/{sub}' if sub else folder] = meta
            rows['weapons'].append((f'{folder} {sub}  H {meta["height"]}m  W {meta["width"]}m' + ('  (placeholder shape)' if rough else ''), [base / f'{b}.png' for _, b in SLOTS]))
        for f, n in art:
            flat(f, PACK / 'weapons' / folder / 'art' / f'{n}.png')
        lines.append(f'  weapons/{folder}  {name}' + ('  ※仮の形（原画・設定図が無い）' if rough else ''))
    for folder, name, art in HUNTER:
        for f, n in art:
            flat(f, PACK / 'hunter' / folder / f'{n}.png')
        rows['hunter'].append((folder, [PACK / 'hunter' / folder / f'{b}.png' for _, b in SLOTS]))
        lines.append(f'  hunter/{folder}  {name}')
    (PACK / 'sizes.json').write_text(json.dumps(sizes, ensure_ascii=False, indent=1) + '\n')
    (PACK / 'README.txt').write_text(README.format(list='\n'.join(lines)), encoding='utf-8')
    out = ROOT / 'tools/out'
    for k, r in rows.items():
        sheet(r, out / f'hi3d_preview_{k}.jpg', 300 if k != 'weapons' else 220)
    for k in ('monsters', 'weapons', 'hunter'):
        z = out / f'hi3d_{k}.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_STORED) as zf:
            zf.write(PACK / 'README.txt', f'hi3d_{k}/README.txt')
            zf.write(PACK / 'sizes.json', f'hi3d_{k}/sizes.json')
            for f in sorted((PACK / k).rglob('*.png')):
                zf.write(f, f'hi3d_{k}/{f.relative_to(PACK / k)}')
        print(z.name, round(z.stat().st_size / 1e6, 1), 'MB', sum(1 for _ in (PACK / k).rglob('*.png')), 'files')
    big = [(f, f.stat().st_size) for f in PACK.rglob('*.png') if f.stat().st_size > 10e6]
    print('10MB を超える画像:', big or 'なし')


README = """Hi3D（Hitem3D）へ入れる画像  —  霧境の狩人 VEILBOUND HUNTERS（tools/hi3d-shots.mjs・tools/hi3d-pack.py が作る）

■ 入れ方（Multi-view to 3D）
  1_front → Front（正面。必ず要る）   2_back → Back（背面）   3_left → Left（左）   4_right → Right（右）
  5_quarter は、1 枚だけで作る時（Image to 3D）用の、斜め前の絵。
  横（3・4）を入れて形が崩れる時は、正面と背面の 2 枚だけにしてみてください。

■ フォルダの見方
  model = いまのゲームの 3D モデル・武器の形を撮ったもの。平行投影（遠近なし）・4 枚とも同じ縮尺と同じ中心・白い背景・影なし・同じ光。
          左 = その物の左の面（頭が画面の左を向く）。モンスターは、立ち姿（待機の姿）。2048×2048。
  art   = 設定図・原画（ゲームの形の元になった絵。そのままの写し）。設定図は 1〜4 の名前を付けてあるので、そのまま入れられます。
          concept・model_sheet は、1 枚に複数の絵や文字が入った資料です（そのままは入れにくい。見た目の確認用）。

■ 中身
{list}

■ 気を付けること
  ・響笛・銃槍・軽弩・重弩は、原画・設定図が無く、ゲームの中も仮の形です。この画像から作ると、仮の形のままになります。
  ・モンスターの model は、いまのゲームの体をそのまま撮っています。原画の方が細かい所（デルヴァス・アルヴォーダ）は、art も見てください。
  ・ハンターは、設定図（art）だけです（ゲームの体は、この設定図から作った簡単な形なので、撮っていません）。
  ・大きさ（m）は sizes.json。Hi3D で作ったモデルは大きさがまちまちなので、ゲームへ入れる時に、この高さ・全長へ合わせます。
  ・Hi3D で作ったモデルには、骨と動きがありません。ゲームへ入れるには、骨（いまの数と名前）へ付け直す作業が要ります。
"""

if __name__ == '__main__':
    main()
