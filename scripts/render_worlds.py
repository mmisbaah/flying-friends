"""
Flying Friends: world art, built and rendered with Blender.

Companion to render_creatures.py and built from the same toy-style helpers.
Renders three groups of assets:

  backgrounds  three tileable parallax layers per world (far / mid / near),
               stacked into one image per world: assets/world/bg-{world}.webp
  obstacles    a ground obstacle and an airborne one per world, packed into
               assets/world/obstacles@2x.webp
  props        collectibles, the bonus star, three stranded friends (two
               waving frames each) and the bouncy marshmallow cloud, packed
               into assets/world/props@2x.webp

and writes assets/world/manifest.js with every rectangle, anchor and size.

    python3 scripts/render_worlds.py                      # everything
    python3 scripts/render_worlds.py --part backgrounds --only candy ocean
    python3 scripts/render_worlds.py --part props --samples 48
"""

import argparse
import json
import math
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_creatures as rc  # noqa: E402  (imports bpy first)

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

ROOT = rc.ROOT
OUT_DIR = os.path.join(ROOT, "assets", "world")

ball, cone, tube, vinyl, gradient = rc.ball, rc.cone, rc.tube, rc.vinyl, rc.gradient

# Background strips: W world units wide, rendered at BG_PPU pixels per unit.
# They're soft and sit behind the action, so one density (@1x) is enough.
W = 16.0
BG_PPU = 48
LAYER_H = {"far": 5.0, "mid": 4.0, "near": 2.5}
LAYER_SPEED = {"far": 0.2, "mid": 0.5, "near": 1.0}


# --------------------------------------------------------------------------
# Extra shapes
# --------------------------------------------------------------------------

def box(name, x0, x1, z0, z1, color, y=4.0, depth=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    return rc._mesh_obj(name, bm, mat(color), ((x0 + x1) / 2, y, (z0 + z1) / 2), (0, 0, 0),
                        (x1 - x0, depth, z1 - z0), None, smooth=False)


def cyl(name, base, r, h, color, rot=(0, 0, 0), parent=None):
    return cone(name, base, r, r, h, mat(color), parent, rot=rot)


def star_mesh(name, loc, r_out, r_in, depth, color, points=5, rot=(0, 0, 0), emit=0.0, metal=0.0):
    """Puffy star facing the camera (built in XZ, extruded along Y, subdivided)."""
    bm = bmesh.new()
    verts = []
    for i in range(points * 2):
        a = math.pi / 2 + i * math.pi / points
        r = r_out if i % 2 == 0 else r_in
        verts.append(bm.verts.new((r * math.cos(a), 0, r * math.sin(a))))
    face = bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    moved = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, depth, 0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, -depth / 2, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = rc._mesh_obj(name, bm, vinyl(color, rough=0.3, coat=0.7, emit=emit, metal=metal),
                     loc, rot, (1, 1, 1), None)
    m = o.modifiers.new("soft", "SUBSURF")
    m.levels = m.render_levels = 2
    return o


def ring(name, center, radius, thickness, color, tilt=(-14, 16, 0), emit=0.0):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thickness
    cu.bevel_resolution = 4
    sp = cu.splines.new("NURBS")
    n = 16
    sp.points.add(n - 1)
    for i in range(n):
        a = 2 * math.pi * i / n
        sp.points[i].co = (radius * math.cos(a), radius * math.sin(a), 0, 1)
    sp.use_cyclic_u = True
    sp.order_u = 4
    sp.resolution_u = 8
    cu.materials.append(vinyl(color, emit=emit))
    o = rc.link(bpy.data.objects.new(name, cu))
    o.location = center
    o.rotation_euler = rc.rad(tilt)
    return o


def mat(color, emit=0.0, alpha=1.0):
    # backgrounds use a softer, less glossy finish than the characters
    return vinyl(color, rough=0.55, coat=0.2, emit=emit, alpha=alpha)


# --------------------------------------------------------------------------
# Scenery pieces (front view: x across, z up, y = depth, camera at -y)
# --------------------------------------------------------------------------

def hill(x, z, rx, rz, color, y=3.0):
    ball("hill", (x, y, z), (rx, 1.5, rz), mat(color))


def round_tree(x, z, s, leaf, trunk, y=1.0, fruit=None):
    cyl("trunk", (x, y, z), 0.12 * s, 0.7 * s, trunk)
    ball("canopy", (x, y, z + 0.95 * s), (0.55 * s, 0.5 * s, 0.5 * s), mat(leaf))
    ball("canopy2", (x - 0.32 * s, y - 0.05, z + 0.72 * s), 0.36 * s, mat(leaf))
    ball("canopy3", (x + 0.34 * s, y - 0.05, z + 0.76 * s), 0.34 * s, mat(leaf))
    if fruit:
        for dx, dz in ((-0.25, 1.0), (0.2, 1.15), (0.3, 0.75)):
            ball("fruit", (x + dx * s, y - 0.5 * s, z + dz * s), 0.07 * s, vinyl(fruit))


def pine(x, z, s, leaf, trunk, y=1.0, snow=None):
    cyl("trunk", (x, y, z), 0.1 * s, 0.35 * s, trunk)
    for i, (r, h, dz) in enumerate(((0.55, 0.7, 0.25), (0.44, 0.6, 0.6), (0.32, 0.52, 0.92))):
        cone("tier", (x, y, z + dz * s), r * s, 0.04 * s, h * s, mat(leaf))
        if snow:  # a soft snow skirt on each tier's brim plus a snowy tip
            ball("snow", (x, y, z + (dz + 0.04) * s), (r * s * 1.02, r * s * 1.02, 0.07 * s), mat(snow))
    if snow:
        ball("snowtip", (x, y, z + 1.38 * s), 0.09 * s, mat(snow))


def cloud(x, z, s, color, y=0.0, alpha=1.0, emit=0.0):
    m = mat(color, emit=emit, alpha=alpha)
    for dx, dz, r in ((0, 0.18, 0.42), (-0.45, 0, 0.32), (0.45, 0.02, 0.34),
                      (-0.2, 0.05, 0.36), (0.22, 0.1, 0.36)):
        ball("puff", (x + dx * s, y, z + dz * s), (r * s, r * s * 0.8, r * s * 0.85), m)


def flower(x, z, s, petal, center="#a16207", y=-0.3, glow=0.0):
    tube("stem", [(x, y, z), (x + 0.04 * s, y, z + 0.25 * s), (x, y, z + 0.5 * s)], 0.025 * s,
         mat("#16a34a"))
    c = Vector((x, y - 0.05, z + 0.55 * s))
    for i in range(7):
        a = 2 * math.pi * i / 7
        ball("petal", c + Vector((math.cos(a) * 0.12 * s, 0.02, math.sin(a) * 0.12 * s)),
             (0.08 * s, 0.03 * s, 0.08 * s), mat(petal, emit=glow))
    ball("center", c + Vector((0, -0.03, 0)), (0.07 * s, 0.04 * s, 0.07 * s), mat(center, emit=glow))


def mushroom(x, z, s, cap="#ef4444", y=-0.2, glow=0.0):
    cyl("stem", (x, y, z), 0.09 * s, 0.32 * s, "#fef3c7")
    ball("cap", (x, y, z + 0.34 * s), (0.28 * s, 0.24 * s, 0.17 * s), mat(cap, emit=glow))
    for dx, dz in ((-0.12, 0.42), (0.1, 0.44), (0.0, 0.48)):
        ball("dot", (x + dx * s, y - 0.18 * s, z + dz * s), 0.04 * s, mat("#ffffff"))


def rock(x, z, s, color, y=-0.1):
    ball("rock", (x, y, z), (0.35 * s, 0.25 * s, 0.22 * s), mat(color))


def crystal(x, z, s, color, tilt=0.0, y=0.0, glow=0.6):
    m = vinyl(color, rough=0.15, coat=0.9, emit=glow)
    cone("crystal", (x, y, z - 0.05 * s), 0.16 * s, 0.0, 0.7 * s, m, rot=(0, tilt, 0))
    cone("crystal_b", (x + 0.14 * s, y + 0.05, z - 0.05 * s), 0.1 * s, 0.0, 0.42 * s, m,
         rot=(0, tilt + 22, 0))


def kelp(x, z, h, color, y=1.0, phase=0.0):
    pts = [(x + 0.18 * math.sin(phase + i * 1.3), y, z + h * i / 5) for i in range(6)]
    tube("kelp", pts, 0.09, mat(color), radii=[1.0, 1.0, 0.9, 0.8, 0.6, 0.4])
    for i in range(1, 5):
        p = pts[i]
        ball("leaf", (p[0] + 0.14 * (-1) ** i, y - 0.05, p[2]), (0.16, 0.05, 0.08), mat(color),
             rot=(0, 25 * (-1) ** i, 0))


def stalactite(x, ztop, length, color, tip=None, y=0.5):
    cone("stalactite", (x, y, ztop + 0.05), 0.28 * length / 1.5, 0.02, length, mat(color),
         rot=(180, 0, 0))
    if tip:
        ball("tip", (x, y - 0.1, ztop - length * 0.92), 0.07, vinyl(tip, emit=1.2))


def volcano(x, z, s, rock_c, lava, y=2.0):
    cone("cone", (x, y, z), 1.5 * s, 0.35 * s, 1.6 * s, mat(rock_c))
    ball("crater", (x, y - 0.2, z + 1.6 * s), (0.36 * s, 0.2 * s, 0.08 * s), vinyl(lava, emit=3.0))
    for k in (-1, 1):
        tube("lava", [(x + k * 0.2 * s, y - 0.7 * s, z + 1.55 * s),
                      (x + k * 0.45 * s, y - 0.9 * s, z + 1.0 * s),
                      (x + k * 0.7 * s, y - 1.1 * s, z + 0.4 * s)], 0.05 * s,
             vinyl(lava, emit=2.5))


def planet(x, z, r, color, ring_c=None, y=2.0):
    ball("planet", (x, y, z), r, gradient("planet", color, ring_c or color, 0.0, r * 1.3))
    if ring_c:
        ring("ring", (x, y, z), r * 1.55, r * 0.07, ring_c)


def twinkle(x, z, r, color="#fef9c3", y=1.0):
    ball("star", (x, y, z), r, vinyl(color, emit=5.0))


def ribbon(x, z, span, color, y=1.0, phase=0.0):
    pts = [(x - span / 2 + span * i / 6, y, z + 0.35 * math.sin(phase + i * 1.1)) for i in range(7)]
    tube("aurora", pts, 0.16, vinyl(color, emit=2.2, alpha=0.6),
         radii=[0.3, 0.8, 1.0, 1.0, 1.0, 0.8, 0.3])


def rainbow(x, z, r, y=2.5):
    for i, c in enumerate(("#f87171", "#fb923c", "#facc15", "#4ade80", "#60a5fa", "#a78bfa")):
        rr = r - i * 0.16
        pts = [(x + rr * math.cos(a), y, z + rr * math.sin(a))
               for a in [math.pi * k / 10 for k in range(11)]]
        tube("band", pts, 0.08, vinyl(c, rough=0.4, coat=0.4, emit=0.3))


def lollipop(x, z, s, c1, c2, y=1.0):
    cyl("stick", (x, y, z), 0.04 * s, 0.75 * s, "#fefce8")
    m = rc.stripes("swirl", c1, c2, 22.0)
    ball("pop", (x, y, z + 0.95 * s), (0.32 * s, 0.1 * s, 0.32 * s), m)


def gumdrop(x, z, s, color, y=-0.2):
    ball("gumdrop", (x, y, z + 0.1 * s), (0.2 * s, 0.18 * s, 0.22 * s),
         vinyl(color, rough=0.25, coat=0.9))


def snowman_hill(x, z, rx, rz, y=3.0):
    hill(x, z, rx, rz, "#f8fafc", y)


def mountain(x, z, s, rock_c, snow="#f8fafc", y=3.0):
    cone("mountain", (x, y, z), 1.4 * s, 0.12 * s, 2.4 * s, mat(rock_c))
    cone("cap", (x, y - 0.02, z + 1.45 * s), 0.6 * s, 0.11 * s, 0.97 * s, mat(snow))


def coral(x, z, s, color, y=0.0):
    m = vinyl(color, rough=0.45, coat=0.5)
    for k, (dx, h, lean) in enumerate(((0, 1.0, 0), (-0.25, 0.75, -0.3), (0.28, 0.82, 0.35))):
        pts = [(x + dx * s, y, z), (x + (dx + lean * 0.3) * s, y, z + h * 0.5 * s),
               (x + (dx + lean * 0.6) * s, y, z + h * s)]
        tube("branch", pts, 0.09 * s, m, radii=[1.0, 0.85, 0.7])
        ball("tip", pts[-1], 0.1 * s, m)


def starfish(x, z, s, color, y=-0.3):
    star_mesh("starfish", (x, y, z + 0.12 * s), 0.22 * s, 0.09 * s, 0.06 * s, color)


def shell(x, z, s, color, y=-0.3):
    m = rc.stripes("shell", color, "#fff7ed", 30.0)
    ball("shell", (x, y, z + 0.1 * s), (0.2 * s, 0.08 * s, 0.16 * s), m)


def crater(x, z, s, color, y=-0.2):
    ball("crater", (x, y, z), (0.4 * s, 0.1 * s, 0.07 * s), mat(color))


def grass(x, z, s, color, y=-0.35):
    for dx in (-0.06, 0.0, 0.06):
        cone("blade", (x + dx * s, y, z - 0.02), 0.045 * s, 0.0, 0.22 * s, mat(color),
             rot=(0, dx * 180, 0))


def ground(z_top, color, bump_color=None, y=0.4, bump=0.28):
    box("ground", -W, 2 * W, -3, z_top - 0.1, color, y=y + 0.5, depth=2.5)


def bumps(z_top, color, r=0.42, step=0.62, y=-0.1, seed=0):
    rng = random.Random(seed)
    n = int(W / step)
    for i in range(n):
        x = i * step + rng.uniform(-0.1, 0.1)
        rr = r * rng.uniform(0.85, 1.15)
        for dx in (-W, 0, W):
            ball("bump", (x + dx, y, z_top - rr * 0.55), (rr, 0.5, rr * 0.75), mat(color))


# --------------------------------------------------------------------------
# Worlds: each layer is a function that places its scenery. Placement goes
# through wrap(), which draws every piece three times (x - W, x, x + W) so
# the strip tiles seamlessly. Sun lighting is directional, so all three
# copies shade identically.
# --------------------------------------------------------------------------

def wrap(fn, x, *args, **kw):
    for dx in (-W, 0.0, W):
        fn(x + dx, *args, **kw)


def spread(n, rng, jitter=0.3):
    return [(i + 0.5 + rng.uniform(-jitter, jitter)) * W / n for i in range(n)]


def L_hills(colors, trees=None, tree_fn=None, n=7, base=1.0, hmax=2.4, seed=1, fill=None):
    def build():
        rng = random.Random(seed)
        for i, x in enumerate(spread(n, rng, 0.25)):
            rx, rz = rng.uniform(1.8, 2.6), rng.uniform(base + 0.4, hmax)
            wrap(hill, x, 0.0, rx, rz, colors[i % len(colors)], y=3.0 + (i % 2) * 0.6)
            if tree_fn:
                for k in range(rng.randint(1, 2)):
                    tx = x + rng.uniform(-rx * 0.4, rx * 0.4)
                    tz = rz * math.sqrt(max(0.0, 1 - ((tx - x) / rx) ** 2)) - 0.12
                    wrap(tree_fn, tx, tz, rng.uniform(0.55, 0.8), *trees, y=1.6)
        box("fill", -W, 2 * W, -3, base, fill or colors[0], y=5.0)
    return build


def L_clouds(colors, n=6, zmin=2.6, zmax=3.5, smin=0.7, smax=1.2, seed=2, alpha=1.0, emit=0.0):
    def build():
        rng = random.Random(seed)
        for i, x in enumerate(spread(n, rng, 0.35)):
            wrap(cloud, x, rng.uniform(zmin, zmax), rng.uniform(smin, smax),
                 colors[i % len(colors)], alpha=alpha, emit=emit)
    return build


def L_ground(color, bump_color, decor, z_top=1.0, seed=3):
    def build():
        ground(z_top, color)
        bumps(z_top + 0.25, bump_color, seed=seed)
        rng = random.Random(seed + 10)
        for fn, n, args in decor:
            for x in spread(n, rng, 0.45):
                wrap(fn, x, z_top + 0.12, rng.uniform(0.8, 1.15), *args)
    return build


def L_items(fn, n, zmin, zmax, args, seed=4, smin=0.8, smax=1.2):
    def build():
        rng = random.Random(seed)
        for x in spread(n, rng, 0.4):
            wrap(fn, x, rng.uniform(zmin, zmax), rng.uniform(smin, smax), *args)
    return build


def combine(*builders):
    def build():
        for b in builders:
            b()
    return build


WORLDS = {
    "meadow": {
        "far": L_hills(["#86efac", "#6ee7b7", "#a7f3d0"], trees=("#22c55e", "#92400e"),
                       tree_fn=round_tree),
        "mid": L_clouds(["#ffffff", "#f0f9ff"]),
        "near": L_ground("#22c55e", "#4ade80",
                         [(flower, 9, ("#facc15", "#92400e")), (grass, 14, ("#16a34a",)),
                          (flower, 5, ("#f472b6", "#fde047"))]),
        "mid_anchor": "top",
    },
    "forest": {
        "far": L_hills(["#166534", "#14532d", "#15803d"], trees=("#14532d", "#422006"),
                       tree_fn=pine, n=6),
        "mid": combine(L_items(round_tree, 5, 0.0, 0.0, ("#15803d", "#713f12"), smin=1.6, smax=2.0),
                       L_items(twinkle, 14, 1.0, 3.6, (), smin=0.04, smax=0.07)),
        "near": L_ground("#14532d", "#166534",
                         [(mushroom, 6, ("#ef4444",)), (grass, 14, ("#15803d",)),
                          (mushroom, 3, ("#f97316",))]),
        "mid_anchor": "bottom",
    },
    "starry": {
        "far": combine(L_hills(["#4338ca", "#3730a3", "#4f46e5"], n=6),
                       lambda: wrap(lambda x: ball("moon", (x, 4.0, 3.9), 0.55,
                                                   vinyl("#fef9c3", emit=2.5)), 11.0)),
        "mid": combine(L_items(twinkle, 22, 0.6, 3.8, (), smin=0.04, smax=0.08),
                       L_clouds(["#6d28d9", "#7c3aed"], n=4, zmin=2.9, zmax=3.4, alpha=0.75)),
        "near": L_ground("#312e81", "#3730a3",
                         [(flower, 8, ("#67e8f9", "#f0abfc", 0, 1.5)), (grass, 12, ("#4338ca",))]),
        "mid_anchor": "top",
    },
    "ocean": {
        "far": combine(L_hills(["#075985", "#0c4a6e", "#0369a1"], n=6, hmax=2.0),
                       L_items(rock, 6, 1.2, 1.8, ("#164e63",), smin=1.2, smax=1.8)),
        "mid": lambda: [wrap(kelp, x, 0.0, h, c, phase=x)
                        for x, h, c in ((1.2, 3.2, "#059669"), (3.8, 2.4, "#10b981"),
                                        (6.5, 3.5, "#047857"), (9.4, 2.6, "#10b981"),
                                        (12.0, 3.0, "#059669"), (14.6, 2.2, "#34d399"))],
        "near": L_ground("#fcd34d", "#fde68a",
                         [(shell, 6, ("#fb7185",)), (starfish, 4, ("#f97316",)),
                          (coral, 3, ("#f472b6",)), (rock, 4, ("#a8a29e",))]),
        "mid_anchor": "bottom",
    },
    "clouds": {
        "far": L_clouds(["#e0f2fe", "#bfdbfe", "#dbeafe"], n=6, zmin=0.6, zmax=1.6, smin=2.2,
                        smax=3.0, seed=7),
        "mid": L_clouds(["#ffffff", "#fce7f3"], n=5, zmin=2.6, zmax=3.4),
        "near": combine(lambda: box("floor", -W, 2 * W, -3, 0.9, "#eff6ff", y=1.0),
                        L_clouds(["#ffffff", "#f8fafc"], n=10, zmin=0.9, zmax=1.1, smin=0.9,
                                 smax=1.2, seed=8)),
        "mid_anchor": "top",
    },
    "crystal": {
        "far": combine(L_hills(["#4c1d95", "#3b0764", "#581c87"], n=6),
                       L_items(crystal, 6, 1.1, 1.8, ("#c084fc",), smin=1.2, smax=1.7, seed=9)),
        "mid": lambda: [wrap(stalactite, x, 4.0, ln, "#3b0764", tip)
                        for x, ln, tip in ((0.8, 1.6, "#e879f9"), (2.7, 1.0, None),
                                           (4.6, 2.0, "#67e8f9"), (7.3, 1.2, "#e879f9"),
                                           (9.6, 1.8, None), (12.0, 1.1, "#67e8f9"),
                                           (14.2, 1.5, "#e879f9"))],
        "near": L_ground("#3b0764", "#4c1d95",
                         [(crystal, 6, ("#e879f9",)), (crystal, 4, ("#67e8f9",)),
                          (rock, 4, ("#2e1065",))]),
        "mid_anchor": "top",
    },
    "rainbow": {
        "far": combine(L_hills(["#f9a8d4", "#fbcfe8", "#f0abfc"], n=6),
                       lambda: wrap(rainbow, 8.0, 0.4, 3.6)),
        "mid": L_clouds(["#ffffff", "#fdf2f8"], n=5),
        "near": L_ground("#ec4899", "#f472b6",
                         [(flower, 8, ("#ffffff", "#facc15")), (flower, 6, ("#a78bfa", "#fde047")),
                          (grass, 10, ("#db2777",))]),
        "mid_anchor": "top",
    },
    "galaxy": {
        "far": lambda: [wrap(planet, x, z, r, c, rc_) for x, z, r, c, rc_ in
                        ((3.0, 3.4, 0.9, "#a78bfa", "#f0abfc"), (9.5, 2.4, 0.45, "#38bdf8", None),
                         (13.2, 3.9, 0.3, "#fb7185", None))] +
        [wrap(twinkle, x, z, 0.04) for x, z in
         ((1, 4.6), (2.2, 1.8), (5.4, 4.2), (6.8, 2.7), (8.1, 4.5), (11.0, 3.2), (12.3, 1.6),
          (14.8, 2.9), (15.5, 4.4), (4.6, 1.2), (10.4, 4.7))],
        "mid": L_items(rock, 7, 1.0, 3.4, ("#6b7280",), smin=0.6, smax=1.1, seed=11),
        "near": L_ground("#475569", "#64748b",
                         [(crater, 6, ("#334155",)), (rock, 5, ("#94a3b8",))]),
        "mid_anchor": "top",
    },
    "volcano": {
        "far": combine(lambda: [wrap(volcano, x, 0.0, s, "#57202a", "#fb923c")
                                for x, s in ((3.0, 1.2), (10.5, 0.9))],
                       L_hills(["#7f1d1d", "#5b1414"], n=5, hmax=1.6, base=0.6)),
        "mid": L_clouds(["#78716c", "#57534e"], n=5, alpha=0.85),
        "near": L_ground("#450a0a", "#5b1414",
                         [(rock, 6, ("#292524",)), (crystal, 4, ("#f97316", 0, 0, 2.0))]),
        "mid_anchor": "top",
    },
    "candy": {
        "far": L_hills(["#fbcfe8", "#ddd6fe", "#bae6fd"], trees=("#f472b6", "#ffffff"),
                       tree_fn=lollipop, n=6),
        "mid": L_clouds(["#f9a8d4", "#bae6fd", "#ddd6fe"], n=5),
        "near": L_ground("#f9a8d4", "#fbcfe8",
                         [(gumdrop, 8, ("#a78bfa",)), (gumdrop, 6, ("#34d399",)),
                          (gumdrop, 6, ("#fb923c",))]),
        "mid_anchor": "top",
    },
    "aurora": {
        "far": combine(lambda: [wrap(mountain, x, 0.0, s, "#64748b")
                                for x, s in ((2.5, 1.2), (6.8, 0.9), (11.0, 1.35), (14.6, 0.85))],
                       L_hills(["#e2e8f0", "#f1f5f9"], n=6, hmax=1.4, base=0.6)),
        "mid": lambda: [wrap(ribbon, x, z, 7.0, c, phase=x)
                        for x, z, c in ((3.5, 3.1, "#34d399"), (10.5, 3.4, "#2dd4bf"),
                                        (7.0, 2.6, "#a78bfa"))],
        "near": L_ground("#e2e8f0", "#f8fafc",
                         [(pine, 5, ("#065f46", "#422006", -0.2, "#ffffff")),
                          (rock, 4, ("#94a3b8",))]),
        "mid_anchor": "top",
    },
}


def setup_bg(layer, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rc._mat_cache.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.film_transparent = True
    h = LAYER_H[layer]
    s.render.resolution_x = int(W * BG_PPU)
    s.render.resolution_y = int(h * BG_PPU)
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "Standard"
    s.view_settings.exposure = -0.1
    world = bpy.data.worlds.new("w")
    s.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = rc.hex_lin("#e0f2fe")
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = W
    cam = rc.link(bpy.data.objects.new("cam", cd))
    cam.location = (W / 2, -30, h / 2)
    cam.rotation_euler = (math.radians(90), 0, 0)
    s.camera = cam
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(25)
    so = rc.link(bpy.data.objects.new("sun", sun))
    so.rotation_euler = Vector((0.5, 1.0, -0.9)).to_track_quat("-Z", "Y").to_euler()
    return s


def render_backgrounds(only, samples, tmp):
    from PIL import Image

    out = {}
    for wid, spec in WORLDS.items():
        if only and wid not in only:
            continue
        print(f"[bg] {wid}", flush=True)
        layers = {}
        for layer in ("far", "mid", "near"):
            s = setup_bg(layer, samples)
            spec[layer]()
            p = os.path.join(tmp, f"bg_{wid}_{layer}.png")
            s.render.filepath = p
            bpy.ops.render.render(write_still=True)
            layers[layer] = Image.open(p).convert("RGBA")
        wpx = layers["far"].width
        sheet = Image.new("RGBA", (wpx, sum(im.height for im in layers.values())), (0, 0, 0, 0))
        y = 0
        meta = {"src": f"bg-{wid}.webp", "w": wpx, "layers": {}}
        for layer in ("far", "mid", "near"):
            im = layers[layer]
            sheet.paste(im, (0, y))
            anchor = spec.get("mid_anchor", "top") if layer == "mid" else "bottom"
            meta["layers"][layer] = {"y": y, "h": im.height, "speed": LAYER_SPEED[layer],
                                     "anchor": anchor}
            y += im.height
        path = os.path.join(OUT_DIR, meta["src"])
        sheet.save(path, "WEBP", quality=62, alpha_quality=70, method=6)
        meta["bytes"] = os.path.getsize(path)
        out[wid] = meta
    return out


# --------------------------------------------------------------------------
# Obstacles and props: rendered with the creature camera and light rig so
# they match the characters, then packed into atlases.
# --------------------------------------------------------------------------

def ob_tree(leaf, trunk, fruit=None):
    def b():
        round_tree(0, -1.6, 2.4, leaf, trunk, y=0.0, fruit=fruit)
    return b


def ob_pine(leaf, trunk, snow=None):
    def b():
        pine(0, -1.6, 2.6, leaf, trunk, y=0.0, snow=snow)
    return b


def ob_cloud(color, bolt=None):
    def b():
        cloud(0, 0.3, 1.5, color)
        if bolt:
            m = vinyl(bolt, emit=2.5)
            tube("bolt", [(0.1, -0.4, -0.15), (-0.12, -0.4, -0.45), (0.12, -0.4, -0.6),
                          (-0.05, -0.4, -0.95)], 0.05, m)
    return b


def ob_coral(color):
    def b():
        coral(0, -1.6, 2.2, color)
        coral(0.5, -1.6, 1.4, "#fb923c", y=-0.3)
        rock(0, -1.6, 2.0, "#a8a29e", y=0.3)
    return b


def ob_jelly(color):
    def b():
        m = vinyl(color, rough=0.2, coat=0.9, alpha=0.75, film=300)
        ball("bell", (0, 0, 0.35), (0.55, 0.5, 0.42), m)
        rc.eyes(None, (0, 0, 0.35), 0.5, 0.09, yaw=30, pitch=-5)
        for i in range(5):
            x = -0.32 + i * 0.16
            tube("tentacle", [(x, 0, 0.05), (x + 0.06, 0, -0.3), (x - 0.04, 0, -0.65),
                              (x + 0.03, 0, -0.95)], 0.035, m)
    return b


def ob_crystal(colors):
    def b():
        rock(0, -1.6, 2.2, "#3b0764", y=0.2)
        for i, (x, s, t) in enumerate(((0, 2.6, 0), (-0.45, 1.8, -20), (0.45, 1.9, 18))):
            crystal(x, -1.55, s, colors[i % len(colors)], tilt=t, glow=0.9)
    return b


def ob_stalactite(color, tip):
    def b():
        rock(0, 1.75, 2.2, color, y=0.2)
        cone("spike", (0, 0, 1.7), 0.5, 0.03, 2.6, vinyl(color, rough=0.5, coat=0.3),
             rot=(180, 0, 0))
        crystal(0.35, 1.2, 1.0, tip, tilt=180)
    return b


def ob_spire(color, accent, glow=0.0):
    def b():
        cone("spire", (0, 0, -1.6), 0.75, 0.2, 2.6, vinyl(color, rough=0.5, coat=0.3))
        ball("top", (0, 0, 1.0), 0.28, vinyl(color, rough=0.5, coat=0.3))
        for z in (-1.0, -0.4, 0.25):
            r = 0.75 - (z + 1.6) / 2.6 * 0.55  # cone radius at this height
            ring("band", (0, 0, z), r + 0.02, 0.06, accent, tilt=(0, 0, 0), emit=glow)
    return b


def ob_asteroid(color):
    def b():
        ball("asteroid", (0, 0, 0.2), (0.75, 0.6, 0.6), mat(color))
        for dx, dz in ((-0.3, 0.4), (0.25, 0.0), (0.1, 0.55)):
            ball("pit", (dx, -0.5, 0.2 + dz - 0.2), (0.14, 0.05, 0.12), mat("#4b5563"))
        ring("dust", (0, 0, 0.2), 1.0, 0.03, "#c4b5fd", emit=1.0)
    return b


def ob_cane():
    def b():
        # built lengthwise along local X (stripes run across X), then stood upright
        m = rc.stripes("cane", "#ffffff", "#ef4444", 10.0)
        pts = [(-1.6, 0, 0), (0.3, 0, 0), (0.75, 0, -0.05), (0.98, 0, -0.35), (0.8, 0, -0.65),
               (0.5, 0, -0.7)]
        t = tube("cane", pts, 0.17, m)
        t.rotation_euler = (0, math.radians(-90), 0)
        gumdrop(-0.35, -1.65, 1.6, "#a78bfa", y=-0.2)
    return b


def ob_lollipop():
    def b():
        lollipop(0, -0.8, 1.6, "#f472b6", "#fef3c7", y=0)
    return b


def ob_smoke():
    def b():
        cloud(0, 0.3, 1.4, "#57534e")
        for dx, dz in ((-0.4, -0.3), (0.2, -0.5), (0.5, -0.2)):
            ball("ember", (dx, -0.6, dz), 0.06, vinyl("#fb923c", emit=4.0))
    return b


OBSTACLES = {
    "meadow": {"ground": ob_tree("#22c55e", "#92400e", fruit="#ef4444"), "float": ob_cloud("#94a3b8")},
    "forest": {"ground": ob_pine("#166534", "#422006"), "float": ob_cloud("#64748b", bolt="#fde047")},
    "starry": {"ground": ob_spire("#4338ca", "#fde047", glow=1.5), "float": ob_cloud("#6d28d9")},
    "ocean": {"ground": ob_coral("#f472b6"), "float": ob_jelly("#f9a8d4")},
    "clouds": {"ground": ob_spire("#cbd5e1", "#ffffff"), "float": ob_cloud("#94a3b8", bolt="#fde047")},
    "crystal": {"ground": ob_crystal(["#e879f9", "#67e8f9", "#c084fc"]),
                "ceiling": ob_stalactite("#3b0764", "#67e8f9")},
    "rainbow": {"ground": ob_spire("#f9a8d4", "#a78bfa"), "float": ob_cloud("#c4b5fd")},
    "galaxy": {"ground": ob_spire("#475569", "#a78bfa", glow=1.0), "float": ob_asteroid("#6b7280")},
    "volcano": {"ground": ob_spire("#44131a", "#fb923c", glow=2.0), "float": ob_smoke()},
    "candy": {"ground": ob_cane(), "float": ob_lollipop()},
    "aurora": {"ground": ob_pine("#065f46", "#422006", snow="#ffffff"), "float": ob_cloud("#cbd5e1")},
}


def pr_sunflower():
    flower(0, -0.4, 1.6, "#facc15", "#92400e", y=0)


def pr_mushroom():
    mushroom(0, -0.35, 1.6, "#ef4444", y=0)


def pr_star(color="#fde047", metal=0.0, emit=0.4):
    def b():
        star_mesh("star", (0, 0, 0.2), 0.42, 0.2, 0.18, color, emit=emit, metal=metal)
    return b


def pr_shell():
    m = rc.stripes("shell", "#fb7185", "#fff1f2", 26.0)
    ball("shell", (0, 0, 0.2), (0.38, 0.15, 0.32), m)
    ball("hinge", (0, 0, -0.12), (0.14, 0.1, 0.08), vinyl("#fda4af"))


def pr_puff():
    cloud(0, 0.15, 0.6, "#ffffff")


def pr_gem():
    m = vinyl("#22d3ee", rough=0.08, coat=1.0, emit=0.4)
    cone("gem_top", (0, 0, 0.2), 0.34, 0.15, 0.2, m)
    cone("gem_bot", (0, 0, 0.2), 0.34, 0.0, 0.42, m, rot=(180, 0, 0))


def pr_drop():
    m = vinyl("#f0abfc", rough=0.1, coat=1.0, film=500, emit=0.3)
    ball("drop", (0, 0, 0.05), 0.3, m)
    cone("drop_tip", (0, 0, 0.18), 0.27, 0.0, 0.4, m)


def pr_planet():
    planet(0, 0.2, 0.3, "#60a5fa", "#fbbf24", y=0)


def pr_ember():
    m = gradient("ember", "#fef08a", "#ea580c", 0.0, 0.45, emit_outer=4.0)
    ball("ember", (0, 0, 0.05), 0.28, m)
    cone("flame", (0, 0, 0.15), 0.25, 0.0, 0.5, m)


def pr_candy():
    m = rc.stripes("candy", "#f472b6", "#ffffff", 30.0)
    ball("candy", (0, 0, 0.2), (0.3, 0.24, 0.24), m)
    for s in (-1, 1):
        cone("wrap", (s * 0.25, 0, 0.2), 0.04, 0.18, 0.22, vinyl("#f9a8d4"), rot=(0, s * 90, 0))


def pr_stardust():
    star_mesh("dust", (0, 0, 0.2), 0.38, 0.1, 0.12, "#a7f3d0", points=4, emit=2.0)


def friend(kind, wave):
    """Little stranded friends, waving (wave=1) or resting (wave=0)."""
    def b():
        if kind == "chick":
            body = vinyl("#fde047")
            ball("body", (0, 0, 0), (0.42, 0.4, 0.4), body)
            ball("head", (0.05, 0, 0.42), 0.3, body)
            rc.eyes(None, (0.05, 0, 0.42), 0.3, 0.09, yaw=28, pitch=8)
            rc.beak(None, (0.32, 0, 0.38), 0.14, 0.06, "#fb923c")
            rc.cheeks(None, (0.05, 0, 0.42), 0.3, size=0.07)
            ball("shell", (0, 0, -0.32), (0.48, 0.44, 0.22), vinyl("#f8fafc"))
            ang = 70 if wave else 10
            p = rc.empty("wing", (0.0, -0.36, 0.08))
            p.rotation_euler = (math.radians(-ang), 0, 0)
            ball("wing", (0, -0.02, 0.18), (0.1, 0.06, 0.2), body, p)
        elif kind == "bunny":
            fur = vinyl("#f8fafc")
            ball("body", (0, 0, 0), (0.38, 0.34, 0.42), fur)
            ball("head", (0.05, 0, 0.5), 0.3, fur)
            for s, lean in ((-1, -8), (1, 10)):
                ball("ear", (0.0, s * 0.12, 0.9), (0.08, 0.06, 0.24), fur, rot=(s * 8, lean, 0))
                ball("ear_in", (0.02, s * 0.12 - 0.03, 0.9), (0.05, 0.04, 0.18), vinyl("#fbcfe8"))
            rc.eyes(None, (0.05, 0, 0.5), 0.3, 0.09, yaw=30, pitch=6)
            rc.cheeks(None, (0.05, 0, 0.5), 0.3, size=0.07)
            ball("nose", (0.34, -0.08, 0.46), 0.04, vinyl("#f472b6"))
            ang = 75 if wave else 15
            p = rc.empty("arm", (0.05, -0.3, 0.15))
            p.rotation_euler = (math.radians(-ang), 0, 0)
            ball("arm", (0, -0.02, 0.15), (0.08, 0.08, 0.18), fur, p)
        else:  # turtle
            shell_m = gradient("tshell", "#4ade80", "#15803d", 0.0, 0.5)
            skin = vinyl("#86efac")
            ball("shell", (0, 0, 0.1), (0.45, 0.4, 0.32), shell_m)
            ball("belly", (0, 0, -0.08), (0.42, 0.38, 0.12), vinyl("#fef3c7"))
            ball("head", (0.45, 0, 0.25), 0.22, skin)
            rc.eyes(None, (0.45, 0, 0.25), 0.22, 0.08, yaw=26, pitch=10)
            rc.cheeks(None, (0.45, 0, 0.25), 0.22, size=0.05)
            ang = 70 if wave else 5
            p = rc.empty("flipper", (0.2, -0.32, 0.0))
            p.rotation_euler = (math.radians(-ang), 0, 0)
            ball("flipper", (0, -0.02, 0.14), (0.1, 0.06, 0.18), skin, p)
            ball("float", (0, 0, -0.3), (0.62, 0.55, 0.1), rc.stripes("ring", "#ef4444", "#ffffff", 12))
    return b


def pr_marshmallow():
    m = vinyl("#fbcfe8", rough=0.7, coat=0.1)
    for dx, dz, r in ((0, 0.1, 0.45), (-0.5, 0, 0.36), (0.5, 0, 0.38), (-0.25, 0.25, 0.32),
                      (0.25, 0.28, 0.32)):
        ball("mallow", (dx, 0, dz), (r, r * 0.8, r * 0.75), m)
    rc.eyes(None, (0, 0, 0.1), 0.45, 0.08, yaw=20, pitch=10)
    rc.cheeks(None, (0, 0, 0.1), 0.45, size=0.08)


PROPS = {
    "c_meadow": pr_sunflower, "c_forest": pr_mushroom, "c_starry": pr_star(),
    "c_ocean": pr_shell, "c_clouds": pr_puff, "c_crystal": pr_gem, "c_rainbow": pr_drop,
    "c_galaxy": pr_planet, "c_volcano": pr_ember, "c_candy": pr_candy, "c_aurora": pr_stardust,
    "bonus_star": pr_star("#fbbf24", metal=0.6, emit=1.2),
    "friend_chick_0": friend("chick", 0), "friend_chick_1": friend("chick", 1),
    "friend_bunny_0": friend("bunny", 0), "friend_bunny_1": friend("bunny", 1),
    "friend_turtle_0": friend("turtle", 0), "friend_turtle_1": friend("turtle", 1),
    "marshmallow": pr_marshmallow,
}


def render_object(build, samples, tmp, name):
    from PIL import Image

    s, cam = rc.setup_scene(samples)
    build()
    p = os.path.join(tmp, f"{name}.png")
    s.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = Image.open(p).convert("RGBA")
    box_ = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    pad = 3
    x0, y0 = max(0, box_[0] - pad), max(0, box_[1] - pad)
    x1, y1 = min(im.width, box_[2] + pad), min(im.height, box_[3] + pad)
    if (x1 - x0) % 2:
        x1 += 1
    if (y1 - y0) % 2:
        y1 += 1
    return im.crop((x0, y0, x1, y1))


def shelf_pack(images, max_w=1024, gap=2):
    """Simple shelf packer. Returns (atlas, {name: (x, y, w, h)})."""
    from PIL import Image

    order = sorted(images, key=lambda n: -images[n].height)
    rects, x, y, shelf_h, width = {}, 0, 0, 0, 0
    for n in order:
        im = images[n]
        if x + im.width > max_w:
            x, y, shelf_h = 0, y + shelf_h + gap, 0
        rects[n] = (x, y, im.width, im.height)
        x += im.width + gap
        shelf_h = max(shelf_h, im.height)
        width = max(width, x)
    atlas = Image.new("RGBA", (width, y + shelf_h), (0, 0, 0, 0))
    for n, (rx, ry, _, _) in rects.items():
        atlas.paste(images[n], (rx, ry))
    return atlas, rects


def render_atlas(kind, table, only, samples, tmp):
    images = {}
    for key, build in table.items():
        print(f"[{kind}] {key}", flush=True)
        images[key] = render_object(build, samples, tmp, key)
    atlas, rects = shelf_pack(images)
    src = f"{kind}@2x.webp"
    path = os.path.join(OUT_DIR, src)
    atlas.save(path, "WEBP", quality=74, alpha_quality=75, method=6)
    # sizes in the manifest are @1x CSS pixels; x/y/w/h index the @2x atlas
    entries = {k: {"x": r[0], "y": r[1], "w": r[2] // 2, "h": r[3] // 2} for k, r in rects.items()}
    return {"src": src, "bytes": os.path.getsize(path), "items": entries}


def obstacle_table():
    t = {}
    for wid, kinds in OBSTACLES.items():
        for kind, build in kinds.items():
            t[f"{wid}_{kind}"] = build
    return t


def write_manifest(data):
    with open(os.path.join(OUT_DIR, "manifest.js"), "w") as fh:
        fh.write("// Generated by scripts/render_worlds.py. Do not edit by hand.\n")
        fh.write(f"export const WORLD_ART = {json.dumps(data, indent=1)};\n")


def load_manifest():
    path = os.path.join(OUT_DIR, "manifest.js")
    if not os.path.exists(path):
        return {}
    t = open(path).read()
    return json.loads(t[t.index("{"):t.rindex("}") + 1])


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["backgrounds", "obstacles", "props", "all"], default="all")
    ap.add_argument("--only", nargs="*", help="world ids (backgrounds only)")
    ap.add_argument("--samples", type=int, default=40)
    args = ap.parse_args(argv)
    os.makedirs(OUT_DIR, exist_ok=True)
    data = load_manifest()
    data["bgPxPerUnit"] = BG_PPU
    with tempfile.TemporaryDirectory() as tmp:
        if args.part in ("backgrounds", "all"):
            data.setdefault("backgrounds", {}).update(render_backgrounds(args.only, args.samples, tmp))
        if args.part in ("obstacles", "all"):
            data["obstacles"] = render_atlas("obstacles", obstacle_table(), None, args.samples, tmp)
        if args.part in ("props", "all"):
            data["props"] = render_atlas("props", PROPS, None, args.samples, tmp)
    write_manifest(data)
    total = sum(b.get("bytes", 0) for b in data.get("backgrounds", {}).values())
    total += data.get("obstacles", {}).get("bytes", 0) + data.get("props", {}).get("bytes", 0)
    print(f"[total] world art {total / 1024:.1f} KB")


if __name__ == "__main__":
    main()
