// The flight: physics, creature abilities, world mechanics, friendly
// obstacles, scoring and drawing. Everything uses seconds and CSS pixels, so
// the game runs at the same speed on 60 Hz and 120 Hz screens.
import { prepCanvas, drawCreature } from './draw.js';
import { playSound } from './audio.js';
import { drawLayer, drawItem, drawItemCentered, itemSize, preloadWorld } from './worldart.js';

const COURSE = 3500;          // distance to the finish, in px
const BASE_SPEED = 180;       // px per second at 1x
const ITEM_COINS = 5, FRIEND_COINS = 60, HIDDEN_STAR_COINS = 15, RING_BONUS = 25;
const ITEMS = 30, FRIENDS = 3, HIDDEN_STARS = 6;
const FRIEND_KINDS = ['chick', 'bunny', 'turtle'];
const HUD_TOP = 104;          // play area starts below the HUD
const GROUND = 58;            // ground height at the bottom of the canvas

let S = null;                 // the running flight, or null
let raf = 0;

const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const $ = id => document.getElementById(id);

export function isFlying() { return !!S && !S.done; }

/**
 * Starts a flight. opts: { canvas, creature, world, onComplete(result) }
 */
export function startFlight({ canvas, creature, world, onComplete }) {
    stopFlight();
    preloadWorld(world.id);
    const st = creature.stats || {};
    S = {
        canvas, creature, world, onComplete, st,
        ctx: null, viewW: 0, viewH: 0,
        distance: 0, time: 0, done: false, paused: false, last: 0,
        speedMult: st.speed || 1, burst: 0,
        player: { x: 0, y: 0, vy: 0, spin: 0, invuln: 0, shield: !!st.shield, trail: [], trailT: 0 },
        pointer: { active: false, y: 0 },
        items: [], hidden: [], obstacles: [], friends: [], particles: [], texts: [],
        thermals: [], currents: [], pads: [], ringPaths: [],
        gust: { t: 0, phase: 'calm', dir: 1 },
        collected: 0, scatterLost: 0, combo: 0, comboT: 0,
        friendsHelped: 0, hiddenFound: 0, ringBonuses: 0, cheerBonus: 0, friendBonus: 0,
        lastCheer: 0,
    };
    resize();
    layoutCourse();
    S.player.x = Math.max(90, Math.min(140, S.viewW * 0.16));
    S.player.y = S.pointer.y = playTop() + (floorY() - playTop()) / 2;
    bindInput();
    window.addEventListener('resize', resize);
    updateHud(true);
    S.last = performance.now();
    raf = requestAnimationFrame(loop);
    exposeDebug();
}

export function stopFlight() {
    cancelAnimationFrame(raf);
    window.removeEventListener('resize', resize);
    if (S?.canvas) {
        const c = S.canvas;
        c.onpointerdown = c.onpointermove = c.onpointerup = c.onpointercancel = null;
    }
    S = null;
}

export function pauseFlight() { if (S) S.paused = true; }
export function resumeFlight() { if (S) { S.paused = false; S.last = performance.now(); S.pointer.active = false; } }

function resize() {
    if (!S) return;
    const parent = S.canvas.parentElement;
    S.viewW = parent.clientWidth;
    S.viewH = parent.clientHeight;
    // 2x is visually indistinguishable on 3x phones and draws ~44% fewer pixels
    S.ctx = prepCanvas(S.canvas, S.viewW, S.viewH, 2);
}

const playTop = () => HUD_TOP;
const floorY = () => S.viewH - GROUND;

// ---- input: canvas-relative pointer coordinates -------------------------

function canvasY(e) {
    const r = S.canvas.getBoundingClientRect();
    return (e.clientY - r.top) * (S.viewH / r.height);
}

function bindInput() {
    const c = S.canvas;
    c.onpointerdown = e => {
        if (!S || S.paused) return;
        try { c.setPointerCapture(e.pointerId); } catch { /* old browsers */ }
        S.pointer.active = true;
        S.pointer.y = canvasY(e);
        if (S.st.dart) { S.burst = 0.5; spawnBurst(S.player.x - 20, S.player.y, '#a5f3fc', 6); }
    };
    c.onpointermove = e => { if (S && S.pointer.active) S.pointer.y = canvasY(e); };
    c.onpointerup = c.onpointercancel = () => { if (S) S.pointer.active = false; };
}

// ---- course layout -------------------------------------------------------

function obstacleBox(kind, x, y) {
    const key = `${S.world.id}_${kind}`;
    const size = itemSize('obstacles', key) || { w: 60, h: kind === 'float' ? 60 : 110 };
    const scale = clamp((floorY() - playTop()) / 560, 0.62, 1.0);
    const w = size.w * scale, h = size.h * scale;
    let top;
    if (kind === 'ground') top = floorY() - h + 6;
    else if (kind === 'ceiling') top = playTop() - 30;
    else top = y - h / 2;
    // hitbox: the solid middle of the sprite, so near-misses feel fair
    const inset = kind === 'float' ? [0.16, 0.18, 0.16, 0.22] : kind === 'ceiling' ? [0.25, 0.0, 0.25, 0.12] : [0.24, 0.1, 0.24, 0.0];
    return { key, kind, x, top, w, h, hit: { l: w * inset[0], t: h * inset[1], r: w * inset[2], b: h * inset[3] } };
}

function layoutCourse() {
    const top = playTop(), floor = floorY(), span = floor - top;
    const mech = S.world.mechanic;

    // collectibles: in cave worlds some come in gem clusters inside passages
    const clusterAt = mech === 'caverns' ? [900, 1700, 2500] : [];
    let n = 0;
    for (const cx of clusterAt) {
        const cy = top + span * rand(0.35, 0.65);
        for (let k = 0; k < 4; k++) S.items.push(item(cx + k * 34, cy + Math.sin(k) * 24));
        n += 4;
    }
    const rest = ITEMS - n;
    for (let i = 0; i < rest; i++) {
        const x = 320 + i * ((COURSE - 500) / rest) + rand(0, 40);
        if (clusterAt.some(c => Math.abs(c - x) < 160)) { S.items.push(item(x + 170, top + span * rand(0.2, 0.8))); continue; }
        S.items.push(item(x, top + span * rand(0.12, 0.85)));
    }

    // obstacles
    for (let i = 0; i < 14; i++) {
        const x = 560 + i * 245 + rand(0, 50);
        if (mech === 'caverns') {
            if (i % 3 === 1) {        // a narrow passage: spike above, crystals below
                S.obstacles.push(obstacleBox('ceiling', x));
                S.obstacles.push(obstacleBox('ground', x));
            } else S.obstacles.push(obstacleBox(i % 2 ? 'ceiling' : 'ground', x));
        } else if (i % 2 === 0) S.obstacles.push(obstacleBox('ground', x));
        else S.obstacles.push(obstacleBox('float', x, top + span * rand(0.18, 0.5)));
    }

    // stranded friends wait on the ground (the turtle floats on its ring)
    for (let i = 0; i < FRIENDS; i++) {
        const kind = FRIEND_KINDS[i];
        const size = itemSize('props', `friend_${kind}_0`) || { w: 48, h: 48 };
        S.friends.push({ x: 820 + i * 1000, y: floor - size.h / 2 + 4, kind, helped: false, spotted: false, w: size.w, h: size.h });
    }

    if (S.world.dark) {
        for (let i = 0; i < HIDDEN_STARS; i++) {
            S.hidden.push({ x: 500 + i * 480 + rand(0, 120), y: top + span * rand(0.15, 0.7), got: false, alpha: 0 });
        }
    }

    if (mech === 'thermals') {
        const strength = S.world.id === 'volcano' ? 1.5 : 1;
        for (let i = 0; i < 6; i++) S.thermals.push({ x: 450 + i * 520 + rand(0, 80), w: 96, strength });
    }
    if (mech === 'currents') {
        for (let i = 0; i < 4; i++) {
            S.currents.push({ x: 500 + i * 780, len: 460, y: top + span * rand(0.25, 0.7), h: 110 });
        }
    }
    if (mech === 'bounce') {
        for (let i = 0; i < 6; i++) {
            const size = itemSize('props', 'marshmallow') || { w: 70, h: 44 };
            S.pads.push({ x: 600 + i * 500 + rand(0, 80), y: top + span * rand(0.55, 0.8), w: size.w, h: size.h, squash: 0 });
        }
    }
    if (mech === 'rings') {
        for (let p = 0; p < 3; p++) {
            const x0 = 700 + p * 1000, y0 = top + span * rand(0.3, 0.6), amp = span * 0.16;
            const rings = [];
            for (let k = 0; k < 5; k++) rings.push({ x: x0 + k * 120, y: clamp(y0 + Math.sin(k * 0.9) * amp, top + 50, floor - 60), state: 'open' });
            S.ringPaths.push({ rings, next: 0, broken: false, done: false });
        }
    }
}

function item(x, y) {
    return { x, y, got: false, vx: 0, vy: 0, scatter: false, ready: 0 };
}

// ---- main loop -----------------------------------------------------------

function loop(now) {
    if (!S) return;
    const dt = Math.min(0.05, (now - S.last) / 1000);
    S.last = now;
    if (!S.paused && !S.done) {
        update(dt);
        render();
    }
    raf = requestAnimationFrame(loop);
}

function update(dt) {
    const p = S.player, st = S.st, w = S.world;
    S.time += dt;

    // ---- forward speed
    S.burst = Math.max(0, S.burst - dt);
    let speed = BASE_SPEED * S.speedMult * (S.burst > 0 ? 1.6 : 1);
    const inCurrent = S.currents.find(c => p.x > c.x && p.x < c.x + c.len && Math.abs(p.y - c.y) < c.h / 2);
    if (inCurrent) speed *= 1.5;
    const dx = speed * dt;
    S.distance += dx;
    scroll(dx);

    // ---- vertical physics
    let gravity = 260 * (st.gravity || 1);
    if (w.lowGravity) gravity *= 0.5;
    if (w.mechanic === 'currents') gravity *= 0.45;
    if (S.pointer.active && p.spin <= 0) {
        // critically damped spring toward the finger: settles exactly on it
        const omega = 7 * (st.steer || 1) * (st.smooth ? 0.8 : 1);
        const target = clamp(S.pointer.y, playTop() + 16, floorY() - 18);
        p.vy += ((target - p.y) * omega * omega - 2 * omega * p.vy) * dt;
    } else if (st.hover && p.spin <= 0) {
        p.vy *= Math.exp(-8 * dt);                  // hummingbird: hold altitude
    } else {
        p.vy += gravity * dt;
        p.vy *= Math.exp(-(w.mechanic === 'currents' ? 2.4 : 1.4) * dt);
    }
    if (inCurrent) p.vy += (inCurrent.y - p.y) * 2.5 * dt;

    // world forces
    for (const t of S.thermals) {
        if (Math.abs(p.x - t.x) < t.w / 2) p.vy -= 520 * t.strength * dt;
    }
    updateGust(dt);
    if (S.gust.phase === 'gust') p.vy += S.gust.dir * (w.id === 'aurora' ? 300 : 420) * dt;

    p.y += p.vy * dt;
    const minY = playTop() + 16, maxY = floorY() - 18;
    if (p.y < minY) { p.y = minY; p.vy = Math.max(0, p.vy); }
    if (p.y > maxY) { p.y = maxY; p.vy = Math.min(0, p.vy); }

    p.spin = Math.max(0, p.spin - dt);
    p.invuln = Math.max(0, p.invuln - dt);

    // ---- abilities
    if (st.trail) {
        p.trailT -= dt;
        if (p.trailT <= 0) { p.trail.push({ x: p.x - 18, y: p.y + 4, age: 0 }); p.trailT = 0.025; }
        p.trail.forEach(t => { t.age += dt; });
        p.trail = p.trail.filter(t => t.age < 0.9);
    }

    // ---- collectibles
    const reach = 38 * (st.pickup || 1);
    for (const it of S.items) {
        if (it.got) continue;
        if (it.scatter) {
            it.ready = Math.max(0, it.ready - dt);
            it.vy += 300 * dt; it.vy *= Math.exp(-2 * dt); it.vx *= Math.exp(-3 * dt);
            it.x += it.vx * dt; it.y += it.vy * dt;
            it.y = Math.min(it.y, floorY() - 20);
            if (it.ready > 0) continue;
        }
        let d = Math.hypot(p.x - it.x, p.y - it.y);
        if (st.magnet && d < st.magnet && d > 1) {
            const pull = 420 * (1 - d / st.magnet) + 120;
            it.x += (p.x - it.x) / d * pull * dt;
            it.y += (p.y - it.y) / d * pull * dt;
            d = Math.hypot(p.x - it.x, p.y - it.y);
        }
        let hit = d < reach;
        if (!hit && st.trail) hit = p.trail.some(t => Math.hypot(t.x - it.x, t.y - it.y) < 30);
        if (hit) collect(it);
    }
    S.comboT = Math.max(0, S.comboT - dt);
    if (S.comboT === 0) S.combo = 0;

    // ---- hidden bonus stars (Luna's glow)
    for (const h of S.hidden) {
        if (h.got) continue;
        const d = Math.hypot(p.x - h.x, p.y - h.y);
        h.alpha = st.glow ? clamp(1 - (d - 120) / 90, 0, 1) : 0;
        if (h.alpha > 0.5 && d < 40) {
            h.got = true;
            S.hiddenFound++;
            playSound('reward');
            floatText(h.x, h.y - 20, `+${HIDDEN_STAR_COINS} hidden star!`, '#fde047');
            spawnBurst(h.x, h.y, '#fde047', 14);
        }
    }

    // ---- friends
    for (const f of S.friends) {
        if (!f.helped && st.finder && !f.spotted && f.x < S.viewW + 700) {
            f.spotted = true;
            playSound('chirp');
        }
        if (!f.helped && Math.hypot(p.x - f.x, p.y - f.y) < 58) {
            f.helped = true;
            S.friendsHelped++;
            if (st.friendBonus) S.friendBonus += st.friendBonus;
            playSound('friend');
            for (let k = 0; k < 6; k++) S.particles.push({ x: f.x, y: f.y - 20, vx: rand(-60, 60), vy: rand(-140, -60), life: 1.2, max: 1.2, kind: 'heart', size: rand(12, 18) });
            floatText(f.x, f.y - 40, st.friendBonus ? `Friend helped! +${st.friendBonus}` : 'Friend helped!', '#f472b6');
        }
    }

    // ---- obstacles
    if (p.invuln <= 0) {
        const r = 20 * (st.hitbox || 1);
        for (const o of S.obstacles) {
            const l = o.x + o.hit.l, rgt = o.x + o.w - o.hit.r, t = o.top + o.hit.t, b = o.top + o.h - o.hit.b;
            const cx = clamp(p.x, l, rgt), cy = clamp(p.y, t, b);
            if (Math.hypot(p.x - cx, p.y - cy) < r) { bump(o); break; }
        }
    }

    // ---- marshmallow pads
    for (const pad of S.pads) {
        pad.squash = Math.max(0, pad.squash - dt * 3);
        if (Math.abs(p.x - pad.x) < pad.w * 0.45 && p.y > pad.y - pad.h * 0.75 && p.y < pad.y + pad.h * 0.2 && p.vy > -200) {
            p.vy = -560;
            pad.squash = 1;
            playSound('boing');
            spawnBurst(pad.x, pad.y - pad.h / 2, '#fbcfe8', 8);
        }
    }

    // ---- star rings
    for (const path of S.ringPaths) {
        if (path.done || path.broken) continue;
        const ring = path.rings[path.next];
        if (!ring) continue;
        if (Math.abs(ring.x - p.x) < 14 && Math.abs(ring.y - p.y) < 34) {
            ring.state = 'passed';
            playSound('ring', path.next);
            path.next++;
            if (path.next === path.rings.length) {
                path.done = true;
                S.ringBonuses++;
                playSound('reward');
                floatText(p.x + 40, p.y - 30, `Ring bonus +${RING_BONUS}!`, '#fde047');
            }
        } else if (ring.x < p.x - 20) {
            path.broken = true;
            path.rings.forEach(rg => { if (rg.state === 'open') rg.state = 'missed'; });
        }
    }

    // ---- particles & floating text
    for (const pt of S.particles) { pt.life -= dt; pt.x += pt.vx * dt; pt.y += pt.vy * dt; pt.vy += (pt.kind === 'heart' ? -20 : 120) * dt; }
    S.particles = S.particles.filter(pt => pt.life > 0).slice(-220);
    for (const t of S.texts) { t.life -= dt; t.y -= 30 * dt; }
    S.texts = S.texts.filter(t => t.life > 0);

    updateHud();
    if (S.distance >= COURSE) finish();
}

function scroll(dx) {
    const move = o => { o.x -= dx; };
    S.items.forEach(move); S.hidden.forEach(move); S.obstacles.forEach(move); S.friends.forEach(move);
    S.thermals.forEach(move); S.currents.forEach(move); S.pads.forEach(move);
    S.ringPaths.forEach(pth => pth.rings.forEach(move));
    S.particles.forEach(move);
    S.player.trail.forEach(move);
}

function updateGust(dt) {
    if (S.world.mechanic !== 'gusts') return;
    const g = S.gust;
    g.t += dt;
    if (g.phase === 'calm' && g.t > 3.4) { g.phase = 'warn'; g.t = 0; g.dir = Math.random() < 0.5 ? -1 : 1; }
    else if (g.phase === 'warn' && g.t > 0.9) { g.phase = 'gust'; g.t = 0; playSound('soft'); }
    else if (g.phase === 'gust' && g.t > 1.3) { g.phase = 'calm'; g.t = 0; }
}

function collect(it) {
    it.got = true;
    S.collected++;
    S.combo++;
    S.comboT = 1.2;
    playSound('collect', S.combo - 1);
    spawnBurst(it.x, it.y, '#fef9c3', 5);
    if (S.st.cheer && Math.floor(S.collected / 10) > S.lastCheer) {
        S.lastCheer = Math.floor(S.collected / 10);
        S.cheerBonus += 10;
        floatText(it.x, it.y - 24, 'Sunny Cheer! +10', '#fde047');
    }
}

function bump(o) {
    const p = S.player;
    const below = p.y > o.top + o.h / 2;
    p.vy = below ? 240 : -260;
    if (p.shield) {
        p.shield = false;
        p.invuln = 0.8;
        playSound('puff');
        for (let k = 0; k < 14; k++) S.particles.push({ x: p.x, y: p.y, vx: rand(-120, 120), vy: rand(-120, 60), life: 0.8, max: 0.8, kind: 'smoke', size: rand(10, 22) });
        floatText(p.x, p.y - 40, 'Puff! Shield used', '#e2e8f0');
        return;
    }
    p.spin = 0.6;
    p.invuln = 0.8;
    playSound('bump');
    // drop 2-3 collected items back into the air so they can be caught again
    const drop = Math.min(S.collected, 2 + Math.floor(Math.random() * 2));
    for (let k = 0; k < drop; k++) {
        const it = item(p.x, p.y);
        it.scatter = true;
        it.ready = 0.5;
        it.vx = rand(60, 200);
        it.vy = rand(-260, -60);
        S.items.push(it);
    }
    S.collected -= drop;
    S.scatterLost += drop;
    S.combo = 0;
    if (drop) floatText(p.x, p.y - 40, `Oops! -${drop}`, '#fecaca');
}

function spawnBurst(x, y, color, n) {
    for (let k = 0; k < n; k++) {
        const a = Math.random() * Math.PI * 2, v = rand(40, 140);
        S.particles.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 0.5, max: 0.5, kind: 'spark', color, size: rand(2, 4) });
    }
}

function floatText(x, y, text, color) {
    S.texts.push({ x, y, text, color, life: 1.3 });
}

// ---- finish & scoring ----------------------------------------------------

/** 1-3 stars from items gathered and friends helped (60/40 weighting). */
export function starRating(itemsGot, itemsTotal, friends, friendsTotal) {
    const score = 0.6 * (itemsGot / itemsTotal) + 0.4 * (friends / friendsTotal);
    return score >= 0.8 ? 3 : score >= 0.45 ? 2 : 1;
}

function finish() {
    S.done = true;
    const items = Math.min(S.collected, ITEMS);
    const breakdown = [
        { label: `${S.world.nameCol} x${items}`, coins: items * ITEM_COINS },
        { label: `Friends helped x${S.friendsHelped}`, coins: S.friendsHelped * FRIEND_COINS },
    ];
    if (S.friendBonus) breakdown.push({ label: 'Friend Finder bonus', coins: S.friendBonus });
    if (S.cheerBonus) breakdown.push({ label: 'Sunny Cheer bonus', coins: S.cheerBonus });
    if (S.hiddenFound) breakdown.push({ label: `Hidden stars x${S.hiddenFound}`, coins: S.hiddenFound * HIDDEN_STAR_COINS });
    if (S.ringBonuses) breakdown.push({ label: `Star-ring paths x${S.ringBonuses}`, coins: S.ringBonuses * RING_BONUS });
    const result = {
        worldId: S.world.id,
        items, itemsTotal: ITEMS,
        friends: S.friendsHelped, friendsTotal: FRIENDS,
        stars: starRating(items, ITEMS, S.friendsHelped, FRIENDS),
        breakdown,
        coins: breakdown.reduce((a, b) => a + b.coins, 0),
    };
    playSound('fanfare');
    const cb = S.onComplete;
    cancelAnimationFrame(raf);
    cb?.(result);
}

// ---- HUD -------------------------------------------------------------------

let hudCache = {};
function updateHud(force) {
    const pct = Math.floor(Math.min(1, S.distance / COURSE) * 100);
    const vals = {
        pct, items: `${S.collected}/${ITEMS}`, friends: `${S.friendsHelped}/${FRIENDS}`,
        shield: S.player.shield,
    };
    if (force) hudCache = {};
    if (hudCache.pct !== vals.pct) {
        const fill = $('level-progress-fill'), lbl = $('level-progress-pct');
        if (fill) fill.style.width = `${pct}%`;
        if (lbl) lbl.textContent = `${pct}%`;
    }
    if (hudCache.items !== vals.items) { const el = $('hud-sparkle-count'); if (el) el.textContent = vals.items; }
    if (hudCache.friends !== vals.friends) { const el = $('hud-friend-count'); if (el) el.textContent = vals.friends; }
    hudCache = vals;
}

// ---- drawing ---------------------------------------------------------------

function render() {
    const { ctx, viewW: W, viewH: H, world: w } = S;
    if (!ctx) return;
    const floor = floorY();

    // sky
    const sky = ctx.createLinearGradient(0, 0, 0, H);
    sky.addColorStop(0, w.color);
    sky.addColorStop(1, w.sky2 || w.color);
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);

    // far + mid parallax layers (vector fallback while loading)
    if (drawLayer(ctx, w.id, 'far', S.distance, W, H, { groundY: floor }) === null) drawFallbackHills(ctx, W, floor);
    if (drawLayer(ctx, w.id, 'mid', S.distance, W, H, { top: 40, groundY: floor }) === null) drawFallbackClouds(ctx, W);

    drawMechanicsBack(ctx, W, H);

    for (const o of S.obstacles) if (o.kind !== 'float' && onScreen(o.x, o.w)) drawObstacle(ctx, o);

    // near ground layer sits in front of obstacle bases
    if (drawLayer(ctx, w.id, 'near', S.distance, W, H, { groundY: floor }) === null) {
        ctx.fillStyle = w.groundColor;
        ctx.fillRect(0, floor, W, H - floor);
    }

    for (const pad of S.pads) if (onScreen(pad.x - pad.w / 2, pad.w)) drawPad(ctx, pad);
    for (const o of S.obstacles) if (o.kind === 'float' && onScreen(o.x, o.w)) drawObstacle(ctx, o);
    drawRings(ctx);
    for (const f of S.friends) if (onScreen(f.x - 40, 80)) drawFriend(ctx, f);
    for (const it of S.items) if (!it.got && onScreen(it.x - 20, 40)) drawCollectible(ctx, it.x, it.y);
    for (const h of S.hidden) if (!h.got && h.alpha > 0.02) drawHidden(ctx, h);

    drawPlayer(ctx);
    drawParticles(ctx);
    if (w.dark) drawNight(ctx, W, H);
    drawFinder(ctx, W);
    drawGustWarning(ctx, W, H);
    for (const t of S.texts) {
        ctx.globalAlpha = clamp(t.life / 0.4, 0, 1);
        ctx.font = '700 16px Nunito, sans-serif';
        ctx.textAlign = 'center';
        ctx.lineWidth = 4;
        ctx.strokeStyle = 'rgba(30,27,75,.65)';
        ctx.strokeText(t.text, t.x, t.y);
        ctx.fillStyle = t.color;
        ctx.fillText(t.text, t.x, t.y);
        ctx.globalAlpha = 1;
    }
}

const onScreen = (x, w) => x + w > -40 && x < S.viewW + 40;

function drawFallbackHills(ctx, W, floor) {
    ctx.fillStyle = 'rgba(255,255,255,0.12)';
    for (let i = 0; i < 5; i++) {
        const x = ((i * 300 - S.distance * 0.2) % 1500 + 1500) % 1500 - 200;
        ctx.beginPath(); ctx.ellipse(x, floor, 220, 120, 0, Math.PI, 0); ctx.fill();
    }
}

function drawFallbackClouds(ctx, W) {
    ctx.fillStyle = 'rgba(255,255,255,0.25)';
    for (let i = 0; i < 6; i++) {
        const cx = (i * 280 - (S.distance * 0.5) % 1500 + 1500) % 1500 - 100;
        ctx.beginPath();
        ctx.arc(cx, 80 + (i % 3) * 50, 45, 0, Math.PI * 2);
        ctx.arc(cx + 30, 70 + (i % 3) * 50, 35, 0, Math.PI * 2);
        ctx.fill();
    }
}

function drawObstacle(ctx, o) {
    const s = o.w / (itemSize('obstacles', o.key)?.w || o.w);
    if (drawItem(ctx, 'obstacles', o.key, o.x, o.top, s)) return;
    ctx.fillStyle = S.world.groundColor;
    ctx.beginPath(); ctx.roundRect(o.x + o.hit.l, o.top + o.hit.t, o.w - o.hit.l - o.hit.r, o.h - o.hit.t - o.hit.b, 16); ctx.fill();
}

function drawCollectible(ctx, x, y) {
    const bob = Math.sin(S.time * 3 + x * 0.05) * 3;
    if (drawItemCentered(ctx, 'props', `c_${S.world.id}`, x, y + bob, 0.9)) return;
    ctx.font = '26px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(S.world.collectible, x, y + bob);
}

function drawHidden(ctx, h) {
    ctx.globalAlpha = h.alpha;
    const tw = 1 + Math.sin(S.time * 6 + h.x) * 0.1;
    if (!drawItemCentered(ctx, 'props', 'bonus_star', h.x, h.y, tw)) {
        ctx.font = '28px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('🌟', h.x, h.y);
    }
    ctx.globalAlpha = 1;
}

function drawFriend(ctx, f) {
    const frame = f.helped ? 0 : Math.floor(S.time * 2.5) % 2;
    const key = `friend_${f.kind}_${frame}`;
    if (!f.helped && (S.st.finder || f.x < S.viewW)) {
        // soft "help me" glow (brighter for Pip's Friend Finder)
        const g = ctx.createRadialGradient(f.x, f.y, 4, f.x, f.y, 52);
        g.addColorStop(0, S.st.finder ? 'rgba(253,224,71,.55)' : 'rgba(255,255,255,.35)');
        g.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(f.x, f.y, 52, 0, Math.PI * 2); ctx.fill();
    }
    if (!drawItemCentered(ctx, 'props', key, f.x, f.y)) {
        ctx.font = '34px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText({ chick: '🐣', bunny: '🐰', turtle: '🐢' }[f.kind], f.x, f.y);
    }
    if (f.helped) {
        ctx.font = '16px sans-serif'; ctx.textAlign = 'center'; ctx.fillText('❤️', f.x + 18, f.y - f.h / 2 - 4);
    } else if (f.x < S.viewW) {
        // speech bubble
        ctx.fillStyle = '#fff';
        ctx.beginPath(); ctx.roundRect(f.x - 26, f.y - f.h / 2 - 30, 52, 22, 11); ctx.fill();
        ctx.fillStyle = '#be185d'; ctx.font = '800 12px Nunito, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText('Help!', f.x, f.y - f.h / 2 - 19);
    }
}

function drawPad(ctx, pad) {
    const sq = pad.squash;
    ctx.save();
    ctx.translate(pad.x, pad.y);
    ctx.scale(1 + sq * 0.15, 1 - sq * 0.25);
    if (!drawItemCentered(ctx, 'props', 'marshmallow', 0, 0)) {
        ctx.fillStyle = '#fbcfe8';
        ctx.beginPath(); ctx.ellipse(0, 0, pad.w / 2, pad.h / 2, 0, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
}

function drawRings(ctx) {
    for (const path of S.ringPaths) {
        path.rings.forEach((r, k) => {
            if (!onScreen(r.x - 30, 60)) return;
            const next = !path.broken && !path.done && k === path.next;
            ctx.save();
            ctx.globalAlpha = r.state === 'missed' ? 0.25 : r.state === 'passed' ? 0.45 : 1;
            ctx.lineWidth = next ? 7 : 5;
            ctx.strokeStyle = r.state === 'passed' ? '#86efac' : '#fde047';
            ctx.shadowColor = '#fef08a';
            ctx.shadowBlur = next ? 16 : 6;
            ctx.beginPath(); ctx.ellipse(r.x, r.y, 14, 34, 0, 0, Math.PI * 2); ctx.stroke();
            ctx.restore();
        });
    }
}

function drawMechanicsBack(ctx, W, H) {
    const t = S.time;
    for (const th of S.thermals) {
        if (!onScreen(th.x - th.w / 2, th.w)) continue;
        const hot = S.world.id === 'volcano';
        const g = ctx.createLinearGradient(0, playTop(), 0, floorY());
        g.addColorStop(0, 'rgba(255,255,255,0)');
        g.addColorStop(1, hot ? 'rgba(251,146,60,.28)' : 'rgba(255,255,255,.22)');
        ctx.fillStyle = g;
        ctx.fillRect(th.x - th.w / 2, playTop(), th.w, floorY() - playTop());
        ctx.fillStyle = hot ? 'rgba(254,215,170,.7)' : 'rgba(255,255,255,.7)';
        for (let k = 0; k < 7; k++) {
            const y = floorY() - ((t * 90 + k * 70) % (floorY() - playTop()));
            const x = th.x + Math.sin(t * 2 + k) * th.w * 0.3;
            ctx.beginPath(); ctx.arc(x, y, 3, 0, Math.PI * 2); ctx.fill();
        }
    }
    for (const c of S.currents) {
        if (!onScreen(c.x, c.len)) continue;
        ctx.fillStyle = 'rgba(186,230,253,.16)';
        ctx.beginPath(); ctx.roundRect(c.x, c.y - c.h / 2, c.len, c.h, c.h / 2); ctx.fill();
        ctx.strokeStyle = 'rgba(255,255,255,.75)';
        ctx.lineWidth = 2;
        for (let k = 0; k < 14; k++) {
            const x = c.x + c.len - ((t * 220 + k * 37) % c.len);
            const y = c.y + Math.sin(k * 1.7 + t * 2) * c.h * 0.35;
            ctx.beginPath(); ctx.arc(x, y, 3 + (k % 3) * 2, 0, Math.PI * 2); ctx.stroke();
        }
    }
}

function drawGustWarning(ctx, W, H) {
    const g = S.gust;
    if (S.world.mechanic !== 'gusts' || g.phase === 'calm') return;
    const strong = g.phase === 'gust';
    ctx.save();
    ctx.strokeStyle = strong ? 'rgba(255,255,255,.85)' : 'rgba(255,255,255,.5)';
    ctx.lineWidth = strong ? 4 : 3;
    ctx.lineCap = 'round';
    for (let k = 0; k < 7; k++) {
        const x = W - ((g.t * (strong ? 900 : 500) + k * 170) % (W + 200));
        const y = playTop() + 40 + k * ((floorY() - playTop() - 80) / 7);
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.bezierCurveTo(x + 40, y + g.dir * 14, x + 80, y + g.dir * 20, x + 130, y + g.dir * 34);
        ctx.stroke();
    }
    ctx.fillStyle = 'rgba(255,255,255,.9)';
    ctx.font = '800 15px Nunito, sans-serif';
    ctx.textAlign = 'center';
    if (!strong) ctx.fillText(g.dir < 0 ? 'Wind coming! ⬆' : 'Wind coming! ⬇', W / 2, playTop() + 24);
    ctx.restore();
}

function drawPlayer(ctx) {
    const p = S.player, st = S.st;
    if (st.trail && p.trail.length) {
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        for (const t of p.trail) {
            const k = 1 - t.age / 0.9;
            const g = ctx.createRadialGradient(t.x, t.y, 0, t.x, t.y, 22 * k + 4);
            g.addColorStop(0, `rgba(254,240,138,${0.5 * k})`);
            g.addColorStop(1, 'rgba(234,88,12,0)');
            ctx.fillStyle = g;
            ctx.beginPath(); ctx.arc(t.x, t.y, 22 * k + 4, 0, Math.PI * 2); ctx.fill();
        }
        ctx.restore();
    }
    if (st.magnet) {
        const g = ctx.createRadialGradient(p.x, p.y, 10, p.x, p.y, st.magnet);
        g.addColorStop(0, 'rgba(253,224,71,.22)');
        g.addColorStop(1, 'rgba(253,224,71,0)');
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.arc(p.x, p.y, st.magnet, 0, Math.PI * 2); ctx.fill();
    }
    ctx.save();
    ctx.translate(p.x, p.y);
    if (p.spin > 0) ctx.rotate((1 - p.spin / 0.6) * Math.PI * 2);
    if (p.invuln > 0 && p.spin <= 0) ctx.globalAlpha = 0.6 + 0.4 * Math.sin(S.time * 40);
    const beats = S.time * 4.3;
    drawCreature(ctx, S.creature, 0, 0, 52, Math.sin(beats * Math.PI * 2) * 0.6, 1, beats);
    ctx.restore();
    if (p.spin > 0) {
        ctx.font = '14px sans-serif';
        ctx.textAlign = 'center';
        for (let k = 0; k < 3; k++) {
            const a = S.time * 8 + k * 2.1;
            ctx.fillText('⭐', p.x + Math.cos(a) * 24, p.y - 34 + Math.sin(a) * 6);
        }
    }
    if (p.shield) {
        ctx.strokeStyle = 'rgba(167,243,208,.8)';
        ctx.fillStyle = 'rgba(167,243,208,.12)';
        ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(p.x, p.y, 44 + Math.sin(S.time * 4) * 2, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
}

function drawParticles(ctx) {
    for (const pt of S.particles) {
        const k = pt.life / pt.max;
        ctx.globalAlpha = k;
        if (pt.kind === 'heart') {
            ctx.font = `${pt.size}px sans-serif`; ctx.textAlign = 'center'; ctx.fillText('💖', pt.x, pt.y);
        } else if (pt.kind === 'smoke') {
            ctx.fillStyle = 'rgba(226,232,240,.8)';
            ctx.beginPath(); ctx.arc(pt.x, pt.y, pt.size * (1.6 - k), 0, Math.PI * 2); ctx.fill();
        } else {
            ctx.fillStyle = pt.color;
            ctx.beginPath(); ctx.arc(pt.x, pt.y, pt.size, 0, Math.PI * 2); ctx.fill();
        }
    }
    ctx.globalAlpha = 1;
}

function drawNight(ctx, W, H) {
    const p = S.player;
    if (S.st.glow) {
        // Luna's lantern: the night lifts around her
        const g = ctx.createRadialGradient(p.x, p.y, 40, p.x, p.y, 260);
        g.addColorStop(0, 'rgba(10,8,40,0)');
        g.addColorStop(1, 'rgba(10,8,40,.45)');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, W, H);
        const warm = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, 150);
        warm.addColorStop(0, 'rgba(253,230,138,.28)');
        warm.addColorStop(1, 'rgba(253,230,138,0)');
        ctx.fillStyle = warm;
        ctx.beginPath(); ctx.arc(p.x, p.y, 150, 0, Math.PI * 2); ctx.fill();
    } else {
        ctx.fillStyle = 'rgba(10,8,40,.28)';
        ctx.fillRect(0, 0, W, H);
    }
}

function drawFinder(ctx, W) {
    if (!S.st.finder) return;
    for (const f of S.friends) {
        if (f.helped || f.x < W - 10 || f.x > W + 700) continue;
        const y = clamp(f.y, playTop() + 30, floorY() - 30);
        const pulse = 1 + Math.sin(S.time * 6) * 0.08;
        ctx.save();
        ctx.translate(W - 34, y);
        ctx.scale(pulse, pulse);
        ctx.fillStyle = 'rgba(255,255,255,.95)';
        ctx.beginPath(); ctx.arc(0, 0, 22, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#f59e0b';
        ctx.beginPath(); ctx.moveTo(24, 0); ctx.lineTo(14, -8); ctx.lineTo(14, 8); ctx.closePath(); ctx.fill();
        if (!drawItemCentered(ctx, 'props', `friend_${f.kind}_0`, 0, 0, 0.6)) {
            ctx.font = '20px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
            ctx.fillText({ chick: '🐣', bunny: '🐰', turtle: '🐢' }[f.kind], 0, 0);
        }
        ctx.restore();
    }
}

// ---- test hook (only with ?debug in the URL) ---------------------------------

function exposeDebug() {
    if (!/[?&]debug\b/.test(location.search)) return;
    window.__ffFlight = {
        get state() { return S; },
        get player() { return S && { x: S.player.x, y: S.player.y, vy: S.player.vy }; },
        canvasToClient(x, y) {
            const r = S.canvas.getBoundingClientRect();
            return { x: r.left + x * (r.width / S.viewW), y: r.top + y * (r.height / S.viewH) };
        },
        finishNow() { S.distance = COURSE; },
    };
}
