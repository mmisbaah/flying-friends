// Blender-rendered world art (see scripts/render_worlds.py): parallax
// backgrounds, obstacles and props. Everything loads lazily and never blocks;
// each draw function returns false when its image isn't ready so the caller
// can draw a vector fallback instead.
import { WORLD_ART } from './assets/world/manifest.js';

const BASE = './assets/world/';
const images = new Map(); // src -> { img, ready, failed }

function load(src) {
    if (!src) return null;
    let e = images.get(src);
    if (!e) {
        const img = new Image();
        e = { img, ready: false, failed: false };
        img.decoding = 'async';
        img.onload = () => { e.ready = true; };
        img.onerror = () => { e.failed = true; console.warn(`[worldart] ${src} failed to load; using vector fallback`); };
        img.src = BASE + src;
        images.set(src, e);
    }
    return e;
}

/** Start fetching what a world needs (call before a flight starts). */
export function preloadWorld(worldId) {
    load(WORLD_ART.backgrounds?.[worldId]?.src);
    load(WORLD_ART.obstacles?.src);
    load(WORLD_ART.props?.src);
}

export function worldArtStatus() {
    return [...images.entries()].map(([src, e]) => ({ src, ready: e.ready, failed: e.failed }));
}

// ---- parallax backgrounds -------------------------------------------------

/**
 * Draws one parallax layer tiled across the view.
 * layer: 'far' | 'mid' | 'near'; distance = pixels scrolled at full speed.
 * Returns the layer's on-screen top edge, or null if not drawn.
 */
export function drawLayer(ctx, worldId, layer, distance, viewW, viewH, { top = 0, groundY = viewH } = {}) {
    const bg = WORLD_ART.backgrounds?.[worldId];
    const e = bg && load(bg.src);
    if (!e || !e.ready) return null;
    const L = bg.layers[layer];
    let y;
    if (layer === 'near') y = viewH - L.h;
    else if (layer === 'far') y = groundY - L.h + 10;
    else y = L.anchor === 'top' ? top : groundY - L.h + 20;
    const offset = ((distance * L.speed) % bg.w + bg.w) % bg.w;
    for (let x = -offset; x < viewW; x += bg.w) {
        ctx.drawImage(e.img, 0, L.y, bg.w, L.h, Math.round(x), Math.round(y), bg.w, L.h);
    }
    return y;
}

// ---- atlas sprites (obstacles + props, packed at @2x) ---------------------

function atlasItem(group, key) {
    const g = WORLD_ART[group];
    const item = g?.items?.[key];
    const e = g && load(g.src);
    if (!item || !e || !e.ready) return null;
    return { item, img: e.img };
}

/** Size (CSS px) of an atlas item, or null if unknown. */
export function itemSize(group, key) {
    const item = WORLD_ART[group]?.items?.[key];
    return item ? { w: item.w, h: item.h } : null;
}

/** Draws an atlas item with its top-left at (x, y), scaled by `scale`. */
export function drawItem(ctx, group, key, x, y, scale = 1) {
    const a = atlasItem(group, key);
    if (!a) return false;
    const { item, img } = a;
    ctx.drawImage(img, item.x, item.y, item.w * 2, item.h * 2, x, y, item.w * scale, item.h * scale);
    return true;
}

/** Draws an atlas item centred on (cx, cy). */
export function drawItemCentered(ctx, group, key, cx, cy, scale = 1) {
    const s = itemSize(group, key);
    if (!s) return false;
    return drawItem(ctx, group, key, cx - (s.w * scale) / 2, cy - (s.h * scale) / 2, scale);
}

export function hasObstacle(worldId, kind) {
    return !!WORLD_ART.obstacles?.items?.[`${worldId}_${kind}`];
}
