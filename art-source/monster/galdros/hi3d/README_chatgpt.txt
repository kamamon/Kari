岩殻獣ガルドロス — Hi3D支給モデルのKari組み込み候補

対象: kamamon/Kari / monster.galdros / v0.94.0
統合手順・重み転写・ゲーム内プレビュー用コード:
https://github.com/kamamon/Kari/pull/63

同梱:
  galdros_hi3d_review.glb  — 静的な軽量化候補（7,330,740 bytes）
  manifest.json           — SHA-256、頂点数・面数、寸法
  prepare_hi3d.py         — 元のhi3d-galdros_1.glbを再変換するPythonスクリプト
  preview.png             — 4方向の頂点投影確認画像

元のGLBはユーザーの添付ファイル。原本は変更していない。
原本 SHA-256: 8ac81d28a66281b1102975b77c9bde38244c48b5c314017d44069c2a680a1468
候補 SHA-256: fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d

GLB 2.0、180k面弱、2K PBRテクスチャ2枚、全長5.8m、Y上/Z前。
候補GLBはまだスキニングされていない。PR #63の導入手順で既存79骨の
重みを転写し、接地・当たり・部位破壊・iPhone性能を確認すること。
正式ゲームへの反映は未完了。PR内のREADMEに従って実施する。
