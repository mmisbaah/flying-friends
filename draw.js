// Shared drawing helpers: hi-DPI canvases and creature drawing (Blender
// sprite when loaded, the original vector art as fallback).
import { drawCreatureSprite, frameForPhase, pixelRatio } from './sprites.js';
import { SPRITE_MANIFEST } from './assets/sprites/manifest.js';

// Size a canvas for the screen's pixel density while keeping drawing
// coordinates in CSS pixels.
export function prepCanvas(canvas, logicalW, logicalH, maxDpr = 3) {
    const dpr = Math.min(pixelRatio(), maxDpr);
    const w = Math.round(logicalW * dpr), h = Math.round(logicalH * dpr);
    if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
    }
    const c = canvas.getContext('2d');
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    return c;
}

// Wing beats elapsed, for previews that animate on the wall clock.
export function clockBeats(rate = 1) {
    return (performance.now() / 1000) * 4.3 * rate;
}

export function drawCreature(ctx, creature, x, y, size, wingAngle, facing = 1, beats = 0) {
    const frame = frameForPhase(creature.id, beats);
    if (drawCreatureSprite(ctx, creature.id, x, y, size, frame, facing)) return;
    drawVectorCreature(ctx, creature.tier, x, y, size, wingAngle, facing);
}

// Fits a creature inside a w x h box (shop, menu, splash, toasts).
export function drawCreatureInBox(ctx, creature, w, h, beats, vectorSize = Math.min(w, h) * 0.58, vectorY = h * 0.55) {
    const meta = SPRITE_MANIFEST.creatures[creature.id];
    if (meta) {
        const k = Math.min(w / meta.w, h / meta.h) * 0.98;
        const size = 52 * k;
        const x = w / 2 + (meta.ax - meta.w / 2) * k;
        const y = h / 2 + (meta.ay - meta.h / 2) * k;
        if (drawCreatureSprite(ctx, creature.id, x, y, size, frameForPhase(creature.id, beats))) return;
    }
    drawVectorCreature(ctx, creature.tier, w / 2, vectorY, vectorSize, Math.sin(beats * Math.PI * 2) * 0.4);
}

export function drawVectorCreature(ctx, tier, x, y, size, wingAngle, facing = 1) {
    ctx.save();
    ctx.translate(x, y);
    if (facing < 0) ctx.scale(-1, 1);
    if (tier === 'free') {
        ctx.fillStyle = '#fde047';
        ctx.beginPath(); ctx.ellipse(0, 0, size * 0.45, size * 0.35, 0, 0, Math.PI * 2); ctx.fill();
        ctx.lineWidth = 2; ctx.strokeStyle = '#ca8a04'; ctx.stroke();
        ctx.fillStyle = '#fef08a';
        ctx.beginPath(); ctx.ellipse(size * 0.1, size * 0.1, size * 0.25, size * 0.2, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#fde047';
        ctx.beginPath(); ctx.arc(size * 0.3, -size * 0.15, size * 0.25, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#f97316';
        ctx.beginPath(); ctx.moveTo(size * 0.5, -size * 0.18); ctx.lineTo(size * 0.7, -size * 0.12); ctx.lineTo(size * 0.48, -size * 0.06); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#1e293b'; ctx.beginPath(); ctx.arc(size * 0.38, -size * 0.22, size * 0.06, 0, Math.PI * 2); ctx.fill();
        ctx.save(); ctx.translate(-size * 0.05, -size * 0.05); ctx.rotate(wingAngle);
        ctx.fillStyle = '#facc15'; ctx.beginPath(); ctx.ellipse(0, -size * 0.2, size * 0.2, size * 0.35, Math.PI * 0.3, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();
    } else if (tier === 'coins') {
        const grad = ctx.createLinearGradient(-size * 0.4, -size * 0.4, size * 0.4, size * 0.4);
        grad.addColorStop(0, '#ec4899'); grad.addColorStop(1, '#8b5cf6');
        ctx.fillStyle = grad;
        ctx.beginPath(); ctx.ellipse(0, 0, size * 0.48, size * 0.36, 0, 0, Math.PI * 2); ctx.fill();
        ctx.lineWidth = 2.5; ctx.strokeStyle = '#4c1d95'; ctx.stroke();
        ctx.fillStyle = '#fef08a';
        ctx.beginPath(); ctx.arc(-size * 0.1, -size * 0.1, size * 0.08, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(size * 0.1, size * 0.1, size * 0.08, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#312e81';
        ctx.beginPath(); ctx.arc(size * 0.35, 0, size * 0.2, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath(); ctx.arc(size * 0.4, -size * 0.06, size * 0.07, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#000000';
        ctx.beginPath(); ctx.arc(size * 0.42, -size * 0.06, size * 0.03, 0, Math.PI * 2); ctx.fill();
        ctx.save(); ctx.translate(0, -size * 0.1); ctx.rotate(wingAngle * 1.5);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.75)';
        ctx.beginPath(); ctx.ellipse(0, -size * 0.3, size * 0.25, size * 0.45, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();
    } else {
        const pGrad = ctx.createRadialGradient(0, 0, 5, 0, 0, size * 0.6);
        pGrad.addColorStop(0, '#fef08a'); pGrad.addColorStop(0.5, '#f97316'); pGrad.addColorStop(1, '#dc2626');
        ctx.fillStyle = pGrad;
        ctx.beginPath(); ctx.ellipse(0, 0, size * 0.52, size * 0.4, 0, 0, Math.PI * 2); ctx.fill();
        ctx.lineWidth = 3; ctx.strokeStyle = '#fef08a'; ctx.stroke();
        ctx.fillStyle = '#f59e0b';
        ctx.beginPath(); ctx.moveTo(0, -size * 0.4); ctx.lineTo(-size * 0.15, -size * 0.6); ctx.lineTo(size * 0.05, -size * 0.45); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#ea580c';
        ctx.beginPath(); ctx.arc(size * 0.35, -size * 0.1, size * 0.25, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#fef08a';
        ctx.beginPath(); ctx.moveTo(size * 0.5, -size * 0.15); ctx.lineTo(size * 0.75, -0.08); ctx.lineTo(size * 0.48, 0); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(size * 0.4, -size * 0.15, size * 0.08, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#1e1b4b'; ctx.beginPath(); ctx.arc(size * 0.42, -size * 0.15, size * 0.04, 0, Math.PI * 2); ctx.fill();
        ctx.save(); ctx.translate(-size * 0.05, -size * 0.05); ctx.rotate(wingAngle * 1.8);
        ctx.fillStyle = 'rgba(254, 240, 138, 0.85)';
        ctx.beginPath(); ctx.ellipse(0, -size * 0.35, size * 0.3, size * 0.55, Math.PI * 0.25, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();
    }
    ctx.restore();
}
