# 採用デザイン：設定原画・Hi3D画像の生成記録

生成手段：組み込み画像生成。背景は不透明。納品は原画6枚。右側面は盾殻上部の高さを修正した最終版だけを収録する。

採用顔：`../face-refinement-v4/face-a-tall-v4.png`。身体の初期参照：`../concept-01-hero.png`。

## 1. 単画像用の斜め全身 — 01-hi3d-main.png

採用顔と従来の全身を参照。

```text
Use case: identity-preserve.
Asset type: clean full-body single-image-to-3D input for Hi3D, canonical production master of an original monster.
REFERENCE IMAGE 1 is the USER-APPROVED FINAL FACE, authoritative identity. REFERENCE IMAGE 2 is the earlier FULL BODY, authoritative body anatomy and colors ONLY. Replace its obsolete small head with the exact approved head from image 1.
Create ONE entire Valkeratos shield-horn WYVERN, isolated on PURE WHITE, no text.
APPROVED HEAD MUST MATCH IMAGE 1: extremely broad natural heater-shield-shaped facial shell, greatly extended UPWARD above the eyes, broad shoulders and short tapered bottom point, a low organic central keel. One continuous matte weathered stone-brown / gray BONE-AND-KERATIN surface, uneven thick natural edge, tiny amber eyes recessed behind the lateral edges, small articulated lower jaw below. Two short backward swept horns at original skull position behind the shield; the top shield rises HIGHER than their bases. NO RIVETS, NO BOLTS, NO DOT BORDER, NO METAL FRAME, no attached manufactured shield, no new ornamental crest. Do not shorten the tall upper shield.
BODY: same original thick short neck, strong barrel chest, charcoal-gray scales on shoulders/flanks and tail, russet/red-brown soft skin on upper hind legs and joints, a BROAD unarmored rust-red leathery strip along CENTER BACK between the wing roots down to pelvis, with armor only to EITHER SIDE of this soft strip. Large weathered gray-brown batlike wing membranes, rust-brown near their roots. Long muscular balancing tail, no new tail club.
CRITICAL ANATOMY: a FOUR-LIMBED FLYING WYVERN, exactly TWO hind LEGS plus TWO WING ARMS. The wings ARE the forelimbs. There are NO separate front walking legs or front paws in addition to the two wings. Exactly TWO clawed FEET on the ground. Both wing wrists and their short hooked claws are UP in the air at shoulder height, linked to the shoulders by the forearm. Each wing has long coherent supporting finger rays and membrane. Clear empty white space under the projecting chest, forward of the hind legs.
POSE FOR RECONSTRUCTION: calm, stable neutral standing pose on two hind legs, both feet visible and naturally separated. Torso nearly horizontal, head upright, tail balances forward weight. Wings are moderately opened symmetrically sideways and upward, about halfway between folded and full flight, showing their arm bones and membrane without covering legs or the center back. Keep a visible gap between each wing membrane and each leg. Tail extends backward in a simple shallow gentle curve, never coiling in front of the feet. No attacking, jumping, roaring or dynamic motion.
CAMERA: clean FRONT-LEFT THREE-QUARTER full body view, slightly elevated, near orthographic long-lens perspective. Face turned toward lower-left, body and complete tail extend to right. The approved tall shield face, one flank, the dorsal soft strip, both hind feet, both wing wrists and all wing tips must be readable. ALL extremities fully in frame with at least 6 percent margin, no clipping.
BACKGROUND: solid pure white (#FFFFFF), no rock floor, no pedestal, no ground objects, no scenic background, no dark gradient. At most a faint small contact shadow beneath the two feet. One creature only, one angle only, no inset views, no panels, no lettering, no arrows, no labels.
STYLE: sharp realistic AAA creature production art and high-end 3D character reference quality, uniform neutral diffuse studio lighting with controlled highlights and no strong directional shadows. Anatomically coherent, clear large volumes, fine natural textures, healthy intact russet skin, no wounds or gore.
Landscape 3:2, high resolution, crisp fine detail and easily readable silhouette. Preserve the accepted FACE design exactly while fitting it to the existing body.
```

## 2. 正面 — 02-hi3d-front.png

斜め全身と採用顔を参照。多視点セットの中立姿勢を作る。

```text
Use case: identity-preserve. Asset type: single FRONT VIEW image for Hi3D multi-view reconstruction.
REFERENCE 1 is the current full-body Valkeratos, canonical BODY and COLORS. REFERENCE 2 is the USER-APPROVED FINAL HEAD and is authoritative for facial geometry. Show exactly this same original shield-horn wyvern.
The enormous face shield is a single organically grown matte stone-brown/gray bone-and-keratin shell. Preserve its broad heater-shield shape, large squared shoulders, short pointed bottom and greatly extended upper section ABOVE the tiny side-set amber eyes. Tall central top crest of the broad shield rises above the two short horns behind it. Thick organic edges and one LOW central keel, no separate metallic frame. NO RIVETS, no studs, no dots around the edge, no manufactured armor. Small articulated lower jaw beneath the point. Do not revert to a normal dragon snout or short forehead.
Charcoal scales cover flanks, wing arms and long muscular tail. Healthy rusty red-brown soft skin covers thighs and joints. A BROAD unarmored rust-red leathery strip extends down the CENTER BACK between the wing roots to pelvis. Preserve that exposed soft dorsal strip, do not cover it with plates or spines. Gray-brown leathery wing membranes with russet roots.
CRITICAL: EXACTLY FOUR LIMBS TOTAL = TWO hind legs plus TWO wing forelimbs. There must NEVER be four walking legs plus two wings. Each wing has one connected upper arm/elbow/forearm/wrist claw and coherent long finger rays. Do not add a walking leg beneath a wing.
ONE SAME creature only, entire full-body straight FRONT view, near orthographic perspective. Solid PURE WHITE background. No text or labels, no inset, no multiple views, no pedestal or rocks. Soft even neutral studio lighting, faint contact shadow under feet only.
Pose to establish for a consistent multi-view set: stable SYMMETRICAL neutral stance on exactly TWO hind feet, naturally separated. Both WING ARMS are opened symmetrically outward at approximately 55 degrees and gently raised, and BOTH wing wrist claws are clearly IN THE AIR near shoulder height. Only the two HIND FEET touch the ground. Clear empty white space under the projecting chest; do not create front walking legs. Wing membranes do not fuse with or cover the lower legs. Entire wings and horns visible, comfortable margin on all sides.
The long tail extends directly behind the body, natural and uncoiled, not wrapped around a leg; in the exact frontal view much of the tail may be naturally occluded by the torso. Do NOT move the tail off to one side merely to show it.
Head upright and shield face square toward camera. Tall shield rises above the eyes and horns, preserve its approved dimensions relative to the skull, not a smaller replacement. Keep both eyes and lower jaw visible. Calm closed or slightly parted mouth, no roaring. Same creature proportions and surface colors as the references, high-detail realistic production render quality, landscape 3:2.
The wings ARE its front limbs. Exactly TWO hind legs and TWO wing arms, no fifth or sixth limb.
```

## 3. 設定原画 — 06-concept-sheet.png

斜め全身と採用顔を参照。

```text
Use case: identity-preserve. Asset type: finished creature DESIGN CONCEPT SHEET for the approved Valkeratos.
REFERENCE 1 is the current full-body Valkeratos, canonical BODY and COLORS. REFERENCE 2 is the USER-APPROVED FINAL HEAD and is authoritative for facial geometry. Show exactly this same original shield-horn wyvern.
The enormous face shield is a single organically grown matte stone-brown/gray bone-and-keratin shell. Preserve its broad heater-shield shape, large squared shoulders, short pointed bottom and greatly extended upper section ABOVE the tiny side-set amber eyes. Tall central top crest of the broad shield rises above the two short horns behind it. Thick organic edges and one LOW central keel, no separate metallic frame. NO RIVETS, no studs, no dots around the edge, no manufactured armor. Small articulated lower jaw beneath the point. Do not revert to a normal dragon snout or short forehead.
Charcoal scales cover flanks, wing arms and long muscular tail. Healthy rusty red-brown soft skin covers thighs and joints. A BROAD unarmored rust-red leathery strip extends down the CENTER BACK between the wing roots to pelvis. Preserve that exposed soft dorsal strip, do not cover it with plates or spines. Gray-brown leathery wing membranes with russet roots.
CRITICAL: EXACTLY FOUR LIMBS TOTAL = TWO hind legs plus TWO wing forelimbs. There must NEVER be four walking legs plus two wings. Each wing has one connected upper arm/elbow/forearm/wrist claw and coherent long finger rays. Do not add a walking leg beneath a wing.
Create a beautiful clean 2x2 production art sheet, landscape 3:2, four well separated panels on a warm light-gray neutral background, sharp photorealistic AAA creature art, subdued natural material rendering and matching diffuse light.
Panel 01 TOP LEFT: large complete full-body three-quarter front view, preserving the new broad tall face and the complete torso, wings, hind legs, and tail from reference 1. All extremities fit within the panel.
Panel 02 TOP RIGHT: complete LEFT SIDE PROFILE, head pointing left, tail right. Make the tall shield's height above the eye and its substantial organic thickness clear. Only TWO ordinary walking feet, both under the HIPS. Raise both WING WRISTS off the ground and leave clear negative space beneath the chest. There are NO extra walking front legs. Fold the wing membranes enough to reveal the body outline and soft hind leg joints without changing the wing anatomy.
Panel 03 BOTTOM LEFT: elevated REAR THREE-QUARTER full-body view with wings opened to reveal the BROAD exposed rust-red strip down the center back to the hips. Exactly TWO hind feet supporting the body; both wing wrists up, no extra forelegs. Long tail fully visible. Preserve the same shield visible behind the neck, its back surface naturally joined to the skull.
Panel 04 BOTTOM RIGHT: large close frontal head portrait matching reference 2 exactly: tall broad natural shield, no rivets or metal frame, protected eyes, small lower jaw, organic material. Keep the entire shield inside this panel.
Text: ONLY small clean numerals '01', '02', '03', '04' in the upper-left of each panel. NO other lettering, arrows, diagrams, measurements, logos or watermarks. The panel labels identify views, not different monster variants. No props, hunters, weapons or scenery.
```

## 4. 背面・左右側面の共通指示

参照1：02-hi3d-front.png。参照2：01-hi3d-main.png。参照3：採用顔。

```text
Use case: identity-preserve.
Asset type: ONE clean full-body view of Valkeratos for the SAME Hi3D multi-view set.
INPUT IMAGE 1 is the CANONICAL NEUTRAL POSE / FRONT VIEW. Preserve its proportions and its symmetrical wing and hind-leg pose. Rotate the camera around this exact creature, do not invent a new pose.
INPUT IMAGE 2 supplies body length, tail anatomy and colors only. Do not copy its asymmetrical grounding of one wing.
INPUT IMAGE 3 is the authoritative accepted shield FACE design.
Fixed identity: greatly enlarged tall heater-shield natural facial shell with a broad high upper section above the small recessed amber eyes, one low central organic keel, thick smooth irregular edges, short bottom point, small lower jaw, two short horns behind upper shell. NO RIVETS or metal border. Matte warm stone-gray/brown bone-and-keratin. Short thick neck, broad chest, charcoal scaled flanks and long tail, russet leathery soft thighs, gray/russet wing membranes. Preserve the broad exposed RUST-RED SOFT STRIP down the center back between wing roots to pelvis, no plates or spines covering it.
Anatomy: exactly TWO hind legs and TWO WING ARMS. The wings ARE the front limbs. There are NO extra front walking legs. Two ordinary clawed feet on the ground, both attached to the hips at the REAR of the torso. Both wing wrists / wrist claws are raised off the ground as in image 1. The chest projects forward with clear empty air beneath it. A wing has a single anatomically connected upper arm, elbow, forearm, wrist and finger rays; do not split the arm into a walking leg plus a separate wing.
Pose: the SAME symmetrical neutral standing pose as image 1, hind feet naturally separated, both wings evenly half-open outward at about 55 degrees, wrist claws in air at shoulder level, membrane clear of legs. The long tail extends STRAIGHT BACK along the body centerline with a gentle natural downward slope and slightly lifted tip. It does not curl sideways, loop around feet or coil upward. This straight tail is mostly hidden in the front view image 1.
Background pure WHITE, no rocks, no base, no scenery, no labels, no text, no insets, ONE creature and ONE viewpoint only. Uniform soft neutral studio light, faint contact shadow under feet only, detailed realistic creature production render, crisp readable shapes. Landscape 3:2. Entire creature and all extremities in frame with generous margin.
```

### 03-hi3d-back.png

共通指示に追加する視点別指示：

```text
CAMERA: EXACT STRAIGHT REAR VIEW, centered behind the creature along its body axis, near orthographic perspective, slightly elevated just enough to see the exposed central back strip. Show the REVERSE of the shield behind the neck, not its front face: the back of the shell is thick natural bone flowing into the skull and short neck, with no extra face or eyes on the back. Both wings have the same even opening as the front. Two hind feet seen from behind; all wing tips visible. Tail comes toward the camera along the centerline and is naturally foreshortened, centered in the gap between the feet, not randomly pushed sideways. The rust-red central dorsal band and soft rear thighs must be clearly recognizable.
```

### 04-hi3d-left.png

共通指示に追加する視点別指示：

```text
CAMERA: TRUE LEFT SIDE PROFILE of the creature, head pointing to the LEFT edge and tail extending to the RIGHT. Near-orthographic camera, no front three-quarter view. Preserve the SAME pose from input 1 by changing camera only. Show the approved shield in profile as a thick, broad, tall organic facial shell rising far ABOVE eye height; the mouth and lower jaw underneath remain identifiable. Both hind legs attach at the rear hips and their feet support the body. The far hind leg may overlap naturally but must not be moved to the chest. Clear empty white space under the chest and neck. The near wing is raised, not resting on ground; the far wing remains in its corresponding symmetrical position. Tail is fully visible, mostly straight backward with a gentle curve in the vertical plane. Keep the whole animal including muzzle, horns, wing tips, toes and tail tip within frame.
```

### 05-hi3d-right.png（初回生成、下記で修正）

共通指示に追加する視点別指示：

```text
CAMERA: TRUE RIGHT SIDE PROFILE of the SAME creature, head pointing to the RIGHT edge and tail extending to the LEFT. Near-orthographic camera, no front three-quarter view. Preserve the SAME pose from input 1 by changing camera only. Show the approved shield in profile as a thick, broad, tall organic facial shell rising far ABOVE eye height; the mouth and lower jaw underneath remain identifiable. Both hind legs attach at the rear hips and their feet support the body. The far hind leg may overlap naturally but must not be moved to the chest. Clear empty white space under the chest and neck. The near wing is raised, not resting on ground; the far wing remains in its corresponding symmetrical position. Tail is fully visible, mostly straight backward with a gentle curve in the vertical plane. Keep the whole animal including muzzle, horns, wing tips, toes and tail tip within frame. Same color map and bilateral major anatomy as all the other views.
```

## 5. 右側面の盾殻修正 — 05-hi3d-right.png 最終版

初回右側面は盾殻が角より低く見えたため修正。初回右側面、左側面、採用顔を参照し、体や姿勢を保って上部外殻を高くした。

```text
Use case: precise-object-edit / identity-preserve.
INPUT 1 is the RIGHT-SIDE full body portrait to correct. INPUT 2 is the matching LEFT-SIDE view. INPUT 3 is the USER-APPROVED tall shield-face design.
Correct ONLY the upper facial shield geometry in INPUT 1 so it matches the very tall upper shield of INPUT 3 and the head proportions of INPUT 2. The right-side result currently has a shield that ends too low relative to the horns.
Keep the EXACT body, wings, legs, feet, tail, neutral pose, material colors, white background and right-facing camera view of INPUT 1.
Enlarge the upper part of the natural facial shield UPWARD above the eye. From this right side view it must stand visibly HIGHER THAN BOTH HORN TIPS, like the side silhouette of a large tall medieval heater shield organically grown from the head. Preserve its thick natural edge and upper high central crest. The raised upper shield is one broad thick surface, not a new horn, spike, crest, ear or frill behind an ordinary snout.
Use the eye and jaw positions as fixed reference points. Preserve the lower shield, mouth and lower jaw shape. Extend and reshape the broad upper shield toward the top of the image, restoring the approved height above the eyes. Keep the original two horns anchored in their current skull positions BEHIND the taller shield; do not raise the horns. Some of their bases may be naturally occluded. No new horns.
The side of the shield must read as a continuous thick bone/keratin plate forming the face. Matte stone-gray/brown, NO rivets, NO stud patterns, NO metal frame, no decorative engraving.
Keep exactly TWO hind legs and TWO wing arms, all extremities intact. Keep the same entire long tail.
Provide enough white margin above the newly raised shield without cropping any anatomy. The whole body remains visible on pure white, no text, no labels, one creature one view. Match the sharp naturalistic rendering quality.
```
