"""海戦の物の Hi3D 用の画像（tools/naval/hi3d-shots.mjs の出力）を、ZIP と一覧の絵にまとめる（v0.115.0。docs/hi3d-naval.md）。

  入力: tools/out/hi3d/naval/<物>/{front,back,left,right,top,three_quarter}.png と size.json
  出力: tools/out/hi3d_naval.zip（物ごとのフォルダ + 一覧の絵 + 説明 docs/hi3d-naval.md の写し）
        tools/out/hi3d_naval_sheet.png（全部を並べた一覧の絵）
  どちらもリポジトリに入れない。
"""
import json
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent.parent.parent
SRC = ROOT / 'tools/out/hi3d/naval'
ITEMS = ['ship', 'aldoid', 'aldoid_head', 'islet', 'cannon', 'ballista', 'charge']
NAMES = {'ship': '船（漁師の帆船）', 'aldoid': '渦鰭竜アルドイド（全身）', 'aldoid_head': 'アルドイドの頭（寄り）', 'islet': '岩の小島',
         'cannon': '舷側の大砲', 'ballista': '船首の槍と弩', 'charge': '爆雷の樽'}
VIEWS = ['front', 'back', 'left', 'right', 'top', 'three_quarter']
VIEW_NAMES = {'front': '正面', 'back': '背面', 'left': '左', 'right': '右', 'top': '上', 'three_quarter': '斜め前'}


def font(size):
    for p in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
              '/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc', 'C:/Windows/Fonts/meiryo.ttc']:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    items = [i for i in ITEMS if (SRC / i / 'front.png').exists()]
    if not items:
        raise SystemExit('先に node tools/naval/hi3d-shots.mjs を走らせる')
    T, H = 300, 44
    sheet = Image.new('RGB', (T * len(VIEWS) + 260, (T + 8) * len(items) + H), 'white')
    d = ImageDraw.Draw(sheet)
    f, fs = font(22), font(16)
    for c, v in enumerate(VIEWS):
        d.text((260 + c * T + 8, 10), VIEW_NAMES[v], fill='#333', font=f)
    for r, i in enumerate(items):
        y = H + r * (T + 8)
        size = json.loads((SRC / i / 'size.json').read_text())
        d.text((10, y + 10), NAMES[i], fill='#111', font=f)
        d.text((10, y + 44), f"{i}", fill='#666', font=fs)
        d.text((10, y + 70), f"幅 {size['widthX']}m", fill='#666', font=fs)
        d.text((10, y + 92), f"高さ {size['heightY']}m", fill='#666', font=fs)
        d.text((10, y + 114), f"長さ {size['lengthZ']}m", fill='#666', font=fs)
        for c, v in enumerate(VIEWS):
            im = Image.open(SRC / i / f'{v}.png').convert('RGB').resize((T, T), Image.LANCZOS)
            sheet.paste(im, (260 + c * T, y))
            d.rectangle([260 + c * T, y, 260 + c * T + T - 1, y + T - 1], outline='#ddd')
    out_sheet = ROOT / 'tools/out/hi3d_naval_sheet.png'
    sheet.save(out_sheet)
    out_zip = ROOT / 'tools/out/hi3d_naval.zip'
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for i in items:
            for p in sorted((SRC / i).iterdir()):
                z.write(p, f'{i}/{p.name}')
        z.write(out_sheet, 'sheet.png')
        z.write(ROOT / 'docs/hi3d-naval.md', 'README.md')
    print(out_zip, out_zip.stat().st_size // 1024, 'KB')
    print(out_sheet)


main()
