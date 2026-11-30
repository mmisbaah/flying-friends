// Creature content. Unlock state lives in the save (state.js), not here.
// `ability` is shown on the shop card and in the flight HUD; the numbers in
// `stats` are read by flight.js.
export const CREATURES = [
    {
        id: 'canary', name: 'Sunny the Canary', icon: '🐦', tier: 'free', price: 0,
        desc: 'Cheerful and friendly starter companion!',
        ability: { name: 'Sunny Cheer', desc: '+10 bonus coins for every 10 items collected.' },
        stats: { cheer: true },
    },
    {
        id: 'butterfly', name: 'Bella the Butterfly', icon: '🦋', tier: 'coins', price: 300,
        desc: 'Graceful flyer with vibrant wings.',
        ability: { name: 'Flutter Drift', desc: 'Extra-gentle glide and a wider reach for items.' },
        stats: { gravity: 0.45, pickup: 1.5, steer: 0.8 },
    },
    {
        id: 'bee', name: 'Buzz the Bee', icon: '🐝', tier: 'coins', price: 450,
        desc: 'Energetic and quick pollinator.',
        ability: { name: 'Honey Magnet', desc: 'Pulls nearby items in with a golden glow.' },
        stats: { magnet: 150 },
    },
    {
        id: 'dragonfly', name: 'Dottie the Dragonfly', icon: '🪰', tier: 'coins', price: 600,
        desc: 'Super agile acrobatic flyer.',
        ability: { name: 'Quick Dart', desc: 'Snappy steering, and a speed burst every new tap.' },
        stats: { steer: 1.7, dart: true },
    },
    {
        id: 'bluebird', name: 'Sky the Bluebird', icon: '🐦', tier: 'coins', price: 750,
        desc: 'Loves soaring at high altitudes.',
        ability: { name: 'Tailwind Glide', desc: 'Smooth, steady momentum and a faster cruise.' },
        stats: { speed: 1.12, smooth: true },
    },
    {
        id: 'robin', name: 'Pip the Robin', icon: '🐤', tier: 'coins', price: 900,
        desc: 'Always cheerful and energetic.',
        ability: { name: 'Friend Finder', desc: 'Spots friends early and earns +10 coins per friend.' },
        stats: { finder: true, friendBonus: 10 },
    },
    {
        id: 'eagle', name: 'Majestic Eagle', icon: '🦅', tier: 'money', price: 1.99,
        desc: 'King of the high alpine skies.',
        ability: { name: 'Soaring Speed', desc: 'The fastest flyer, with extra room around obstacles.' },
        stats: { speed: 1.3, hitbox: 0.7 },
    },
    {
        id: 'owl', name: 'Luna the Owl', icon: '🦉', tier: 'money', price: 2.49,
        desc: 'Wise nighttime celestial flyer.',
        ability: { name: 'Starlight Glow', desc: 'Lights up night worlds and finds hidden bonus stars.' },
        stats: { glow: true },
    },
    {
        id: 'hummingbird', name: 'Ruby Hummingbird', icon: '🐦', tier: 'money', price: 2.99,
        desc: 'Lightning-fast hovering wings.',
        ability: { name: 'Precision Hover', desc: 'Stays perfectly still in the air when you let go.' },
        stats: { hover: true, steer: 1.3 },
    },
    {
        id: 'dragon', name: 'Puff Baby Dragon', icon: '🐉', tier: 'money', price: 3.49,
        desc: 'Magical warm flame guardian.',
        ability: { name: 'Puff Shield', desc: 'Shrugs off the first bump each flight with a puff of smoke.' },
        stats: { shield: true },
    },
    {
        id: 'phoenix', name: 'Solar Phoenix', icon: '🔥', tier: 'money', price: 4.99,
        desc: 'Legendary radiant firebird.',
        ability: { name: 'Sparkle Trail', desc: 'A glowing flame trail collects anything it touches.' },
        stats: { trail: true },
    },
];
