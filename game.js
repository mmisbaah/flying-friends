import { CREATURES } from './creatures.js';
import { WORLDS } from './worlds.js';
import { ACHIEVEMENTS, checkAchievements } from './achievements.js';
import {
    gameState, loadGame, saveGame, resetGame, isCreatureUnlocked, isWorldUnlocked,
    unlockCreature, unlockWorld, spendCoins, setSetting, dailyStatus, claimDaily,
    DAILY_REWARDS, recordFlight,
} from './state.js';
import { playSound, setSoundEnabled } from './audio.js';
import { initUI, toast, achievementBadge, parentGate, holdToConfirm, setToastArtist } from './ui.js';
import { loadSprites } from './sprites.js';
import { prepCanvas, clockBeats, drawCreatureInBox } from './draw.js';
import { startFlight, stopFlight, pauseFlight, resumeFlight, isFlying } from './flight.js';

const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const currentCreature = () => CREATURES.find(c => c.id === gameState.currentCreatureId) || CREATURES[0];
const currentWorld = () => WORLDS.find(w => w.id === gameState.currentWorldId) || WORLDS[0];
const firstName = c => c.name.split(' ')[0];

function safeClick(fn) {
    try { fn(); } catch (e) { console.error(e); }
}

// Every state change goes through here: save, refresh coins, award badges.
function afterChange() {
    const earned = checkAchievements(gameState);
    saveGame();
    updateCoinDisplays();
    earned.forEach((a, i) => setTimeout(() => achievementBadge(a), 300 + i * 1800));
}

// ---- screens ---------------------------------------------------------------

const SCREENS = ['splash', 'main-menu', 'creature-select', 'world-select', 'achievements', 'flight', 'pause', 'results', 'daily-rewards', 'settings', 'parent-zone'];

function showScreen(id) {
    if (id !== 'flight' && id !== 'pause' && isFlying()) stopFlight();
    SCREENS.forEach(s => $(`screen-${s}`)?.classList.add('hidden'));
    $('screen-checkout')?.classList.add('hidden');
    $(`screen-${id}`)?.classList.remove('hidden');
    if (id === 'creature-select') renderCreatureShop();
    if (id === 'world-select') renderWorldSelect();
    if (id === 'achievements') renderAchievements();
    if (id === 'main-menu') updateMainMenuUI();
    if (id === 'daily-rewards') renderDaily();
    if (id === 'settings') renderSettings();
    updateCoinDisplays();
}

function updateCoinDisplays() {
    document.querySelectorAll('.coin-display').forEach(el => { el.textContent = gameState.coins.toLocaleString(); });
}

function updateMainMenuUI() {
    const c = currentCreature();
    $('menu-creature-name').textContent = c.name;
    $('menu-creature-desc').textContent = `✨ ${c.ability.name}: ${c.ability.desc}`;
    $('menu-creature-count').textContent = `${gameState.unlockedCreatures.length}/${CREATURES.length}`;
    const st = dailyStatus();
    const badge = $('menu-daily-badge');
    if (badge) badge.textContent = st.canClaim ? `Day ${st.day} 🎁 Ready!` : `Day ${st.day} ✓`;
}

// ---- creature shop -----------------------------------------------------------

function renderCreatureShop() {
    const box = $('creature-list-container');
    box.innerHTML = '';
    CREATURES.forEach(c => {
        const owned = isCreatureUnlocked(c.id);
        const selected = c.id === gameState.currentCreatureId;
        const price = owned ? 'Unlocked & Ready' : c.tier === 'coins' ? `Cost: ${c.price} 💰` : `$${c.price.toFixed(2)} · grown-up purchase`;
        const btnText = selected ? '✓ CURRENTLY FLYING' : owned ? 'SELECT FRIEND' : c.tier === 'coins' ? `UNLOCK (${c.price} 💰)` : `ASK A GROWN-UP ($${c.price.toFixed(2)})`;
        const btnColor = selected ? 'bg-amber-500 text-white' : owned ? 'bg-emerald-500 hover:bg-emerald-400 text-white' : c.tier === 'coins' ? 'bg-purple-500 hover:bg-purple-400 text-white' : 'bg-rose-500 hover:bg-rose-400 text-white';
        const card = document.createElement('div');
        card.className = `bg-white/95 backdrop-blur-md rounded-3xl p-4 shadow-xl border-4 ${selected ? 'border-amber-400 ring-4 ring-amber-200' : 'border-white'} flex flex-col gap-3`;
        card.innerHTML = `
            <div class="flex items-center gap-4">
                <div class="w-16 h-16 bg-gradient-to-br from-amber-100 to-orange-200 rounded-2xl flex items-center justify-center shadow-inner shrink-0">
                    <canvas id="shop-canvas-${c.id}" width="60" height="60" class="w-14 h-14"></canvas>
                </div>
                <div class="flex-1 min-w-0">
                    <h3 class="font-fredoka text-lg text-indigo-900">${esc(c.name)}</h3>
                    <p class="text-xs text-gray-600">${esc(c.desc)}</p>
                    <p class="text-xs text-indigo-700 mt-1"><b>✨ ${esc(c.ability.name)}:</b> ${esc(c.ability.desc)}</p>
                    <span class="text-xs font-bold text-amber-700">${price}</span>
                </div>
            </div>
            <button data-creature="${c.id}" class="w-full ${btnColor} font-fredoka py-2.5 rounded-xl shadow text-sm transition cursor-pointer">${btnText}</button>`;
        card.querySelector('button').addEventListener('click', () => safeClick(() => selectOrUnlockCreature(c.id)));
        box.appendChild(card);
    });
}

async function selectOrUnlockCreature(id) {
    const c = CREATURES.find(x => x.id === id);
    if (!c) return;
    if (isCreatureUnlocked(id)) {
        gameState.currentCreatureId = id;
        playSound('tap');
        afterChange();
    } else if (c.tier === 'coins') {
        if (spendCoins(c.price)) {
            unlockCreature(id);
            playSound('reward');
            afterChange();
            toast(`Hooray! ${c.name} is your new flying friend!`, { kind: 'happy' });
        } else {
            playSound('soft');
            toast(`Keep flying to earn ${c.price - gameState.coins} more coins for ${firstName(c)}!`, { kind: 'gentle' });
        }
    } else {
        await openCheckout({ type: 'creature', id, name: c.name, price: c.price });
    }
    renderCreatureShop();
    updateMainMenuUI();
}

// ---- worlds ------------------------------------------------------------------

function renderWorldSelect() {
    const box = $('world-list-container');
    box.innerHTML = '';
    WORLDS.forEach(w => {
        const owned = isWorldUnlocked(w.id);
        const selected = w.id === gameState.currentWorldId;
        const label = owned ? 'Unlocked & Ready' : w.tier === 'coins' ? `Cost: ${w.price} 💰` : `$${w.price.toFixed(2)} · grown-up purchase`;
        const btnText = selected ? '✨ FLY HERE!' : owned ? 'FLY HERE' : w.tier === 'coins' ? `UNLOCK (${w.price} 💰)` : `ASK A GROWN-UP ($${w.price.toFixed(2)})`;
        const btnColor = owned ? 'bg-gradient-to-r from-emerald-400 to-teal-500 text-white' : w.tier === 'coins' ? 'bg-purple-500 text-white' : 'bg-rose-500 text-white';
        const flown = gameState.stats.worldsFlown.includes(w.id);
        const card = document.createElement('div');
        card.className = `bg-white/95 backdrop-blur-md rounded-3xl p-5 shadow-xl border-4 ${selected ? 'border-amber-400 ring-4 ring-amber-200' : 'border-white'} flex flex-col justify-between`;
        card.innerHTML = `
            <div>
                <div class="flex justify-between items-start mb-2">
                    <span class="text-4xl">${w.icon}</span>
                    <span class="bg-sky-100 text-sky-800 text-xs font-bold px-2.5 py-1 rounded-full">${w.diff}${flown ? ' · flown ✓' : ''}</span>
                </div>
                <h3 class="font-fredoka text-xl text-indigo-900">${esc(w.name)}</h3>
                <p class="text-xs text-gray-600 mb-1">${esc(w.desc)}</p>
                <p class="text-xs text-indigo-700 font-bold mb-1">🌀 ${esc(w.mechanicName)} · Items: ${esc(w.nameCol)}</p>
                <span class="text-xs font-bold text-amber-700">${label}</span>
            </div>
            <div class="mt-3">
                <button data-world="${w.id}" class="w-full ${btnColor} font-fredoka py-3 rounded-xl shadow transition text-sm cursor-pointer">${btnText}</button>
            </div>`;
        card.querySelector('button').addEventListener('click', () => safeClick(() => selectWorld(w.id)));
        box.appendChild(card);
    });
}

async function selectWorld(id) {
    const w = WORLDS.find(x => x.id === id);
    if (!w) return;
    if (isWorldUnlocked(id)) {
        gameState.currentWorldId = id;
        saveGame();
        startFlightJourney();
    } else if (w.tier === 'coins') {
        if (spendCoins(w.price)) {
            unlockWorld(id);
            playSound('reward');
            afterChange();
            toast(`${w.name} is open! Tap "Fly here" to explore.`, { kind: 'happy' });
        } else {
            playSound('soft');
            toast(`Keep flying to earn ${w.price - gameState.coins} more coins for ${w.name}!`, { kind: 'gentle' });
        }
        renderWorldSelect();
    } else {
        await openCheckout({ type: 'world', id, name: w.name, price: w.price });
        renderWorldSelect();
    }
}

// ---- simulated checkout, behind the grown-up gate ---------------------------

let pendingCheckout = null;

async function openCheckout(item) {
    const ok = await parentGate(`Buying ${item.name} needs a grown-up.`);
    if (!ok) return;
    pendingCheckout = item;
    $('checkout-item-desc').textContent = item.type === 'world' ? `Unlock World: ${item.name}` : `Unlock ${item.name}`;
    $('checkout-item-price').textContent = `$${item.price.toFixed(2)}`;
    $('screen-checkout').classList.remove('hidden');
}

function confirmRealMoneyPurchase() {
    const item = pendingCheckout;
    if (!item) return;
    pendingCheckout = null;
    if (item.type === 'creature') unlockCreature(item.id); else unlockWorld(item.id);
    $('screen-checkout').classList.add('hidden');
    playSound('reward');
    afterChange();
    if (item.type === 'creature') { renderCreatureShop(); updateMainMenuUI(); } else renderWorldSelect();
    toast(`✨ ${item.name} is unlocked. Have fun!`, { kind: 'happy' });
}

function cancelCheckout() {
    pendingCheckout = null;
    $('screen-checkout').classList.add('hidden');
}

// ---- achievements --------------------------------------------------------------

function renderAchievements() {
    const box = $('achievements-list-container');
    box.innerHTML = '';
    ACHIEVEMENTS.forEach(a => {
        const done = !!gameState.achievements[a.id];
        const [cur, goal] = a.progress(gameState);
        const pct = Math.min(100, Math.round((cur / goal) * 100));
        const card = document.createElement('div');
        card.className = `bg-white/90 backdrop-blur-md rounded-2xl p-4 flex items-center gap-4 border-2 ${done ? 'border-emerald-400 bg-emerald-50/90' : 'border-gray-200'}`;
        card.innerHTML = `
            <div class="text-3xl">${a.icon}</div>
            <div class="flex-1">
                <h4 class="font-fredoka text-indigo-900">${esc(a.title)}</h4>
                <p class="text-xs text-gray-600">${esc(a.desc)}</p>
                <div class="w-full bg-gray-200 h-2 rounded-full overflow-hidden mt-1.5"><div class="${done ? 'bg-emerald-400' : 'bg-amber-400'} h-full rounded-full" style="width:${pct}%"></div></div>
                <p class="text-[11px] text-gray-500 mt-0.5">${Math.min(cur, goal).toLocaleString()} / ${goal.toLocaleString()}</p>
            </div>
            <span class="text-xs font-bold px-2.5 py-1 rounded-full ${done ? 'bg-emerald-500 text-white' : 'bg-gray-300 text-gray-700'}">${done ? 'Unlocked' : 'Locked'}</span>`;
        box.appendChild(card);
    });
}

// ---- daily rewards ---------------------------------------------------------------

function renderDaily() {
    const st = dailyStatus();
    $('daily-title').textContent = st.canClaim ? `Day ${st.day} reward!` : `Day ${st.day} claimed`;
    $('daily-sub').textContent = st.canClaim
        ? 'Come back every day to keep your streak growing.'
        : `Come back tomorrow for Day ${st.nextDay}!`;
    const grid = $('daily-grid');
    grid.innerHTML = '';
    const claimedUpTo = st.canClaim ? st.day - 1 : st.day;
    DAILY_REWARDS.forEach((coins, i) => {
        const day = i + 1;
        const done = day <= claimedUpTo;
        const today = st.canClaim && day === st.day;
        const el = document.createElement('div');
        el.className = `rounded-xl p-2 text-center border-2 ${done ? 'bg-emerald-100 border-emerald-500' : today ? 'bg-amber-100 border-amber-500 animate-pulse' : 'bg-gray-100 border-gray-300 opacity-70'}`;
        el.innerHTML = `<span class="text-xs font-bold ${done ? 'text-emerald-800' : today ? 'text-amber-800' : 'text-gray-600'}">Day ${day}</span><p class="text-xs text-gray-800">${coins} 💰${done ? ' ✓' : ''}</p>`;
        grid.appendChild(el);
    });
    const btn = $('daily-claim');
    btn.disabled = !st.canClaim;
    btn.textContent = st.canClaim ? `✨ CLAIM ${st.reward} COINS! ✨` : `Come back tomorrow for Day ${st.nextDay}!`;
    btn.classList.toggle('opacity-60', !st.canClaim);
    btn.classList.toggle('cursor-not-allowed', !st.canClaim);
}

function claimDailyReward() {
    const got = claimDaily();
    if (!got) return renderDaily();
    playSound('reward');
    afterChange();
    renderDaily();
    updateMainMenuUI();
    toast(`You got ${got.reward} coins! See you tomorrow for Day ${got.day >= 7 ? 1 : got.day + 1}.`, { kind: 'happy' });
}

// ---- settings, sound ---------------------------------------------------------------

function applySound() {
    setSoundEnabled(gameState.settings.sound);
    const on = gameState.settings.sound;
    const hud = $('hud-sound');
    if (hud) { hud.textContent = on ? '🔊' : '🔇'; hud.setAttribute('aria-label', on ? 'Mute sounds' : 'Turn sounds on'); }
    const btn = $('toggle-sound');
    if (btn) {
        btn.textContent = on ? 'ON' : 'OFF';
        btn.className = `${on ? 'bg-emerald-500' : 'bg-gray-400'} text-white font-fredoka px-4 py-1.5 rounded-xl text-sm shadow cursor-pointer`;
    }
}

function toggleSound() {
    setSetting('sound', !gameState.settings.sound);
    applySound();
    playSound('tap');
}

function renderSettings() { applySound(); }

// ---- parent zone ---------------------------------------------------------------------

async function openParentZone() {
    if (!(await parentGate('The Parent Zone has stats and settings for grown-ups.'))) return;
    renderParentZone();
    showScreen('parent-zone');
}

function renderParentZone() {
    const s = gameState.stats;
    const set = (id, v) => { const el = $(id); if (el) el.textContent = v; };
    set('stat-flights', s.flights.toLocaleString());
    set('stat-sparkles', s.collectibles.toLocaleString());
    set('stat-friends', s.friends.toLocaleString());
    set('stat-worlds', `${gameState.unlockedWorlds.length} / ${WORLDS.length}`);
    set('stat-creatures', `${gameState.unlockedCreatures.length} / ${CREATURES.length}`);
    const st = dailyStatus();
    set('stat-streak', gameState.daily.streakDay ? `Day ${st.canClaim ? Math.max(0, st.day - 1) : st.day}` : '—');
}

function doReset() {
    resetGame();
    applySound();
    renderParentZone();
    updateMainMenuUI();
    updateCoinDisplays();
    toast('Progress reset. A fresh start!', { kind: 'gentle', withCreature: false });
}

// ---- flight ----------------------------------------------------------------------------

function startFlightJourney() {
    showScreen('flight');
    const c = currentCreature(), w = currentWorld();
    $('hud-creature-name').textContent = firstName(c);
    $('hud-ability').textContent = `✨ ${c.ability.name}`;
    $('hud-world-mech').textContent = `🌀 ${w.mechanicName}`;
    $('hud-collectible-icon').textContent = w.collectible;
    startFlight({ canvas: $('game-canvas'), creature: c, world: w, onComplete: completeFlight });
}

function completeFlight(r) {
    recordFlight({ worldId: r.worldId, collectibles: r.items, friends: r.friends, coins: r.coins });
    afterChange();
    const w = currentWorld();
    $('results-stars-container').innerHTML =
        '<span>⭐</span>'.repeat(r.stars) + `<span style="opacity:.25">${'⭐'.repeat(3 - r.stars)}</span>`;
    $('results-cheer').textContent = ['', 'Nice flying!', 'Great flying!', 'Amazing flying!'][r.stars];
    $('results-world-name').textContent = w.name;
    $('res-collectible-label').textContent = `${w.collectible} ${w.nameCol}:`;
    $('res-sparkles').textContent = `${r.items}/${r.itemsTotal}`;
    $('res-sparkle-bar').style.width = `${(r.items / r.itemsTotal) * 100}%`;
    $('res-friends').textContent = `${r.friends}/${r.friendsTotal}`;
    $('res-friend-bar').style.width = `${(r.friends / r.friendsTotal) * 100}%`;
    $('res-breakdown').innerHTML = r.breakdown.filter(b => b.coins > 0)
        .map(b => `<div class="flex justify-between"><span>${esc(b.label)}</span><span class="font-bold">+${b.coins}</span></div>`).join('');
    $('res-coins').textContent = r.coins;
    $('screen-results').classList.remove('hidden');
}

function pauseGame() {
    if (!isFlying()) return;
    pauseFlight();
    $('screen-pause').classList.remove('hidden');
}

function resumeGame() {
    $('screen-pause').classList.add('hidden');
    resumeFlight();
}

function restartFlight() {
    $('screen-pause').classList.add('hidden');
    $('screen-results').classList.add('hidden');
    startFlightJourney();
}

// ---- previews (splash, menu, shop thumbnails) -------------------------------------------

function runPreviews() {
    const previews = [
        ['splash-creature-canvas', CREATURES[0], 120, 120, 1],
        ['menu-creature-canvas', currentCreature(), 80, 80, 1],
        ...CREATURES.map(c => [`shop-canvas-${c.id}`, c, 60, 60, 0.45]),
    ];
    previews.forEach(([elId, creature, w, h, rate]) => {
        const el = $(elId);
        if (!el || el.offsetParent === null) return;
        const c = prepCanvas(el, w, h);
        c.clearRect(0, 0, w, h);
        drawCreatureInBox(c, creature, w, h, clockBeats(rate));
    });
    requestAnimationFrame(runPreviews);
}

// ---- boot --------------------------------------------------------------------------------

window.addEventListener('load', () => {
    loadGame();
    checkAchievements(gameState);   // quietly catch up anything already earned
    saveGame();
    applySound();
    loadSprites();
    setToastArtist((canvas, size) => {
        const c = prepCanvas(canvas, size, size);
        drawCreatureInBox(c, currentCreature(), size, size, 0.2);
    });
    updateMainMenuUI();
    updateCoinDisplays();
    initUI();
    holdToConfirm($('reset-progress'), 2000, doReset);
    requestAnimationFrame(runPreviews);
});

Object.assign(window, {
    safeClick, showScreen, pauseGame, resumeGame, restartFlight, claimDailyReward,
    toggleSound, openParentZone, selectOrUnlockCreature, selectWorld,
    confirmRealMoneyPurchase, cancelCheckout,
});
