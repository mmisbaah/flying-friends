// The one save object. Everything that should survive a reload lives here;
// creatures.js and worlds.js stay as read-only content definitions.
import { loadState, saveState, clearState } from './storage.js';
import { CREATURES } from './creatures.js';
import { WORLDS } from './worlds.js';

export const SAVE_VERSION = 1;
const STARTING_COINS = 1250; // same welcome balance the game always had

function defaults() {
    return {
        version: SAVE_VERSION,
        coins: STARTING_COINS,
        currentCreatureId: 'canary',
        currentWorldId: 'meadow',
        unlockedCreatures: CREATURES.filter(c => c.tier === 'free').map(c => c.id),
        unlockedWorlds: WORLDS.filter(w => w.tier === 'free').map(w => w.id),
        achievements: {},                 // id -> ISO date unlocked
        daily: { lastClaimDate: null, streakDay: 0 },
        stats: { flights: 0, collectibles: 0, friends: 0, worldsFlown: [] },
        settings: { sound: true },
    };
}

export const gameState = defaults();

const isStr = v => typeof v === 'string';
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const knownCreature = id => CREATURES.some(c => c.id === id);
const knownWorld = id => WORLDS.some(w => w.id === id);
const dateRe = /^\d{4}-\d{2}-\d{2}$/;

/** Builds a clean state from whatever was saved, dropping anything invalid. */
function sanitize(raw) {
    const d = defaults();
    if (!raw || typeof raw !== 'object' || raw.version !== SAVE_VERSION) return d;
    const s = d;
    if (isNum(raw.coins) && raw.coins >= 0) s.coins = Math.floor(raw.coins);
    if (Array.isArray(raw.unlockedCreatures)) {
        s.unlockedCreatures = [...new Set([...d.unlockedCreatures, ...raw.unlockedCreatures.filter(knownCreature)])];
    }
    if (Array.isArray(raw.unlockedWorlds)) {
        s.unlockedWorlds = [...new Set([...d.unlockedWorlds, ...raw.unlockedWorlds.filter(knownWorld)])];
    }
    if (isStr(raw.currentCreatureId) && s.unlockedCreatures.includes(raw.currentCreatureId)) s.currentCreatureId = raw.currentCreatureId;
    if (isStr(raw.currentWorldId) && s.unlockedWorlds.includes(raw.currentWorldId)) s.currentWorldId = raw.currentWorldId;
    if (raw.achievements && typeof raw.achievements === 'object') {
        for (const [k, v] of Object.entries(raw.achievements)) if (isStr(v)) s.achievements[k] = v;
    }
    if (raw.daily && typeof raw.daily === 'object') {
        if (isStr(raw.daily.lastClaimDate) && dateRe.test(raw.daily.lastClaimDate)) s.daily.lastClaimDate = raw.daily.lastClaimDate;
        if (isNum(raw.daily.streakDay) && raw.daily.streakDay >= 0 && raw.daily.streakDay <= 7) s.daily.streakDay = Math.floor(raw.daily.streakDay);
    }
    if (raw.stats && typeof raw.stats === 'object') {
        for (const k of ['flights', 'collectibles', 'friends']) {
            if (isNum(raw.stats[k]) && raw.stats[k] >= 0) s.stats[k] = Math.floor(raw.stats[k]);
        }
        if (Array.isArray(raw.stats.worldsFlown)) s.stats.worldsFlown = [...new Set(raw.stats.worldsFlown.filter(knownWorld))];
    }
    if (raw.settings && typeof raw.settings.sound === 'boolean') s.settings.sound = raw.settings.sound;
    return s;
}

function replaceState(next) {
    for (const k of Object.keys(gameState)) delete gameState[k];
    Object.assign(gameState, next);
}

export function loadGame() {
    replaceState(sanitize(loadState()));
    return gameState;
}

export function saveGame() {
    saveState(gameState);
}

export function resetGame() {
    clearState();
    replaceState(defaults());
    saveGame();
}

export const isCreatureUnlocked = id => gameState.unlockedCreatures.includes(id);
export const isWorldUnlocked = id => gameState.unlockedWorlds.includes(id);

export function unlockCreature(id) {
    if (!isCreatureUnlocked(id)) gameState.unlockedCreatures.push(id);
    gameState.currentCreatureId = id;
    saveGame();
}

export function unlockWorld(id) {
    if (!isWorldUnlocked(id)) gameState.unlockedWorlds.push(id);
    gameState.currentWorldId = id;
    saveGame();
}

export function addCoins(n) {
    gameState.coins = Math.max(0, gameState.coins + Math.round(n));
    saveGame();
}

export function spendCoins(n) {
    if (gameState.coins < n) return false;
    gameState.coins -= n;
    saveGame();
    return true;
}

export function setSetting(key, value) {
    gameState.settings[key] = value;
    saveGame();
}

// ---- Daily rewards -------------------------------------------------------

export const DAILY_REWARDS = [50, 75, 100, 125, 150, 200, 300]; // day 1..7, then repeats

// Local calendar date. `now` is injectable so tests can travel in time.
export function localDate(now = new Date()) {
    const p = n => String(n).padStart(2, '0');
    return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
}

function dayNumber(iso) {
    const [y, m, d] = iso.split('-').map(Number);
    return Math.round(Date.UTC(y, m - 1, d) / 86400000);
}

/** What the daily-reward screen should show right now. */
export function dailyStatus(now = new Date()) {
    const today = localDate(now);
    const { lastClaimDate, streakDay } = gameState.daily;
    if (lastClaimDate === today) {
        const next = streakDay >= 7 ? 1 : streakDay + 1;
        return { canClaim: false, day: streakDay, nextDay: next, reward: DAILY_REWARDS[streakDay - 1] };
    }
    const consecutive = lastClaimDate && dayNumber(today) - dayNumber(lastClaimDate) === 1;
    const day = consecutive ? (streakDay >= 7 ? 1 : streakDay + 1) : 1;
    return { canClaim: true, day, nextDay: day, reward: DAILY_REWARDS[day - 1] };
}

export function claimDaily(now = new Date()) {
    const st = dailyStatus(now);
    if (!st.canClaim) return null;
    gameState.daily = { lastClaimDate: localDate(now), streakDay: st.day };
    gameState.coins += st.reward;
    saveGame();
    return st;
}

// ---- Flights -------------------------------------------------------------

export function recordFlight({ worldId, collectibles, friends, coins }) {
    const s = gameState.stats;
    s.flights += 1;
    s.collectibles += collectibles;
    s.friends += friends;
    if (!s.worldsFlown.includes(worldId)) s.worldsFlown.push(worldId);
    gameState.coins += coins;
    saveGame();
}
