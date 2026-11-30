// World content. Unlock state lives in the save (state.js), not here.
// `mechanic` selects the world's special physics in flight.js:
//   thermals  rising air columns that lift you
//   gusts     telegraphed wind gusts that nudge you up or down
//   currents  floaty water with bubble streams that speed you up
//   caverns   narrow passages between floor crystals and ceiling spikes
//   bounce    marshmallow clouds that boing you upward
//   rings     star-ring paths that pay a bonus when flown in order
// `dark` worlds get a night overlay; Luna the Owl's glow reveals hidden stars.
export const WORLDS = [
    { id: 'meadow', name: 'Sunny Meadow', icon: '🌻', diff: 'Easy', tier: 'free', price: 0, color: '#38bdf8', sky2: '#bae6fd', groundColor: '#4ade80', desc: 'Bright, sunny meadows with warm rising breezes.', collectible: '🌻', nameCol: 'Sunflowers', mechanic: 'thermals', mechanicName: 'Warm Breezes' },
    { id: 'forest', name: 'Enchanted Forest', icon: '🌲', diff: 'Easy', tier: 'coins', price: 400, color: '#1e3a8a', sky2: '#1e40af', groundColor: '#15803d', desc: 'Magical trees, fireflies and gentle updrafts.', collectible: '🍄', nameCol: 'Magic Mushrooms', mechanic: 'thermals', mechanicName: 'Forest Updrafts' },
    { id: 'starry', name: 'Starry Sky', icon: '⭐', diff: 'Medium', tier: 'coins', price: 700, color: '#312e81', sky2: '#4338ca', groundColor: '#4338ca', desc: 'Dreamy starlit skies with star-ring paths.', collectible: '⭐', nameCol: 'Twinkling Stars', mechanic: 'rings', mechanicName: 'Star Rings', dark: true },
    { id: 'ocean', name: 'Underwater Kingdom', icon: '🌊', diff: 'Medium', tier: 'coins', price: 1000, color: '#0369a1', sky2: '#0ea5e9', groundColor: '#0284c7', desc: 'Floaty water and speedy bubble streams.', collectible: '🐚', nameCol: 'Sea Shells', mechanic: 'currents', mechanicName: 'Bubble Currents' },
    { id: 'clouds', name: 'Cotton Cloud Land', icon: '☁️', diff: 'Hard', tier: 'coins', price: 1300, color: '#60a5fa', sky2: '#dbeafe', groundColor: '#93c5fd', desc: 'Soft pastel dreamland with playful wind gusts.', collectible: '☁️', nameCol: 'Cloud Puffs', mechanic: 'gusts', mechanicName: 'Wind Gusts' },
    { id: 'crystal', name: 'Crystal Caves', icon: '💎', diff: 'Hard', tier: 'coins', price: 1600, color: '#581c87', sky2: '#3b0764', groundColor: '#7e22ce', desc: 'Shimmering gem caves with narrow passages.', collectible: '💎', nameCol: 'Gems', mechanic: 'caverns', mechanicName: 'Narrow Passages', dark: true },
    { id: 'rainbow', name: 'Rainbow Bridge', icon: '🌈', diff: 'Expert', tier: 'money', price: 1.99, color: '#ec4899', sky2: '#fbcfe8', groundColor: '#db2777', desc: 'A prismatic sky path full of star rings.', collectible: '🌈', nameCol: 'Rainbow Drops', mechanic: 'rings', mechanicName: 'Star Rings' },
    { id: 'galaxy', name: 'Deep Galaxy', icon: '🌌', diff: 'Expert', tier: 'money', price: 2.99, color: '#0f172a', sky2: '#1e1b4b', groundColor: '#1e1b4b', desc: 'Float among planets with star rings.', collectible: '🪐', nameCol: 'Planets', mechanic: 'rings', mechanicName: 'Low Gravity + Star Rings', dark: true, lowGravity: true },
    { id: 'volcano', name: 'Magma Mountain', icon: '🌋', diff: 'Master', tier: 'money', price: 3.99, color: '#7f1d1d', sky2: '#b45309', groundColor: '#991b1b', desc: 'Fiery peaks with strong hot updrafts.', collectible: '🔥', nameCol: 'Embers', mechanic: 'thermals', mechanicName: 'Hot Updrafts' },
    { id: 'candy', name: 'Sweet Candyland', icon: '🍬', diff: 'Master', tier: 'money', price: 4.99, color: '#f472b6', sky2: '#fbcfe8', groundColor: '#db2777', desc: 'Sugary skies with bouncy marshmallow clouds.', collectible: '🍬', nameCol: 'Candies', mechanic: 'bounce', mechanicName: 'Marshmallow Bounce' },
    { id: 'aurora', name: 'Aurora Borealis', icon: '✨', diff: 'Ultimate', tier: 'money', price: 5.99, color: '#065f46', sky2: '#134e4a', groundColor: '#047857', desc: 'Northern lights and gentle polar gusts.', collectible: '✨', nameCol: 'Stardust', mechanic: 'gusts', mechanicName: 'Polar Gusts', dark: true },
];
