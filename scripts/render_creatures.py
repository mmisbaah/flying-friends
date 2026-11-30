"""
Flying Friends: procedural creature sprites, built and rendered with Blender.

Run with the `bpy` Python module (pip install bpy) or Blender's bundled Python:

    python3 scripts/render_creatures.py                  # all creatures
    python3 scripts/render_creatures.py --only owl dragon
    python3 scripts/render_creatures.py --samples 96 --save-blend

What it does, per creature:
  1. Builds a chunky, vinyl-toy style model out of rounded primitives.
  2. Keyframes an 8-frame wing-flap loop (frames 1-8) with a body bob.
  3. Renders every frame with Cycles on a transparent background.
  4. Crops all frames to one shared box, packs them into a horizontal strip
     and writes assets/sprites/{id}@2x.webp and {id}.webp (half size).
  5. Regenerates assets/sprites/manifest.js, which the game reads for frame
     sizes, the body anchor point and each creature's flap speed.

Everything you are likely to tweak lives in CREATURES at the bottom of the file
(colors, proportions, flap angles, flap speed). Re-run the script afterwards.
"""

import argparse
import json
import math
import os
import sys
import tempfile

import bpy  # must come first: it makes bmesh/mathutils importable
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "sprites")

FRAMES = 8
PX_PER_UNIT_2X = 92      # render scale at @2x; @1x is half of this
ORTHO_SCALE = 4.4        # world units visible across the (square) render
RENDER_PX = round(ORTHO_SCALE * PX_PER_UNIT_2X)
CAM_YAW = math.radians(28)    # how far the camera swings toward the face
CAM_PITCH = math.radians(16)  # how far above the creature it looks down
CAM_DIST = 12.0


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def hex_lin(h, a=1.0):
    """'#rrggbb' (sRGB) -> linear RGBA tuple for shader inputs."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, a)


def rad(v):
    return tuple(math.radians(a) for a in v)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    e = link(bpy.data.objects.new(name, None))
    e.location = loc
    e.rotation_euler = rad(rot)
    e.parent = parent
    return e


def _mesh_obj(name, bm, mat, loc, rot, scale, parent, smooth=True, sharp_angle=None):
    # Bake the placement into the vertices and leave the object at its parent's
    # origin. That way "Object" texture coordinates are in the parent's real
    # units, so gradients measure distance from the wing pivot / body centre.
    xf = (Matrix.Translation(loc) @ Euler(rad(rot)).to_matrix().to_4x4()
          @ Matrix.Diagonal((*scale, 1.0)))
    bmesh.ops.transform(bm, matrix=xf, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    if sharp_angle is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp_angle))
    if mat:
        me.materials.append(mat)
    o = link(bpy.data.objects.new(name, me))
    o.parent = parent
    return o


def ball(name, loc, scale, mat, parent=None, rot=(0, 0, 0)):
    """Ellipsoid: the basic building block of every creature."""
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
    return _mesh_obj(name, bm, mat, loc, rot, scale, parent)


def cone(name, loc, r1, r2, depth, mat, parent=None, rot=(0, 0, 0)):
    """Cone along local +Z, base at loc. Use rot to aim it."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=r1,
                          radius2=r2, depth=depth)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, depth / 2))
    return _mesh_obj(name, bm, mat, loc, rot, (1, 1, 1), parent, sharp_angle=50)


def tube(name, points, radius, mat, parent=None, radii=None):
    """Smooth round tube through points (antennae, tail ribbons, curls)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1.0)
        sp.points[i].radius = radii[i] if radii else 1.0
    sp.order_u = min(4, len(points))
    sp.use_endpoint_u = True
    sp.resolution_u = 12
    cu.materials.append(mat)
    o = link(bpy.data.objects.new(name, cu))
    o.parent = parent
    return o


# --------------------------------------------------------------------------
# Materials: satin vinyl with a clear coat
# --------------------------------------------------------------------------

_mat_cache = {}


def _principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes["Principled BSDF"], m.node_tree


def vinyl(color, rough=0.42, coat=0.45, emit=0.0, alpha=1.0, film=0.0, metal=0.0):
    key = (color, rough, coat, emit, alpha, film, metal)
    if key in _mat_cache:
        return _mat_cache[key]
    m, p, _ = _principled(f"vinyl_{color}")
    p.inputs["Base Color"].default_value = hex_lin(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.12
    p.inputs["Sheen Weight"].default_value = 0.15
    if emit:
        p.inputs["Emission Color"].default_value = hex_lin(color)
        p.inputs["Emission Strength"].default_value = emit
    if film:
        p.inputs["Thin Film Thickness"].default_value = film
        p.inputs["Thin Film IOR"].default_value = 1.45
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
    _mat_cache[key] = m
    return m


def gradient(name, inner, outer, start=0.2, end=1.0, emit_outer=0.0,
             rough=0.42, coat=0.45, alpha=1.0, film=0.0, spots=None):
    """Color shifts with distance from the object's origin (wing roots sit at
    the origin, so tips get the outer color). Optional polka dots."""
    m, p, nt = _principled(name)
    nodes, links = nt.nodes, nt.links
    tc = nodes.new("ShaderNodeTexCoord")
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    links.new(tc.outputs["Object"], length.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = start
    ramp.color_ramp.elements[0].color = hex_lin(inner)
    ramp.color_ramp.elements[1].position = end
    ramp.color_ramp.elements[1].color = hex_lin(outer)
    links.new(length.outputs["Value"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]

    if spots:
        dot_color, dot_scale, dot_size = spots
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = dot_scale
        vor.inputs["Randomness"].default_value = 0.6
        links.new(tc.outputs["Object"], vor.inputs["Vector"])
        step = nodes.new("ShaderNodeMath")
        step.operation = "LESS_THAN"
        step.inputs[1].default_value = dot_size
        links.new(vor.outputs["Distance"], step.inputs[0])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        links.new(step.outputs[0], mix.inputs["Factor"])
        links.new(color_out, mix.inputs[6])
        mix.inputs[7].default_value = hex_lin(dot_color)
        color_out = mix.outputs[2]

    links.new(color_out, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.12
    p.inputs["Sheen Weight"].default_value = 0.15
    if film:
        p.inputs["Thin Film Thickness"].default_value = film
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
    if emit_outer:
        links.new(color_out, p.inputs["Emission Color"])
        e_ramp = nodes.new("ShaderNodeMapRange")
        e_ramp.inputs["From Min"].default_value = start + (end - start) * 0.45
        e_ramp.inputs["From Max"].default_value = end
        e_ramp.inputs["To Min"].default_value = 0.0
        e_ramp.inputs["To Max"].default_value = emit_outer
        links.new(length.outputs["Value"], e_ramp.inputs["Value"])
        links.new(e_ramp.outputs["Result"], p.inputs["Emission Strength"])
    return m


def stripes(name, c1, c2, freq, offset=0.0):
    """Bands along the object's local X axis (bee body)."""
    m, p, nt = _principled(name)
    nodes, links = nt.nodes, nt.links
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs[0])
    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY_ADD"
    mul.inputs[1].default_value = freq
    mul.inputs[2].default_value = offset
    links.new(sep.outputs["X"], mul.inputs[0])
    sine = nodes.new("ShaderNodeMath")
    sine.operation = "SINE"
    links.new(mul.outputs[0], sine.inputs[0])
    gt = nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.0
    links.new(sine.outputs[0], gt.inputs[0])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    links.new(gt.outputs[0], mix.inputs["Factor"])
    mix.inputs[6].default_value = hex_lin(c1)
    mix.inputs[7].default_value = hex_lin(c2)
    links.new(mix.outputs[2], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.42
    p.inputs["Coat Weight"].default_value = 0.45
    p.inputs["Sheen Weight"].default_value = 0.15
    return m


# --------------------------------------------------------------------------
# Shared features
# --------------------------------------------------------------------------

def cam_dir():
    return Vector((math.sin(CAM_YAW) * math.cos(CAM_PITCH),
                   -math.cos(CAM_YAW) * math.cos(CAM_PITCH),
                   math.sin(CAM_PITCH)))


def eyes(parent, center, head_r, size, yaw=38, pitch=12, iris=None,
         look=0.45, brow=None, sides=(-1, 1)):
    """Big glossy toy eyes stuck onto a head of radius head_r."""
    center = Vector(center)
    white = vinyl("#ffffff", rough=0.25, coat=0.8)
    pupil = vinyl("#111827", rough=0.12, coat=1.0)
    shine = vinyl("#ffffff", emit=4.0)
    iris_m = vinyl(iris, rough=0.2, coat=0.9) if iris else None
    to_cam = cam_dir()
    for s in sides:
        y, p = math.radians(yaw), math.radians(pitch)
        d = Vector((math.cos(p) * math.cos(y), s * math.cos(p) * math.sin(y), math.sin(p)))
        ec = center + d * head_r * 0.8
        ball(f"eye{s}", ec, size, white, parent)
        look_d = (d * (1 - look) + to_cam * look).normalized()
        if iris_m:
            ball(f"iris{s}", ec + look_d * size * 0.5, size * 0.72, iris_m, parent)
            ball(f"pupil{s}", ec + look_d * size * 0.78, size * 0.46, pupil, parent)
        else:
            ball(f"pupil{s}", ec + look_d * size * 0.5, size * 0.66, pupil, parent)
        up = Vector((0, 0, 1))
        ball(f"shine{s}", ec + look_d * size * 1.02 + up * size * 0.28, size * 0.2, shine, parent)
        if brow:
            ball(f"brow{s}", ec + up * size * 1.05 + d * size * 0.2,
                 (size * 0.75, size * 0.22, size * 0.18), vinyl(brow),
                 parent, rot=(0, 18, 0))


def cheeks(parent, center, head_r, color="#fb7185", yaw=62, pitch=-14, size=0.09):
    m = vinyl(color, rough=0.6, coat=0.1)
    for s in (-1, 1):
        y, p = math.radians(yaw), math.radians(pitch)
        d = Vector((math.cos(p) * math.cos(y), s * math.cos(p) * math.sin(y), math.sin(p)))
        ball(f"cheek{s}", Vector(center) + d * head_r * 0.93, (size, size * 0.45, size * 0.7),
             m, parent, rot=(0, 0, math.degrees(math.atan2(d.y, d.x))))


def beak(parent, base, length, radius, color, pitch=-8):
    """Rounded cone pointing forward (+X), tipped slightly down."""
    m = vinyl(color, rough=0.35, coat=0.6)
    b = cone("beak", base, radius, radius * 0.12, length, m, parent,
             rot=(0, 90 + pitch, 0))
    ball("beak_round", base, radius * 1.0, m, parent)
    return b


# Wings -------------------------------------------------------------------
# Each wing hangs off a pivot empty at the shoulder. Flap = rotation of that
# pivot around the body's long (X) axis. Two-segment wings have a second pivot
# at the elbow so the tips can lag behind the stroke.

class Wing:
    def __init__(self, side, pivot, elbow=None):
        self.side, self.pivot, self.elbow = side, pivot, elbow


def bird_wing(parent, side, shoulder, span, chord, mat_in, mat_out,
              feathers=3, feather_len=0.4, sweep=-8, inner_frac=0.5, thick=0.09):
    s = side  # -1 = near (camera) side, +1 = far side
    pivot = empty(f"wing{s}", shoulder, parent=parent)
    inner = span * inner_frac
    ball(f"wing_in{s}", (0, s * inner * 0.5, 0), (chord * 0.5, inner * 0.62, thick),
         mat_in, pivot, rot=(0, 0, sweep * s * -1))
    elbow = empty(f"elbow{s}", (-0.02, s * inner * 0.88, 0), parent=pivot)
    outer = span - inner
    ball(f"wing_out{s}", (-chord * 0.08, s * outer * 0.5, 0),
         (chord * 0.42, outer * 0.62, thick * 0.85), mat_out, elbow,
         rot=(0, 0, (sweep - 6) * s * -1))
    for i in range(feathers):
        t = (i - (feathers - 1) / 2) / max(1, feathers - 1)
        ang = -20 * t - 12  # fan backward
        ball(f"feather{s}_{i}",
             (-chord * 0.18 + t * -chord * 0.28, s * (outer * 0.82 + feather_len * 0.35), 0),
             (feather_len * 0.26, feather_len * 0.6, thick * 0.65), mat_out, elbow,
             rot=(0, 0, ang * -s))
    return Wing(s, pivot, elbow)


def flat_wing(parent, side, root, span, chord, mat, sweep=0.0, name="wing", thick=0.025):
    """Single-piece insect wing (thin ellipsoid)."""
    s = side
    pivot = empty(f"{name}{s}", root, parent=parent)
    ball(f"{name}_m{s}", (0, s * span * 0.5, 0), (chord * 0.5, span * 0.5, thick),
         mat, pivot, rot=(0, 0, sweep * -s))
    return Wing(s, pivot)


def bird_tail(parent, base, length, width, mat, count=3, droop=-12):
    t = empty("tail", base, rot=(0, -droop, 0), parent=parent)
    for i in range(count):
        k = (i - (count - 1) / 2)
        ball(f"tail{i}", (-length * 0.5, k * width * 0.32, -abs(k) * 0.02),
             (length * 0.5, width * 0.22, 0.05), mat, t, rot=(0, 0, k * 14))
    return t


# --------------------------------------------------------------------------
# Creature builders
# --------------------------------------------------------------------------

def build_bird(c):
    """Generic chunky songbird / raptor / owl / hummingbird / phoenix."""
    root = empty("root")
    body = empty("body", rot=(0, c.get("tilt", 0), 0), parent=root)
    col = c["colors"]
    bs = c.get("body", (0.62, 0.52, 0.52))
    body_m = (gradient("body_grad", col["body"], col["body2"], 0.38, 0.95,
                       emit_outer=c.get("body_glow", 0))
              if "body2" in col else vinyl(col["body"]))
    ball("torso", (0, 0, 0), bs, body_m, body)
    if "belly" in col:
        ball("belly", (bs[0] * 0.22, -bs[1] * 0.18, -bs[2] * 0.12),
             (bs[0] * 0.72, bs[1] * 0.85, bs[2] * 0.8), vinyl(col["belly"]), body)

    hr = c.get("head_r", 0.42)
    hc = Vector(c.get("head", (0.5, 0, 0.36)))
    head_m = vinyl(col.get("head", col["body"]))
    if "body2" in col and "head" not in col:
        head_m = body_m
    ball("head", hc, hr, head_m, body)
    if "throat" in col:
        ball("throat", hc + Vector((hr * 0.35, -hr * 0.1, -hr * 0.45)),
             (hr * 0.62, hr * 0.85, hr * 0.5), vinyl(col["throat"], film=c.get("film", 0)), body)
    if "disc" in col:  # owl facial disc
        for s in (-1, 1):
            ya = math.radians(c.get("eye_yaw", 50))
            d = Vector((math.cos(ya), s * math.sin(ya), 0.12))
            ball(f"disc{s}", hc + d * hr * 0.66, (hr * 0.46, hr * 0.46, hr * 0.52),
                 vinyl(col["disc"]), body,
                 rot=(0, 0, math.degrees(math.atan2(d.y, d.x))))

    bk = c.get("beak", {})
    beak(body, hc + Vector((hr * 0.86, 0, bk.get("z", -0.04))), bk.get("len", 0.28),
         bk.get("r", 0.1), col["beak"], pitch=bk.get("pitch", 8))
    eyes(body, hc, hr, c.get("eye", 0.16), yaw=c.get("eye_yaw", 50),
         pitch=c.get("eye_pitch", 14), iris=col.get("iris"), brow=col.get("brow"))
    if c.get("cheeks", True):
        cheeks(body, hc, hr, size=hr * 0.22)

    for i, (dx, dz, ang, ln) in enumerate(c.get("crest", [])):
        m = gradient(f"crest{i}", col.get("crest", col["body"]), col.get("crest2", col["body"]),
                     0.0, ln, emit_outer=c.get("crest_glow", 0))
        p = empty(f"crest_p{i}", hc + Vector((dx, 0, dz)), rot=(0, ang, 0), parent=body)
        ball(f"crest{i}", (0, 0, ln * 0.5), (0.06, 0.05, ln * 0.5), m, p)
    for s in (-1, 1) if c.get("tufts") else ():
        cone(f"tuft{s}", hc + Vector((0.0, s * hr * 0.55, hr * 0.7)), 0.11, 0.015, 0.3,
             vinyl(col["body"]), body, rot=(-s * 22, -18, 0))

    wing = c.get("wing", {})
    w_in = vinyl(col["wing"])
    w_out = (gradient("wing_grad", col["wing"], col["wing2"], 0.0, wing.get("span", 1.0) * 0.6,
                      emit_outer=c.get("wing_glow", 0))
             if "wing2" in col else w_in)
    shoulder = wing.get("shoulder", (0.02, 0.3, 0.26))
    wings = [bird_wing(body, s, (shoulder[0], s * shoulder[1], shoulder[2]),
                       wing.get("span", 1.0), wing.get("chord", 0.5), w_in, w_out,
                       feathers=wing.get("feathers", 3), feather_len=wing.get("feather_len", 0.4),
                       sweep=wing.get("sweep", -8)) for s in (-1, 1)]

    tail_m = vinyl(col.get("tail", col["wing"]))
    tail = bird_tail(body, (-bs[0] * 0.85, 0, c.get("tail_z", 0.05)), c.get("tail_len", 0.5),
                     c.get("tail_w", 0.5), tail_m, count=c.get("tail_n", 3),
                     droop=c.get("tail_droop", 10))
    for i, pts in enumerate(c.get("ribbons", [])):
        m = gradient(f"ribbon{i}", col["ribbon"], col["ribbon2"], 0.2, 1.6,
                     emit_outer=c.get("ribbon_glow", 0))
        tube(f"ribbon{i}", pts, 0.095, m, tail, radii=[1.0, 0.9, 0.7, 0.5, 0.25][:len(pts)])
    feet = vinyl(col.get("feet", col["beak"]))
    for s in (-1, 1):
        ball(f"foot{s}", (0.05, s * 0.14, -bs[2] * 0.92), (0.1, 0.07, 0.06), feet, body)
    return root, body, wings, {"tail": tail}


def build_butterfly(c):
    col = c["colors"]
    root = empty("root")
    body = empty("body", rot=(0, -6, 0), parent=root)
    bm = vinyl(col["body"])
    ball("abdomen", (-0.42, 0, -0.04), (0.5, 0.17, 0.17), bm, body, rot=(0, 8, 0))
    ball("thorax", (0.02, 0, 0.0), (0.24, 0.22, 0.22), bm, body)
    hc = Vector((0.36, 0, 0.1))
    ball("head", hc, 0.27, vinyl(col["head"]), body)
    eyes(body, hc, 0.27, 0.11, yaw=34, pitch=12)
    cheeks(body, hc, 0.27, size=0.06)
    am = vinyl(col["body"])
    for s in (-1, 1):
        pts = [hc + Vector(p) for p in [(0.05, s * 0.08, 0.2), (0.12, s * 0.15, 0.45),
                                         (0.3, s * 0.2, 0.62), (0.45, s * 0.22, 0.66)]]
        tube(f"antenna{s}", pts, 0.018, am, body)
        ball(f"antenna_tip{s}", pts[-1], 0.06, vinyl(col["dots"]), body)
    fore = gradient("forewing", col["wing"], col["wing2"], 0.15, 1.0,
                    spots=(col["dots"], 5.5, 0.17))
    hind = gradient("hindwing", col["wing2"], col["wing"], 0.1, 0.75,
                    spots=(col["dots"], 6.0, 0.15))
    wings = []
    for s in (-1, 1):
        wings.append(flat_wing(body, s, (0.05, s * 0.12, 0.12), 1.18, 0.88, fore,
                               sweep=-22, name="fore", thick=0.035))
        wings.append(flat_wing(body, s, (-0.08, s * 0.12, 0.06), 0.88, 0.68, hind,
                               sweep=28, name="hind", thick=0.035))
    return root, body, wings, {}


def build_bee(c):
    col = c["colors"]
    root = empty("root")
    body = empty("body", parent=root)
    ball("torso", (-0.08, 0, 0), (0.6, 0.48, 0.48),
         stripes("bee_stripes", col["body"], col["stripe"], 14.0, 1.0), body)
    cone("stinger", (-0.62, 0, -0.02), 0.08, 0.005, 0.24, vinyl(col["stripe"]), body,
         rot=(0, -96, 0))
    hc = Vector((0.5, 0, 0.14))
    ball("head", hc, 0.36, vinyl(col["body"]), body)
    eyes(body, hc, 0.36, 0.13, yaw=36, pitch=10)
    cheeks(body, hc, 0.36, size=0.08)
    ball("smile", hc + Vector((0.33, -0.1, -0.12)), (0.04, 0.07, 0.025), vinyl("#7c2d12"), body,
         rot=(0, 0, -20))
    am = vinyl(col["stripe"])
    for s in (-1, 1):
        pts = [hc + Vector(p) for p in [(0.1, s * 0.1, 0.28), (0.18, s * 0.16, 0.5), (0.3, s * 0.18, 0.6)]]
        tube(f"antenna{s}", pts, 0.022, am, body)
        ball(f"antenna_tip{s}", pts[-1], 0.065, am, body)
    for i, x in enumerate((0.15, -0.15)):
        for s in (-1, 1):
            ball(f"leg{i}{s}", (x, s * 0.16, -0.46), (0.07, 0.06, 0.09), am, body)
    wm = vinyl(col["wing"], rough=0.15, coat=0.9, alpha=0.55, film=380)
    wings = []
    for s in (-1, 1):
        wings.append(flat_wing(body, s, (0.06, s * 0.1, 0.38), 0.72, 0.46, wm, sweep=-18, name="fw"))
        wings.append(flat_wing(body, s, (-0.12, s * 0.1, 0.36), 0.5, 0.34, wm, sweep=22, name="hw"))
    return root, body, wings, {}


def build_dragonfly(c):
    col = c["colors"]
    root = empty("root")
    body = empty("body", parent=root)
    ball("thorax", (0.1, 0, 0), (0.3, 0.22, 0.24), vinyl(col["body"], film=300), body)
    seg_a, seg_b = vinyl(col["body"], film=300), vinyl(col["body2"], film=300)
    x, z, r = -0.18, -0.02, 0.15
    for i in range(7):
        ball(f"seg{i}", (x, 0, z), (0.17, r, r), seg_a if i % 2 == 0 else seg_b, body)
        x -= 0.2
        z += 0.012 * i
        r *= 0.88
    hc = Vector((0.48, 0, 0.06))
    ball("head", hc, 0.25, vinyl(col["body"]), body)
    # big compound eyes as giant toy eyes with teal irises
    eyes(body, hc + Vector((0.02, 0, 0.06)), 0.25, 0.15, yaw=40, pitch=22, iris=col["eye"])
    cheeks(body, hc, 0.25, size=0.055)
    wm_f = vinyl(col["wing"], rough=0.12, coat=1.0, alpha=0.5, film=420)
    wm_h = vinyl(col["wing"], rough=0.12, coat=1.0, alpha=0.5, film=520)
    wings = []
    for s in (-1, 1):
        wings.append(flat_wing(body, s, (0.18, s * 0.1, 0.18), 1.15, 0.24, wm_f, sweep=-6, name="fw"))
        wings.append(flat_wing(body, s, (0.0, s * 0.1, 0.16), 1.1, 0.27, wm_h, sweep=10, name="hw"))
    return root, body, wings, {}


def build_dragon(c):
    col = c["colors"]
    root = empty("root")
    body = empty("body", rot=(0, -4, 0), parent=root)
    bm, belly = vinyl(col["body"]), vinyl(col["belly"])
    ball("torso", (0, 0, 0), (0.62, 0.5, 0.52), bm, body)
    ball("belly", (0.12, -0.1, -0.1), (0.5, 0.44, 0.42), belly, body)
    hc = Vector((0.55, 0, 0.42))
    ball("head", hc, 0.42, bm, body)
    ball("snout", hc + Vector((0.32, 0, -0.1)), (0.26, 0.24, 0.2), bm, body)
    nm = vinyl("#14532d")
    for s in (-1, 1):
        ball(f"nostril{s}", hc + Vector((0.56, s * 0.08, -0.03)), (0.025, 0.03, 0.02), nm, body)
    eyes(body, hc + Vector((-0.02, 0, 0.04)), 0.42, 0.14, yaw=36, pitch=16)
    cheeks(body, hc, 0.42, size=0.09)
    hm = vinyl(col["horn"], rough=0.3, coat=0.7)
    for s in (-1, 1):
        cone(f"horn{s}", hc + Vector((-0.12, s * 0.2, 0.3)), 0.09, 0.02, 0.32, hm, body,
             rot=(-s * 18, -35, 0))
    sm = vinyl(col["spine"], rough=0.3, coat=0.7)
    for i, (x, z, h) in enumerate([(0.25, 0.75, 0.16), (0.12, 0.5, 0.18), (-0.12, 0.5, 0.17),
                                   (-0.36, 0.42, 0.15), (-0.55, 0.28, 0.12)]):
        cone(f"spine{i}", (x, 0, z), 0.08, 0.012, h, sm, body, rot=(0, -20 - i * 8, 0))
    # curled tail: a chain of shrinking balls along a spiral
    tail = empty("tail", (-0.5, 0, -0.08), parent=body)
    pts = []
    for i in range(12):
        t = i / 11
        ang = math.pi * 1.6 * t
        rr = 0.55 * (1 - 0.55 * t)
        pts.append(Vector((-rr * math.sin(ang) * 0.9 - 0.15 * t, 0, -0.1 + rr * (1 - math.cos(ang)) * 0.5)))
    for i, p in enumerate(pts):
        ball(f"tailseg{i}", p, 0.18 * (1 - 0.7 * i / 11), bm, tail)
    cone("tail_tip", pts[-1], 0.1, 0.01, 0.2, sm, tail, rot=(0, 30, 0))
    for i, x in enumerate((0.25, -0.25)):
        for s in (-1, 1):
            ball(f"leg{i}{s}", (x, s * 0.26, -0.42), (0.13, 0.1, 0.12), bm, body)
    # bat wings: an arm bone with three membrane lobes hanging off it
    mem = gradient("membrane", col["wing"], col["wing2"], 0.1, 1.0)
    wings = []
    for s in (-1, 1):
        pivot = empty(f"wing{s}", (0.0, s * 0.3, 0.38), parent=body)
        ball(f"arm{s}", (0.02, s * 0.58, 0.04), (0.075, 0.64, 0.075), bm, pivot)
        cone(f"claw{s}", (0.02, s * 1.18, 0.04), 0.055, 0.005, 0.16, hm, pivot, rot=(-90 * s, 0, 0))
        for i, (y, x, ln) in enumerate([(0.34, -0.26, 0.52), (0.7, -0.32, 0.58), (1.02, -0.26, 0.46)]):
            ball(f"lobe{s}{i}", (x, s * y, 0.0), (ln, 0.26, 0.035), mem, pivot,
                 rot=(0, 0, s * (-55 + i * 25)))
        wings.append(Wing(s, pivot))
    return root, body, wings, {"tail": tail}


BUILDERS = {"bird": build_bird, "butterfly": build_butterfly, "bee": build_bee,
            "dragonfly": build_dragonfly, "dragon": build_dragon}


# --------------------------------------------------------------------------
# Animation
# --------------------------------------------------------------------------

def flap_curve(t, snap):
    """0..1 loop -> -1 (wings down) .. +1 (wings up). Frame 0 is the apex.
    `snap` > 0 makes the downstroke quicker than the recovery."""
    warped = t + snap * math.sin(2 * math.pi * t) / (2 * math.pi)
    return math.cos(2 * math.pi * warped)


def animate(c, body, wings, extras):
    f = c["flap"]
    up, down = f["up"], f["down"]
    mid, amp = (up + down) / 2, (up - down) / 2
    for i in range(FRAMES):
        frame = i + 1
        t = i / FRAMES
        k = flap_curve(t, f.get("snap", 0.35))
        for w in wings:
            # dragonfly: hind wings run half a cycle behind the fore wings
            offset = 0.5 if (f.get("alternate") and "hw" in w.pivot.name) else 0.0
            kk = flap_curve((t + offset) % 1.0, f.get("snap", 0.35)) if offset else k
            ang = math.radians(mid + amp * kk)
            w.pivot.rotation_euler.x = -ang if w.side < 0 else ang
            w.pivot.keyframe_insert("rotation_euler", frame=frame)
            if w.elbow is not None:
                # tips trail the stroke: bend later and a bit further
                lag = flap_curve((t - 0.12) % 1.0, 0.0)
                bend = math.radians(f.get("lag", 18) * lag)
                w.elbow.rotation_euler.x = -bend if w.side < 0 else bend
                w.elbow.keyframe_insert("rotation_euler", frame=frame)
        # body rises on the downstroke and sinks on recovery
        bob = -f.get("bob", 0.05) * flap_curve((t - 0.15) % 1.0, 0.0)
        body.location.z = bob
        body.keyframe_insert("location", frame=frame)
        if "tail" in extras:
            tail = extras["tail"]
            if "base_y" not in tail:
                tail["base_y"] = tail.rotation_euler.y
            tail.rotation_euler.y = tail["base_y"] + math.radians(f.get("tail_wave", 6)) * \
                math.sin(2 * math.pi * t)
            extras["tail"].keyframe_insert("rotation_euler", frame=frame)


# --------------------------------------------------------------------------
# Scene, lights, camera
# --------------------------------------------------------------------------

def setup_scene(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mat_cache.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.use_denoising = True
    try:
        s.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    s.cycles.max_bounces = 6
    s.cycles.transparent_max_bounces = 8
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = RENDER_PX
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "8"
    try:
        s.view_settings.view_transform = "Standard"
        s.view_settings.look = "None"
    except TypeError:
        pass
    s.view_settings.exposure = -0.15
    s.frame_start, s.frame_end = 1, FRAMES

    world = bpy.data.worlds.new("world")
    s.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_lin("#dbeafe")
    bg.inputs["Strength"].default_value = 0.55

    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ORTHO_SCALE
    cam = link(bpy.data.objects.new("cam", cam_data))
    cam.location = cam_dir() * CAM_DIST + Vector((0, 0, 0.25))
    target = Vector((0, 0, 0.25))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    s.camera = cam

    def area(name, energy, color, size, loc):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy, size
        ld.color = hex_lin(color)[:3]
        o = link(bpy.data.objects.new(name, ld))
        o.location = loc
        o.rotation_euler = (Vector((0, 0, 0.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    # soft studio rig: warm key, cool fill, two bright rims from behind
    area("key", 900, "#fff4e0", 5, (4.5, -6, 6))
    area("fill", 300, "#dbeafe", 7, (-6, -5, 1.5))
    area("rim_top", 900, "#ffffff", 3, (-1.5, 5, 6))
    area("rim_back", 650, "#e0f2fe", 3, (-6, 4, 1.0))
    return s, cam


# --------------------------------------------------------------------------
# Render + pack
# --------------------------------------------------------------------------

def render_creature(c, samples, save_blend, tmp):
    scene, cam = setup_scene(samples)
    root, body, wings, extras = BUILDERS[c["kind"]](c)
    sc = c.get("scale", 1.0)
    root.scale = (sc, sc, sc)
    animate(c, body, wings, extras)

    paths = []
    for i in range(FRAMES):
        scene.frame_set(i + 1)
        p = os.path.join(tmp, f"{c['id']}_{i}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append(p)

    # where the body's origin lands on screen = the sprite's anchor point
    scene.frame_set(1)
    v = world_to_camera_view(scene, cam, Vector((0, 0, 0)))
    anchor = (v.x * RENDER_PX, (1 - v.y) * RENDER_PX)

    if save_blend:
        os.makedirs(os.path.join(ROOT, "scripts", "blend"), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "scripts", "blend", f"{c['id']}.blend"))
    return paths, anchor


def pack(c, paths, anchor):
    from PIL import Image

    frames = [Image.open(p).convert("RGBA") for p in paths]
    box = None
    for f in frames:
        b = f.getchannel("A").point(lambda a: 255 if a > 6 else 0).getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]),
                                         max(box[2], b[2]), max(box[3], b[3]))
    pad = 4
    x0, y0 = max(0, box[0] - pad), max(0, box[1] - pad)
    x1, y1 = min(RENDER_PX, box[2] + pad), min(RENDER_PX, box[3] + pad)
    # even sizes so the @1x strip is an exact half
    if (x1 - x0) % 2:
        x1 += 1
    if (y1 - y0) % 2:
        y1 += 1
    w2, h2 = x1 - x0, y1 - y0
    strip2 = Image.new("RGBA", (w2 * FRAMES, h2), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        strip2.paste(f.crop((x0, y0, x1, y1)), (i * w2, 0))
    # downscale with premultiplied alpha so edges don't go dark
    strip1 = strip2.convert("RGBa").resize((strip2.width // 2, h2 // 2),
                                           Image.LANCZOS).convert("RGBA")

    sizes = {}
    # @2x tolerates harder compression: artifacts shrink with the pixels
    for img, suffix, q, aq in ((strip2, "@2x", 72, 70), (strip1, "", 80, 80)):
        path = os.path.join(OUT_DIR, f"{c['id']}{suffix}.webp")
        img.save(path, "WEBP", quality=q, alpha_quality=aq, method=6)
        sizes[suffix or "@1x"] = os.path.getsize(path)

    return {
        "w": w2 // 2, "h": h2 // 2,                 # @1x frame size (CSS px)
        "ax": round((anchor[0] - x0) / 2, 1),       # body anchor inside the frame
        "ay": round((anchor[1] - y0) / 2, 1),
        "flapSpeed": c["flap"].get("speed", 1.0),
        "bytes": sizes,
    }


def write_manifest(entries):
    data = {
        "frames": FRAMES,
        "pxPerUnit": PX_PER_UNIT_2X / 2,
        "creatures": entries,
    }
    body = json.dumps(data, indent=2)
    with open(os.path.join(OUT_DIR, "manifest.js"), "w") as fh:
        fh.write("// Generated by scripts/render_creatures.py. Do not edit by hand.\n")
        fh.write(f"export const SPRITE_MANIFEST = {body};\n")


def load_existing_manifest():
    path = os.path.join(OUT_DIR, "manifest.js")
    if not os.path.exists(path):
        return {}
    text = open(path).read()
    start = text.index("{")
    return json.loads(text[start:text.rindex("}") + 1]).get("creatures", {})


# --------------------------------------------------------------------------
# The cast. Tweak away.
#   flap.up / flap.down : wing angle at the top / bottom of the stroke (deg)
#   flap.speed          : wing beats relative to the base game cadence
#   flap.snap           : 0 = even stroke, higher = quicker downstroke
#   flap.lag            : extra wingtip bend (two-part bird wings)
# --------------------------------------------------------------------------

CREATURES = [
    {
        "id": "canary", "kind": "bird",
        "colors": {"body": "#fcd34d", "belly": "#fef3c7", "wing": "#fbbf24", "wing2": "#f59e0b",
                   "tail": "#f59e0b", "beak": "#fb923c", "crest": "#fcd34d", "crest2": "#f59e0b"},
        "crest": [(-0.05, 0.36, -20, 0.22), (-0.15, 0.32, -38, 0.18)],
        "wing": {"span": 0.95, "chord": 0.5},
        "flap": {"up": 62, "down": -42, "speed": 1.0, "bob": 0.05, "lag": 20},
    },
    {
        "id": "butterfly", "kind": "butterfly",
        "colors": {"body": "#6d28d9", "head": "#a78bfa", "wing": "#db2777", "wing2": "#f9a8d4",
                   "dots": "#fdf2f8"},
        "flap": {"up": 94, "down": 30, "speed": 0.9, "snap": 0.5, "bob": 0.09},
    },
    {
        "id": "bee", "kind": "bee",
        "colors": {"body": "#facc15", "stripe": "#1f2937", "wing": "#e0f2fe"},
        "flap": {"up": 80, "down": 8, "speed": 1.8, "snap": 0.2, "bob": 0.03},
    },
    {
        "id": "dragonfly", "kind": "dragonfly", "scale": 1.05,
        "colors": {"body": "#06b6d4", "body2": "#0e7490", "eye": "#2dd4bf", "wing": "#ecfeff"},
        "flap": {"up": 42, "down": -22, "speed": 1.4, "snap": 0.1, "bob": 0.03, "alternate": True},
    },
    {
        "id": "bluebird", "kind": "bird",
        "colors": {"body": "#60a5fa", "belly": "#e0f2fe", "wing": "#3b82f6", "wing2": "#1d4ed8",
                   "tail": "#2563eb", "beak": "#facc15", "feet": "#f59e0b"},
        "wing": {"span": 1.05, "chord": 0.5, "feathers": 4},
        "tail_len": 0.62, "tail_n": 4,
        "flap": {"up": 60, "down": -40, "speed": 0.95, "bob": 0.05, "lag": 22},
    },
    {
        "id": "robin", "kind": "bird", "body": (0.62, 0.58, 0.58), "head_r": 0.4,
        "colors": {"body": "#9a6a44", "belly": "#f97316", "wing": "#7c5132", "wing2": "#5b3a22",
                   "tail": "#5b3a22", "beak": "#fbbf24"},
        "wing": {"span": 0.9, "chord": 0.48},
        "tail_len": 0.4,
        "flap": {"up": 64, "down": -44, "speed": 1.15, "snap": 0.45, "bob": 0.06, "lag": 18},
    },
    {
        "id": "eagle", "kind": "bird", "scale": 1.05, "body": (0.68, 0.5, 0.5), "head_r": 0.4,
        "head": (0.58, 0, 0.3), "eye": 0.155, "eye_yaw": 50, "cheeks": False,
        "colors": {"body": "#7c4a1e", "head": "#f8fafc", "wing": "#8b5a2b", "wing2": "#3f2a14",
                   "tail": "#f8fafc", "beak": "#fbbf24", "brow": "#64748b", "feet": "#fbbf24"},
        "beak": {"len": 0.32, "r": 0.13, "pitch": 22, "z": -0.02},
        "wing": {"span": 1.35, "chord": 0.56, "feathers": 5, "feather_len": 0.5, "sweep": -4},
        "tail_len": 0.5, "tail_w": 0.6, "tail_n": 4, "tail_droop": 4,
        "flap": {"up": 52, "down": -30, "speed": 0.6, "snap": 0.2, "bob": 0.06, "lag": 26},
    },
    {
        "id": "owl", "kind": "bird", "body": (0.6, 0.58, 0.64), "head_r": 0.46,
        "head": (0.38, 0, 0.42), "eye": 0.19, "eye_yaw": 33, "eye_pitch": 10, "tufts": True,
        "colors": {"body": "#6d5a9c", "belly": "#ddd6fe", "disc": "#ede9fe", "wing": "#5b4a8a",
                   "wing2": "#3b2f63", "tail": "#4c3d78", "beak": "#f59e0b", "iris": "#fbbf24"},
        "beak": {"len": 0.16, "r": 0.08, "pitch": 40, "z": -0.1},
        "wing": {"span": 1.1, "chord": 0.62, "feathers": 4, "feather_len": 0.38},
        "tail_len": 0.36,
        "flap": {"up": 55, "down": -38, "speed": 0.75, "snap": 0.25, "bob": 0.06, "lag": 20},
    },
    {
        "id": "hummingbird", "kind": "bird", "scale": 1.12, "tilt": -18,
        "body": (0.5, 0.33, 0.35), "head_r": 0.32, "head": (0.44, 0, 0.26), "eye": 0.11,
        "film": 520,
        "colors": {"body": "#10b981", "body2": "#047857", "head": "#10b981", "throat": "#e11d48",
                   "belly": "#d1fae5", "wing": "#a7f3d0", "wing2": "#6ee7b7", "tail": "#065f46",
                   "beak": "#1f2937", "feet": "#1f2937"},
        "beak": {"len": 0.62, "r": 0.04, "pitch": 4, "z": -0.02},
        "wing": {"span": 0.95, "chord": 0.3, "feathers": 2, "feather_len": 0.3, "sweep": 10},
        "tail_len": 0.38, "tail_w": 0.36,
        "flap": {"up": 82, "down": -22, "speed": 2.2, "snap": 0.1, "bob": 0.02, "lag": 8},
    },
    {
        "id": "dragon", "kind": "dragon",
        "colors": {"body": "#4ade80", "belly": "#fef9c3", "horn": "#fde68a", "spine": "#fb923c",
                   "wing": "#a7f3d0", "wing2": "#0d9488"},
        "flap": {"up": 58, "down": -34, "speed": 0.7, "snap": 0.3, "bob": 0.07, "tail_wave": 8},
    },
    {
        "id": "phoenix", "kind": "bird", "scale": 1.0, "body_glow": 0.25,
        "colors": {"body": "#fcd34d", "body2": "#f97316", "belly": "#fef3c7", "wing": "#fbbf24",
                   "wing2": "#dc2626", "tail": "#f59e0b", "beak": "#fde047", "crest": "#fde047",
                   "crest2": "#e11d48", "ribbon": "#fbbf24", "ribbon2": "#dc2626", "feet": "#fbbf24"},
        "crest": [(-0.02, 0.38, -12, 0.4), (-0.14, 0.34, -32, 0.48), (-0.24, 0.26, -52, 0.4)],
        "crest_glow": 3.0, "wing_glow": 4.0, "ribbon_glow": 3.0,
        "wing": {"span": 1.2, "chord": 0.55, "feathers": 5, "feather_len": 0.5},
        "tail_len": 0.45, "tail_n": 3,
        "ribbons": [
            [(0, 0, 0), (-0.4, 0.0, 0.1), (-0.8, 0.0, -0.05), (-1.15, 0.0, 0.12), (-1.4, 0.0, 0.25)],
            [(0, 0, 0), (-0.35, 0.1, -0.12), (-0.7, 0.15, -0.3), (-1.0, 0.15, -0.25), (-1.25, 0.15, -0.1)],
        ],
        "flap": {"up": 58, "down": -38, "speed": 0.8, "snap": 0.3, "bob": 0.06, "lag": 24, "tail_wave": 9},
    },
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="creature ids to render")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--save-blend", action="store_true",
                    help="also save scripts/blend/{id}.blend for hand editing")
    ap.add_argument("--keep-frames", help="copy raw frames into this folder")
    args = ap.parse_args(argv)

    os.makedirs(OUT_DIR, exist_ok=True)
    entries = load_existing_manifest()
    todo = [c for c in CREATURES if not args.only or c["id"] in args.only]
    with tempfile.TemporaryDirectory() as tmp:
        for c in todo:
            print(f"[render] {c['id']}", flush=True)
            paths, anchor = render_creature(c, args.samples, args.save_blend, tmp)
            entries[c["id"]] = pack(c, paths, anchor)
            if args.keep_frames:
                import shutil
                os.makedirs(args.keep_frames, exist_ok=True)
                for p in paths:
                    shutil.copy(p, args.keep_frames)
            print(f"[done]   {c['id']} {entries[c['id']]}", flush=True)
    ordered = {c["id"]: entries[c["id"]] for c in CREATURES if c["id"] in entries}
    write_manifest(ordered)
    total = sum(sum(e["bytes"].values()) for e in ordered.values())
    print(f"[total]  {len(ordered)} creatures, {total / 1024:.1f} KB (both densities)")


if __name__ == "__main__":
    main()
