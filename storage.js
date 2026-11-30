// Raw localStorage access. Storage can be unavailable (private mode, blocked
// site data), so every call is guarded and the game keeps running without it.
export const SAVE_KEY = 'flying-friends-save-v1';

export function loadState() {
    try { return JSON.parse(localStorage.getItem(SAVE_KEY) || 'null'); } catch { return null; }
}

export function saveState(state) {
    try { localStorage.setItem(SAVE_KEY, JSON.stringify(state)); return true; } catch { return false; }
}

export function clearState() {
    try { localStorage.removeItem(SAVE_KEY); } catch { /* nothing to clear */ }
}
