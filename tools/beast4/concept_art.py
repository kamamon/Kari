"""図鑑の絵（art-source/monster/concepts/<種>_model_v1.png。1440×960）を、ゲームの描画で撮った斜め前の絵から作る（Kari（Claude）。v0.118.0）。

  CHROME=<chrome> node tools/hi3d-shots.mjs --only=monsters --list=durgand,nazrok,skorva,balkadon,murgant --size=1400   （npm run build の後）
  python3 tools/beast4/concept_art.py      → art-source/monster/concepts/<種>_model_v1.png
  npm run bestiary:thumbs                  → public/assets/bestiary/<種>_model_v1.webp（図鑑に出す小さな絵）

白い背景を抜き（白さから透明さを決める）、種の色の上下の濃淡の背景と、足元の影の上に置く。
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P))
from species import SPECIES  # noqa: E402

W, H = 1440, 960
for key, sp in SPECIES.items():
    src = Image.open(ROOT / f'tools/out/hi3d/monsters/{key}/quarter.png').convert('RGB')
    a = np.asarray(src).astype(np.float32) / 255
    white = a.min(2)
    alpha = np.clip((1 - white) / .06, 0, 1)                      # 白から少し離れたら不透明
    ys, xs = np.where(alpha > .5)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    rgba = Image.fromarray(np.dstack([np.asarray(src), (alpha * 255).astype(np.uint8)])).crop(box)
    s = min(W * .82 / rgba.width, H * .80 / rgba.height)
    rgba = rgba.resize((round(rgba.width * s), round(rgba.height * s)), Image.LANCZOS)
    c = np.array([int(sp['color'][i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    top, bot = c * .55 + 60, c * .22 + 12
    t = np.linspace(0, 1, H)[:, None, None]
    bg = (top * (1 - t) + bot * t) * np.ones((1, W, 1))
    canvas = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
    x0, y0 = (W - rgba.width) // 2, H - rgba.height - 70
    sh = Image.new('L', (W, H), 0)
    sh.paste(Image.new('L', (int(rgba.width * .9), 60), 150), (x0 + int(rgba.width * .05), y0 + rgba.height - 40))
    sh = sh.filter(ImageFilter.GaussianBlur(28))
    canvas.paste(Image.new('RGB', (W, H), (10, 6, 4)), (0, 0), sh)
    canvas.paste(rgba, (x0, y0), rgba)
    out = ROOT / f'art-source/monster/concepts/{key}_model_v1.png'
    canvas.save(out)
    print(out.relative_to(ROOT), canvas.size)
