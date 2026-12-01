// 歩き・走りの動きの足の運びを直す（v0.116.0。D-225。docs/spec.md の 50.2）。
// 利用者の指示（2026-12-01「動物としておかしくない動きに仕上げて」）で、モデルに入っている歩き・走りの動き（ChatGPT の V2 など、
// ここの道具では作り直さない動き）を測ると（tools/gait-measure.py）、地面に着いている足が体に対して前へ動いていた
// （体は前へ進むので、足が地面を前へ滑る = 後ろ向きの歩き）。読み込んだ動きを、描画の前に、ここで直す（GLB と戦闘データは変えない）。
//   reverse: 時間を逆に回す（地面の足が後ろへ下がる。体の上下・首の振りは、ほぼ同じ形）
//   amplify: 脚の骨（legs）の回転の、動きの平均からの外れを、その倍率で大きくする（小股で速く脚を回す歩きを、大きな獣らしい、ゆっくり大きな歩きへ）
// 描画の歩幅（各 rig の STRIDE）は、直した後の動きを測った値（足が地面で止まる値）。
import { type AnimationClip, type Object3D, Quaternion, QuaternionKeyframeTrack, QuaternionLinearInterpolant } from 'three';

export interface LocoFix {
  /** 動きの名前の頭（bg_ など） */
  pre: string;
  /** 逆に回す動き（頭を除いた名前） */
  reverse: readonly string[];
  /** 歩幅を広げる倍率 */
  amplify: Readonly<Record<string, number>>;
  /** 脚の骨の名前 */
  legs: RegExp;
}

const LOCO = ['walk', 'trot', 'sprint', 'run', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r'];

export const LOCO_FIX: Record<'borgam' | 'frostald' | 'venolka' | 'alvoda' | 'delvas', LocoFix> = {
  borgam: { pre: 'bg_', reverse: LOCO, amplify: { walk: 1.3, limp: 1.2, trot: 1.2 }, legs: /^(fore_(clavicle|upper|elbow|wrist)|hind_(hip|knee|hock))_/ },
  frostald: { pre: 'fa_', reverse: LOCO, amplify: { walk: 1.7, limp: 1.6, trot: 1.6, sprint: 1.6 }, legs: /^(fore|hind)_(upper|lower|ankle)_/ },
  venolka: { pre: 'vn_', reverse: LOCO, amplify: { walk: 1.25, limp: 1.25, trot: 1.25 }, legs: /^(hip|knee|hock|ankle)_/ },
  alvoda: { pre: 'av_', reverse: LOCO, amplify: { walk: 1.4, limp: 1.3, run: 1.4 }, legs: /^(fore|hind)_(shoulder|upper|elbow|wrist)_/ },
  delvas: { pre: 'dv_', reverse: LOCO, amplify: { walk: 1.5, limp: 1.4, run: 1.5 }, legs: /^(shoulder|upper|elbow|wrist)_/ },
};

const fixed = new WeakSet<AnimationClip>();
const qa = new Quaternion(), qb = new Quaternion(), qm = new Quaternion(), qi = new Quaternion();

/** 回転 q を、平均 mean からの外れを k 倍にした回転にする（q = mean · d → mean · d^k） */
function amplifyQuat(q: Quaternion, mean: Quaternion, k: number): void {
  qi.copy(mean).invert();
  qb.copy(qi).multiply(q).normalize();
  if (qb.w < 0) qb.set(-qb.x, -qb.y, -qb.z, -qb.w);
  const w = Math.min(1, Math.max(-1, qb.w));
  const angle = 2 * Math.acos(w);
  const s = Math.sqrt(Math.max(0, 1 - w * w));
  if (s < 1e-8) return;
  const half = (angle * k) / 2;
  const sh = Math.sin(half) / s;
  qb.set(qb.x * sh, qb.y * sh, qb.z * sh, Math.cos(half));
  q.copy(mean).multiply(qb).normalize();
}

/** 読み込んだ動きの歩き・走りを直す（同じ動きは 1 回だけ）。直した動きの名前を返す */
export function fixLocomotion(clips: readonly AnimationClip[], fix: LocoFix): string[] {
  const out: string[] = [];
  for (const clip of clips) {
    if (fixed.has(clip) || !clip.name.startsWith(fix.pre)) continue;
    const name = clip.name.slice(fix.pre.length);
    const rev = fix.reverse.includes(name);
    const amp = fix.amplify[name] ?? 1;
    if (!rev && amp === 1) continue;
    fixed.add(clip);
    for (const track of clip.tracks) {
      const n = track.times.length;
      const size = track.getValueSize();
      const bone = track.name.split('.')[0] ?? '';
      if (amp !== 1 && track instanceof QuaternionKeyframeTrack && fix.legs.test(bone) && n > 1) {
        const v = track.values;
        // 平均（向きをそろえてから足す）
        qm.set(0, 0, 0, 0);
        const first = new Quaternion(v[0], v[1], v[2], v[3]);
        for (let i = 0; i < n; i++) {
          qa.fromArray(v, i * 4);
          if (qa.dot(first) < 0) qa.set(-qa.x, -qa.y, -qa.z, -qa.w);
          qm.set(qm.x + qa.x, qm.y + qa.y, qm.z + qa.z, qm.w + qa.w);
        }
        qm.normalize();
        const mean = qm.clone();
        for (let i = 0; i < n; i++) {
          qa.fromArray(v, i * 4);
          amplifyQuat(qa, mean, amp);
          qa.toArray(v, i * 4);
        }
      }
      if (rev) {
        const dur = clip.duration;
        const t = track.times, v = track.values;
        const t2 = new Float32Array(n), v2 = new Float32Array(v.length);
        for (let i = 0; i < n; i++) {
          t2[i] = Math.max(0, dur - t[n - 1 - i]!);
          for (let j = 0; j < size; j++) v2[i * size + j] = v[(n - 1 - i) * size + j]!;
        }
        track.times = t2;
        track.values = v2;
      }
    }
    out.push(name);
  }
  return out;
}

/** 技で体が速く進む間（突進など）、脚だけを走りの動きへ寄せる種の表（v0.116.0。D-225）。clips = 寄せる技の動き、run = 寄せる走りの動き、stride = その歩幅 (m) */
export interface LegLayerDef { run: string; stride: number; clips: readonly string[]; legs: RegExp }
export const LEG_LAYER: Record<string, LegLayerDef> = {
  borgam: { run: 'bg_sprint', stride: 2.86, clips: ['bg_charge', 'bg_tackle'], legs: /^(fore|hind)_/ },
  alvoda: { run: 'av_run', stride: 2.32, clips: ['av_charge', 'av_fin_ram'], legs: /^(fore|hind)_/ },
  frostald: { run: 'fa_sprint', stride: 2.22, clips: ['fa_body_ram'], legs: /^(fore|hind)_/ },
  venolka: { run: 'vn_sprint', stride: 2.77, clips: ['vn_rush'], legs: /^(hip|knee|hock|ankle|foot|toe|dewtoe)/ },
  delvas: { run: 'dv_run', stride: 1.57, clips: ['dv_charge'], legs: /^(shoulder|upper|elbow|wrist|palm|digit|claw)_/ },
  spinegale: { run: 'sg_sprint', stride: 3.24, clips: ['sg_dash', 'sg_triple_dash'], legs: /^(hind_|hock|metatarsus|toe_|fore_|wrist|palm|digit)/ },
};

/**
 * 突進などの技の間、脚の骨だけを、走りの動きの姿勢へ寄せる（技の動きの脚は、その場で足踏みしていて、地面を滑っていた）。
 * 寄せる量は、体の進む速さ（2〜4 m/s で 0 → 1）。走りの動きの時刻は、進んだ距離 ÷ 歩幅。mixer.update の後に呼ぶ（描画だけ）
 */
export class LegLayer {
  private readonly tracks: { bone: Object3D; track: QuaternionKeyframeTrack; interp: QuaternionLinearInterpolant | null }[] = [];
  private readonly duration: number;
  private weight = 0;
  constructor(root: Object3D, clips: readonly AnimationClip[], private readonly def: LegLayerDef) {
    const run = clips.find((c) => c.name === def.run);
    this.duration = run?.duration ?? 1;
    for (const tr of run?.tracks ?? []) {
      if (!(tr instanceof QuaternionKeyframeTrack)) continue;
      const name = tr.name.split('.')[0] ?? '';
      if (!def.legs.test(name)) continue;
      const bone = root.getObjectByName(name);
      // 補間は、初めて使う時に作る（fixLocomotion が走りの動きを書き換えた後の値を使う）
      if (bone) this.tracks.push({ bone, track: tr, interp: null });
    }
  }

  /** clip = いまの技の動き（無ければ null）。moved = この描画で進んだ距離 (m)、cycle = 進んだ距離の合計 */
  apply(clip: string | null, moved: number, dt: number, cycle: number): void {
    const on = !!clip && this.def.clips.includes(clip);
    const speed = moved / Math.max(dt, 1e-3);
    const want = on ? Math.min(1, Math.max(0, (speed - 2) / 2)) : 0;
    this.weight += (want - this.weight) * Math.min(1, dt * 10);
    if (this.weight < 0.01) return;
    const t = (((cycle / this.def.stride) % 1) + 1) % 1 * this.duration;
    for (const e of this.tracks) {
      e.interp ??= new QuaternionLinearInterpolant(e.track.times, e.track.values, 4, new Float32Array(4));
      const v = e.interp.evaluate(t);
      const bone = e.bone;
      qa.set(v[0]!, v[1]!, v[2]!, v[3]!);
      bone.quaternion.slerp(qa, this.weight);
    }
  }
}
