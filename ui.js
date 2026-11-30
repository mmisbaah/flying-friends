// Kid-friendly UI pieces: toasts (instead of alert()), achievement badges,
// the grown-up gate, and a hold-to-confirm button. Styles live in styles.css.
import { playSound } from './audio.js';

let artist = null; // (canvas, size) => draws the current creature
export function setToastArtist(fn) { artist = fn; }

function host() {
    let h = document.getElementById('toast-host');
    if (!h) {
        h = document.createElement('div');
        h.id = 'toast-host';
        h.setAttribute('aria-live', 'polite');
        (document.getElementById('app') || document.body).appendChild(h);
    }
    return h;
}

/**
 * Speech-bubble toast with the current creature beside it.
 * kind: 'info' | 'happy' | 'gentle'
 */
export function toast(text, { kind = 'info', ms = 3200, withCreature = true } = {}) {
    const el = document.createElement('div');
    el.className = `ff-toast ff-toast-${kind}`;
    el.setAttribute('role', 'status');
    if (withCreature && artist) {
        const c = document.createElement('canvas');
        c.className = 'ff-toast-art';
        artist(c, 52);
        el.appendChild(c);
    }
    const msg = document.createElement('div');
    msg.className = 'ff-toast-text';
    msg.textContent = text;
    el.appendChild(msg);
    host().appendChild(el);
    requestAnimationFrame(() => el.classList.add('show'));
    const close = () => { el.classList.remove('show'); setTimeout(() => el.remove(), 350); };
    el.addEventListener('click', close);
    setTimeout(close, ms);
    return el;
}

export function achievementBadge(a) {
    const el = document.createElement('div');
    el.className = 'ff-badge';
    el.setAttribute('role', 'status');
    el.innerHTML = `<div class="ff-badge-icon"></div><div><div class="ff-badge-kicker">Achievement unlocked!</div><div class="ff-badge-title"></div></div>`;
    el.querySelector('.ff-badge-icon').textContent = a.icon;
    el.querySelector('.ff-badge-title').textContent = a.title;
    (document.getElementById('app') || document.body).appendChild(el);
    playSound('badge');
    requestAnimationFrame(() => el.classList.add('show'));
    setTimeout(() => { el.classList.remove('show'); setTimeout(() => el.remove(), 400); }, 3400);
}

// ---- Grown-up gate --------------------------------------------------------
// A typed arithmetic answer on a keypad. Multiple choice would let a child
// pass by guessing; this needs the actual answer.

function makeQuestion() {
    if (Math.random() < 0.5) {
        const a = 11 + Math.floor(Math.random() * 19), b = 3 + Math.floor(Math.random() * 7);
        return { text: `${a} + ${b}`, answer: a + b };
    }
    const a = 3 + Math.floor(Math.random() * 7), b = 3 + Math.floor(Math.random() * 7);
    return { text: `${a} × ${b}`, answer: a * b };
}

let gateOpen = false;

/** Resolves true if a grown-up answers correctly, false if cancelled. */
export function parentGate(reason = 'This part is for grown-ups.') {
    if (gateOpen) return Promise.resolve(false);
    gateOpen = true;
    return new Promise(resolve => {
        let q = makeQuestion();
        let typed = '';
        const wrap = document.createElement('div');
        wrap.className = 'ff-gate';
        wrap.id = 'parent-gate';
        wrap.setAttribute('role', 'dialog');
        wrap.setAttribute('aria-modal', 'true');
        wrap.innerHTML = `
          <div class="ff-gate-card">
            <div class="ff-gate-lock">🔒</div>
            <h3 class="ff-gate-title">Grown-ups only</h3>
            <p class="ff-gate-reason"></p>
            <p class="ff-gate-q">What is <b class="ff-gate-sum"></b>?</p>
            <div class="ff-gate-display" aria-live="polite"></div>
            <p class="ff-gate-hint"></p>
            <div class="ff-gate-keys">
              ${[1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => `<button data-k="${n}">${n}</button>`).join('')}
              <button data-k="del" aria-label="Delete">⌫</button><button data-k="0">0</button><button data-k="ok" class="ok">OK</button>
            </div>
            <button class="ff-gate-cancel">Cancel</button>
          </div>`;
        const $ = s => wrap.querySelector(s);
        $('.ff-gate-reason').textContent = reason;
        const render = () => {
            $('.ff-gate-sum').textContent = q.text;
            $('.ff-gate-display').textContent = typed || ' ';
        };
        const finish = ok => {
            gateOpen = false;
            wrap.remove();
            resolve(ok);
        };
        wrap.addEventListener('click', e => {
            const k = e.target.closest('button')?.dataset.k;
            if (e.target.closest('.ff-gate-cancel')) return finish(false);
            if (!k) return;
            if (k === 'del') typed = typed.slice(0, -1);
            else if (k === 'ok') {
                if (Number(typed) === q.answer && typed !== '') return finish(true);
                q = makeQuestion();
                typed = '';
                $('.ff-gate-hint').textContent = 'Not quite. Here is a new one.';
            } else if (typed.length < 3) typed += k;
            render();
        });
        render();
        (document.getElementById('app') || document.body).appendChild(wrap);
    });
}

/**
 * Turns a button into a press-and-hold control (for destructive actions).
 * onDone runs after `ms` of continuous holding.
 */
export function holdToConfirm(button, ms, onDone) {
    let start = 0, raf = 0;
    const fill = document.createElement('span');
    fill.className = 'ff-hold-fill';
    button.classList.add('ff-hold');
    button.prepend(fill);
    const stop = () => { cancelAnimationFrame(raf); start = 0; fill.style.width = '0%'; };
    const tick = () => {
        const p = Math.min(1, (performance.now() - start) / ms);
        fill.style.width = `${p * 100}%`;
        if (p >= 1) { stop(); onDone(); return; }
        raf = requestAnimationFrame(tick);
    };
    button.addEventListener('pointerdown', e => { e.preventDefault(); start = performance.now(); tick(); });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev => button.addEventListener(ev, stop));
}

export function initUI() {
    document.addEventListener('visibilitychange', () => {
        if (document.hidden && typeof window.pauseGame === 'function') window.pauseGame();
    });
}
