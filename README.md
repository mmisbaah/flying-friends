# Flying Friends

A gentle side-scrolling flying game for young kids. Pick a flying friend, pick a world, and glide through it collecting sparkles and helping the little creatures you meet along the way. There's no way to lose. Touch or click and hold to steer up and down; let go and your friend drifts on its own.

Plain HTML, CSS and ES modules. No build step, no dependencies to install.

## Running it

ES modules don't load from `file://`, so serve the folder over HTTP:

```bash
python3 -m http.server 4173
```

Then open http://127.0.0.1:4173. Styling comes from the Tailwind CDN and fonts from Google Fonts, so the first load needs a connection.

## What's in the game

- **11 flying friends.** Sunny the Canary is free. Bella the Butterfly, Buzz the Bee, Dottie the Dragonfly, Sky the Bluebird and Pip the Robin unlock with coins. The Eagle, Luna the Owl, Ruby the Hummingbird, Puff the Baby Dragon and the Solar Phoenix are premium.
- **11 worlds**, from Sunny Meadow to Aurora Borealis, each with its own collectible.
- **A flight** lasts about 20 seconds. You earn 5 coins per collectible and 60 per friend helped, plus a 1–5 star rating.
- Achievements, a daily coin reward, settings, and a Parent Zone with play stats (tap the small button on the main menu three times).

Premium purchases go through a **simulated** checkout screen. No payment provider is connected and no money changes hands.

## Code layout

| File | What it does |
| --- | --- |
| `index.html` | All screens as markup; loads `game.js` as a module |
| `game.js` | Screen flow, shop, flight loop, rendering |
| `sprites.js` | Loads creature sprite sheets and draws animation frames |
| `creatures.js`, `worlds.js`, `achievements.js` | Game content |
| `state.js`, `storage.js` | Game state and localStorage helpers |
| `audio.js`, `ui.js` | Sound effects helper, pause-on-hide |
| `scripts/render_creatures.py` | Blender script that builds and renders the creature sprites |
| `assets/sprites/` | Rendered sprite strips plus the generated `manifest.js` |

## Creature sprites (Blender)

Every creature is modelled, animated and rendered by `scripts/render_creatures.py`. No hand-made art files are involved, so changing a colour or a wing shape means editing a number and re-running the script.

```bash
pip install bpy pillow                       # Blender as a Python module, plus Pillow
python3 scripts/render_creatures.py          # all 11 creatures, ~4 minutes on 4 CPU cores
python3 scripts/render_creatures.py --only owl phoenix
python3 scripts/render_creatures.py --save-blend   # also writes scripts/blend/{id}.blend to open in Blender
```

How it works:

1. Each creature is built from rounded primitives (ellipsoids, cones, tubes) with satin, clear-coated "vinyl toy" materials. Wings hang off pivot points at the shoulder; bird wings have a second joint so the tips trail the stroke.
2. An 8-frame flap loop is keyframed: apex, downstroke, bottom, recovery, with the body rising on the downstroke.
3. Cycles renders each frame from a 3/4 side view facing right, on a transparent background, under a soft studio rig (warm key, cool fill, two rim lights so edges stand out against any sky colour).
4. The frames are cropped to one shared box and packed into a horizontal strip: `{id}@2x.webp` and a half-size `{id}.webp`.
5. `assets/sprites/manifest.js` is regenerated with each creature's frame size, the body's anchor point inside the frame, and its flap speed.

Everything you'd normally want to change lives in the `CREATURES` list at the bottom of the script: colours, proportions, `flap.up` / `flap.down` (wing angles in degrees), `flap.speed` (wing beats relative to the base rhythm, so 2.2 for the hummingbird and 0.6 for the eagle) and `flap.snap` (how much quicker the downstroke is).

In the game, `sprites.js` downloads only the density the screen needs (@2x on high-density screens) and never blocks start-up. Until a sheet arrives, or if it fails to load, the original vector drawing for that creature's tier is used instead. Canvases are sized for the device pixel ratio, so @2x sprites stay sharp on phones.

## Known gaps

- Progress isn't saved yet. `storage.js` has `saveState()`, but nothing calls it, so coins and unlocks reset on reload.
- `audio.js` defines sound effects, but the game never plays them.
- The Settings toggles for sound and music change state only.
