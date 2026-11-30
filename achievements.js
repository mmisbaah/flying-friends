// Achievements are checked against the saved state after every change.
// `progress` returns [current, goal] for the achievements screen.
export const ACHIEVEMENTS = [
    {
        id: 'first_flight', title: 'First Flight', icon: '🚀',
        desc: 'Complete your very first flight.',
        progress: s => [s.stats.flights, 1],
    },
    {
        id: 'sky_explorer', title: 'Sky Explorer', icon: '🌍',
        desc: 'Unlock or fly in 3 different worlds.',
        progress: s => [new Set([...s.unlockedWorlds, ...s.stats.worldsFlown]).size, 3],
    },
    {
        id: 'friend_collector', title: 'Animal Friend', icon: '🐣',
        desc: 'Help 15 stranded friends.',
        progress: s => [s.stats.friends, 15],
    },
    {
        id: 'master_soarer', title: 'Master Soarer', icon: '⭐',
        desc: 'Collect 500 items in total.',
        progress: s => [s.stats.collectibles, 500],
    },
];

/** Marks newly earned achievements in `state` and returns them. */
export function checkAchievements(state) {
    const earned = [];
    for (const a of ACHIEVEMENTS) {
        if (state.achievements[a.id]) continue;
        const [cur, goal] = a.progress(state);
        if (cur >= goal) {
            state.achievements[a.id] = new Date().toISOString();
            earned.push(a);
        }
    }
    return earned;
}
