# 顔殻6案：生成プロンプト記録

作成日：2026-12-01（日本時間）

手段：組み込み画像生成。元の全身原画を同じ参照として、A〜Fを各1枚ずつ独立に生成。背景は不透明。合計6枚、すべて比較用・未選択。

参照画像：`../concept-01-hero.png`。

## 共通プロンプト

各案には、以下の共通プロンプトと案別プロンプトを連結して渡した。

```text
Use case: identity-preserve / precise-object-edit.
Asset type: one of SIX comparable high-end original creature head concept paintings for the same shield-horn WYVERN, Valkeratos.
Input image: canonical creature reference. KEEP the creature's charcoal-scaled body, thick short neck, rust-red soft skin, batlike wing forelimbs, naturalistic texture and amber eyes. REDESIGN THE ENTIRE FACE SHIELD according to the variant below. This is a major geometric redesign of the face, NOT merely a new surface pattern on the existing pointed dinosaur forehead.
USER'S CENTRAL REQUEST: make its entire face look much MORE LIKE A MEDIEVAL SHIELD. The shield must be unmistakable at thumbnail size: a clean intentional shield silhouette, broad nearly planar or convex protective FRONT FACE, a continuous THICK RAISED METAL-LIKE RIM, central boss or structural rib, and evenly spaced RIVET-LIKE natural bony studs. The shield IS its facial skull and external shell, organically fused into the back of its head. The material can look like weathered dark steel, horn and antique bronze, with microscopic biological growth grain. NO leather straps, NO hands holding a shield, NO separate plate simply floating over a normal dragon head. No ordinary long reptile snout protruding in front of the shield. Tiny amber eyes are recessed at the lateral outer edges; the small lower jaw opens UNDER the shield rim.
Composition for ALL variants: a single close-up HEAD AND SHOULDERS portrait, landscape 3:2. Show the shield almost FACE-ON with only a slight 10-degree three-quarter turn; shield front held upright to display its full outer outline. The entire head and both short horns are inside the frame, generous small margin, head fills about 65% of image height. Neck and upper chest beneath, partial wing roots and a little rust-red back behind. Crop at the upper chest, do not show full legs, no extra limbs. Identical neutral warm light-gray studio background, soft daylight from upper left and subtle warm rim light, sharp readable contours and photorealistic AAA game concept art, detailed tactile weathering but organized large shapes. Clean concept presentation, no battle background, no decorative borders, no extra inset views, no collage.
The face's external shield outline is the main design, not a frill behind its face. Its two short horn stubs sit behind the upper corners and must NOT dominate or destroy the intended shield silhouette.
Text: one LARGE CLEAR single-letter variant label at the UPPER LEFT, specified below. No other text, no watermark.
Avoid: ordinary triceratops frill, a standard triangular dragon snout with superficial trim, random spiky rock monster, enormous horns, a knight wearing a helmet, human face, cartoon, low-poly, crystals, magic glow, blood, exposed muscle or wounds.

```

## A — 騎士盾型

出力：`a-knight-shield.png`

```text
VARIANT A — CLASSIC KNIGHT'S HEATER SHIELD FACE.
The face silhouette is a BROAD SHORT HEATER SHIELD: broad near-horizontal top, very wide strong shoulders, straight upper sides, curved tapering lower edges, one SHORT centered bottom point. Width about 1.05 times height. It should look almost exactly like the recognizable outline of a medieval knight's shield translated into living anatomy. A continuous thick antique-bronze rim with regularly spaced large rounded rivet-like bone studs surrounds a broad charcoal-blue-gray front surface. One low straight raised central vertical keel divides two large flat face panels. Muted warm ivory growth at the lower point. Keep surface restrained and powerful, battlefield shield, no heraldic picture. Eyes visible only tucked into side rims. Text label: 'A'.
```

## B — 縦長盾型

出力：`b-long-kite-shield.png`

```text
VARIANT B — LONG MEDIEVAL KITE SHIELD FACE.
The entire face is a very TALL NARROW KITE/TEARDROP SHIELD: smoothly rounded upper crown, sloping shoulders, gently convex slender sides flowing down into a LONG BLUNTLY POINTED lower tip extending well below the tiny hidden jaw. Height about 1.65 times width, visibly much longer and narrower than a short heater shield. A slim double antique-bronze perimeter rim with small bone studs; a continuous silvery weathered dark-steel-like convex face surface; one long central ridge down its full length and a short transverse natural rib near the upper third, suggesting the reinforcement of a medieval kite shield. The head is naturally long and vertical, not a giant loose object strapped onto a dragon. Short swept-back horns behind top rim. Text label: 'B'.
```

## C — 円盾型

出力：`c-round-boss-shield.png`

```text
VARIANT C — ROUND MEDIEVAL BOSS SHIELD FACE.
The entire head FRONT is an unmistakable NEAR-PERFECT CIRCULAR SHIELD, width equals height, without a pointed snout or pointed chin in the disk silhouette. At its center is a very large rounded HEMISPHERICAL BOSS of dark bronze-like dense horn, projecting forward as its blunt nose. Broad dark slate-gray radial face sections surround the boss, with subtle short radial reinforcing ribs. A heavy pale horn and antique-bronze continuous CIRCULAR rim is set with evenly spaced large round rivet-like bony growths. The circle is clear and unbroken; tiny amber eyes sit behind side cutouts at 3 and 9 o'clock, not in the central boss. Small jaw is recessed below the circle. Two low horn stubs grow backward from behind the upper circumference, preserving the round face outline. It should immediately read as a massive medieval ROUND SHIELD that is alive. Text label: 'C'.
```

## D — 塔盾型

出力：`d-tower-shield.png`

```text
VARIANT D — HEAVY TOWER SHIELD FACE.
The whole face front is a tall ROUNDED RECTANGULAR TOWER SHIELD: near-HORIZONTAL FLAT TOP and near-HORIZONTAL FLAT BOTTOM, mostly parallel vertical sides, slight clipped/rounded corners. Height about 1.35 times width. NO pointed bottom, no triangular dragon snout. Very thick raised antique bronze-like vertical edge rails and a massive dark central vertical reinforcing rib divide three rectangular panels of weathered steel-gray organic shell. Large orderly blunt rivet-like studs around the perimeter. A few horizontal growth ribs suggest a fortified iron gate. Tiny narrow eyes recessed at the two vertical side edges. Small powerful jaw emerges beneath the flat lower edge. Two short thick horns sweep backward from behind the flat upper corners. Extremely imposing, dense defensive geometry with no jagged outline. Text label: 'D'.
```

## E — 広壁盾型

出力：`e-wide-wall-shield.png`

```text
VARIANT E — BROAD PAVISE / WALL SHIELD FACE.
The face is a HUGE WIDE WALL-LIKE SHIELD, distinctly wider than tall, width about 1.45 times height. Outline has a shallow broad ARCHED TOP, short near-vertical sides and a FLAT broad BOTTOM edge with slightly rounded corners. Unlike the rectangular tower shield this face spreads dramatically SIDEWAYS beyond the neck. The front consists of TWO BROAD swollen dark steel-gray shell panels divided by a DEEP straight CENTRAL VERTICAL CHANNEL with antique-bronze-like edges; thick continuous reinforced outer border carries widely spaced big square-ish bony rivets. The two panels curl slightly around the skull sides, like a defensive pavise. Eye slits sit recessed behind the outer lateral flanges; jaw is centered beneath the wide flat bottom. Two very low backward horn stubs behind the top, no sharp nose point. This must read as a broad stationary medieval defense shield transformed into a creature face. Text label: 'E'.
```

## F — 紋章盾型

出力：`f-heraldic-shield.png`

```text
VARIANT F — ORNATE HERALDIC KNIGHT'S SHIELD FACE.
The face itself is a distinct ornate heraldic ESCUTCHEON shield silhouette: TWO ROUND UPPER LOBES separated by a shallow centered top notch, outward-flaring shoulder corners, deep inward WAISTS below the shoulders, then a clean centered pointed lower tip. The outline is SCALLOPED and sculpturally symmetrical, clearly different from a plain triangular heater shield. Large raised DIAMOND-SHAPED central boss; branching symmetrical ribs divide the dark steel-blue-gray shell into four broad heraldic-like fields. A thick worn antique-bronze perimeter rim with pearl-like ivory bony rivets traces every curve. The symmetrical embossed growth patterns suggest a medieval coat-of-arms without depicting a real logo, cross, letters or recognizable symbol. This is the most regal and intimidating design, but the pattern is grown shell, not painted jewelry or an attached emblem. Small recessed amber eyes at the outer waist corners; jaw beneath pointed rim, two short backward swept horn stubs. Text label: 'F'.
```
