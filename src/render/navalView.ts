// 海戦の描画（v0.114.0。D-223。docs/spec.md の 49.5）。simulation（src/game/naval.ts）の状態を読むだけで、値を書き戻さない。
// 海面（波のシェーダー。潜った体の影・船の航跡・渦潮・小島の白波も海面のシェーダーで描く）・空・小島・船（手続きで作る木造の帆船）・
// 渦鰭竜アルドイド（節に沿って毎フレーム張り直す皮・頭・背鰭・胸鰭・尾鰭）・弾と警告・水しぶきと煙の粒。
// 描画器（WebGLRenderer）は里の画面と共用する（作り直さない）。
import {
  AdditiveBlending, BackSide, BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture, Color, ConeGeometry, CylinderGeometry, DirectionalLight, DoubleSide,
  Float32BufferAttribute, Fog, Group, HemisphereLight, IcosahedronGeometry, Line, LineBasicMaterial, Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial,
  NormalBlending, Object3D, PerspectiveCamera, PlaneGeometry, Points, Quaternion, RepeatWrapping, RingGeometry, Scene, Shape, ShapeGeometry, ShaderMaterial,
  SphereGeometry, SRGBColorSpace, Vector3, Vector4, type WebGLRenderer,
} from 'three';
import { loadNavalModels, navalModelsEnabled, type NavalPieces } from './navalModels';
import { EXPOSED_Y, ISLETS, NAVAL_TPS, SEA_RADIUS, SHIP_HALF, starboard, type NavalEvent, type NavalSim, type SeaNode } from '../game/naval';

// ---------------------------------------------------------------- 波
/** 波（向き x・z、波長、高さ）。海面のシェーダーと、船の揺れ・体の浮きの計算で同じ値を使う */
const WAVES: readonly [number, number, number, number][] = [
  [0.82, 0.57, 34, 0.42], [-0.38, 0.92, 21, 0.26], [0.95, -0.31, 13, 0.14], [0.2, 0.98, 8.5, 0.08], [-0.7, -0.71, 5.2, 0.045],
];
export function waveHeight(x: number, z: number, t: number): number {
  let y = 0;
  for (const [dx, dz, L, A] of WAVES) {
    const k = (Math.PI * 2) / L;
    const c = Math.sqrt(9.8 / k);
    y += A * Math.sin(k * (dx * x + dz * z - c * t));
  }
  return y;
}

const OCEAN_VERT = /* glsl */ `
uniform float uTime;
uniform vec4 uW[5];
uniform vec4 uWhirl;
varying vec3 vPos;
varying vec3 vN;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vec3 p = wp.xyz;
  vec3 n = vec3(0.0, 1.0, 0.0);
  float fade = 1.0 - smoothstep(260.0, 520.0, length(p.xz - cameraPosition.xz));
  for (int i = 0; i < 5; i++) {
    vec2 d = uW[i].xy;
    float k = 6.2831853 / uW[i].z;
    float c = sqrt(9.8 / k);
    float a = uW[i].w * fade;
    float f = k * (dot(d, wp.xz) - c * uTime);
    float q = 0.55;
    p.x += q * a * d.x * cos(f);
    p.z += q * a * d.y * cos(f);
    p.y += a * sin(f);
    n.x -= d.x * k * a * cos(f);
    n.z -= d.y * k * a * cos(f);
    n.y -= q * k * a * sin(f);
  }
  // 渦潮: 芯へ向かって沈む
  if (uWhirl.w > 0.0) {
    float wd = length(p.xz - uWhirl.xy);
    p.y -= uWhirl.w * 2.6 * (1.0 - smoothstep(0.0, uWhirl.z, wd));
  }
  vPos = p;
  vN = normalize(n);
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
}`;

const OCEAN_FRAG = /* glsl */ `
uniform float uTime;
uniform vec3 uSun;
uniform vec3 uDeep;
uniform vec3 uShallow;
uniform vec3 uSkyTop;
uniform vec3 uHorizon;
uniform vec4 uBody[16];
uniform int uBodyN;
uniform vec4 uShip;
uniform vec4 uWhirl;
uniform vec4 uIslets[4];
uniform float uEdge;
varying vec3 vPos;
varying vec3 vN;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 4; i++) { s += a * noise(p); p *= 2.03; a *= 0.5; } return s; }
void main() {
  vec3 V = normalize(cameraPosition - vPos);
  // 細かい波の凹凸（法線を揺らす）
  vec2 q = vPos.xz * 0.35 + vec2(uTime * 0.25, uTime * 0.18);
  vec3 N = normalize(vN + vec3(fbm(q) - 0.5, 0.0, fbm(q + 7.3) - 0.5) * 0.16);
  float fres = pow(1.0 - max(dot(N, V), 0.0), 4.0);
  fres = clamp(0.02 + 0.6 * fres, 0.0, 1.0);
  vec3 R = reflect(-V, N);
  vec3 sky = mix(uHorizon * 0.85, uSkyTop, clamp(R.y * 1.6, 0.0, 1.0));
  float crest = clamp((vPos.y + 0.2) * 1.2, 0.0, 1.0);
  vec3 water = mix(uDeep, uShallow, crest * 0.55 + 0.12);
  // 太陽の照り返しと、光の透ける波頭
  float spec = pow(max(dot(R, uSun), 0.0), 380.0) * 4.0 + pow(max(dot(R, uSun), 0.0), 60.0) * 0.12;
  vec3 col = mix(water, sky, fres) + vec3(1.0, 0.92, 0.78) * spec;
  col += uShallow * 0.35 * pow(crest, 3.0) * max(dot(normalize(vec3(uSun.x, 0.0, uSun.z)), -V), 0.0);
  float foam = 0.0;
  // 波頭の白
  foam += smoothstep(0.78, 1.05, vPos.y + fbm(vPos.xz * 0.5 + uTime * 0.1) * 0.45) * 0.35;
  // 体: 潜っている節は影を落とし、水面に近い節のまわりは泡立つ
  float shade = 0.0;
  for (int i = 0; i < 16; i++) {
    if (i >= uBodyN) break;
    vec4 b = uBody[i];
    float d = length(vPos.xz - b.xy);
    float depth = -b.z;
    if (depth > 0.8) {
      float k = smoothstep(b.w * 1.4 + 1.2, b.w * 0.4, d) * clamp(1.15 - depth / 9.0, 0.2, 1.0);
      shade = max(shade, k);
      float ring = smoothstep(b.w + 2.6, b.w + 0.6, d) * smoothstep(3.6, 1.0, depth);
      foam += ring * (0.4 + 0.6 * noise(vPos.xz * 1.8 + uTime * 3.0)) * 0.7;
    } else {
      float ring = smoothstep(b.w + 1.6, b.w - 0.2, d) * (1.0 - smoothstep(0.0, b.w + 0.3, d - b.w + 0.8));
      foam += ring * noise(vPos.xz * 2.2 + uTime * 2.0) * 0.9;
    }
  }
  col = mix(col, uDeep * 0.28, shade * 0.62);
  // 船の航跡（八の字の白い筋と、後ろの泡）・舳先の白波
  {
    vec2 rel = vPos.xz - uShip.xy;
    vec2 f = vec2(sin(uShip.z), cos(uShip.z));
    float along = dot(rel, f);
    float side = abs(rel.x * f.y - rel.y * f.x);
    float spd = clamp(uShip.w / 11.0, 0.0, 1.0);
    float back = -along - 7.5;
    if (back > 0.0 && back < 90.0) {
      float v = abs(side - (1.8 + back * 0.36));
      float arms = smoothstep(1.6 + back * 0.04, 0.0, v) * (1.0 - back / 90.0);
      float trail = smoothstep(2.6 + back * 0.05, 0.0, side) * (1.0 - back / 55.0);
      float n = noise(vec2(along * 0.7, side * 0.9) + uTime * 0.6);
      foam += (arms * 0.55 + max(trail, 0.0) * 0.6) * spd * (0.3 + 0.7 * n * n);
    }
    float hull = smoothstep(4.6, 2.9, side) * smoothstep(9.5, 7.5, abs(along));
    foam += hull * (0.25 + 0.75 * spd) * noise(vPos.xz * 2.5 + uTime * 4.0);
  }
  // 渦潮: 渦巻く白い筋と、暗い芯
  if (uWhirl.w > 0.0) {
    vec2 r = vPos.xz - uWhirl.xy;
    float d = length(r);
    float a = atan(r.y, r.x);
    float sp = sin(a * 3.0 + d * 0.45 - uTime * 4.0);
    float inR = 1.0 - smoothstep(uWhirl.z * 0.6, uWhirl.z, d);
    foam += smoothstep(0.55, 1.0, sp) * inR * uWhirl.w * 0.9;
    col = mix(col, uDeep * 0.2, (1.0 - smoothstep(0.0, uWhirl.z * 0.35, d)) * uWhirl.w * 0.8);
  }
  // 小島の根元の白波
  for (int i = 0; i < 4; i++) {
    float d = length(vPos.xz - uIslets[i].xy) - uIslets[i].z;
    foam += smoothstep(3.5, 0.0, d) * (0.5 + 0.5 * noise(vPos.xz * 1.5 + uTime)) * 0.9;
  }
  // 海の外周（これより外へは出られない）: 浅瀬の明るい帯
  float edge = length(vPos.xz) - uEdge;
  col = mix(col, uShallow * 1.6, smoothstep(-14.0, 0.0, edge) * 0.55);
  foam += smoothstep(-3.0, 0.0, edge) * smoothstep(2.0, 0.0, edge) * noise(vPos.xz * 1.3 + uTime) ;
  foam = clamp(foam, 0.0, 1.0);
  col = mix(col, vec3(0.93, 0.96, 0.97), foam * 0.85);
  // 遠くは空の色へ
  float dist = length(vPos.xz - cameraPosition.xz);
  col = mix(col, uHorizon, smoothstep(140.0, 520.0, dist));
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const SKY_FRAG = /* glsl */ `
uniform vec3 uTop;
uniform vec3 uHorizon;
uniform vec3 uSun;
varying vec3 vDir;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
void main() {
  vec3 d = normalize(vDir);
  float h = clamp(d.y, -0.1, 1.0);
  vec3 col = mix(uHorizon, uTop, pow(max(h, 0.0), 0.55));
  float s = max(dot(d, uSun), 0.0);
  col += vec3(1.0, 0.85, 0.6) * (pow(s, 900.0) * 8.0 + pow(s, 14.0) * 0.35);
  // 雲（水平線に近いほど薄く伸びる）
  vec2 uv = d.xz / max(d.y + 0.08, 0.04) * 1.4;
  float c = noise(uv) * 0.55 + noise(uv * 2.3) * 0.3 + noise(uv * 5.1) * 0.15;
  float cloud = smoothstep(0.52, 0.85, c) * smoothstep(0.0, 0.25, d.y);
  col = mix(col, vec3(0.97, 0.97, 0.95) + vec3(0.06, 0.04, 0.0) * s, cloud * 0.8);
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// ---------------------------------------------------------------- 粒
interface Particle { x: number; y: number; z: number; vx: number; vy: number; vz: number; life: number; max: number; size: number; grow: number; r: number; g: number; b: number; a: number; grav: number; drag: number; float: boolean }

class ParticlePool {
  readonly points: Points;
  private list: Particle[] = [];
  private pos: Float32Array;
  private col: Float32Array;
  private size: Float32Array;
  constructor(private cap: number, additive: boolean) {
    const g = new BufferGeometry();
    this.pos = new Float32Array(cap * 3);
    this.col = new Float32Array(cap * 4);
    this.size = new Float32Array(cap);
    g.setAttribute('position', new BufferAttribute(this.pos, 3));
    g.setAttribute('pcolor', new BufferAttribute(this.col, 4));
    g.setAttribute('size', new BufferAttribute(this.size, 1));
    const m = new ShaderMaterial({
      uniforms: { uScale: { value: 600 } },
      vertexShader: `attribute float size; attribute vec4 pcolor; uniform float uScale; varying vec4 vC;
        void main(){ vC = pcolor; vec4 mv = modelViewMatrix * vec4(position,1.0); gl_PointSize = size * uScale / max(-mv.z, 0.5); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: `varying vec4 vC; void main(){ vec2 d = gl_PointCoord - 0.5; float r = length(d); if (r > 0.5) discard; float a = vC.a * smoothstep(0.5, 0.15, r); gl_FragColor = vec4(vC.rgb, a);
        #include <colorspace_fragment>
      }`,
      transparent: true, depthWrite: false, blending: additive ? AdditiveBlending : NormalBlending,
    });
    this.points = new Points(g, m);
    this.points.frustumCulled = false;
    this.points.renderOrder = 5;
  }
  setScale(h: number): void {
    (this.points.material as ShaderMaterial).uniforms.uScale!.value = h * 0.9;
  }
  add(p: Partial<Particle> & { x: number; y: number; z: number }): void {
    if (this.list.length >= this.cap) this.list.shift();
    this.list.push({ vx: 0, vy: 0, vz: 0, life: 0, max: 1, size: 1, grow: 0, r: 1, g: 1, b: 1, a: 1, grav: 0, drag: 0, float: false, ...p });
  }
  update(dt: number, t: number): void {
    const out: Particle[] = [];
    for (const p of this.list) {
      p.life += dt;
      if (p.life >= p.max) continue;
      p.vy -= p.grav * dt;
      const k = Math.max(0, 1 - p.drag * dt);
      p.vx *= k; p.vy *= k; p.vz *= k;
      p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
      if (p.float) p.y = waveHeight(p.x, p.z, t) + 0.15;
      else if (p.grav > 0 && p.y < waveHeight(p.x, p.z, t) - 0.3) continue;
      out.push(p);
    }
    this.list = out;
    const n = out.length;
    for (let i = 0; i < this.cap; i++) {
      const p = out[i];
      if (!p) { this.size[i] = 0; this.col[i * 4 + 3] = 0; continue; }
      const u = p.life / p.max;
      this.pos[i * 3] = p.x; this.pos[i * 3 + 1] = p.y; this.pos[i * 3 + 2] = p.z;
      this.col[i * 4] = p.r; this.col[i * 4 + 1] = p.g; this.col[i * 4 + 2] = p.b;
      this.col[i * 4 + 3] = p.a * (u < 0.1 ? u / 0.1 : 1 - (u - 0.1) / 0.9);
      this.size[i] = p.size + p.grow * p.life;
    }
    const g = this.points.geometry;
    g.attributes.position!.needsUpdate = true;
    g.attributes.pcolor!.needsUpdate = true;
    g.attributes.size!.needsUpdate = true;
    g.setDrawRange(0, n);
  }
}

// ---------------------------------------------------------------- 絵（手続き）
function canvasTex(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, repeat = true): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d')!);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  if (repeat) { t.wrapS = RepeatWrapping; t.wrapT = RepeatWrapping; }
  t.anisotropy = 4;
  return t;
}
const rnd = (seed: number): (() => number) => {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
};
function woodTexture(base: string, dark: string, planks: number, seed: number): CanvasTexture {
  return canvasTex(256, 256, (g) => {
    const r = rnd(seed);
    g.fillStyle = base; g.fillRect(0, 0, 256, 256);
    const h = 256 / planks;
    for (let i = 0; i < planks; i++) {
      const l = 0.85 + r() * 0.3;
      g.fillStyle = `rgba(${Math.round(40 * l)},${Math.round(25 * l)},${Math.round(10 * l)},${0.12 + r() * 0.18})`;
      g.fillRect(0, i * h, 256, h);
      for (let k = 0; k < 14; k++) {
        g.strokeStyle = `rgba(30,18,8,${0.08 + r() * 0.12})`;
        g.lineWidth = 0.6 + r();
        g.beginPath();
        const y = i * h + r() * h;
        g.moveTo(0, y);
        for (let x = 0; x <= 256; x += 32) g.lineTo(x, y + (r() - 0.5) * 2.5);
        g.stroke();
      }
      g.fillStyle = dark; g.fillRect(0, i * h, 256, 1.6);
      const cut = r() * 256;
      g.fillRect(cut, i * h, 1.5, h);
      g.fillStyle = 'rgba(20,14,8,0.6)';
      g.beginPath(); g.arc(cut + 6, i * h + h * 0.5, 1.2, 0, 7); g.arc(cut - 6, i * h + h * 0.5, 1.2, 0, 7); g.fill();
    }
  });
}
function clothTexture(): CanvasTexture {
  return canvasTex(256, 256, (g) => {
    const r = rnd(9);
    g.fillStyle = '#e8dcc0'; g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 2600; i++) { g.fillStyle = `rgba(120,95,60,${r() * 0.06})`; g.fillRect(r() * 256, r() * 256, 2, 2); }
    g.strokeStyle = 'rgba(110,85,50,0.35)'; g.lineWidth = 1.2;
    for (let x = 0; x <= 256; x += 42) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 256); g.stroke(); }
    g.fillStyle = 'rgba(150,120,80,0.18)'; g.fillRect(170, 60, 50, 40); g.fillRect(40, 170, 36, 44);
    g.fillStyle = 'rgba(155,50,40,0.85)'; g.fillRect(0, 212, 256, 18);
    // 里の印（円と三本の波）
    g.strokeStyle = 'rgba(150,48,38,0.8)'; g.lineWidth = 6;
    g.beginPath(); g.arc(128, 110, 46, 0, Math.PI * 2); g.stroke();
    g.lineWidth = 4;
    for (let k = -1; k <= 1; k++) { g.beginPath(); for (let x = 92; x <= 164; x += 4) { const y = 110 + k * 16 + Math.sin(x * 0.18) * 4; if (x === 92) g.moveTo(x, y); else g.lineTo(x, y); } g.stroke(); }
  }, false);
}
function scaleTexture(): CanvasTexture {
  return canvasTex(512, 256, (g) => {
    const r = rnd(31);
    // u = 胴まわり（0 = 背 → 0.5 = 腹 → 1 = 背）、v = 長さ
    const grad = g.createLinearGradient(0, 0, 512, 0);
    grad.addColorStop(0, '#173c49'); grad.addColorStop(0.18, '#24596a'); grad.addColorStop(0.33, '#5d8c90'); grad.addColorStop(0.42, '#c5cdb8');
    grad.addColorStop(0.5, '#d9dccb'); grad.addColorStop(0.58, '#c5cdb8'); grad.addColorStop(0.67, '#5d8c90'); grad.addColorStop(0.82, '#24596a'); grad.addColorStop(1, '#173c49');
    g.fillStyle = grad; g.fillRect(0, 0, 512, 256);
    // 鱗（重なる半円）
    for (let y = 0; y < 256 + 12; y += 9) {
      for (let x = (y / 9) % 2 ? 0 : 7; x < 512 + 14; x += 14) {
        const belly = Math.abs(x / 512 - 0.5) < 0.12;
        g.strokeStyle = belly ? 'rgba(90,100,80,0.25)' : `rgba(6,20,26,${0.35 + r() * 0.2})`;
        g.lineWidth = 1.1;
        g.beginPath(); g.arc(x, y, 7, 0.1 * Math.PI, 0.9 * Math.PI); g.stroke();
        if (!belly && r() < 0.5) { g.fillStyle = `rgba(150,200,200,${r() * 0.08})`; g.beginPath(); g.arc(x, y + 2, 4.5, 0, Math.PI); g.fill(); }
      }
    }
    // 腹の横筋
    for (let y = 0; y < 256; y += 11) { g.fillStyle = 'rgba(120,120,100,0.25)'; g.fillRect(256 - 58, y, 116, 2); }
    // 脇の縞と、光る斑点の列
    for (let y = 8; y < 256; y += 22) {
      for (const cx of [120, 392]) {
        g.fillStyle = 'rgba(10,28,36,0.4)';
        g.beginPath(); g.ellipse(cx, y, 22, 5, 0.3, 0, 7); g.fill();
        g.fillStyle = 'rgba(140,240,230,0.85)';
        g.beginPath(); g.arc(cx + 30 * Math.sign(cx - 256) * -1, y + 6, 2.6, 0, 7); g.fill();
      }
    }
  });
}
function glowTexture(): CanvasTexture {
  // 光る斑点だけ（emissiveMap）
  return canvasTex(512, 256, (g) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, 512, 256);
    for (let y = 8; y < 256; y += 22) for (const cx of [120, 392]) {
      const gr = g.createRadialGradient(cx + 30 * Math.sign(cx - 256) * -1, y + 6, 0, cx + 30 * Math.sign(cx - 256) * -1, y + 6, 6);
      gr.addColorStop(0, 'rgba(120,255,235,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(cx - 40, y - 10, 80, 30);
    }
  });
}
function finTexture(): CanvasTexture {
  return canvasTex(256, 256, (g) => {
    const gr = g.createLinearGradient(0, 256, 0, 0);
    gr.addColorStop(0, '#1d4c58'); gr.addColorStop(0.6, '#3f8794'); gr.addColorStop(1, '#a9e4dc');
    g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
    g.strokeStyle = 'rgba(8,30,36,0.75)'; g.lineWidth = 4;
    for (let i = 0; i < 9; i++) { g.beginPath(); g.moveTo(10 + i * 28, 256); g.quadraticCurveTo(40 + i * 26, 120, 90 + i * 20, 0); g.stroke(); }
    g.fillStyle = 'rgba(200,255,250,0.25)';
    for (let i = 0; i < 60; i++) g.fillRect(Math.random() * 256, Math.random() * 256, 2, 2);
  }, false);
}

// ---------------------------------------------------------------- 船
interface ShipModel {
  group: Group;
  cannons: { mesh: Object3D; side: -1 | 1; rest: number }[];
  spear: Mesh;
  sail: Mesh;
  sailBase: Float32Array;
  flag: Mesh;
  flagBase: Float32Array;
  barrels: Mesh[];
}

/** 船の幅（中心から舷までの半分）と、舷の高さ（u: 0 = 艫 → 1 = 舳先） */
const beamAt = (u: number): number => 3.0 * (u < 0.45 ? 0.78 + 0.22 * Math.sin((u / 0.45) * Math.PI / 2) : Math.pow(Math.max(0, Math.cos(((u - 0.45) / 0.55) * Math.PI / 2)), 0.75));
const sheerAt = (u: number): number => 1.5 + 1.1 * Math.pow(u, 3) + 0.7 * Math.pow(1 - u, 3);
const keelAt = (u: number): number => -1.5 + 0.9 * Math.pow(u, 4) + 0.4 * Math.pow(1 - u, 6);
const SHIP_LEN = SHIP_HALF * 2 + 1;

function buildHull(): { hull: BufferGeometry; deck: BufferGeometry; rail: BufferGeometry } {
  const ST = 40, RS = 18;
  const pos: number[] = [], uv: number[] = [], idx: number[] = [];
  for (let i = 0; i <= ST; i++) {
    const u = i / ST;
    const z = -SHIP_LEN / 2 + u * SHIP_LEN;
    const b = beamAt(u), top = sheerAt(u), keel = keelAt(u);
    for (let j = 0; j <= RS; j++) {
      const phi = (j / RS) * Math.PI;
      const x = b * Math.cos(phi);
      const y = top + (keel - top) * Math.pow(Math.sin(phi), 0.55);
      pos.push(x, y, z);
      uv.push(u * 4, j / RS * 2);
    }
  }
  for (let i = 0; i < ST; i++) for (let j = 0; j < RS; j++) {
    const a = i * (RS + 1) + j, b2 = a + RS + 1;
    idx.push(a, b2, a + 1, a + 1, b2, b2 + 1);
  }
  // 艫の板（平らな面）
  const base = pos.length / 3;
  const u0 = 0, b0 = beamAt(u0), t0 = sheerAt(u0), k0 = keelAt(u0);
  pos.push(0, (t0 + k0) / 2, -SHIP_LEN / 2); uv.push(0.5, 0.5);
  for (let j = 0; j <= RS; j++) {
    const phi = (j / RS) * Math.PI;
    pos.push(b0 * Math.cos(phi), t0 + (k0 - t0) * Math.pow(Math.sin(phi), 0.55), -SHIP_LEN / 2);
    uv.push(j / RS, 0);
  }
  for (let j = 0; j < RS; j++) idx.push(base, base + 1 + j + 1, base + 1 + j);
  const hull = new BufferGeometry();
  hull.setAttribute('position', new Float32BufferAttribute(pos, 3));
  hull.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  hull.setIndex(idx);
  hull.computeVertexNormals();
  // 甲板（舷の少し下）
  const dp: number[] = [], du: number[] = [], di: number[] = [];
  for (let i = 0; i <= ST; i++) {
    const u = i / ST;
    const z = -SHIP_LEN / 2 + u * SHIP_LEN;
    const b = beamAt(u) * 0.95, y = sheerAt(u) - 0.35;
    dp.push(-b, y, z, b, y, z);
    du.push(0, u * 6, 1, u * 6);
  }
  for (let i = 0; i < ST; i++) { const a = i * 2; di.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  const deck = new BufferGeometry();
  deck.setAttribute('position', new Float32BufferAttribute(dp, 3));
  deck.setAttribute('uv', new Float32BufferAttribute(du, 2));
  deck.setIndex(di);
  deck.computeVertexNormals();
  // 舷墻（甲板のふちの低い壁と手すり）
  const rp: number[] = [], ru: number[] = [], ri: number[] = [];
  for (const side of [-1, 1]) {
    const start = rp.length / 3;
    for (let i = 0; i <= ST; i++) {
      const u = i / ST;
      const z = -SHIP_LEN / 2 + u * SHIP_LEN;
      const b = beamAt(u) * side, y = sheerAt(u);
      rp.push(b, y - 0.05, z, b * 0.98, y + 0.75, z);
      ru.push(u * 8, 0, u * 8, 1);
    }
    for (let i = 0; i < ST; i++) { const a = start + i * 2; if (side > 0) ri.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); else ri.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  }
  const rail = new BufferGeometry();
  rail.setAttribute('position', new Float32BufferAttribute(rp, 3));
  rail.setAttribute('uv', new Float32BufferAttribute(ru, 2));
  rail.setIndex(ri);
  rail.computeVertexNormals();
  return { hull, deck, rail };
}

function buildShip(): ShipModel {
  const group = new Group();
  const hullTex = woodTexture('#5b3a22', 'rgba(15,8,4,0.9)', 10, 3);
  const deckTex = woodTexture('#a27b52', 'rgba(40,26,14,0.8)', 8, 5);
  const trimTex = woodTexture('#7a4d2a', 'rgba(20,10,5,0.8)', 4, 7);
  const hullMat = new MeshStandardMaterial({ map: hullTex, roughness: 0.82, metalness: 0.02 });
  const deckMat = new MeshStandardMaterial({ map: deckTex, roughness: 0.9 });
  const trimMat = new MeshStandardMaterial({ map: trimTex, roughness: 0.85, side: DoubleSide });
  const ironMat = new MeshStandardMaterial({ color: 0x2b2d30, roughness: 0.45, metalness: 0.7 });
  const brassMat = new MeshStandardMaterial({ color: 0xb08a3e, roughness: 0.35, metalness: 0.8 });
  const redMat = new MeshStandardMaterial({ color: 0x8d2a22, roughness: 0.7 });
  const ropeMat = new LineBasicMaterial({ color: 0x3d3122 });
  const { hull, deck, rail } = buildHull();
  const hullMesh = new Mesh(hull, hullMat);
  hullMesh.castShadow = true;
  group.add(hullMesh, new Mesh(deck, deckMat), new Mesh(rail, trimMat));
  // 喫水の線（赤い帯）と、舷の黒い帯
  for (const [y, h, mat] of [[0.15, 0.32, redMat], [1.15, 0.16, new MeshStandardMaterial({ color: 0x1b1410, roughness: 0.7 })]] as const) {
    const g = new BufferGeometry();
    const p: number[] = [], ix: number[] = [];
    for (const side of [-1, 1]) {
      const s0 = p.length / 3;
      for (let i = 0; i <= 40; i++) {
        const u = i / 40, z = -SHIP_LEN / 2 + u * SHIP_LEN;
        const top = sheerAt(u), keel = keelAt(u);
        // y の高さでの舷の幅（断面の式を逆に解く）
        const s = Math.min(1, Math.max(0, (top - y) / (top - keel)));
        const phi = Math.asin(Math.pow(s, 1 / 0.55));
        const x = beamAt(u) * Math.cos(phi) * 1.01;
        p.push(x * side, y - h / 2, z, x * side, y + h / 2, z);
      }
      for (let i = 0; i < 40; i++) { const a = s0 + i * 2; if (side > 0) ix.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); else ix.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    }
    g.setAttribute('position', new Float32BufferAttribute(p, 3));
    g.setIndex(ix);
    g.computeVertexNormals();
    group.add(new Mesh(g, mat));
  }
  // 艫の小屋
  const cabin = new Mesh(new BoxGeometry(4.2, 1.9, 3.4), trimMat);
  cabin.position.set(0, sheerAt(0.12) - 0.35 + 0.95, -5.6);
  cabin.castShadow = true;
  const roof = new Mesh(new BoxGeometry(4.8, 0.22, 4.0), deckMat);
  roof.position.set(0, cabin.position.y + 1.05, -5.6);
  group.add(cabin, roof);
  for (const side of [-1, 1]) {
    const win = new Mesh(new PlaneGeometry(0.7, 0.5), new MeshBasicMaterial({ color: 0xffd38a }));
    win.position.set(2.11 * side, cabin.position.y + 0.25, -5.6);
    win.rotation.y = (Math.PI / 2) * side;
    group.add(win);
  }
  // 舵輪
  const wheel = new Mesh(new CylinderGeometry(0.6, 0.6, 0.08, 12, 1, true), brassMat);
  wheel.rotation.x = Math.PI / 2;
  wheel.position.set(0, roof.position.y + 0.9, -4.1);
  group.add(wheel);
  // 帆柱・帆桁・見張り台
  const mastY = sheerAt(0.55) - 0.35;
  const mast = new Mesh(new CylinderGeometry(0.2, 0.3, 15, 10), trimMat);
  mast.position.set(0, mastY + 7.5, 0.9);
  mast.castShadow = true;
  const yard = new Mesh(new CylinderGeometry(0.12, 0.12, 10, 8), trimMat);
  yard.rotation.z = Math.PI / 2;
  yard.position.set(0, mastY + 12, 1.2);
  const boom = new Mesh(new CylinderGeometry(0.1, 0.1, 9, 8), trimMat);
  boom.rotation.z = Math.PI / 2;
  boom.position.set(0, mastY + 4.6, 1.2);
  const nest = new Mesh(new CylinderGeometry(0.9, 0.7, 0.8, 10, 1, true), trimMat);
  nest.position.set(0, mastY + 13.6, 0.9);
  group.add(mast, yard, boom, nest);
  // 帆（風をはらんだ面。毎フレーム、少し揺らす）
  const sailGeo = new PlaneGeometry(9, 7.2, 14, 12);
  const sailBase = new Float32Array(sailGeo.attributes.position!.array as Float32Array);
  const sail = new Mesh(sailGeo, new MeshStandardMaterial({ map: clothTexture(), roughness: 0.95, side: DoubleSide }));
  sail.position.set(0, mastY + 8.3, 1.35);
  sail.castShadow = true;
  group.add(sail);
  // 旗
  const flagGeo = new PlaneGeometry(2.2, 1.1, 10, 4);
  flagGeo.translate(1.1, 0, 0);
  const flagBase = new Float32Array(flagGeo.attributes.position!.array as Float32Array);
  const flag = new Mesh(flagGeo, new MeshStandardMaterial({ color: 0x9d2c22, roughness: 0.8, side: DoubleSide }));
  flag.position.set(0, mastY + 15.2, 0.9);
  group.add(flag);
  // 舳先の突き棒（帆柱の綱を受ける）
  const sprit = new Mesh(new CylinderGeometry(0.12, 0.18, 6, 8), trimMat);
  sprit.rotation.x = Math.PI / 2 - 0.35;
  sprit.position.set(0, sheerAt(1) + 0.4, SHIP_LEN / 2 + 1.8);
  group.add(sprit);
  // 綱（帆柱の上から、舳先と艫と両舷へ）
  const top = new Vector3(0, mastY + 14.5, 0.9);
  const ropes = [new Vector3(0, sheerAt(1) + 1.3, SHIP_LEN / 2 + 4.3), new Vector3(0, roof.position.y, -7.3), new Vector3(2.9, sheerAt(0.5), 0.2), new Vector3(-2.9, sheerAt(0.5), 0.2), new Vector3(2.8, sheerAt(0.6), 3), new Vector3(-2.8, sheerAt(0.6), 3)];
  for (const end of ropes) group.add(new Line(new BufferGeometry().setFromPoints([top, end]), ropeMat));
  // 舷側の大砲（片舷 3 門）
  const cannons: ShipModel['cannons'] = [];
  for (const side of [-1, 1] as const) {
    for (const z of [-2.2, 0.4, 3.0]) {
      const u = (z + SHIP_LEN / 2) / SHIP_LEN;
      const holder = new Group();
      const carriage = new Mesh(new BoxGeometry(0.9, 0.45, 1.1), trimMat);
      const barrel = new Mesh(new CylinderGeometry(0.2, 0.27, 2.1, 12), ironMat);
      barrel.rotation.z = Math.PI / 2;
      barrel.position.set(0.7, 0.4, 0);
      const muzzle = new Mesh(new CylinderGeometry(0.28, 0.28, 0.18, 12), ironMat);
      muzzle.rotation.z = Math.PI / 2;
      muzzle.position.set(1.72, 0.4, 0);
      holder.add(carriage, barrel, muzzle);
      // starboard（右舷）は -X（+Z が前の右手系）
      const x = -side * (beamAt(u) * 0.9 - 0.9);
      holder.position.set(x, sheerAt(u) - 0.35 + 0.22, z);
      holder.rotation.y = side > 0 ? Math.PI : 0;
      group.add(holder);
      cannons.push({ mesh: holder, side, rest: x });
    }
  }
  // 舳先の槍（据え付けの弩）
  const bowY = sheerAt(0.9) - 0.35;
  const stand = new Mesh(new CylinderGeometry(0.35, 0.5, 0.9, 10), trimMat);
  stand.position.set(0, bowY + 0.45, 5.9);
  const frame = new Mesh(new BoxGeometry(3.4, 0.22, 0.3), trimMat);
  frame.position.set(0, bowY + 1.15, 6.4);
  const rail2 = new Mesh(new BoxGeometry(0.3, 0.25, 3.0), trimMat);
  rail2.position.set(0, bowY + 1.05, 6.2);
  group.add(stand, frame, rail2);
  for (const sx of [-1, 1]) {
    const arm = new Mesh(new CylinderGeometry(0.07, 0.11, 1.9, 8), ironMat);
    arm.rotation.z = Math.PI / 2;
    arm.rotation.y = 0.35 * sx;
    arm.position.set(0.9 * sx, bowY + 1.2, 6.2);
    group.add(arm);
  }
  const spearGeo = new CylinderGeometry(0.07, 0.07, 3.6, 8);
  spearGeo.rotateX(Math.PI / 2);
  const spear = new Mesh(spearGeo, ironMat);
  const tip = new Mesh(new ConeGeometry(0.2, 0.7, 8), brassMat);
  tip.rotation.x = Math.PI / 2;
  tip.position.z = 2.1;
  spear.add(tip);
  spear.position.set(0, bowY + 1.32, 6.6);
  group.add(spear);
  // 艫の爆雷（樽）
  const barrels: Mesh[] = [];
  const barrelGeo = new CylinderGeometry(0.38, 0.38, 0.85, 12);
  const barrelMat = new MeshStandardMaterial({ map: trimTex, roughness: 0.8 });
  const sternY = sheerAt(0.04) - 0.35;
  for (let i = 0; i < 10; i++) {
    const b = new Mesh(barrelGeo, barrelMat);
    const row = Math.floor(i / 5), col = i % 5;
    b.position.set(-1.6 + col * 0.8, sternY + 0.45 + row * 0.86, -7.95);
    const band = new Mesh(new CylinderGeometry(0.4, 0.4, 0.08, 12), ironMat);
    b.add(band);
    group.add(b);
    barrels.push(b);
  }
  // 灯り
  const lamp = new Mesh(new SphereGeometry(0.16, 8, 6), new MeshBasicMaterial({ color: 0xffcf7a }));
  lamp.position.set(0, roof.position.y + 0.5, -7.2);
  group.add(lamp);
  group.traverse((o) => { if (o instanceof Mesh) o.castShadow = true; });
  return { group, cannons, spear, sail, sailBase, flag, flagBase, barrels };
}

// ---------------------------------------------------------------- アルドイド
interface SeaBeast {
  group: Group;
  body: Mesh;
  bodyMat: MeshStandardMaterial;
  head: Group;
  jaw: Group;
  eyes: MeshStandardMaterial;
  hornR: Mesh;
  hornStumpR: Mesh;
  fins: Mesh[];
  flippers: Mesh[];
  flukeL: Mesh;
  flukeR: Mesh;
  frills: Mesh[];
}
const RINGS = 84, RADIAL = 20;

function finShape(w: number, h: number): Shape {
  const s = new Shape();
  s.moveTo(-w / 2, 0);
  s.quadraticCurveTo(-w * 0.1, h * 0.55, w * 0.35, h);
  s.quadraticCurveTo(w * 0.28, h * 0.5, w / 2, 0);
  s.lineTo(-w / 2, 0);
  return s;
}

function buildBeast(): SeaBeast {
  const group = new Group();
  const geo = new BufferGeometry();
  const n = (RINGS + 1) * (RADIAL + 1);
  geo.setAttribute('position', new BufferAttribute(new Float32Array(n * 3), 3));
  geo.setAttribute('normal', new BufferAttribute(new Float32Array(n * 3), 3));
  const uvs = new Float32Array(n * 2);
  for (let i = 0; i <= RINGS; i++) for (let j = 0; j <= RADIAL; j++) { const k = i * (RADIAL + 1) + j; uvs[k * 2] = j / RADIAL; uvs[k * 2 + 1] = (i / RINGS) * 6; }
  geo.setAttribute('uv', new BufferAttribute(uvs, 2));
  const idx: number[] = [];
  for (let i = 0; i < RINGS; i++) for (let j = 0; j < RADIAL; j++) {
    const a = i * (RADIAL + 1) + j, b = a + RADIAL + 1;
    idx.push(a, a + 1, b, a + 1, b + 1, b);
  }
  geo.setIndex(idx);
  const map = scaleTexture();
  const glow = glowTexture();
  const bodyMat = new MeshStandardMaterial({ map, emissiveMap: glow, emissive: new Color(0x2fd8c4), emissiveIntensity: 0.5, roughness: 0.45, metalness: 0.15 });
  const body = new Mesh(geo, bodyMat);
  body.frustumCulled = false;
  body.castShadow = true;
  group.add(body);

  // 頭（上あご・下あご・角・目・えらの襞）
  const head = new Group();
  const skullMat = new MeshStandardMaterial({ color: 0x1f4e5b, roughness: 0.5, metalness: 0.1 });
  const boneMat = new MeshStandardMaterial({ color: 0xcfc6a8, roughness: 0.55 });
  const skull = new Mesh(new SphereGeometry(1, 24, 16), skullMat);
  skull.scale.set(1.75, 1.15, 3.3);
  skull.position.set(0, 0.25, 0.9);
  const snout = new Mesh(new ConeGeometry(1.15, 2.8, 16), skullMat);
  snout.rotation.x = Math.PI / 2;
  snout.scale.set(1.25, 0.75, 1);
  snout.position.set(0, 0.15, 4.4);
  const crest = new Mesh(new ConeGeometry(0.5, 2.6, 6), boneMat);
  crest.rotation.x = -Math.PI / 2 - 0.5;
  crest.position.set(0, 1.4, 1.6);
  head.add(skull, snout, crest);
  const jaw = new Group();
  const jawMesh = new Mesh(new SphereGeometry(1, 20, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), new MeshStandardMaterial({ color: 0xa9b3a0, roughness: 0.6 }));
  jawMesh.scale.set(1.45, 0.75, 3.6);
  jawMesh.position.set(0, 0, 1.8);
  const mouth = new Mesh(new PlaneGeometry(2.4, 5.6), new MeshStandardMaterial({ color: 0x5a1820, roughness: 0.7, side: DoubleSide }));
  mouth.rotation.x = -Math.PI / 2;
  mouth.position.set(0, 0.02, 2.2);
  jaw.add(jawMesh, mouth);
  const toothGeo = new ConeGeometry(0.1, 0.42, 6);
  for (let i = 0; i < 11; i++) {
    for (const sx of [-1, 1]) {
      const t = new Mesh(toothGeo, boneMat);
      const z = 0.4 + i * 0.42;
      const w = 1.25 * Math.sqrt(Math.max(0, 1 - Math.pow((z - 1.8) / 3.7, 2)));
      t.position.set(w * sx, 0.2, z);
      jaw.add(t);
      const u = new Mesh(toothGeo, boneMat);
      u.rotation.x = Math.PI;
      u.position.set(w * sx * 0.95, -0.12, z + 0.2);
      head.add(u);
    }
  }
  jaw.position.set(0, -0.45, -0.6);
  head.add(jaw);
  const eyes = new MeshStandardMaterial({ color: 0x111111, emissive: new Color(0xffcc33), emissiveIntensity: 1.6, roughness: 0.2 });
  for (const sx of [-1, 1]) {
    const e = new Mesh(new SphereGeometry(0.26, 12, 8), eyes);
    e.position.set(1.42 * sx, 0.62, 2.1);
    head.add(e);
  }
  const hornGeo = new ConeGeometry(0.42, 3.4, 10);
  hornGeo.translate(0, 1.7, 0);
  const hornL = new Mesh(hornGeo, boneMat);
  hornL.position.set(0.9, 0.95, -0.4);
  hornL.rotation.set(-1.9, 0, 0.35);
  const hornR = new Mesh(hornGeo, boneMat);
  hornR.position.set(-0.9, 0.95, -0.4);
  hornR.rotation.set(-1.9, 0, -0.35);
  const stumpGeo = new ConeGeometry(0.42, 0.9, 10);
  stumpGeo.translate(0, 0.45, 0);
  const hornStumpR = new Mesh(stumpGeo, boneMat);
  hornStumpR.position.copy(hornR.position);
  hornStumpR.rotation.copy(hornR.rotation);
  hornStumpR.visible = false;
  head.add(hornL, hornR, hornStumpR);
  const finMat = new MeshStandardMaterial({ map: finTexture(), roughness: 0.5, side: DoubleSide, transparent: true, opacity: 0.93 });
  const frills: Mesh[] = [];
  for (const sx of [-1, 1]) {
    const f = new Mesh(new ShapeGeometry(finShape(2.6, 2.4), 6), finMat);
    f.position.set(1.5 * sx, 0.3, -0.6);
    f.rotation.set(0, (Math.PI / 2) * sx, -0.4 * sx);
    head.add(f);
    frills.push(f);
  }
  group.add(head);

  // 背鰭（節に沿って 7 枚）
  const fins: Mesh[] = [];
  for (let i = 0; i < 7; i++) {
    const h = 3.6 - Math.abs(i - 2) * 0.45;
    const f = new Mesh(new ShapeGeometry(finShape(3.1, h), 8), finMat);
    f.castShadow = true;
    group.add(f);
    fins.push(f);
  }
  // 胸鰭
  const flippers: Mesh[] = [];
  for (let i = 0; i < 2; i++) {
    const f = new Mesh(new ShapeGeometry(finShape(2.8, 5.4), 8), finMat);
    group.add(f);
    flippers.push(f);
  }
  // 尾鰭（左右に分けて、壊れた時は片方を短くする）
  const flukeShape = (sx: number): Shape => {
    const s = new Shape();
    s.moveTo(0, 0);
    s.quadraticCurveTo(2.5 * sx, 0.6, 5.6 * sx, -2.4);
    s.quadraticCurveTo(3.2 * sx, -1.2, 0.2 * sx, -1.6);
    s.lineTo(0, 0);
    return s;
  };
  const flukeL = new Mesh(new ShapeGeometry(flukeShape(1), 10), finMat);
  const flukeR = new Mesh(new ShapeGeometry(flukeShape(-1), 10), finMat);
  group.add(flukeL, flukeR);
  return { group, body, bodyMat, head, jaw, eyes, hornR, hornStumpR, fins, flippers, flukeL, flukeR, frills };
}

// ---------------------------------------------------------------- Hi3D の体を曲げる（v0.121.0）
/**
 * まっすぐの形（頭が +Z・中心の線が y ≒ 0）の頂点を、節の道に沿って曲げる。骨は使わない。
 * 頂点ごとに「頭からの割合 u・横 a・上 b」を覚え、毎フレーム、道の上の点と向き（横 S・上 U・前 T）へ置き直す。
 */
class BeastSkin {
  readonly mesh: Mesh;
  readonly mat: MeshStandardMaterial;
  private u: Float32Array;
  private a: Float32Array;
  private b: Float32Array;
  private n: Float32Array;
  /** 背の棘・角（体の太さより上に出た所）の、壊した時に縮める割合（0 = 体の面まで） */
  private spike: Float32Array;
  private rb: Float32Array;
  static readonly K = 120;
  readonly fp = new Float32Array((BeastSkin.K + 1) * 3);
  readonly fs = new Float32Array((BeastSkin.K + 1) * 3);
  readonly fu = new Float32Array((BeastSkin.K + 1) * 3);
  readonly ft = new Float32Array((BeastSkin.K + 1) * 3);

  constructor(geo: BufferGeometry, material: MeshStandardMaterial) {
    const g = geo.clone();
    const pos = g.getAttribute('position') as BufferAttribute;
    const nrm = g.getAttribute('normal') as BufferAttribute;
    const count = pos.count;
    let zmin = Infinity, zmax = -Infinity;
    for (let i = 0; i < count; i++) { const z = pos.getZ(i); if (z < zmin) zmin = z; if (z > zmax) zmax = z; }
    const L = zmax - zmin;
    const K = BeastSkin.K;
    // 中心の線の高さ（輪切りごとの高さの中央値を、少しならす）と、体の太さ（輪切りの |b| の 6 割の所）
    const bins: number[][] = Array.from({ length: K + 1 }, () => []);
    for (let i = 0; i < count; i++) bins[Math.round(((zmax - pos.getZ(i)) / L) * K)]!.push(pos.getY(i));
    const med = (xs: number[]): number => { if (!xs.length) return 0; const v = [...xs].sort((p, q) => p - q); return v[Math.floor(v.length / 2)]!; };
    const raw = bins.map(med);
    const cy = raw.map((_, k) => { let s2 = 0, c = 0; for (let j = -4; j <= 4; j++) { const v = raw[k + j]; if (v !== undefined) { s2 += v; c++; } } return s2 / c; });
    this.u = new Float32Array(count); this.a = new Float32Array(count); this.b = new Float32Array(count); this.n = new Float32Array(count * 3);
    this.spike = new Float32Array(count); this.rb = new Float32Array(K + 1);
    const absB: number[][] = Array.from({ length: K + 1 }, () => []);
    for (let i = 0; i < count; i++) {
      const u = (zmax - pos.getZ(i)) / L;
      const k = Math.min(K, Math.round(u * K));
      this.u[i] = u;
      this.a[i] = -pos.getX(i);
      this.b[i] = pos.getY(i) - cy[k]!;
      absB[k]!.push(Math.hypot(this.a[i]!, this.b[i]!));
      this.n[i * 3] = -nrm.getX(i); this.n[i * 3 + 1] = nrm.getY(i); this.n[i * 3 + 2] = nrm.getZ(i);
    }
    for (let k = 0; k <= K; k++) { const v = absB[k]!.sort((p, q) => p - q); this.rb[k] = v[Math.floor(v.length * 0.6)] ?? 0; }
    for (let i = 0; i < count; i++) {
      const r = this.rb[Math.min(K, Math.round(this.u[i]! * K))]!;
      this.spike[i] = this.b[i]! > r * 1.1 ? 1 : 0;
    }
    this.mat = material.clone();
    this.mat.emissive = new Color(0x3fd8c8);
    this.mat.emissiveIntensity = 0;
    this.mesh = new Mesh(g, this.mat);
    this.mesh.frustumCulled = false;
    this.mesh.castShadow = true;
  }

  /** 毎フレーム: 道の点と向き（fp・fs・fu・ft。描画が入れる）から形を作る。壊れた部位の棘を縮める */
  update(broken: { head: boolean; fin: boolean; tail: boolean }): void {
    const pos = this.mesh.geometry.getAttribute('position') as BufferAttribute;
    const nrm = this.mesh.geometry.getAttribute('normal') as BufferAttribute;
    const P = pos.array as Float32Array, N = nrm.array as Float32Array;
    const { fp, fs, fu, ft } = this;
    const K = BeastSkin.K;
    for (let i = 0, n = this.u.length; i < n; i++) {
      const x = this.u[i]! * K;
      const k0 = Math.min(K - 1, Math.floor(x)), f = x - k0, g = 1 - f;
      const j0 = k0 * 3, j1 = j0 + 3;
      let a = this.a[i]!, b = this.b[i]!;
      if (this.spike[i]) {
        const u = this.u[i]!;
        const r = this.rb[k0]!;
        if ((broken.head && u < 0.14) || (broken.fin && u >= 0.14 && u < 0.62)) b = r + (b - r) * 0.3;
      }
      if (broken.tail && this.u[i]! > 0.9) a *= 0.55;
      for (let c = 0; c < 3; c++) {
        P[i * 3 + c] = fp[j0 + c]! * g + fp[j1 + c]! * f + (fs[j0 + c]! * g + fs[j1 + c]! * f) * a + (fu[j0 + c]! * g + fu[j1 + c]! * f) * b;
        N[i * 3 + c] = (fs[j0 + c]! * g + fs[j1 + c]! * f) * this.n[i * 3]! + (fu[j0 + c]! * g + fu[j1 + c]! * f) * this.n[i * 3 + 1]! + (ft[j0 + c]! * g + ft[j1 + c]! * f) * this.n[i * 3 + 2]!;
      }
    }
    pos.needsUpdate = true;
    nrm.needsUpdate = true;
  }
}

// ---------------------------------------------------------------- 本体
interface Fx { mesh: Mesh; t: number; max: number; kind: 'ring' | 'column' | 'flash'; grow: number }

export class NavalView {
  readonly scene = new Scene();
  readonly camera = new PerspectiveCamera(55, 1, 0.5, 2400);
  private ocean: Mesh;
  private oceanMat: ShaderMaterial;
  private sky: Mesh;
  private ship: ShipModel;
  private beast: SeaBeast;
  private sun: DirectionalLight;
  private particles = new ParticlePool(1400, false);
  private glowParts = new ParticlePool(300, true);
  private fx: Fx[] = [];
  private balls = new Map<number, Mesh>();
  private ballGeo = new SphereGeometry(0.28, 10, 8);
  private ballMat = new MeshStandardMaterial({ color: 0x1b1b1b, roughness: 0.4, metalness: 0.6 });
  private flyingSpear: Mesh;
  private rope: Line;
  private stuck: { node: number; off: Vector3; until: number; mesh: Mesh }[] = [];
  private barrelGhost = new Map<number, Mesh>();
  private warnRing: Mesh;
  private warnRing2: Mesh;
  private warnLine: Mesh;
  private aimMarker: Mesh;
  private time = 0;
  private shake = 0;
  private camYaw = 0;
  private camPos = new Vector3(0, 20, -60);
  private camLook = new Vector3();
  /** 視点: 相手を画面に入れる（true）か、船の後ろ（false） */
  focus = true;
  /** 指で回した視点のずれ（ゆっくり 0 へ戻る） */
  yawOffset = 0;
  pitchOffset = 0;
  /** Hi3D へ入れる画像を撮る時の姿（tools/naval/hi3d-shots.mjs）: うねり・転がり・口の開き・鰭の揺れを止める */
  refPose = false;
  private lastTick = -1;
  private prevShip = { x: 0, z: 0, yaw: 0 };
  private prevNodes: SeaNode[] = [];
  private renderNodes: SeaNode[] = [];
  private tmpM = new Matrix4();
  private tmpQ = new Quaternion();
  onSound: (id: string, k?: number) => void = () => {};

  constructor(private renderer: WebGLRenderer, private sim: NavalSim) {
    const s = this.scene;
    const horizon = new Color(0xbcd3dc), top = new Color(0x3f7fb4);
    s.background = horizon;
    s.fog = new Fog(horizon, 160, 700);
    const sunDir = new Vector3(0.45, 0.42, 0.78).normalize();
    this.sun = new DirectionalLight(0xfff1dc, 2.4);
    this.sun.position.copy(sunDir).multiplyScalar(80);
    this.sun.castShadow = renderer.shadowMap.enabled;
    this.sun.shadow.mapSize.set(1024, 1024);
    const sc = this.sun.shadow.camera;
    sc.left = -45; sc.right = 45; sc.top = 45; sc.bottom = -45; sc.near = 1; sc.far = 220;
    s.add(this.sun, this.sun.target, new HemisphereLight(0xcfe6ff, 0x1d3a44, 1.05));
    // 空
    this.sky = new Mesh(new SphereGeometry(1800, 32, 16), new ShaderMaterial({
      uniforms: { uTop: { value: top }, uHorizon: { value: horizon }, uSun: { value: sunDir } },
      vertexShader: 'varying vec3 vDir; void main(){ vDir = position; vec4 p = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position = p.xyww; }',
      fragmentShader: SKY_FRAG, side: BackSide, depthWrite: false,
    }));
    this.sky.renderOrder = -10;
    this.sky.frustumCulled = false;
    s.add(this.sky);
    // 海面
    const oceanGeo = new PlaneGeometry(1100, 1100, 220, 220);
    oceanGeo.rotateX(-Math.PI / 2);
    this.oceanMat = new ShaderMaterial({
      uniforms: {
        uTime: { value: 0 }, uW: { value: WAVES.map(([x, z, L, A]) => new Vector4(x, z, L, A)) },
        uSun: { value: sunDir }, uDeep: { value: new Color(0x0a3448) }, uShallow: { value: new Color(0x2a8f9a) },
        uSkyTop: { value: top }, uHorizon: { value: horizon },
        uBody: { value: Array.from({ length: 16 }, () => new Vector4()) }, uBodyN: { value: 0 },
        uShip: { value: new Vector4() }, uWhirl: { value: new Vector4() },
        uIslets: { value: ISLETS.map((i) => new Vector4(i.x, i.z, i.r, 0)) }, uEdge: { value: SEA_RADIUS },
      },
      vertexShader: OCEAN_VERT, fragmentShader: OCEAN_FRAG,
    });
    this.ocean = new Mesh(oceanGeo, this.oceanMat);
    this.ocean.frustumCulled = false;
    this.ocean.receiveShadow = false;
    s.add(this.ocean);
    // 小島（ごつごつした岩と、上の草）
    for (const [k, isl] of ISLETS.entries()) {
      const g = new IcosahedronGeometry(1, 4);
      const p = g.attributes.position!;
      const r = rnd(100 + k);
      const off = [r() * 10, r() * 10, r() * 10];
      const cols: number[] = [];
      for (let i = 0; i < p.count; i++) {
        const v = new Vector3().fromBufferAttribute(p, i);
        const n = Math.sin(v.x * 3.1 + off[0]!) * Math.sin(v.y * 2.7 + off[1]!) * Math.sin(v.z * 3.3 + off[2]!) * 0.22 + Math.sin(v.x * 7 + v.z * 5) * 0.05;
        v.multiplyScalar(1 + n);
        const h = v.y;
        v.set(v.x * isl.r, Math.max(-0.4, h) * (isl.r * 0.9 + 4), v.z * isl.r);
        p.setXYZ(i, v.x, v.y, v.z);
        const grass = h > 0.55 ? 1 : 0;
        const c = grass ? [0.3, 0.42, 0.2] : h < 0.05 ? [0.22, 0.2, 0.18] : [0.42 + n * 0.3, 0.38 + n * 0.25, 0.33 + n * 0.2];
        cols.push(...c);
      }
      g.setAttribute('color', new Float32BufferAttribute(cols, 3));
      g.computeVertexNormals();
      const m = new Mesh(g, new MeshStandardMaterial({ vertexColors: true, roughness: 0.95, flatShading: true }));
      m.position.set(isl.x, -0.6, isl.z);
      m.castShadow = true;
      s.add(m);
      this.isletMeshes.push(m);
    }
    // 船
    this.ship = buildShip();
    s.add(this.ship.group);
    // 体
    this.beast = buildBeast();
    s.add(this.beast.group);
    s.add(this.particles.points, this.glowParts.points);
    // 飛んでいる槍と綱
    const sg = new CylinderGeometry(0.08, 0.08, 3.6, 8);
    sg.rotateX(Math.PI / 2);
    this.flyingSpear = new Mesh(sg, new MeshStandardMaterial({ color: 0x2b2d30, roughness: 0.4, metalness: 0.7 }));
    this.flyingSpear.visible = false;
    s.add(this.flyingSpear);
    this.rope = new Line(new BufferGeometry().setFromPoints([new Vector3(), new Vector3()]), new LineBasicMaterial({ color: 0xe8dcc0 }));
    this.rope.visible = false;
    this.rope.frustumCulled = false;
    s.add(this.rope);
    // 警告（輪と筋）
    const warnMat = (c: number): MeshBasicMaterial => new MeshBasicMaterial({ color: c, transparent: true, opacity: 0.5, depthTest: false, depthWrite: false, side: DoubleSide });
    const ringGeo = new RingGeometry(0.86, 1, 64);
    ringGeo.rotateX(-Math.PI / 2);
    this.warnRing = new Mesh(ringGeo, warnMat(0xff3b2f));
    this.warnRing2 = new Mesh(ringGeo, warnMat(0xff8a2f));
    const lineGeo = new PlaneGeometry(1, 1);
    lineGeo.rotateX(-Math.PI / 2);
    lineGeo.translate(0, 0, 0.5);
    this.warnLine = new Mesh(lineGeo, warnMat(0xff3b2f));
    const aimGeo = new RingGeometry(1.6, 2.2, 32);
    aimGeo.rotateX(-Math.PI / 2);
    this.aimMarker = new Mesh(aimGeo, new MeshBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.7, depthTest: false, depthWrite: false }));
    for (const m of [this.warnRing, this.warnRing2, this.warnLine, this.aimMarker]) { m.visible = false; m.renderOrder = 20; m.frustumCulled = false; s.add(m); }
    // 利用者の Hi3D の形（v0.121.0）: 読めたら入れ替える。読めるまで・読めない時は手続きの形
    if (navalModelsEnabled()) void loadNavalModels().then((m) => { if (m && !this.disposed) this.useModels(m); });
    this.prevShip = { x: sim.ship.x, z: sim.ship.z, yaw: sim.ship.yaw };
    this.prevNodes = sim.mon.nodes.map((n) => ({ ...n }));
    this.camYaw = sim.ship.yaw;
    this.resize();
  }

  resize(): void {
    const c = this.renderer.domElement;
    const w = Math.max(1, c.clientWidth), h = Math.max(1, c.clientHeight);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.particles.setScale(h * this.renderer.getPixelRatio());
    this.glowParts.setScale(h * this.renderer.getPixelRatio());
  }

  /** 画面の外の相手の向き（HUD の矢印）。null = 画面の中 */
  offscreen(): { x: number; y: number; angle: number } | null {
    const m = this.sim.mon;
    if (m.state === 'dead') return null;
    const v = new Vector3(m.x, Math.max(0, m.y), m.z).project(this.camera);
    const inside = v.z < 1 && Math.abs(v.x) < 0.92 && Math.abs(v.y) < 0.88;
    if (inside) return null;
    let x = v.x, y = v.y;
    if (v.z > 1) { x = -x; y = -y; }
    const a = Math.atan2(y, x);
    const k = 0.86 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a)) * 1.1);
    return { x: Math.cos(a) * k, y: Math.sin(a) * k, angle: a };
  }

  handleEvents(events: NavalEvent[]): void {
    const sim = this.sim, s = sim.ship, t = this.time;
    for (const e of events) {
      switch (e.kind) {
        case 'cannon': {
          for (const c of this.ship.cannons) {
            if (c.side !== e.side) continue;
            c.mesh.position.x = c.rest + 0.6 * -c.side;
            const w = c.mesh.getWorldPosition(new Vector3());
            const r = starboard(s.yaw);
            const dx = r.x * e.side, dz = r.z * e.side;
            const mx = w.x + dx * 1.9, mz = w.z + dz * 1.9;
            for (let i = 0; i < 6; i++) this.glowParts.add({ x: mx, y: w.y + 0.4, z: mz, vx: dx * (6 + Math.random() * 8), vy: Math.random() * 2, vz: dz * (6 + Math.random() * 8), max: 0.18, size: 1.6, grow: 4, r: 1, g: 0.7, b: 0.3, a: 0.9, drag: 6 });
            for (let i = 0; i < 6; i++) this.particles.add({ x: mx, y: w.y + 0.4, z: mz, vx: dx * (2 + Math.random() * 5) + (Math.random() - 0.5) * 1.5, vy: 0.6 + Math.random() * 1.5, vz: dz * (2 + Math.random() * 5) + (Math.random() - 0.5) * 1.5, max: 1.6 + Math.random(), size: 0.8, grow: 1.3, r: 0.74, g: 0.72, b: 0.68, a: 0.4, drag: 1.6 });
          }
          this.shake = Math.max(this.shake, 0.25);
          this.onSound('naval_cannon');
          break;
        }
        case 'spear':
          this.ship.spear.visible = false;
          this.onSound('naval_spear');
          break;
        case 'chargeDrop':
          this.onSound('splash', 0.5);
          break;
        case 'splash':
          this.splash(e.x, e.z, e.size);
          break;
        case 'blast':
          this.blast(e.x, e.z, e.under);
          break;
        case 'hit': {
          const big = e.weapon !== 'cannon';
          for (let i = 0; i < (big ? 18 : 8); i++) this.glowParts.add({ x: e.x, y: e.y, z: e.z, vx: (Math.random() - 0.5) * 10, vy: Math.random() * 7, vz: (Math.random() - 0.5) * 10, max: 0.35, size: 0.6, r: 1, g: 0.55, b: 0.25, a: 0.9, grav: 12, drag: 2 });
          for (let i = 0; i < 6; i++) this.particles.add({ x: e.x, y: e.y, z: e.z, vx: (Math.random() - 0.5) * 6, vy: Math.random() * 5, vz: (Math.random() - 0.5) * 6, max: 0.9, size: 0.5, r: 0.45, g: 0.08, b: 0.1, a: 0.8, grav: 9.8 });
          this.flash = 1;
          if (e.weapon === 'spear') {
            // 槍は、当たった節に刺さったまま、しばらく残る
            let best = 0, bd = Infinity;
            sim.mon.nodes.forEach((n, i) => { const d = Math.hypot(n.x - e.x, n.y - e.y, n.z - e.z); if (d < bd) { bd = d; best = i; } });
            const n = sim.mon.nodes[best]!;
            const m = this.flyingSpear.clone();
            m.visible = true;
            this.scene.add(m);
            this.stuck.push({ node: best, off: new Vector3(e.x - n.x, e.y - n.y + 0.4, e.z - n.z), until: t + 7, mesh: m });
          }
          this.onSound(e.part === 'head' ? 'hit_shell' : 'hit_hide', big ? 1.3 : 0.8);
          break;
        }
        case 'break':
          this.onSound('part_break');
          break;
        case 'shipHit': {
          this.shake = Math.max(this.shake, Math.min(1.2, e.damage / 120));
          for (let i = 0; i < 16; i++) this.particles.add({ x: s.x + (Math.random() - 0.5) * 6, y: 2 + Math.random() * 2, z: s.z + (Math.random() - 0.5) * 8, vx: (Math.random() - 0.5) * 8, vy: 3 + Math.random() * 6, vz: (Math.random() - 0.5) * 8, max: 1.4, size: 0.35, r: 0.42, g: 0.27, b: 0.15, a: 1, grav: 9.8 });
          if (e.damage >= 40) this.splash(e.x, e.z, 2.2);
          this.onSound('hurt');
          this.onSound('naval_creak');
          break;
        }
        case 'roar':
          this.onSound('aldoid_roar');
          this.shake = Math.max(this.shake, 0.6);
          break;
        case 'warn':
          this.onSound(e.attack === 'rise' ? 'naval_bubbles' : 'alvoda_warn');
          break;
        case 'dive':
          this.splash(sim.mon.x, sim.mon.z, 2.2);
          this.onSound('water_plunge');
          break;
        case 'surface':
          this.splash(e.x, e.z, 3.4);
          this.onSound('water_plunge');
          break;
        case 'stun':
          this.onSound('monster_topple');
          break;
        case 'rage':
          break;
        case 'repair':
          this.onSound('forge_clank');
          break;
        case 'end':
          if (e.result === 'success') this.onSound('monster_dead');
          break;
        default:
          break;
      }
    }
  }

  private flash = 0;
  private isletMeshes: Mesh[] = [];
  private disposed = false;
  /** Hi3D の形を使っているか（帆と旗を揺らさない） */
  private hi3d = false;
  /** Hi3D のアルドイド（読めたら） */
  private skin: BeastSkin | null = null;

  /** 船・大砲・弩・槍・爆雷・小島を、Hi3D の形へ入れ替える（見た目だけ。当たり・位置の決まりは変えない） */
  private useModels(m: NavalPieces): void {
    const ship = this.ship, g = ship.group;
    const mk = (id: keyof NavalPieces): Mesh => {
      const mesh = new Mesh(m[id].geometry, m[id].material);
      mesh.castShadow = true;
      return mesh;
    };
    const keep = new Set<Object3D>([...ship.cannons.map((c) => c.mesh), ship.spear, ...ship.barrels]);
    for (const c of g.children) if (!keep.has(c)) c.visible = false;
    // 船体（竜骨が y = -2、舳先が +Z）
    g.add(mk('ship'));
    // 舷側の大砲: 舷墻の上に、砲口を外へ（入れ物の +X が外。形は砲口が +Z）
    for (const [k, c] of ship.cannons.entries()) {
      c.mesh.clear();
      const gun = mk('cannon');
      gun.rotation.y = Math.PI / 2;
      gun.scale.setScalar(0.75);
      c.mesh.add(gun);
      const z = [-3.2, 0.2, 3.4][k % 3]!;
      const x = -c.side * 2.9;
      c.mesh.position.set(x, 2.55, z);
      c.rest = x;
    }
    // 舳先の弩と槍
    const bal = mk('ballista');
    bal.scale.setScalar(0.7);
    bal.position.set(0, 3.1, 4.9);
    g.add(bal);
    ship.spear.geometry = m.spear.geometry;
    ship.spear.material = m.spear.material;
    ship.spear.clear();
    ship.spear.scale.setScalar(0.7);
    ship.spear.position.set(0, 3.1 + 1.25, 5.6);
    this.flyingSpear.geometry = m.spear.geometry;
    this.flyingSpear.material = m.spear.material;
    // 艫の爆雷（樽の真ん中が原点になるよう、形を下げた写しを使う）
    const keg = m.charge.geometry.clone();
    keg.translate(0, -0.425, 0);
    ship.barrels.forEach((b, i) => {
      b.geometry = keg;
      b.material = m.charge.material;
      b.clear();
      const row = Math.floor(i / 5), col = i % 5;
      b.position.set(-1.6 + col * 0.8, 3.1 + 0.43 + row * 0.86, -6.3);
    });
    // 小島: 形の幅の半分が 1 = 小島の半径。向きは小島ごとに変える
    this.isletMeshes.forEach((mesh, k) => {
      mesh.visible = false;
      const isl = ISLETS[k]!;
      const rock = mk('islet');
      rock.scale.setScalar(isl.r / 0.8);
      rock.rotation.y = k * 1.7 + 0.4;
      rock.position.set(isl.x, -1.2, isl.z);
      this.scene.add(rock);
    });
    this.hi3d = true;
    // 渦鰭竜アルドイド: 手続きの体を隠し、Hi3D の形を節の道に沿って曲げる
    const B = this.beast;
    for (const c of B.group.children) c.visible = false;
    this.skin = new BeastSkin(m.aldoid.geometry, m.aldoid.material);
    B.group.add(this.skin.mesh);
  }

  private splash(x: number, z: number, size: number): void {
    const t = this.time;
    const y = waveHeight(x, z, t);
    const n = Math.round(14 * size);
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, sp = (1 + Math.random() * 3) * size * 0.8;
      this.particles.add({ x: x + Math.cos(a) * size * 0.4, y: y + 0.2, z: z + Math.sin(a) * size * 0.4, vx: Math.cos(a) * sp, vy: 4 + Math.random() * 5 * Math.sqrt(size), vz: Math.sin(a) * sp, max: 1.2 + Math.random() * 0.6, size: 0.45 * Math.sqrt(size), grow: 0.8, r: 0.93, g: 0.97, b: 1, a: 0.85, grav: 9.8 });
    }
    this.addFx('ring', x, z, size * 1.2, 1.3, size * 3.2);
    if (size >= 1) this.onSound('splash', Math.min(1.4, 0.4 + size * 0.25));
  }

  private blast(x: number, z: number, under: boolean): void {
    const t = this.time;
    const y = waveHeight(x, z, t);
    for (let i = 0; i < 70; i++) {
      const a = Math.random() * Math.PI * 2, sp = Math.random() * 4;
      this.particles.add({ x: x + Math.cos(a) * 1.2, y: y + 0.4, z: z + Math.sin(a) * 1.2, vx: Math.cos(a) * sp, vy: 9 + Math.random() * 13, vz: Math.sin(a) * sp, max: 2.4, size: 0.9, grow: 1.4, r: 0.95, g: 0.98, b: 1, a: 0.85, grav: 9.8, drag: 0.3 });
    }
    this.addFx('column', x, z, 2.6, 1.4, 3);
    this.addFx('ring', x, z, 3, 1.8, 12);
    this.shake = Math.max(this.shake, 0.5);
    this.onSound('naval_blast', under ? 1.2 : 0.9);
  }

  private addFx(kind: Fx['kind'], x: number, z: number, size: number, max: number, grow: number): void {
    let mesh: Mesh;
    if (kind === 'ring') {
      const g = new RingGeometry(0.75, 1, 40);
      g.rotateX(-Math.PI / 2);
      mesh = new Mesh(g, new MeshBasicMaterial({ color: 0xf2f8fa, transparent: true, opacity: 0.8, depthWrite: false }));
      mesh.position.set(x, waveHeight(x, z, this.time) + 0.12, z);
    } else {
      const g = new CylinderGeometry(0.6, 1.2, 1, 16, 1, true);
      g.translate(0, 0.5, 0);
      mesh = new Mesh(g, new MeshBasicMaterial({ color: 0xf4fbff, transparent: true, opacity: 0.75, depthWrite: false, side: DoubleSide }));
      mesh.position.set(x, waveHeight(x, z, this.time) - 0.4, z);
    }
    mesh.scale.setScalar(size);
    mesh.renderOrder = 4;
    this.scene.add(mesh);
    this.fx.push({ mesh, t: 0, max, kind, grow });
  }

  // ---- 毎フレーム ----
  render(alpha: number, dt: number): void {
    const sim = this.sim;
    this.time += dt;
    const t = this.time;
    if (sim.tick !== this.lastTick) {
      // tick が進んだ: 前の tick の位置を覚えて、描画の補間に使う
      if (this.lastTick >= 0) {
        this.prevShip = { ...this.curShip };
        this.prevNodes = this.curNodes.map((n) => ({ ...n }));
      }
      this.curShip = { x: sim.ship.x, z: sim.ship.z, yaw: sim.ship.yaw };
      this.curNodes = sim.mon.nodes.map((n) => ({ ...n }));
      this.lastTick = sim.tick;
    }
    const lerp = (a: number, b: number): number => a + (b - a) * alpha;
    const ang = (a: number, b: number): number => { let d = b - a; while (d > Math.PI) d -= Math.PI * 2; while (d < -Math.PI) d += Math.PI * 2; return a + d * alpha; };
    const sx = lerp(this.prevShip.x, this.curShip.x), sz = lerp(this.prevShip.z, this.curShip.z), syaw = ang(this.prevShip.yaw, this.curShip.yaw);
    this.renderNodes = this.curNodes.map((n, i) => {
      const p = this.prevNodes[i] ?? n;
      return { ...n, x: lerp(p.x, n.x), y: lerp(p.y, n.y), z: lerp(p.z, n.z) };
    });
    this.updateShip(sx, sz, syaw, dt);
    this.updateBeast(dt);
    this.updateShots(dt);
    this.updateWarnings();
    this.updateOcean(sx, sz, syaw);
    this.updateFx(dt);
    this.particles.update(dt, t);
    this.glowParts.update(dt, t);
    this.updateCamera(sx, sz, syaw, dt);
    this.renderer.render(this.scene, this.camera);
  }

  private curShip = { x: 0, z: 0, yaw: 0 };
  private curNodes: SeaNode[] = [];

  private updateShip(x: number, z: number, yaw: number, dt: number): void {
    const s = this.sim.ship, t = this.time, g = this.ship.group;
    const f = { x: Math.sin(yaw), z: Math.cos(yaw) };
    const r = starboard(yaw);
    const hb = waveHeight(x + f.x * 7, z + f.z * 7, t), hs = waveHeight(x - f.x * 7, z - f.z * 7, t);
    const hp = waveHeight(x - r.x * 2.6, z - r.z * 2.6, t), hst = waveHeight(x + r.x * 2.6, z + r.z * 2.6, t);
    const hit = Math.max(0, 1 - (this.sim.tick - s.lastHitTick) / 30);
    g.position.set(x, (hb + hs + hp + hst) / 4 - 0.1 + Math.sin(t * 9) * 0.05 * hit, z);
    const pitch = Math.atan2(hs - hb, 14);
    const roll = Math.atan2(hst - hp, 5.2) + s.rudder * Math.min(1, Math.abs(s.speed) / 8) * 0.07 + Math.sin(t * 13) * 0.04 * hit;
    g.rotation.set(0, 0, 0);
    g.quaternion.setFromAxisAngle(new Vector3(0, 1, 0), yaw);
    g.rotateX(pitch);
    g.rotateZ(-roll);
    // 大砲の反動を戻す・槍を巻き上げる・樽の数
    for (const c of this.ship.cannons) c.mesh.position.x += (c.rest - c.mesh.position.x) * Math.min(1, dt * 3);
    this.ship.spear.visible = this.sim.tick >= s.spearAt && !this.sim.shots.some((x) => x.kind === 'spear' && !x.done);
    this.ship.barrels.forEach((b, i) => { b.visible = i < s.charges; });
    // 帆と旗（風になびく。Hi3D の形の時は帆も旗も形の一部なので動かさない）
    if (this.hi3d) return this.bowSpray(x, z, f, r, hb, s.speed);
    const sp = this.ship.sail.geometry.attributes.position!;
    const sb = this.ship.sailBase;
    for (let i = 0; i < sp.count; i++) {
      const bx = sb[i * 3]!, by = sb[i * 3 + 1]!;
      const u = bx / 4.5, v = (by + 3.6) / 7.2;
      const belly = (1 - u * u) * (0.3 + 0.7 * Math.sin(v * Math.PI)) * (1.6 + 0.15 * Math.sin(t * 1.7 + u * 2));
      sp.setZ(i, belly);
    }
    sp.needsUpdate = true;
    this.ship.sail.geometry.computeVertexNormals();
    const fp = this.ship.flag.geometry.attributes.position!;
    const fb = this.ship.flagBase;
    for (let i = 0; i < fp.count; i++) {
      const bx = fb[i * 3]!;
      fp.setZ(i, Math.sin(bx * 2.4 - t * 7) * 0.22 * (bx / 2.2));
    }
    fp.needsUpdate = true;
    this.bowSpray(x, z, f, r, hb, s.speed);
  }

  private bowSpray(x: number, z: number, f: { x: number; z: number }, r: { x: number; z: number }, hb: number, speed: number): void {
    const s = { speed };
    // 舳先の波しぶき
    if (Math.abs(s.speed) > 5 && Math.random() < Math.abs(s.speed) * 0.04) {
      const side = Math.random() < 0.5 ? -1 : 1;
      this.particles.add({ x: x + f.x * 7.5 + r.x * side * 1.5, y: hb + 0.3, z: z + f.z * 7.5 + r.z * side * 1.5, vx: r.x * side * 3 + f.x * s.speed * 0.6, vy: 2 + Math.random() * 2, vz: r.z * side * 3 + f.z * s.speed * 0.6, max: 0.8, size: 0.45, grow: 0.5, r: 0.94, g: 0.97, b: 1, a: 0.7, grav: 9.8 });
    }
  }

  /** 節の間を滑らかにつなぐ（Catmull-Rom） */
  private spine(u: number, out: Vector3): Vector3 {
    const ns = this.renderNodes;
    const f = u * (ns.length - 1);
    const i = Math.min(ns.length - 2, Math.floor(f));
    const k = f - i;
    const p0 = ns[Math.max(0, i - 1)]!, p1 = ns[i]!, p2 = ns[i + 1]!, p3 = ns[Math.min(ns.length - 1, i + 2)]!;
    const cr = (a: number, b: number, c: number, d: number): number => 0.5 * (2 * b + (-a + c) * k + (2 * a - 5 * b + 4 * c - d) * k * k + (-a + 3 * b - 3 * c + d) * k * k * k);
    return out.set(cr(p0.x, p1.x, p2.x, p3.x), cr(p0.y, p1.y, p2.y, p3.y), cr(p0.z, p1.z, p2.z, p3.z));
  }

  private updateBeast(dt: number): void {
    const m = this.sim.mon, B = this.beast, t = this.time;
    const pos = B.body.geometry.attributes.position as BufferAttribute;
    const nrm = B.body.geometry.attributes.normal as BufferAttribute;
    const P = new Vector3(), Q = new Vector3(), T = new Vector3(), S = new Vector3(), U = new Vector3(), up = new Vector3(0, 1, 0);
    // 転がり（気絶でかしぎ、討伐で腹を見せる）
    const roll = this.refPose ? 0 : m.state === 'dead' ? Math.min(Math.PI * 0.85, (this.sim.tick - this.sim.endTick + 5 * NAVAL_TPS) / 90) : m.state === 'stun' ? 0.9 + Math.sin(t * 3) * 0.25 : 0;
    const swimWave = this.refPose || m.state === 'dead' || m.state === 'stun' ? 0 : 1;
    const frames: { p: Vector3; t: Vector3; s: Vector3; u: Vector3 }[] = [];
    for (let i = 0; i <= RINGS; i++) {
      const u = 0.035 + (i / RINGS) * 0.965;
      this.spine(u, P);
      if (u + 0.01 <= 1) { this.spine(u + 0.01, Q); T.copy(P).sub(Q); }
      else { this.spine(u - 0.01, Q); T.copy(Q).sub(P); }
      if (T.lengthSq() < 1e-6) T.set(Math.sin(m.yaw), 0, Math.cos(m.yaw));
      T.normalize();
      S.crossVectors(T, up);
      if (S.lengthSq() < 1e-6) S.set(1, 0, 0);
      S.normalize();
      U.crossVectors(S, T).normalize();
      if (roll) { S.applyAxisAngle(T, roll); U.applyAxisAngle(T, roll); }
      // 泳ぐ時の横のうねり
      const wv = Math.sin(u * 9 - t * 4.2) * 0.35 * u * swimWave;
      P.addScaledVector(S, wv);
      frames.push({ p: P.clone(), t: T.clone(), s: S.clone(), u: U.clone() });
      // 断面の太さ: 頭のつけ根から細く入り、胴で太く、尾で細い
      const rad = u < 0.08 ? 1.4 + (u - 0.035) / 0.045 * 0.9 : u < 0.3 ? 2.3 + (u - 0.08) * 1.6 : Math.max(0.55, 2.65 - (u - 0.3) * 2.95);
      for (let j = 0; j <= RADIAL; j++) {
        const a = (j / RADIAL) * Math.PI * 2;
        // a = 0 が背、π が腹。横に少し広く、腹は平ら
        const ca = Math.cos(a), sa = Math.sin(a);
        const w = rad * 1.18, h = rad * (ca > 0 ? 0.95 : 0.78);
        // 背の稜線
        const ridge = Math.pow(Math.max(0, ca), 12) * rad * 0.18;
        const k = i * (RADIAL + 1) + j;
        const vx = P.x + S.x * sa * w + U.x * (ca * h + ridge);
        const vy = P.y + S.y * sa * w + U.y * (ca * h + ridge);
        const vz = P.z + S.z * sa * w + U.z * (ca * h + ridge);
        pos.setXYZ(k, vx, vy, vz);
        const nx = S.x * sa / w + U.x * ca / h, ny = S.y * sa / w + U.y * ca / h, nz = S.z * sa / w + U.z * ca / h;
        const l = Math.hypot(nx, ny, nz) || 1;
        nrm.setXYZ(k, nx / l, ny / l, nz / l);
      }
    }
    pos.needsUpdate = true;
    nrm.needsUpdate = true;
    B.body.geometry.computeBoundingSphere();
    if (this.skin) {
      // 頭の先（u = 0）から尾の先（u = 1）まで、K + 1 の所の点と向き（うねり・転がりは上と同じ）
      const sk = this.skin, K = BeastSkin.K;
      for (let k = 0; k <= K; k++) {
        const u = k / K;
        this.spine(u, P);
        if (u + 0.01 <= 1) { this.spine(u + 0.01, Q); T.copy(P).sub(Q); } else { this.spine(u - 0.01, Q); T.copy(Q).sub(P); }
        if (T.lengthSq() < 1e-6) T.set(Math.sin(m.yaw), 0, Math.cos(m.yaw));
        T.normalize();
        S.crossVectors(T, up);
        if (S.lengthSq() < 1e-6) S.set(1, 0, 0);
        S.normalize();
        U.crossVectors(S, T).normalize();
        if (roll) { S.applyAxisAngle(T, roll); U.applyAxisAngle(T, roll); }
        P.addScaledVector(S, Math.sin(u * 9 - t * 4.2) * 0.35 * u * swimWave);
        sk.fp.set([P.x, P.y, P.z], k * 3); sk.fs.set([S.x, S.y, S.z], k * 3); sk.fu.set([U.x, U.y, U.z], k * 3); sk.ft.set([T.x, T.y, T.z], k * 3);
      }
      sk.update({ head: !!m.parts.head?.broken, fin: !!m.parts.fin?.broken, tail: !!m.parts.tail?.broken });
      sk.mat.emissiveIntensity = Math.max(0, this.flash - dt * 5) * 0.9 + (m.enraged && !this.refPose ? 0.18 + Math.sin(t * 6) * 0.08 : 0);
    }
    // 当たった時に白く光る・怒ると光る斑点が強まる
    this.flash = Math.max(0, this.flash - dt * 5);
    B.bodyMat.emissiveIntensity = this.refPose ? 0.35 : (m.enraged ? 1.4 + Math.sin(t * 6) * 0.4 : 0.45) + this.flash * 1.5;
    B.eyes.emissive.setHex(m.enraged ? 0xff3a2a : 0xffcc33);
    // 頭: 先頭の節の向き
    const h0 = frames[0]!;
    const hd = B.head;
    hd.position.copy(h0.p).addScaledVector(h0.t, -0.2);
    this.tmpM.makeBasis(h0.s.clone().negate(), h0.u, h0.t);
    hd.quaternion.setFromRotationMatrix(this.tmpM);
    const open = this.refPose ? 0.08 : m.state === 'roar' ? 0.75 : m.state === 'jet' ? 0.6 : m.state === 'jetWind' ? 0.35 : m.state === 'rise' || m.state === 'reared' ? 0.55 : m.state === 'chargeDash' ? 0.3 : m.state === 'dead' ? 0.4 : 0.06 + Math.sin(t * 1.3) * 0.04;
    B.jaw.rotation.x = this.refPose ? open : B.jaw.rotation.x + (open - B.jaw.rotation.x) * Math.min(1, dt * 10);
    const headBroken = !!m.parts.head?.broken;
    B.hornR.visible = !headBroken;
    B.hornStumpR.visible = headBroken;
    B.frills.forEach((f, i) => { f.rotation.z = (i ? 1 : -1) * (0.4 + (this.refPose ? 0 : Math.sin(t * 2.5 + i) * 0.15 + (m.state === 'roar' ? 0.5 : 0))); });
    // 背鰭: 節の上に立てる
    const finBroken = !!m.parts.fin?.broken;
    B.fins.forEach((f, i) => {
      const fr = frames[Math.round((0.12 + i * 0.065) * RINGS)]!;
      const rad = 2.4;
      f.position.copy(fr.p).addScaledVector(fr.u, rad * 0.9);
      this.tmpM.makeBasis(fr.t.clone().negate(), fr.u, fr.s.clone().negate());
      f.quaternion.setFromRotationMatrix(this.tmpM);
      const sc = finBroken && i % 2 === 0 ? 0.35 : finBroken ? 0.6 : 1;
      f.scale.set(1, sc * (this.refPose ? 1 : 1 + Math.sin(t * 3 + i) * 0.03), 1);
    });
    // 胸鰭: 頭の後ろの脇から、漕ぐように
    B.flippers.forEach((f, i) => {
      const sx = i ? 1 : -1;
      const fr = frames[Math.round(0.1 * RINGS)]!;
      f.position.copy(fr.p).addScaledVector(fr.s, 2.4 * sx).addScaledVector(fr.u, -0.9);
      this.tmpM.makeBasis(fr.t.clone().negate(), fr.s.clone().multiplyScalar(sx), fr.u.clone().multiplyScalar(sx));
      f.quaternion.setFromRotationMatrix(this.tmpM);
      f.rotateX(0.5 + (this.refPose ? 0 : Math.sin(t * 2.2 + i * Math.PI) * 0.35));
    });
    // 尾鰭: 最後の節に水平に
    const last = frames[RINGS]!;
    const tailBroken = !!m.parts.tail?.broken;
    for (const [k, f] of [[1, B.flukeL], [-1, B.flukeR]] as const) {
      f.position.copy(last.p);
      this.tmpM.makeBasis(last.s, last.t, last.u);
      f.quaternion.setFromRotationMatrix(this.tmpM);
      f.rotateX(Math.sin(t * 4.2) * 0.25 * swimWave);
      f.scale.setScalar(tailBroken && k < 0 ? 0.45 : 1);
    }
    // 水面を切る節のしぶき
    for (const n of this.renderNodes) {
      const wy = waveHeight(n.x, n.z, t);
      if (Math.abs(n.y - wy) < n.r * 0.8 && m.speed > 4 && Math.random() < 0.08) {
        this.particles.add({ x: n.x + (Math.random() - 0.5) * n.r * 2, y: wy + 0.2, z: n.z + (Math.random() - 0.5) * n.r * 2, vx: (Math.random() - 0.5) * 2, vy: 1.5 + Math.random() * 2, vz: (Math.random() - 0.5) * 2, max: 0.9, size: 0.6, grow: 1.2, r: 0.93, g: 0.97, b: 1, a: 0.6, grav: 6 });
      }
    }
    // 突き上げの溜め: 泡が湧く
    if (m.state === 'riseWarn' && Math.random() < 0.9) {
      const a = Math.random() * Math.PI * 2, d = Math.random() * 6;
      this.particles.add({ x: m.ax + Math.cos(a) * d, y: 0, z: m.az + Math.sin(a) * d, max: 1.1, size: 0.5 + Math.random() * 0.4, grow: 0.6, r: 0.95, g: 1, b: 1, a: 0.8, float: true });
    }
    // 刺さった槍
    this.stuck = this.stuck.filter((s) => {
      const n = this.renderNodes[s.node];
      if (!n || t > s.until) { this.scene.remove(s.mesh); return false; }
      s.mesh.position.set(n.x + s.off.x, n.y + s.off.y, n.z + s.off.z);
      return true;
    });
  }

  private updateShots(dt: number): void {
    const sim = this.sim, live = new Set<number>();
    let spear: { x: number; y: number; z: number; vx: number; vz: number } | null = null;
    for (const s of sim.shots) {
      if (s.done || sim.tick < s.born) continue;
      live.add(s.id);
      if (s.kind === 'cannon') {
        let m = this.balls.get(s.id);
        if (!m) { m = new Mesh(this.ballGeo, this.ballMat); this.scene.add(m); this.balls.set(s.id, m); }
        m.position.set(s.x, s.y, s.z);
        if (Math.random() < 0.7) this.particles.add({ x: s.x, y: s.y, z: s.z, max: 0.6, size: 0.4, grow: 1, r: 0.8, g: 0.8, b: 0.78, a: 0.35 });
      } else if (s.kind === 'spear') spear = s;
      else {
        let m = this.barrelGhost.get(s.id);
        if (!m) { m = this.ship.barrels[0]!.clone(); m.visible = true; this.scene.add(m); this.barrelGhost.set(s.id, m); }
        m.position.set(s.x, Math.max(s.y, -1.2) + waveHeight(s.x, s.z, this.time) * (s.y > 0 ? 1 : 0.5), s.z);
        m.rotation.z = Math.PI / 2;
        if (s.y < -0.5 && Math.random() < 0.4) this.particles.add({ x: s.x + (Math.random() - 0.5), y: 0, z: s.z + (Math.random() - 0.5), max: 0.8, size: 0.35, r: 0.95, g: 1, b: 1, a: 0.7, float: true });
      }
    }
    for (const [id, m] of this.balls) if (!live.has(id)) { this.scene.remove(m); this.balls.delete(id); }
    for (const [id, m] of this.barrelGhost) if (!live.has(id)) { this.scene.remove(m); this.barrelGhost.delete(id); }
    this.flyingSpear.visible = !!spear;
    this.rope.visible = !!spear;
    if (spear) {
      this.flyingSpear.position.set(spear.x, spear.y, spear.z);
      this.flyingSpear.rotation.set(0, Math.atan2(spear.vx, spear.vz), 0);
      const bow = this.ship.spear.getWorldPosition(new Vector3());
      (this.rope.geometry as BufferGeometry).setFromPoints([bow, this.flyingSpear.position.clone()]);
    }
    void dt;
  }

  private updateWarnings(): void {
    const m = this.sim.mon, s = this.sim.ship, A = this.sim.mdef.attacks, t = this.time;
    const pulse = 0.45 + 0.3 * Math.sin(t * 14);
    const ring = (mesh: Mesh, x: number, z: number, r: number, op: number): void => {
      mesh.visible = true;
      mesh.position.set(x, waveHeight(x, z, t) + 0.3, z);
      mesh.scale.setScalar(r);
      (mesh.material as MeshBasicMaterial).opacity = op;
    };
    this.warnRing.visible = this.warnRing2.visible = this.warnLine.visible = false;
    const st = m.state;
    if (st === 'riseWarn') ring(this.warnRing, m.ax, m.az, A.rise.radius + 2.5, pulse);
    else if (st === 'tailWind') ring(this.warnRing, m.ax, m.az, A.tail.radius, pulse);
    else if (st === 'whirlWind' || st === 'whirl') {
      ring(this.warnRing2, m.ax, m.az, A.whirl.radius, st === 'whirlWind' ? pulse : 0.25);
      ring(this.warnRing, m.ax, m.az, A.whirl.core, st === 'whirlWind' ? pulse : 0.45);
    } else if (st === 'jetWind' || st === 'jet' || st === 'chargeWind') {
      const len = st === 'chargeWind' ? A.charge.speed * A.charge.dashSec : m.parts.head?.broken ? A.jet.brokenRange : A.jet.range;
      const width = st === 'chargeWind' ? 5 : A.jet.width + 1;
      const yaw = st === 'chargeWind' && m.t < m.len * 0.6 ? m.yaw : m.ayaw;
      const L = this.warnLine;
      L.visible = true;
      L.position.set(m.x, 0.6, m.z);
      L.rotation.set(0, yaw, 0);
      L.scale.set(width, 1, len);
      (L.material as MeshBasicMaterial).opacity = st === 'jet' ? 0.75 : pulse;
      (L.material as MeshBasicMaterial).color.setHex(st === 'jet' ? 0x9fe8ff : 0xff3b2f);
      if (st === 'jet') {
        // 水流（白い粒の帯）
        const f = { x: Math.sin(m.ayaw), z: Math.cos(m.ayaw) };
        for (let i = 0; i < 10; i++) {
          const d = Math.random() * len;
          this.particles.add({ x: m.x + f.x * d + (Math.random() - 0.5) * 2, y: 1.6 + Math.random() * 1.6, z: m.z + f.z * d + (Math.random() - 0.5) * 2, vx: f.x * 20, vy: 0, vz: f.z * 20, max: 0.4, size: 1.2, grow: 1.5, r: 0.85, g: 0.95, b: 1, a: 0.7 });
        }
      }
    }
    // 大砲の狙い（射角に入っている時、相手の上に黄色い輪）
    const side = this.sim.cannonSide();
    const tgt = this.sim.cannonTarget(side);
    this.aimMarker.visible = !!tgt && !this.sim.result;
    if (tgt) {
      this.aimMarker.position.set(tgt.x, Math.max(tgt.y, 0) + 0.4, tgt.z);
      this.aimMarker.scale.setScalar(tgt.r * 0.9);
      (this.aimMarker.material as MeshBasicMaterial).color.setHex(this.sim.tick >= s.cannonAt[side < 0 ? 0 : 1] ? 0xffe08a : 0x8a7a55);
    }
  }

  private updateOcean(sx: number, sz: number, syaw: number): void {
    const u = this.oceanMat.uniforms;
    u.uTime!.value = this.time;
    const snap = 5;
    this.ocean.position.set(Math.round(this.camera.position.x / snap) * snap, 0, Math.round(this.camera.position.z / snap) * snap);
    const body = u.uBody!.value as { x: number; y: number; z: number; w: number }[];
    const ns = this.renderNodes;
    const n = Math.min(16, ns.length);
    for (let i = 0; i < n; i++) { const p = ns[i]!; body[i]!.x = p.x; body[i]!.y = p.z; body[i]!.z = this.sim.mon.state === 'dead' ? 0 : p.y; body[i]!.w = p.r; }
    u.uBodyN!.value = n;
    const ship = u.uShip!.value as { x: number; y: number; z: number; w: number };
    ship.x = sx; ship.y = sz; ship.z = syaw; ship.w = Math.abs(this.sim.ship.speed);
    const m = this.sim.mon;
    const wh = u.uWhirl!.value as { x: number; y: number; z: number; w: number };
    const want = m.state === 'whirl' ? 1 : m.state === 'whirlWind' ? Math.min(1, m.t / m.len) * 0.4 : 0;
    wh.w += (want - wh.w) * 0.05;
    wh.x = m.ax; wh.y = m.az; wh.z = this.sim.mdef.attacks.whirl.radius;
    this.sky.position.copy(this.camera.position);
    this.sun.position.set(sx + 40, 60, sz + 70);
    this.sun.target.position.set(sx, 0, sz);
  }

  private updateFx(dt: number): void {
    this.fx = this.fx.filter((f) => {
      f.t += dt;
      const u = f.t / f.max;
      if (u >= 1) { this.scene.remove(f.mesh); f.mesh.geometry.dispose(); (f.mesh.material as MeshBasicMaterial).dispose(); return false; }
      const mat = f.mesh.material as MeshBasicMaterial;
      if (f.kind === 'ring') { f.mesh.scale.setScalar(1 + f.grow * Math.sqrt(u)); mat.opacity = 0.8 * (1 - u); }
      else { f.mesh.scale.set(1 + u * 1.2, 14 * Math.sin(Math.min(1, u * 1.6) * Math.PI * 0.5) * (1 - u * 0.4), 1 + u * 1.2); mat.opacity = 0.75 * (1 - u); }
      return true;
    });
  }

  private updateCamera(sx: number, sz: number, syaw: number, dt: number): void {
    const m = this.sim.mon;
    let want = syaw;
    if (this.focus && m.state !== 'dead' && m.noticed) {
      // 船の向きと、相手の向きの間（相手が画面の上の方に入る）
      const toMon = Math.atan2(m.x - sx, m.z - sz);
      let d = toMon - syaw;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      want = syaw + d * 0.75;
    }
    want += this.yawOffset;
    let d = want - this.camYaw;
    while (d > Math.PI) d -= Math.PI * 2;
    while (d < -Math.PI) d += Math.PI * 2;
    this.camYaw += d * Math.min(1, dt * 2.2);
    this.yawOffset *= Math.max(0, 1 - dt * 0.25);
    const dist = 30, height = 12.5 + this.pitchOffset;
    const target = new Vector3(sx - Math.sin(this.camYaw) * dist, height, sz - Math.cos(this.camYaw) * dist);
    this.camPos.lerp(target, Math.min(1, dt * 4));
    // 岩の小島の中へ入らない（小島の半径の 1.35 倍の外へ押し出す）
    for (const isl of ISLETS) {
      const dx = this.camPos.x - isl.x, dz = this.camPos.z - isl.z;
      const d = Math.hypot(dx, dz), min = isl.r * 1.35;
      if (d < min && d > 0.01) { this.camPos.x = isl.x + (dx / d) * min; this.camPos.z = isl.z + (dz / d) * min; }
    }
    const look = new Vector3(sx + Math.sin(this.camYaw) * 14, 3, sz + Math.cos(this.camYaw) * 14);
    this.camLook.lerp(look, Math.min(1, dt * 5));
    this.shake = Math.max(0, this.shake - dt * 1.8);
    const k = this.shake * this.shake;
    this.camera.position.set(this.camPos.x + (Math.random() - 0.5) * k, Math.max(waveHeight(this.camPos.x, this.camPos.z, this.time) + 2, this.camPos.y + (Math.random() - 0.5) * k), this.camPos.z + (Math.random() - 0.5) * k);
    this.camera.lookAt(this.camLook);
  }

  dispose(): void {
    this.disposed = true;
    this.scene.traverse((o) => {
      if (o instanceof Mesh || o instanceof Line || o instanceof Points) {
        o.geometry.dispose();
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const mt of mats) {
          for (const v of Object.values(mt)) if (v && typeof v === 'object' && 'isTexture' in v) (v as unknown as { dispose(): void }).dispose();
          mt.dispose();
        }
      }
    });
  }
}

/** 水面より上に出ている節があるか（HUD の「潜航中」） */
export const surfaced = (sim: NavalSim): boolean => sim.mon.nodes.some((n) => n.y > EXPOSED_Y);
