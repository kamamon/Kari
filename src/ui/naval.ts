// 海戦の画面（v0.114.0。D-223。docs/spec.md の 49.6）: 漁師ハマトとの会話・出航・船の操作（タッチとキーボード）・HUD・結果と報酬の保存。
// simulation（src/game/naval.ts）へは、毎 tick の入力だけを渡す。描画は src/render/navalView.ts。
import type { WebGLRenderer } from 'three';
import type { AudioSystem } from '../core/audio';
import type { Content } from '../data/schemas';
import { navalHuntUnlocked, rankFinalQuests, rollNavalRewards, type NavalHuntDef } from '../data/naval';
import { IDLE_INPUT, NAVAL_TPS, NavalSim, type NavalInput, type NavalResult } from '../game/naval';
import { NavalView, surfaced } from '../render/navalView';
import type { SaveManager } from '../save/saveManager';

export interface NavalHost {
  readonly content: Content;
  readonly save: SaveManager;
  readonly audio: AudioSystem;
  renderer(): WebGLRenderer;
  /** 里の操作と HUD を隠す（true）・戻す（false） */
  setHubHidden(hidden: boolean): void;
  /** 海から里へ戻った */
  backToHub(): void;
  /** 報酬を保存した後（物語の報告などを、里で出すため） */
  afterSettle(before: Readonly<Record<string, number>>): void;
}

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
const mmss = (sec: number): string => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')}`;
const RESULT_TITLE: Record<NavalResult, string> = { success: '狩猟成功', fail: '船が大破した', timeout: '時間切れ', retire: '帰港した' };

export class NavalMode {
  readonly root: HTMLElement;
  private dialog: HTMLElement;
  private hud: HTMLElement;
  private result: HTMLElement;
  private sim: NavalSim | null = null;
  private view: NavalView | null = null;
  private hunt: NavalHuntDef | null = null;
  private seed = 1;
  private acc = 0;
  private runId = '';
  // 入力
  private keys = new Set<string>();
  private pressed = new Set<string>();
  private stick = { id: -1, ox: 0, oy: 0, x: 0, y: 0, flick: 0 };
  private look = { id: -1, x: 0, y: 0 };
  private btnHeld = new Set<string>();
  // HUD の部品
  private hull!: HTMLElement;
  private hullText!: HTMLElement;
  private repairText!: HTMLElement;
  private gearCells: HTMLElement[] = [];
  private timer!: HTMLElement;
  private status!: HTMLElement;
  private notice!: HTMLElement;
  private noticeUntil = 0;
  private arrow!: HTMLElement;
  private knob!: HTMLElement;
  private stickBase!: HTMLElement;
  private btns = new Map<string, { el: HTMLButtonElement; ring: HTMLElement; sub: HTMLElement }>();
  private focusBtn!: HTMLButtonElement;
  private retireAsk = false;
  private ended = false;
  private onKeyDown = (e: KeyboardEvent): void => this.key(e, true);
  private onKeyUp = (e: KeyboardEvent): void => this.key(e, false);

  constructor(parent: HTMLElement, private host: NavalHost) {
    this.root = el('div', 'naval');
    this.root.hidden = true;
    this.dialog = el('div', 'naval-dialog');
    this.dialog.hidden = true;
    this.hud = el('div', 'naval-hud');
    this.hud.hidden = true;
    this.result = el('div', 'naval-result');
    this.result.hidden = true;
    this.root.append(this.hud, this.dialog, this.result);
    parent.appendChild(this.root);
    this.buildHud();
  }

  /** 会話か海の画面が出ている（里の操作を止める） */
  get open(): boolean {
    return !this.root.hidden;
  }
  /** 海に出ている（里の描画と simulation を止める） */
  get atSea(): boolean {
    return this.sim !== null;
  }

  // ---------------------------------------------------------------- 漁師との会話
  openFisher(): void {
    const c = this.host.content, naval = c.naval;
    if (!naval) return;
    const doc = this.host.save.doc;
    const npc = (c.hub.npcs ?? []).find((n) => n.id === naval.fisherNpcId);
    this.dialog.replaceChildren();
    const card = el('div', 'naval-card');
    const head = el('header', 'naval-card-head');
    head.append(el('span', 'naval-face', '🎣'), el('b', undefined, npc?.name ?? '漁師'));
    card.appendChild(head);
    const open = naval.hunts.filter((h) => navalHuntUnlocked(doc, c, h));
    if (open.length === 0) {
      const first = naval.hunts[0];
      const finals = first ? rankFinalQuests(c, first.unlock.rankCleared) : [];
      const rankName = first ? c.ranks.get(first.unlock.rankCleared)?.name ?? '' : '';
      card.appendChild(el('p', 'naval-talk', `沖の漁場が荒れててな。船は出せるが、陸の獣を一通り狩れる腕がなきゃ、海の主の相手は無理だ。${rankName}の最後の緊急の依頼を片付けたら、また来な。`));
      const ul = el('ul', 'naval-todo');
      for (const q of finals) {
        const done = (doc.progress.questClears[q.id] ?? 0) > 0;
        const li = el('li', done ? 'done' : '', `${done ? '✔' : '・'} ${q.name}`);
        ul.appendChild(li);
      }
      card.appendChild(ul);
    } else {
      card.appendChild(el('p', 'naval-talk', '来たか。船の支度はできてる。海の上じゃ武器は振れねえ。船の大砲と舳先の槍、艫の爆雷で仕留めるんだ。'));
      const list = el('div', 'naval-hunts');
      for (const h of open) {
        const m = naval.monsters.find((x) => x.id === h.monsterId)!;
        const clears = doc.progress.questClears[h.id] ?? 0;
        const item = el('article', 'naval-hunt');
        item.append(el('h3', undefined, h.name), el('p', 'naval-target', `標的: ${m.title}${m.name}　制限 ${Math.round(h.timeLimitSec / 60)} 分　報酬 ${h.rewards.money} G と素材${clears ? `　達成 ${clears} 回` : ''}`), el('p', 'naval-text', h.text));
        const go = el('button', 'naval-go', '出航する');
        go.addEventListener('click', () => this.depart(h));
        item.appendChild(go);
        list.appendChild(item);
      }
      card.appendChild(list);
      const later = naval.hunts.length < c.ranks.size - 1;
      if (later) card.appendChild(el('p', 'naval-note', '級を上げるたびに、沖に新しい海の主が現れるらしい。'));
      const help = el('details', 'naval-help');
      help.append(el('summary', undefined, '船の操り方'));
      help.appendChild(el('p', undefined, '左の舵: 左右で舵を切る。上・下へはじくか ▲▼ で速さの段（後進・停止・微速・半速・全速）。右の画面をなぞると視点を回す。'));
      help.appendChild(el('p', undefined, '大砲: 相手のいる側の舷から 3 発。横腹を向けて、黄色い輪が出ている時が狙い時。左右で別に装填する。'));
      help.appendChild(el('p', undefined, '槍: 舳先から正面へ 1 本。重いが装填が長い。突進の溜めや突進の最中に当てると、相手は気絶する。'));
      help.appendChild(el('p', undefined, '爆雷: 艫から落とし、少し沈んでから爆ぜる。潜っている相手によく効く。泡の上で構えている所に当てると浮き上がる。止まっていると自分の船も傷む。'));
      help.appendChild(el('p', undefined, '赤い輪・赤い筋は攻撃の予告。泡が立ったら全速で抜ける。修理は 2 回まで（その間は止まる）。'));
      help.appendChild(el('p', undefined, 'キーボード: A/D 舵・W/S 速さ・J 大砲・K 槍・L 爆雷・R 修理・C 視点・Esc 帰港。'));
      card.appendChild(help);
    }
    const close = el('button', 'naval-close', 'やめる');
    close.addEventListener('click', () => this.closeFisher());
    card.appendChild(close);
    this.dialog.appendChild(card);
    this.dialog.hidden = false;
    this.root.hidden = false;
    this.host.audio.play('ui');
  }

  closeFisher(): void {
    this.dialog.hidden = true;
    if (!this.sim) this.root.hidden = true;
  }

  // ---------------------------------------------------------------- 出航と帰港
  private depart(h: NavalHuntDef): void {
    const naval = this.host.content.naval!;
    this.hunt = h;
    this.seed = (Date.now() ^ Math.floor(Math.random() * 0x7fffffff)) >>> 0;
    this.runId = `naval-${this.seed.toString(36)}-${Date.now().toString(36)}`;
    this.sim = new NavalSim({ def: naval, huntId: h.id, seed: this.seed });
    this.view = new NavalView(this.host.renderer(), this.sim);
    this.view.onSound = (id, k) => void this.host.audio.play(id, k);
    this.acc = 0;
    this.ended = false;
    this.retireAsk = false;
    this.dialog.hidden = true;
    this.result.hidden = true;
    this.hud.hidden = false;
    this.root.hidden = false;
    this.root.classList.add('at-sea');
    this.host.setHubHidden(true);
    this.host.audio.setHubMusic(false);
    this.host.audio.setAmbience({ water: 0.9, forge: 0, wind: 0.55 });
    window.addEventListener('keydown', this.onKeyDown);
    window.addEventListener('keyup', this.onKeyUp);
    this.say('出航！ 沖の渦を目指せ', 3);
    this.host.audio.play('bell_far');
  }

  private leave(): void {
    window.removeEventListener('keydown', this.onKeyDown);
    window.removeEventListener('keyup', this.onKeyUp);
    this.view?.dispose();
    this.view = null;
    this.sim = null;
    this.hunt = null;
    this.keys.clear();
    this.pressed.clear();
    this.btnHeld.clear();
    this.root.classList.remove('at-sea');
    this.root.hidden = true;
    this.hud.hidden = true;
    this.result.hidden = true;
    this.host.setHubHidden(false);
    this.host.backToHub();
  }

  resize(): void {
    this.view?.resize();
  }

  // ---------------------------------------------------------------- 毎フレーム
  frame(dt: number, paused: boolean): void {
    const sim = this.sim, view = this.view;
    if (!sim || !view) return;
    if (!paused && !this.ended) {
      this.acc += Math.min(0.25, dt);
      let n = 0;
      while (this.acc >= 1 / NAVAL_TPS && n < 10) {
        this.acc -= 1 / NAVAL_TPS;
        n++;
        sim.step(this.input());
        const events = sim.drainEvents();
        if (events.length) {
          view.handleEvents(events);
          for (const e of events) {
            if (e.kind === 'notice') this.say(e.text, 1.6);
            else if (e.kind === 'break') this.say(`部位破壊: ${e.name}`, 2.4);
            else if (e.kind === 'rage') this.say(`${sim.mdef.name}が怒っている！`, 2);
            else if (e.kind === 'warn' && e.attack === 'rise') this.say('船の下に泡が立っている！ 全速で抜けろ', 1.8);
            else if (e.kind === 'warn' && e.attack === 'whirl') this.say('渦が巻き始めた！ 芯から離れろ', 2);
            else if (e.kind === 'stun') this.say('気絶した！ 畳みかけろ', 2);
            else if (e.kind === 'shipHit' && e.damage >= 40) this.say(e.cause, 1.4);
            else if (e.kind === 'repair') this.say('応急修理が済んだ', 1.6);
            else if (e.kind === 'roar' && sim.tick < 40 * NAVAL_TPS) this.say(`${sim.mdef.title}${sim.mdef.name}が姿を現した！`, 2.4);
          }
        }
        if (sim.result && sim.tick >= sim.endTick) { this.finish(sim.result); break; }
      }
      if (n >= 10) this.acc = 0;
    }
    view.render(paused ? 1 : Math.min(1, this.acc * NAVAL_TPS), paused ? 0 : dt);
    this.updateHud();
  }

  private input(): NavalInput {
    const k = this.keys, p = this.pressed;
    let rudder = 0;
    if (k.has('KeyA') || k.has('ArrowLeft')) rudder -= 1;
    if (k.has('KeyD') || k.has('ArrowRight')) rudder += 1;
    if (this.stick.id >= 0) rudder = Math.max(-1, Math.min(1, this.stick.x));
    let throttle: -1 | 0 | 1 = 0;
    if (p.has('KeyW') || p.has('ArrowUp') || p.has('up')) throttle = 1;
    if (p.has('KeyS') || p.has('ArrowDown') || p.has('down')) throttle = -1;
    if (this.stick.flick) { throttle = this.stick.flick as -1 | 1; this.stick.flick = 0; }
    const i: NavalInput = {
      ...IDLE_INPUT, rudder, throttle,
      cannon: p.has('KeyJ') || p.has('Space') || p.has('cannon'),
      harpoon: p.has('KeyK') || p.has('spear'),
      charge: p.has('KeyL') || p.has('charge'),
      repair: p.has('KeyR') || p.has('repair'),
      retire: p.has('retire'),
    };
    p.clear();
    return i;
  }

  private key(e: KeyboardEvent, down: boolean): void {
    if (!this.sim || this.ended) return;
    const code = e.code;
    if (['KeyA', 'KeyD', 'KeyW', 'KeyS', 'KeyJ', 'KeyK', 'KeyL', 'KeyR', 'KeyC', 'Space', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Escape'].includes(code)) e.preventDefault();
    if (down) {
      if (!this.keys.has(code)) this.pressed.add(code);
      this.keys.add(code);
      if (code === 'KeyC') this.toggleFocus();
      if (code === 'Escape') this.askRetire();
    } else this.keys.delete(code);
  }

  private say(text: string, sec: number): void {
    this.notice.textContent = text;
    this.notice.classList.add('show');
    this.noticeUntil = performance.now() + sec * 1000;
  }

  private toggleFocus(): void {
    if (!this.view) return;
    this.view.focus = !this.view.focus;
    this.focusBtn.classList.toggle('on', this.view.focus);
    this.say(this.view.focus ? '視点: 相手を捉える' : '視点: 船の後ろ', 1.2);
  }

  private askRetire(): void {
    if (!this.sim || this.ended) return;
    if (this.retireAsk) { this.pressed.add('retire'); this.retireAsk = false; return; }
    this.retireAsk = true;
    this.say('もう一度押すと帰港する（報酬なし）', 2.5);
    setTimeout(() => { this.retireAsk = false; }, 2600);
  }

  // ---------------------------------------------------------------- HUD とタッチ
  private buildHud(): void {
    const h = this.hud;
    const tl = el('div', 'naval-tl');
    const hullBox = el('div', 'naval-hull');
    hullBox.append(el('span', 'naval-label', '船体'));
    const bar = el('div', 'naval-bar');
    this.hull = el('div', 'naval-bar-fill');
    bar.appendChild(this.hull);
    this.hullText = el('span', 'naval-hull-num');
    this.repairText = el('span', 'naval-repair');
    hullBox.append(bar, this.hullText, this.repairText);
    tl.appendChild(hullBox);
    const gear = el('div', 'naval-gear');
    const up = el('button', 'naval-gear-btn', '▲');
    const down = el('button', 'naval-gear-btn', '▼');
    const cells = el('div', 'naval-gear-cells');
    for (const name of ['全速', '半速', '微速', '停止', '後進']) {
      const c = el('span', 'naval-gear-cell', name);
      cells.appendChild(c);
      this.gearCells.unshift(c);
    }
    this.press(up, 'up');
    this.press(down, 'down');
    gear.append(up, cells, down);
    tl.appendChild(gear);
    h.appendChild(tl);
    const tc = el('div', 'naval-tc');
    this.timer = el('div', 'naval-timer');
    this.status = el('div', 'naval-status');
    tc.append(this.timer, this.status);
    h.appendChild(tc);
    const tr = el('div', 'naval-tr');
    this.focusBtn = el('button', 'naval-small on', '視点');
    this.focusBtn.addEventListener('click', () => this.toggleFocus());
    const retire = el('button', 'naval-small', '帰港');
    retire.addEventListener('click', () => this.askRetire());
    tr.append(this.focusBtn, retire);
    h.appendChild(tr);
    this.notice = el('div', 'naval-notice');
    h.appendChild(this.notice);
    this.arrow = el('div', 'naval-arrow', '➤');
    h.appendChild(this.arrow);
    // 舵（左のスティック）
    this.stickBase = el('div', 'naval-stick');
    this.knob = el('div', 'naval-knob');
    this.stickBase.append(el('span', 'naval-stick-l', '◀ 舵 ▶'), this.knob);
    h.appendChild(this.stickBase);
    // 右のボタン
    const pad = el('div', 'naval-pad');
    for (const [name, label, cls] of [['cannon', '大砲', 'nbs-big'], ['spear', '槍', 'nbs-mid'], ['charge', '爆雷', 'nbs-mid'], ['repair', '修理', 'nbs-small']] as const) {
      const b = el('button', `naval-btn ${cls} nb-${name}`);
      const ring = el('span', 'naval-ring');
      const sub = el('small', 'naval-sub');
      b.append(ring, el('b', undefined, label), sub);
      this.press(b, name);
      pad.appendChild(b);
      this.btns.set(name, { el: b, ring, sub });
    }
    h.appendChild(pad);
    // 指の入力（舵のスティックと、右の画面の視点）
    h.addEventListener('pointerdown', (e) => this.pointerDown(e));
    h.addEventListener('pointermove', (e) => this.pointerMove(e));
    const upHandler = (e: PointerEvent): void => this.pointerUp(e);
    h.addEventListener('pointerup', upHandler);
    h.addEventListener('pointercancel', upHandler);
    h.addEventListener('lostpointercapture', upHandler);
  }

  private press(b: HTMLButtonElement, name: string): void {
    b.type = 'button';
    b.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (this.ended) return;
      this.pressed.add(name);
      b.classList.add('down');
    });
    const off = (): void => b.classList.remove('down');
    b.addEventListener('pointerup', off);
    b.addEventListener('pointercancel', off);
    b.addEventListener('pointerleave', off);
    b.addEventListener('click', (e) => e.preventDefault());
  }

  private pointerDown(e: PointerEvent): void {
    if (!this.sim || this.ended) return;
    const w = window.innerWidth;
    if (e.clientX < w * 0.42 && this.stick.id < 0) {
      this.stick = { id: e.pointerId, ox: e.clientX, oy: e.clientY, x: 0, y: 0, flick: 0 };
      this.stickBase.style.left = `${e.clientX - 60}px`;
      this.stickBase.style.top = `${e.clientY - 60}px`;
      this.stickBase.classList.add('live');
    } else if (this.look.id < 0) this.look = { id: e.pointerId, x: e.clientX, y: e.clientY };
    else return;
    (e.target as HTMLElement).setPointerCapture?.(e.pointerId);
  }

  private pointerMove(e: PointerEvent): void {
    if (e.pointerId === this.stick.id) {
      const dx = e.clientX - this.stick.ox, dy = e.clientY - this.stick.oy;
      this.stick.x = Math.max(-1, Math.min(1, dx / 52));
      const ny = Math.max(-1, Math.min(1, dy / 52));
      // 上・下へはじくと速さの段が 1 つ変わる（戻すまで 1 回だけ）
      if (Math.abs(ny) > 0.75 && Math.abs(this.stick.y) <= 0.75) this.stick.flick = ny < 0 ? 1 : -1;
      this.stick.y = ny;
      this.knob.style.transform = `translate(${this.stick.x * 44}px, ${ny * 44}px)`;
    } else if (e.pointerId === this.look.id && this.view) {
      this.view.yawOffset -= (e.clientX - this.look.x) * 0.006;
      this.view.pitchOffset = Math.max(-6, Math.min(16, this.view.pitchOffset + (e.clientY - this.look.y) * 0.05));
      this.look.x = e.clientX;
      this.look.y = e.clientY;
    }
  }

  private pointerUp(e: PointerEvent): void {
    if (e.pointerId === this.stick.id) {
      this.stick = { id: -1, ox: 0, oy: 0, x: 0, y: 0, flick: 0 };
      this.knob.style.transform = '';
      this.stickBase.classList.remove('live');
      this.stickBase.style.left = '';
      this.stickBase.style.top = '';
    } else if (e.pointerId === this.look.id) this.look = { id: -1, x: 0, y: 0 };
  }

  private updateHud(): void {
    const sim = this.sim, view = this.view;
    if (!sim || !view) return;
    const s = sim.ship, t = sim.tune;
    const k = s.hull / s.maxHull;
    this.hull.style.width = `${(k * 100).toFixed(1)}%`;
    this.hull.classList.toggle('low', k < 0.3);
    this.hullText.textContent = `${Math.ceil(s.hull)}`;
    const repairing = sim.tick < s.repairUntil;
    this.repairText.textContent = repairing ? `修理中…` : `修理 ×${s.repairs}`;
    this.gearCells.forEach((c, i) => c.classList.toggle('on', i === s.gear));
    this.timer.textContent = `残り ${mmss(sim.timeLeft)}`;
    const m = sim.mon;
    const tags: string[] = [`${sim.mdef.title}${sim.mdef.name}`];
    if (!m.noticed) tags.push('まだ気づいていない');
    else if (m.state === 'dead') tags.push('討伐');
    else {
      if (!surfaced(sim)) tags.push('潜航中');
      if (m.state === 'stun') tags.push('気絶');
      if (m.enraged) tags.push('怒り');
      if (m.hp < m.maxHp * 0.2) tags.push('弱っている');
    }
    this.status.textContent = tags.join('　');
    // 装填の輪
    const ring = (name: string, readyAt: number, total: number, sub: string): void => {
      const b = this.btns.get(name)!;
      const left = Math.max(0, readyAt - sim.tick) / (total * NAVAL_TPS);
      b.ring.style.setProperty('--p', `${(1 - left) * 360}deg`);
      b.el.classList.toggle('ready', left <= 0);
      b.sub.textContent = sub;
    };
    const side = sim.cannonSide();
    const port = Math.max(0, s.cannonAt[0] - sim.tick), star = Math.max(0, s.cannonAt[1] - sim.tick);
    ring('cannon', s.cannonAt[side < 0 ? 0 : 1], t.cannon.reload, `${side < 0 ? '左舷' : '右舷'}　左${port ? '…' : '●'} 右${star ? '…' : '●'}`);
    this.btns.get('cannon')!.el.classList.toggle('aim', !!sim.cannonTarget(side));
    ring('spear', s.spearAt, t.harpoon.reload, sim.spearTarget() ? '正面に捉えた' : '');
    this.btns.get('spear')!.el.classList.toggle('aim', !!sim.spearTarget() && sim.tick >= s.spearAt);
    ring('charge', s.chargeAt, t.charge.interval, `残り ${s.charges}`);
    ring('repair', repairing ? s.repairUntil : 0, t.repair.seconds, `×${s.repairs}`);
    if (this.noticeUntil && performance.now() > this.noticeUntil) { this.notice.classList.remove('show'); this.noticeUntil = 0; }
    const off = view.offscreen();
    this.arrow.hidden = !off || !m.noticed;
    if (off) {
      this.arrow.style.left = `${(off.x * 0.5 + 0.5) * 100}%`;
      this.arrow.style.top = `${(-off.y * 0.5 + 0.5) * 100}%`;
      this.arrow.style.transform = `translate(-50%, -50%) rotate(${-off.angle}rad)`;
    }
  }

  // ---------------------------------------------------------------- 結果
  private finish(r: NavalResult): void {
    if (this.ended || !this.sim || !this.hunt) return;
    this.ended = true;
    const sim = this.sim, hunt = this.hunt, c = this.host.content;
    this.host.audio.play(r === 'success' ? 'hunt_clear' : r === 'retire' ? 'ui' : 'hunt_fail');
    this.result.replaceChildren();
    const card = el('div', 'naval-card naval-result-card');
    card.appendChild(el('h2', r === 'success' ? 'win' : 'lose', RESULT_TITLE[r]));
    const sec = sim.tick / NAVAL_TPS;
    const st = sim.stats;
    const lines = [
      `${hunt.name}　${mmss(sec)}`,
      `大砲 ${st.cannonHits} 発命中・槍 ${st.spearHits}・爆雷 ${st.chargeHits}　受けた傷 ${st.damageTaken}`,
      sim.broken.length ? `部位破壊: ${sim.broken.map((p) => sim.mdef.parts.find((x) => x.id === p)?.name ?? p).join('・')}` : '部位破壊: なし',
    ];
    for (const l of lines) card.appendChild(el('p', undefined, l));
    const saving = el('p', 'naval-saving');
    const back = el('button', 'naval-go', '里へ戻る');
    back.addEventListener('click', () => this.leave());
    if (r === 'success') {
      const reward = rollNavalRewards(hunt, sim.broken, this.seed);
      card.appendChild(el('h3', undefined, `報酬　${reward.money} G`));
      card.appendChild(el('p', 'naval-text', '漁師仲間が獲物を引き揚げて、獲れた分を分けてくれた。'));
      const ul = el('ul', 'naval-rewards');
      for (const s of reward.items) ul.appendChild(el('li', undefined, `${c.materials.get(s.itemId)?.name ?? s.itemId} ×${s.count}`));
      card.appendChild(ul);
      saving.textContent = '報酬を保存しています…';
      back.disabled = true;
      const before = { ...this.host.save.doc.progress.questClears };
      void this.host.save.settle({ runId: this.runId, questId: hunt.id, money: reward.money, items: reward.items, cleared: true }).then((res) => {
        back.disabled = false;
        if (res.ok) {
          saving.textContent = this.host.save.mode === 'persistent' ? '素材と通貨を持ち物に入れて、保存しました。' : '素材と通貨を持ち物に入れました（この端末では保存されません）。';
          this.host.afterSettle(before);
        } else {
          saving.textContent = `${res.message} 報酬は持ち物に入っていません。`;
          const retry = el('button', 'naval-close', 'もう一度保存する');
          retry.addEventListener('click', () => {
            retry.disabled = true;
            void this.host.save.settle({ runId: this.runId, questId: hunt.id, money: reward.money, items: reward.items, cleared: true }).then((r2) => {
              saving.textContent = r2.ok ? '保存しました。' : `${r2.message}`;
              retry.disabled = r2.ok;
              if (r2.ok) this.host.afterSettle(before);
            });
          });
          card.appendChild(retry);
        }
      });
    } else saving.textContent = r === 'retire' ? '報酬はありません。' : '船は漁師仲間が曳いて戻した。報酬はありません。';
    card.append(saving, back);
    this.result.appendChild(card);
    this.result.hidden = false;
  }
}
