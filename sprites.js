// Blender-rendered creature sprites (see scripts/render_creatures.py).
//
// Each creature has a horizontal strip of FRAMES wing-flap frames at two
// densities: {id}.webp (@1x) and {id}@2x.webp. Only the density this screen
// needs is downloaded. Loading never blocks the game: until a strip arrives,
// or if it fails, drawCreatureSprite() returns false and the caller falls back
// to the original vector drawing.
import { SPRITE_MANIFEST } from './assets/sprites/manifest.js';

const BASE = './assets/sprites/';
const sheets = new Map(); // id -> { img, status: 'loading' | 'ready' | 'failed' }
const waiters = new Map(); // id -> [callbacks]

// The flight view draws creatures at size 52; sprites were rendered so that
// size maps to the manifest's @1x frame size.
const REFERENCE_SIZE = 52;

export function pixelRatio() {
    return Math.min(3, window.devicePixelRatio || 1);
}

function suffix() {
    return pixelRatio() > 1.25 ? '@2x' : '';
}

export function loadSprites(ids = Object.keys(SPRITE_MANIFEST.creatures)) {
    const sfx = suffix();
    ids.forEach(id => {
        if (sheets.has(id) || !SPRITE_MANIFEST.creatures[id]) return;
        const img = new Image();
        const entry = { img, status: 'loading' };
        sheets.set(id, entry);
        img.decoding = 'async';
        img.onload = () => { entry.status = 'ready'; flush(id); };
        img.onerror = () => {
            entry.status = 'failed';
            console.warn(`[sprites] ${id}${sfx}.webp failed to load; using vector fallback`);
            flush(id);
        };
        img.src = `${BASE}${id}${sfx}.webp`;
    });
}

function flush(id) {
    (waiters.get(id) || []).forEach(fn => fn(sheets.get(id).status === 'ready'));
    waiters.delete(id);
}

/** Calls fn(ok) once the sprite for id has loaded or failed. */
export function whenSpriteSettled(id, fn) {
    const s = sheets.get(id);
    if (s && s.status !== 'loading') return fn(s.status === 'ready');
    if (!waiters.has(id)) waiters.set(id, []);
    waiters.get(id).push(fn);
}

export function spriteStatus(id) {
    return sheets.get(id)?.status || 'missing';
}

/**
 * Frame index for a flap phase measured in wing beats (1.0 = one full beat at
 * the game's base cadence). Each creature's flapSpeed scales it, so the
 * hummingbird buzzes and the eagle glides.
 */
export function frameForPhase(id, beats) {
    const meta = SPRITE_MANIFEST.creatures[id];
    const n = SPRITE_MANIFEST.frames;
    if (!meta) return 0;
    const f = Math.floor(beats * meta.flapSpeed * n) % n;
    return f < 0 ? f + n : f;
}

/**
 * Draws frame `frame` of creature `id` with its body centred on (x, y).
 * `size` uses the same scale as the vector drawing (52 = in-flight size).
 * Returns false (and draws nothing) if the sprite isn't ready.
 */
export function drawCreatureSprite(ctx, id, x, y, size, frame, facing = 1) {
    const s = sheets.get(id);
    const meta = SPRITE_MANIFEST.creatures[id];
    if (!s || s.status !== 'ready' || !meta) return false;
    const k = size / REFERENCE_SIZE;           // CSS px per @1x sprite px
    const density = s.img.naturalHeight / meta.h; // 1 or 2
    const sw = meta.w * density, sh = meta.h * density;
    ctx.save();
    ctx.translate(x, y);
    if (facing < 0) ctx.scale(-1, 1);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(s.img, frame * sw, 0, sw, sh,
        -meta.ax * k, -meta.ay * k, meta.w * k, meta.h * k);
    ctx.restore();
    return true;
}
