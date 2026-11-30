// Gentle synthesized sound effects (Web Audio, no files to download).
// Browsers only allow audio after a user gesture, so the context is created
// lazily on the first sound, which always follows a tap.
let ctx = null;
let master = null;
let enabled = true;

export function setSoundEnabled(on) {
    enabled = !!on;
    if (master) master.gain.value = enabled ? 0.5 : 0;
}

function ac() {
    if (!ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        ctx = new AC();
        master = ctx.createGain();
        master.gain.value = enabled ? 0.5 : 0;
        master.connect(ctx.destination);
    }
    if (ctx.state === 'suspended') ctx.resume();
    return ctx;
}

function tone(freq, start, dur, { type = 'sine', vol = 0.18, slide = 0, attack = 0.01 } = {}) {
    const c = ctx;
    const t = c.currentTime + start;
    const osc = c.createOscillator();
    const g = c.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    if (slide) osc.frequency.exponentialRampToValueAtTime(Math.max(40, freq * slide), t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(g).connect(master);
    osc.start(t);
    osc.stop(t + dur + 0.02);
}

const SOUNDS = {
    tap: () => tone(660, 0, 0.08, { vol: 0.08 }),
    // pitch rises with a combo so streaks feel good
    collect: (step = 0) => {
        const f = 880 * Math.pow(2, Math.min(step, 8) / 12);
        tone(f, 0, 0.12, { vol: 0.12 });
        tone(f * 1.5, 0.05, 0.14, { vol: 0.07 });
    },
    friend: () => [523, 659, 784].forEach((f, i) => tone(f, i * 0.08, 0.2, { type: 'triangle', vol: 0.14 })),
    chirp: () => { tone(1500, 0, 0.07, { slide: 1.4, vol: 0.08 }); tone(1700, 0.09, 0.07, { slide: 1.3, vol: 0.08 }); },
    bump: () => { tone(320, 0, 0.35, { type: 'triangle', slide: 0.45, vol: 0.16 }); tone(180, 0.05, 0.3, { slide: 0.6, vol: 0.08 }); },
    puff: () => tone(240, 0, 0.25, { type: 'sawtooth', slide: 0.5, vol: 0.05 }),
    boing: () => tone(220, 0, 0.3, { type: 'sine', slide: 2.6, vol: 0.16 }),
    ring: (step = 0) => tone(660 * Math.pow(2, step * 2 / 12), 0, 0.18, { type: 'triangle', vol: 0.12 }),
    reward: () => [784, 988, 1175, 1568].forEach((f, i) => tone(f, i * 0.07, 0.22, { vol: 0.12 })),
    fanfare: () => {
        [[523, 0], [659, 0.12], [784, 0.24], [1047, 0.38]].forEach(([f, t]) => tone(f, t, 0.3, { type: 'triangle', vol: 0.15 }));
        [523, 659, 784].forEach(f => tone(f, 0.55, 0.7, { type: 'sine', vol: 0.08 }));
    },
    badge: () => [1047, 1319, 1568, 2093].forEach((f, i) => tone(f, i * 0.06, 0.25, { vol: 0.1 })),
    soft: () => tone(392, 0, 0.18, { type: 'triangle', vol: 0.08 }),
};

export function playSound(name, arg) {
    if (!enabled) return;
    try {
        if (!ac()) return;
        (SOUNDS[name] || SOUNDS.tap)(arg);
    } catch { /* audio is a nice-to-have; never break the game over it */ }
}

export function stopAudio() {
    if (ctx?.state === 'running') ctx.suspend();
}
