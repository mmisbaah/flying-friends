"""
Flying Friends: browser and home-screen icons, rendered with Blender.

    python3 scripts/render_icon.py

Renders Sunny the Canary at high resolution with the creature rig from
render_creatures.py, places it on a rounded sky-blue tile, and writes:

  favicon.ico            16, 32 and 48 px (browser tabs)
  icons/icon-32.png      modern browsers
  icons/apple-touch-icon.png   180 px, opaque (iOS home screen)
  icons/icon-192.png, icons/icon-512.png   web app manifest
  icons/icon-maskable-512.png              Android adaptive icon (extra padding)
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_creatures as rc  # noqa: E402  (imports bpy first)

import bpy  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

ROOT = rc.ROOT
ICON_DIR = os.path.join(ROOT, "icons")
CREATURE = "canary"
FRAME = 3          # wings mid-stroke: reads clearly at tiny sizes
RES = 2600         # big enough that the bird is ~900 px wide after cropping


def render_mascot(tmp):
    c = next(x for x in rc.CREATURES if x["id"] == CREATURE)
    scene, cam = rc.setup_scene(96)
    root, body, wings, extras = rc.BUILDERS[c["kind"]](c)
    rc.animate(c, body, wings, extras)
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.frame_set(FRAME)
    path = os.path.join(tmp, "mascot.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = Image.open(path).convert("RGBA")
    return im.crop(im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())


def tile(mascot, size, pad=0.1, radius=0.22, rounded=True):
    """Mascot centred on a sky gradient tile, drawn at 2x then downscaled."""
    S = size * 2
    bg = Image.new("RGBA", (S, S))
    top, bottom = (125, 211, 252), (56, 189, 248)   # sky-300 -> sky-400
    grad = Image.new("RGBA", (1, S))
    for y in range(S):
        t = y / (S - 1)
        grad.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    bg = grad.resize((S, S))
    # soft sun glow behind the bird
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((S * 0.18, S * 0.12, S * 0.82, S * 0.76), fill=(254, 240, 138, 150))
    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(S * 0.08)))
    inner = int(S * (1 - 2 * pad))
    k = inner / max(mascot.width, mascot.height)   # fit (scales up or down)
    m = mascot.resize((max(1, round(mascot.width * k)), max(1, round(mascot.height * k))), Image.LANCZOS)
    bg.alpha_composite(m, ((S - m.width) // 2, (S - m.height) // 2 + int(S * 0.02)))
    if rounded:
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * radius), fill=255)
        bg.putalpha(mask)
    return bg.convert("RGBa").resize((size, size), Image.LANCZOS).convert("RGBA")


def main():
    os.makedirs(ICON_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        mascot = render_mascot(tmp)
    small = {s: tile(mascot, s, pad=0.04, radius=0.2) for s in (16, 32, 48)}
    small[32].save(os.path.join(ICON_DIR, "icon-32.png"), optimize=True)
    small[48].save(os.path.join(ROOT, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)],
                   append_images=[small[16], small[32]])
    # iOS draws its own rounded corners and needs an opaque square
    tile(mascot, 180, pad=0.1, rounded=False).convert("RGB").save(
        os.path.join(ICON_DIR, "apple-touch-icon.png"), optimize=True)
    for s in (192, 512):
        tile(mascot, s, pad=0.08).save(os.path.join(ICON_DIR, f"icon-{s}.png"), optimize=True)
    # maskable: keep the bird inside the central 80% safe zone, no transparency
    tile(mascot, 512, pad=0.2, rounded=False).save(os.path.join(ICON_DIR, "icon-maskable-512.png"), optimize=True)
    for f in sorted(os.listdir(ICON_DIR)) + ["../favicon.ico"]:
        print(f, os.path.getsize(os.path.join(ICON_DIR, f)), "bytes")


if __name__ == "__main__":
    main()
