# Flying Friends

A gentle side-scrolling flying game for young kids. Pick a flying friend, pick a world, and glide through it collecting treasures and helping stranded baby animals. There's no way to lose. Press and hold to steer (your friend flies to your finger), let go to glide down.

Plain HTML, CSS and ES modules. No build step, no dependencies to install.

**Play it:** https://flyingfriends.mellowpilot.com (Cloudflare Worker `flying-friends`).

## Running it

ES modules don't load from `file://`, so serve the folder over HTTP:

```bash
python3 -m http.server 4173
```

Then open http://127.0.0.1:4173. Styling comes from the Tailwind CDN and fonts from Google Fonts, so the first load needs a connection.

## How it plays

A flight lasts about 20 seconds. You earn 5 coins per item, 60 per friend helped, plus any bonuses, and get 1 to 3 stars. The rating is weighted 60% on items collected and 40% on friends helped. Bumping an obstacle never ends the run: your friend does a short dizzy spin and drops 2 or 3 items back into the air, so you can catch them again.

### The 11 flying friends

| Friend | Unlock | Ability |
| --- | --- | --- |
| Sunny the Canary | free | **Sunny Cheer**: +10 bonus coins for every 10 items |
| Bella the Butterfly | 300 coins | **Flutter Drift**: falls gently, wider pickup reach |
| Buzz the Bee | 450 coins | **Honey Magnet**: pulls nearby items in |
| Dottie the Dragonfly | 600 coins | **Quick Dart**: snappy steering, speed burst on every new tap |
| Sky the Bluebird | 750 coins | **Tailwind Glide**: smooth momentum, 12% faster cruise |
| Pip the Robin | 900 coins | **Friend Finder**: arrows point at friends ahead, +10 coins per friend |
| Majestic Eagle | premium | **Soaring Speed**: 30% faster, smaller hitbox |
| Luna the Owl | premium | **Starlight Glow**: lights up night worlds, finds hidden bonus stars |
| Ruby Hummingbird | premium | **Precision Hover**: holds still in the air when you let go |
| Puff Baby Dragon | premium | **Puff Shield**: shrugs off the first bump each flight |
| Solar Phoenix | premium | **Sparkle Trail**: a flame trail collects whatever it touches |

### The 11 worlds

| World | Special |
| --- | --- |
| Sunny Meadow, Enchanted Forest | warm thermals that lift you |
| Magma Mountain | stronger hot updrafts |
| Cotton Cloud Land, Aurora Borealis | wind gusts, announced a moment early by wind ribbons |
| Underwater Kingdom | floaty water and bubble currents that speed you up |
| Crystal Caves | narrow passages between floor crystals and ceiling spikes, gem clusters |
| Sweet Candyland | marshmallow clouds that bounce you up |
| Starry Sky, Rainbow Bridge, Deep Galaxy | star-ring paths: fly all five in order for a bonus (Galaxy also has low gravity) |

Starry Sky, Crystal Caves, Deep Galaxy and Aurora are night worlds. Each hides six bonus stars that only Luna the Owl can see.

### Progress, rewards and grown-ups

- **Saving.** Everything (coins, unlocks, selected friend and world, achievements, streak, stats, sound setting) lives in one versioned save under `flying-friends-save-v1` in localStorage. It's validated on load, so a broken or old save falls back to safe defaults instead of crashing, and it's written after every change.
- **Daily rewards.** A 7-day streak (50, 75, 100, 125, 150, 200 and 300 coins), based on the local calendar date. You can claim once per day; missing a day restarts at Day 1, and after Day 7 the cycle repeats.
- **Achievements.** First Flight (1 flight), Sky Explorer (3 worlds unlocked or flown), Animal Friend (15 friends helped), Master Soarer (500 items). A badge pops up when one unlocks.
- **Grown-up gate.** Premium purchases and the Parent Zone ask for a typed answer to a random sum on a keypad (for example `14 + 9` or `7 × 6`). The checkout behind it is a **demo**: no payment details are collected and no money is charged.
- **Parent Zone.** Real stats from zero (flights, items, friends, worlds and friends unlocked, streak) and a press-and-hold-for-2-seconds progress reset.
- **No pop-ups.** Messages appear as in-game toasts with your friend beside them; the game never calls `alert()`.
- **Sound.** Soft Web Audio effects (pickups that rise in pitch with a combo, friend chimes, bumps, boings, ring chimes, a finish fanfare). Mute from the 🔊 button in the flight HUD or in Settings; the choice is saved.

## Code layout

| File | What it does |
| --- | --- |
| `index.html`, `styles.css` | Screens and styles |
| `game.js` | Screen flow, shop, worlds, daily rewards, achievements, parent zone, results |
| `flight.js` | The flight: physics, abilities, world mechanics, obstacles, scoring, drawing |
| `state.js`, `storage.js` | Versioned save, validation, daily streak logic |
| `creatures.js`, `worlds.js`, `achievements.js` | Game content and achievement rules |
| `draw.js`, `sprites.js`, `worldart.js` | Creature drawing, creature sprites, world art loading and drawing |
| `ui.js`, `audio.js` | Toasts, badges, grown-up gate, hold-to-confirm; synthesized sound |
| `scripts/render_creatures.py` | Blender script for the creature sprites |
| `scripts/render_worlds.py` | Blender script for backgrounds, obstacles, collectibles and friends |
| `scripts/render_icon.py` | Blender script for the favicon and home-screen icons (`favicon.ico`, `icons/`) |
| `assets/sprites/`, `assets/world/` | Rendered art plus generated `manifest.js` files |

## Blender art pipeline

All art is modelled, lit and rendered by two Python scripts using Blender as a module (`pip install bpy pillow`). Nothing is hand-painted, so changing a colour or a shape means editing a number and re-running.

```bash
python3 scripts/render_creatures.py              # 11 creatures, 8-frame wing loops, ~4 min
python3 scripts/render_creatures.py --only owl
python3 scripts/render_worlds.py                 # all world art, ~4 min
python3 scripts/render_worlds.py --part backgrounds --only candy
python3 scripts/render_worlds.py --part obstacles
```

**Creatures** are built from rounded primitives with satin "vinyl toy" materials. Each one gets a keyframed 8-frame flap loop, rendered with Cycles from a 3/4 view and packed into `{id}.webp` / `{id}@2x.webp` strips. Tweak colours, proportions and flap angles or speed in the `CREATURES` list.

**Worlds** reuse the same helpers:

- three parallax layers per world: far hills or skyline, mid clouds or silhouettes, near ground. They scroll at 0.2×, 0.5× and 1×. Each layer is rendered with directional light, and every piece is placed three times one tile-width apart, so the strips tile seamlessly. The three layers are stacked in one `bg-{world}.webp`.
- a ground obstacle and an airborne one per world (trees, coral, jellyfish, crystals, stalactites, candy canes, storm clouds and more) in `obstacles@2x.webp`
- 11 collectibles, a bonus star, three stranded friends with two waving frames each, and the marshmallow cloud in `props@2x.webp`

`manifest.js` files describe every rectangle, anchor and size, and hitboxes are derived from them. World art totals about 242 KB and creature art about 288 KB at @2x. Every image loads lazily; until it arrives, or if it fails, the game draws simple vector shapes so it stays playable.

## Deploying

The live site is a Cloudflare Worker that carries every game file inside itself, served on the custom domain `flyingfriends.mellowpilot.com`. To publish an update, copy the game files (everything except `scripts/`, `docs/` and the README) into a folder and upload it:

```bash
mkdir -p /tmp/ff-site
git archive HEAD index.html styles.css *.js assets icons favicon.ico site.webmanifest | tar -x -C /tmp/ff-site
CLOUDFLARE_ACCOUNT_ID=<account id> python3 scripts/deploy_worker.py /tmp/ff-site flying-friends
```

The script reads the API token from an `Authorization: Bearer` header; outside a proxied environment, edit it to send your own token. HTML is served with `no-cache` so players get updates straight away, and every response carries `no-transform`, so Cloudflare injects nothing into the page (the zone's Web Analytics beacon included).
