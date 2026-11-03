"""The Antlered Warden: colossal moss-covered stone stag on a broken plinth whose roots arch over
the entrance to Rootdeep Hollow. -> Assets/Game/Art/Environment/Warden/*.fbx

    blender -b -P ArtSource/environment/build_warden.py -- [asset ids...]

Assets
  Warden_Statue   the statue + plinth + roots + entrance arch (LOD0/LOD1, colliders, sockets)
  Warden_Rubble_A/B  fallen antler tine / broken plinth blocks to scatter around the grove

The stag body is sculpted from metaball ellipsoids/capsules (smooth organic unions), weathered
with noise and decimated; antlers are tapered branching tubes. Faces -Y, pivot at the ground
centre of the plinth. The dungeon doorway is in the plinth's -Y face.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402

V = C.V
CAT = "Warden"
PZ = 4.0          # plinth top height
DOOR_W, DOOR_H = 3.2, 3.6


# ============================================================================ metaball sculpt

def metaball_mesh(elements, resolution=0.14, threshold=0.6):
    """elements: list of ('ball'|'ellipsoid'|'capsule', co, radius, size(x,y,z), rotation quat or None)."""
    mb = bpy.data.metaballs.new("_mb")
    mb.resolution = resolution
    mb.render_resolution = resolution
    mb.threshold = threshold
    ob = bpy.data.objects.new("_mb", mb)
    bpy.context.scene.collection.objects.link(ob)
    for kind, co, r, size, rot in elements:
        e = mb.elements.new()
        e.type = {"ball": "BALL", "ellipsoid": "ELLIPSOID", "capsule": "CAPSULE"}[kind]
        e.co = co
        e.radius = r * 1.5   # the iso-surface sits at ~0.67 R (stiffness 2, threshold 0.6)
        e.stiffness = 2.0
        if kind == "ellipsoid":
            e.size_x, e.size_y, e.size_z = size
        elif kind == "capsule":
            e.size_x = size[0]
        if rot is not None:
            e.rotation = rot
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    return bm


def capsule(p0, p1, r):
    """Metaball capsule between two points (size_x = half length along local X)."""
    p0, p1 = V(p0), V(p1)
    d = p1 - p0
    q = V((1, 0, 0)).rotation_difference(d.normalized())
    return ("capsule", (p0 + p1) / 2, r, (d.length / 2, 0, 0), q)


def ell(c, r, sx, sy, sz, rot=None):
    return ("ellipsoid", V(c), r, (sx, sy, sz), rot)


HEAD_PIVOT = Vector((0.0, -3.2, PZ + 7.6))
HEAD_YAW = math.radians(26)       # head turned towards the grove path (to the statue's left, +X)


def head_xf(p):
    """Rotate a head-space point about the neck top so the Warden looks down the approach."""
    return HEAD_PIVOT + Matrix.Rotation(HEAD_YAW, 3, "Z") @ (Vector(p) - HEAD_PIVOT)


def _turn_head(E):
    q = Matrix.Rotation(HEAD_YAW, 3, "Z").to_quaternion()
    out = []
    for kind, co, r, size, rot in E:
        co = Vector(co)
        if co.y < -3.0 and co.z > PZ + 7.0:
            co = head_xf(co)
            rot = q @ rot if rot is not None else q
        out.append((kind, co, r, size, rot))
    return out


def stag_elements():
    """Heroic, stylised stag: deep chest, heavy maned neck, head held high, sturdy legs."""
    z = PZ
    E = []
    E.append(ell((0, -1.85, z + 4.6), 1.0, 1.45, 1.45, 1.8))        # chest
    E.append(ell((0, 0.0, z + 4.65), 1.0, 1.3, 2.3, 1.4))           # barrel
    E.append(ell((0, 2.15, z + 4.75), 1.0, 1.38, 1.45, 1.5))        # hindquarters
    E.append(ell((0, 2.8, z + 5.05), 1.0, 0.95, 0.7, 0.95))         # rump
    E.append(ell((0, -1.4, z + 5.9), 1.0, 0.9, 1.3, 0.6))           # withers
    # neck: thick and maned, rising steeply
    E.append(capsule((0, -2.2, z + 5.3), (0, -3.15, z + 7.6), 1.05))
    E.append(ell((0, -2.65, z + 5.6), 1.0, 1.1, 1.1, 1.45))         # throat / mane bulk
    for k in range(5):                                             # mane ridge down the neck front
        t = k / 4
        E.append(ell((0, -2.85 - 0.35 * t, z + 5.2 + 1.9 * t), 1.0, 0.75 - 0.2 * t, 0.55, 0.55))
    E.append(ell((0, -3.45, z + 8.05), 1.0, 0.86, 1.1, 0.86))       # cranium
    E.append(capsule((0, -3.9, z + 7.85), (0, -4.95, z + 7.3), 0.58))  # muzzle
    E.append(ell((0, -5.0, z + 7.25), 1.0, 0.5, 0.46, 0.44))        # nose
    for s in (-1, 1):
        E.append(ell((s * 0.78, -3.1, z + 8.6), 1.0, 0.26, 0.16, 0.6,
                     V((0, 0, 1)).rotation_difference(V((s * 0.9, 0.3, 0.45)))))   # ears
        E.append(ell((s * 0.42, -3.9, z + 8.15), 1.0, 0.2, 0.3, 0.16))           # brow ridges
        # front legs
        E.append(capsule((s * 0.78, -1.95, z + 4.2), (s * 0.72, -2.2, z + 2.3), 0.62))
        E.append(capsule((s * 0.72, -2.2, z + 2.3), (s * 0.7, -2.28, z + 0.7), 0.38))
        E.append(capsule((s * 0.7, -2.28, z + 0.7), (s * 0.7, -2.42, z + 0.3), 0.36))
        E.append(ell((s * 0.7, -2.5, z + 0.18), 1.0, 0.38, 0.46, 0.24))
        # hind legs
        E.append(ell((s * 0.82, 2.25, z + 4.05), 1.0, 0.68, 1.05, 1.35))
        E.append(capsule((s * 0.82, 2.5, z + 3.4), (s * 0.76, 3.1, z + 1.9), 0.52))
        E.append(capsule((s * 0.76, 3.1, z + 1.9), (s * 0.72, 2.85, z + 0.65), 0.34))
        E.append(capsule((s * 0.72, 2.85, z + 0.65), (s * 0.72, 2.75, z + 0.3), 0.34))
        E.append(ell((s * 0.72, 2.7, z + 0.18), 1.0, 0.38, 0.46, 0.24))
    E.append(capsule((0, 3.25, z + 5.3), (0, 3.6, z + 4.8), 0.32))  # tail
    return _turn_head(E)


def weather(bm, seed, amount=0.07):
    off = V((seed * 1.3, seed * 0.7, seed * 2.1))
    bm.normal_update()
    for v in bm.verts:
        n = noise.fractal(v.co * 0.9 + off, 0.55, 2.1, 4)
        v.co += v.normal * n * amount
        # chiselled: quantise slightly along the normal in coarse noise cells
        c = noise.cell(v.co * 0.6 + off)
        v.co += v.normal * (c - 0.5) * amount * 0.6
    return bm


def decimate_bm(bm, ratio):
    me = bpy.data.meshes.new("_dec")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("_dec", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = ratio
    dg = bpy.context.evaluated_depsgraph_get()
    out = bmesh.new()
    out.from_mesh(ob.evaluated_get(dg).to_mesh())
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return out


# ============================================================================ antlers

def antler_branches(rnd, side):
    """Grand lyre-shaped crown: each main beam sweeps out, back and up, then curls inwards at
    the top, carrying long upward tines and a fan of crown points."""
    s = side
    base = V((s * 0.45, -3.25, PZ + 8.6))
    ctrl = [V((0, 0, 0)), V((s * 0.45, 0.1, 0.9)), V((s * 1.2, 0.45, 1.6)), V((s * 2.1, 0.8, 2.2)), V((s * 2.7, 0.95, 3.0)),
            V((s * 2.95, 0.9, 3.9)), V((s * 2.85, 0.7, 4.8)), V((s * 2.5, 0.45, 5.6)), V((s * 2.0, 0.3, 6.2))]
    beam = [base + c for c in ctrl]
    branches = [(beam, [0.3 * (1 - 0.72 * i / (len(beam) - 1)) + 0.07 for i in range(len(beam))])]
    tines = [(1, V((s * 0.1, -1.0, 0.55)), 1.2), (2, V((s * 0.05, -0.8, 0.8)), 1.5), (3, V((s * 0.0, -0.5, 1.0)), 1.9),
             (4, V((s * -0.2, -0.3, 1.0)), 2.0), (5, V((s * -0.3, -0.2, 1.0)), 1.8), (6, V((s * 0.5, -0.4, 0.9)), 1.6),
             (6, V((s * -0.4, 0.2, 1.0)), 1.5), (7, V((s * 0.6, 0.2, 0.9)), 1.4), (7, V((s * -0.3, -0.5, 0.9)), 1.3),
             (8, V((s * 0.4, 0.4, 0.9)), 1.2), (8, V((s * -0.6, -0.1, 0.8)), 1.1)]
    for idx, dir_, L in tines:
        p0 = beam[idx]
        dd = dir_.normalized()
        tp = [p0]
        q = p0.copy()
        for k in range(4):
            dd = (dd + V((rnd.uniform(-0.08, 0.08), rnd.uniform(-0.08, 0.08), 0.22))).normalized()
            q = q + dd * (L * 1.6 / 4)
            tp.append(q.copy())
        r0 = branches[0][1][idx] * 0.7
        branches.append((tp, [r0 * (1 - 0.82 * k / 4) + 0.025 for k in range(5)]))
    return [([head_xf(p) for p in pts], rad) for pts, rad in branches]


# ============================================================================ plinth & roots

def plinth(b, seed):
    """Broken two-tier octagonal plinth of big blocks, half swallowed by earth and moss."""
    rnd = random.Random(seed)
    tiers = [(6.8, 0.0, 2.0), (5.6, 2.0, PZ)]
    cutters = []
    for i, (r, z0, z1) in enumerate(tiers):
        n = 8
        outline = []
        for k in range(n):
            a = (k + 0.5) / n * math.tau
            sx = 1.0 if i else 1.0
            outline.append((math.cos(a) * r * 0.82, math.sin(a) * r * 1.0))
        bm = C.bm_extrude(outline, z0 - (0.6 if i == 0 else 0.05), z1, bevel=0.12)
        # course lines: slice into block courses and give every block a slight offset
        C.box_uv(bm, EM.metres("M_StoneBlocks"), (0.13 * i, 0.4 * i))
        cutters.append(bm)
    door = C.bm_box((DOOR_W, 6.0, DOOR_H - DOOR_W / 2 + 0.6), center=(0, -6.8, (DOOR_H - DOOR_W / 2) / 2 - 0.6))
    arch = C.bm_cyl(DOOR_W / 2, 6.0, segs=20)
    C.transform(arch, loc=(0, -6.8 + 3.0, DOOR_H - DOOR_W / 2 - 0.3), rot=(math.pi / 2, 0, 0))
    for cb in (door, arch):
        C.box_uv(cb, 2.0)
    body = cutters[0]
    me_body = C.boolean(body, [door, arch])
    b.add(me_body, "M_StoneBlocks", uv="keep", smooth=35, moss=(0.55, 0.3, seed, "M_Moss", 0.35),
          moss_exclude=lambda c: abs(c.x) < DOOR_W * 0.6 and c.y < -3 and c.z < DOOR_H)
    door2 = C.bm_box((DOOR_W, 6.0, DOOR_H - DOOR_W / 2), center=(0, -6.8, (DOOR_H - DOOR_W / 2) / 2 - 0.3))
    arch2 = C.bm_cyl(DOOR_W / 2, 6.0, segs=20)
    C.transform(arch2, loc=(0, -6.8 + 3.0, DOOR_H - DOOR_W / 2 - 0.3), rot=(math.pi / 2, 0, 0))
    C.box_uv(door2, 2.0)
    C.box_uv(arch2, 2.0)
    top = C.boolean(cutters[1], [door2, arch2])
    b.add(top, "M_StoneBlocks", uv="keep", smooth=35, moss=(0.5, 0.3, seed + 1, "M_Moss", 0.35))
    # dark back wall + steps descending inside the doorway
    back = C.bm_box((DOOR_W + 0.4, 0.3, DOOR_H + 0.4), center=(0, -3.7, DOOR_H / 2 - 0.4))
    b.add(back, "M_StoneBlocks", smooth=False, tint=(0.12, 0.12, 0.14))
    for k in range(5):
        st = C.bm_box((DOOR_W - 0.1, 0.55, 0.22), center=(0, -6.5 + k * 0.52 + 0.27, -0.12 - k * 0.22), bevel=0.04)
        b.add(st, "M_StoneFloor", smooth=40, tint=(0.8 - k * 0.1, 0.8 - k * 0.1, 0.82 - k * 0.1))
    # carved frame stones around the door + glowing oath runes
    rr = DOOR_W / 2 + 0.35
    for k in range(11):
        a = math.pi * k / 10
        c = V((math.cos(a) * rr, -6.95, DOOR_H - DOOR_W / 2 - 0.3 + math.sin(a) * rr))
        st = C.bm_box((0.7, 0.55, 0.55), bevel=0.06)
        C.transform(st, loc=c, rot=(0, -a + math.pi / 2, 0))
        b.add(st, "M_Stone", smooth=40, tint=A.jitter_tint(0.06))
    for sx in (-1, 1):
        for k in range(3):
            c = V((sx * rr, -6.95, 0.25 + k * 0.62))
            st = C.bm_box((0.6, 0.55, 0.58), center=c, bevel=0.06)
            b.add(st, "M_Stone", smooth=40, tint=A.jitter_tint(0.06))
    rune_r = rr + 0.02
    for k in range(9):
        a = math.pi * (k + 0.5) / 9 * 0.9 + math.pi * 0.05
        c = V((math.cos(a) * rune_r, -7.24, DOOR_H - DOOR_W / 2 - 0.3 + math.sin(a) * rune_r))
        glyph = rune_glyph(rnd, 0.18)
        C.transform(glyph, loc=c, rot=(math.pi / 2, 0, -a + math.pi / 2))
        b.add(glyph, "M_SpiritGlow", smooth=False, ao=False)
    # fallen blocks around the base
    for k in range(9):
        a = rnd.uniform(0, math.tau)
        if -2.2 < a < -0.9:
            continue
        r = rnd.uniform(6.6, 9.0)
        st = C.bm_box((rnd.uniform(0.8, 1.6), rnd.uniform(0.7, 1.2), rnd.uniform(0.5, 0.9)), bevel=0.08)
        C.weather_ = None
        for v in st.verts:
            v.co += noise.noise_vector(v.co * 2.0 + V((k, 0, 0))) * 0.06
        C.transform(st, loc=(math.cos(a) * r, math.sin(a) * r, rnd.uniform(-0.1, 0.25)),
                    rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3)))
        b.add(st, "M_StoneBlocks", smooth=40, moss=(0.5, 0.6, k, "M_Moss", 0.3))


def rune_glyph(rnd, s):
    """Small angular rune made of 2-4 strokes (original glyphs)."""
    bm = bmesh.new()
    strokes = rnd.randint(2, 4)
    for i in range(strokes):
        x0, y0 = rnd.uniform(-1, 1) * s * 0.5, rnd.uniform(-1, 1) * s
        x1, y1 = rnd.uniform(-1, 1) * s * 0.5, rnd.uniform(-1, 1) * s
        if i == 0:
            x0, y0, x1, y1 = 0, -s, 0, s
        d = V((x1 - x0, y1 - y0, 0))
        if d.length < 1e-3:
            continue
        nrm = V((-d.y, d.x, 0)).normalized() * s * 0.09
        vs = [bm.verts.new(V((x0, y0, 0)) + nrm), bm.verts.new(V((x1, y1, 0)) + nrm),
              bm.verts.new(V((x1, y1, 0)) - nrm), bm.verts.new(V((x0, y0, 0)) - nrm)]
        bm.faces.new(vs)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    return bm


def root_path(rnd, start, end, lift, wobble=0.6, n=9):
    s, e = V(start), V(end)
    pts = []
    for i in range(n + 1):
        t = i / n
        p = s.lerp(e, t) + V((0, 0, lift * math.sin(math.pi * t)))
        if 0 < i < n:
            p += V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.4, 0.4))) * wobble
        pts.append(p)
    return pts


def roots(b, seed, lod=0):
    rnd = random.Random(seed)
    um = EM.metres("M_RootBark")
    segs = 10 if lod == 0 else 6
    # the entrance arch: two great roots rising from the ground either side of the door, meeting
    # over it and climbing into the stag's chest
    for s in (-1, 1):
        pts = [V((s * 3.1, -7.7, -0.5)), V((s * 2.6, -7.2, 0.8)), V((s * 2.4, -7.1, 2.4)), V((s * 2.05, -7.05, 3.6)),
               V((s * 1.05, -7.0, 4.4)), V((-s * 0.2, -6.75, 4.7)), V((-s * 0.35, -6.0, PZ + 0.5)), V((-s * 0.1, -4.5, PZ + 1.7)),
               V((s * 0.25, -2.9, PZ + 3.4))]
        rad = [0.8, 0.7, 0.6, 0.55, 0.5, 0.45, 0.42, 0.36, 0.3]
        b.add(C.bm_tube(pts, rad, segs=segs + 4, uv_metres=um, rough=0.14, seed=seed + s, twist=0.08, cap_start=False),
              "M_RootBark", uv="keep", smooth=True, moss=(0.55, 0.5, seed + s, "M_Moss", 0.35))
        # secondary rootlets splaying from the arch roots into the ground
        for k in range(3):
            p0 = pts[1 + k]
            p1 = p0 + V((s * rnd.uniform(0.6, 1.4), -rnd.uniform(0.3, 0.9), -p0.z - 0.4))
            b.add(C.bm_tube([p0, p0.lerp(p1, 0.5) + V((s * 0.3, -0.2, 0.2)), p1], [0.28, 0.2, 0.06], segs=segs, uv_metres=um,
                            rough=0.12, seed=seed + 9 + k, cap_start=False, tip_point=True), "M_RootBark", uv="keep", smooth=True)
    # roots spilling over the plinth edges: creep across the top, hug the tier faces, dive into the ground
    for k in range(16 if lod == 0 else 8):
        a = rnd.uniform(0, math.tau)
        if -2.1 < a < -1.05:
            continue
        d = V((math.cos(a) * 0.82, math.sin(a), 0))
        side = V((-d.y, d.x, 0)).normalized()
        wig = rnd.uniform(-0.5, 0.5)
        pts = [d * rnd.uniform(1.6, 3.2) + V((0, 0, PZ + 0.05)),
               d * 4.6 + side * wig + V((0, 0, PZ + 0.15)),
               d * 5.65 + side * wig * 1.3 + V((0, 0, PZ - 0.25)),
               d * 5.8 + side * wig * 1.5 + V((0, 0, 2.3)),
               d * 6.85 + side * wig * 1.8 + V((0, 0, 1.85)),
               d * 7.05 + side * wig * 2.0 + V((0, 0, 0.6)),
               d * rnd.uniform(8.0, 10.0) + side * wig * 2.5 + V((0, 0, -0.5))]
        r0 = rnd.uniform(0.22, 0.42)
        b.add(C.bm_tube(pts, [r0 * 0.6, r0, r0, r0 * 0.95, r0 * 0.9, r0 * 0.75, r0 * 0.35], segs=segs, uv_metres=um, rough=0.14,
                        seed=seed + 20 + k, cap_start=False, tip_point=True), "M_RootBark", uv="keep", smooth=True,
              moss=(0.6, 0.6, seed + k, "M_Moss", 0.3))
    # roots spiralling up the legs
    legs = [(-0.65, -2.3), (0.65, -2.3), (-0.7, 2.8), (0.7, 2.8)]
    for i, (lx, ly) in enumerate(legs):
        for j in range(2 if lod == 0 else 1):
            ph = rnd.random() * math.tau
            pts = []
            for t in range(13):
                tt = t / 12
                a = ph + tt * math.tau * 1.3 * (1 if j else -1)
                rr = 0.5 - 0.12 * tt
                pts.append(V((lx + math.cos(a) * rr, ly + math.sin(a) * rr, PZ - 0.2 + tt * 3.0)))
            b.add(C.bm_tube(pts, [0.11 * (1 - 0.7 * t / 12) + 0.03 for t in range(13)], segs=6, uv_metres=um, rough=0.1,
                            seed=seed + 50 + i * 2 + j, cap_start=False, tip_point=True), "M_RootBark", uv="keep", smooth=True)


# ============================================================================ the statue

def statue(asset_id="Warden_Statue", seed=777):
    A.seed(seed)
    rnd = random.Random(seed)
    objs = []
    lights = []
    for lod, res, ratio in ((0, 0.11, 0.22), (1, 0.2, 0.25)):
        b = C.Builder(f"{asset_id}_LOD{lod}")
        body = metaball_mesh(stag_elements(), resolution=res, threshold=0.6)
        weather(body, seed, 0.06)
        body = decimate_bm(body, ratio)
        C.box_uv(body, EM.metres("M_Stone"), (0.3, 0.7))
        b.add(body, "M_Stone", uv="keep", smooth=55, moss=(0.22, 0.45, seed, "M_Moss", 0.45),
              moss_exclude=lambda c: (Matrix.Rotation(-HEAD_YAW, 3, "Z") @ (c - HEAD_PIVOT)).y < -0.1 and c.z > PZ + 7.0)   # keep the face clean
        # antlers
        for s in (-1, 1):
            for pts, rad in antler_branches(rnd, s):
                b.add(C.bm_tube(pts, rad, segs=9 if lod == 0 else 6, uv_metres=EM.metres("M_Stone"), rough=0.08,
                                seed=seed + len(pts), tip_point=True), "M_Stone", uv="keep", smooth=True,
                      moss=(0.6, 0.6, seed + 3, "M_Moss", 0.3))
        # glowing eyes
        for s in (-1, 1):
            eye = C.bm_sphere(0.13, (0, 0, 0), (0.6, 1.0, 0.7), subd=2)
            C.transform(eye, loc=head_xf((s * 0.5, -4.05, PZ + 8.02)), rot=(0, 0, HEAD_YAW))
            b.add(eye, "M_SpiritGlow", smooth=True, ao=False)
        plinth(b, seed)
        roots(b, seed, lod)
        if lod == 0:
            # hanging moss/vines from the antlers and jaw, ferns and grass tufts on the plinth
            for k in range(14):
                s = rnd.choice([-1, 1])
                br = antler_branches(random.Random(seed + k), s)
                pts, _ = br[rnd.randrange(len(br))]
                p = pts[rnd.randrange(1, len(pts))]
                L = rnd.uniform(1.2, 3.0)
                strip = P.bm_strip([p, p - V((0, 0, L * 0.5)), p - V((0, 0, L))], [0.55, 0.5, 0.35], EM.ATLAS2[k % 2],
                                   side=V((math.cos(k), math.sin(k), 0)))
                uvl = strip.loops.layers.uv.active
                for f in strip.faces:
                    for loop in f.loops:
                        loop[uvl].uv.y = 1.0 - loop[uvl].uv.y
                b.add(strip, "M_HangingRoots", uv="keep", wind=lambda co, pz=p.z, L=L: (min(1, (pz - co.z) / L), 0.4, 0.3))
            # ivy draped over the back and down the flanks
            for k in range(9):
                y = -1.9 + k * 0.55 + rnd.uniform(-0.15, 0.15)
                sd = 1 if k % 2 else -1
                top_z = PZ + 6.05 - 0.15 * abs(y) / 2
                pts = [V((sd * 0.2, y, top_z + 0.12)), V((sd * 1.0, y, top_z - 0.22)), V((sd * 1.5, y + 0.05, PZ + 5.0)),
                       V((sd * 1.58, y + 0.1, PZ + 4.0)), V((sd * 1.5, y + 0.1, PZ + 3.1))]
                strip = P.bm_strip(pts, [0.7, 0.8, 0.8, 0.7, 0.5], (0, 0, 1, 1), side=V((0, 1, 0)))
                b.add(strip, "M_Vines", uv="keep", wind=lambda co: (0.15, 0.5, 0.2), normal_fn=lambda co, sd=sd: (sd, 0, 0.6),
                      normal_blend=0.5)
            for k in range(26):
                a = rnd.uniform(0, math.tau)
                r = rnd.uniform(3.0, 5.4)
                c = V((math.cos(a) * r * 0.82, math.sin(a) * r, PZ))
                if abs(c.x) < 2.2 and c.y < -2:
                    continue
                cell = rnd.randrange(4)
                for j in range(2):
                    ang = rnd.random() * math.pi
                    b.add(C.bm_card(c, 0.9, 0.75, EM.ATLAS4[cell], normal=(math.cos(ang), math.sin(ang), 0), bend=0.08, segs_v=2),
                          "M_GrassCards", uv="keep", wind=C.wind_grass(0.75, rnd.random(), 0.25), normal_fn=lambda co: (0, 0, 1),
                          normal_blend=0.6)
        ob = b.build(ao_dist=2.2, ao_samples=16 if lod == 0 else 6)
        objs.append(ob)
    o0 = objs[0]
    C.socket("socket_eye_L", head_xf((-0.5, -4.1, PZ + 8.02)), o0)
    C.socket("socket_eye_R", head_xf((0.5, -4.1, PZ + 8.02)), o0)
    C.socket("socket_entrance", (0, -6.6, 0.0), o0)
    C.socket("socket_spirit", (0, -4.6, PZ + 9.6), o0)
    C.socket("socket_light", (0, -7.6, DOOR_H + 0.3), o0)
    cols = []
    # plinth collider around the doorway (3 boxes) + statue hull
    cols.append(C.collider_box((13.6, 8.0, PZ), (0, 2.6, PZ / 2), "collider"))
    cols.append(C.collider_box((5.0, 4.4, PZ), (-4.3, -4.6, PZ / 2), "collider_plinth_L"))
    cols.append(C.collider_box((5.0, 4.4, PZ), (4.3, -4.6, PZ / 2), "collider_plinth_R"))
    cols.append(C.collider_box((DOOR_W + 1.0, 4.4, PZ - DOOR_H + 0.2 if PZ > DOOR_H else 0.6),
                               (0, -4.6, PZ - 0.3), "collider_plinth_lintel"))
    cols.append(C.collider_box((2.8, 7.6, 3.4), (0, 0.3, PZ + 4.5), "collider_stag_body"))
    cols.append(C.collider_box((1.4, 2.0, 3.2), (0, -3.3, PZ + 6.6), "collider_stag_neck"))
    C.finish_asset(objs + cols, CAT, asset_id,
                   notes=f"Antlered Warden statue: plinth ~13.6 x 13.6 m, top at z={PZ}; stag faces -Y; head top ~{PZ + 8.9:.1f} m, "
                         f"antler tips ~14.5 m. Dungeon doorway {DOOR_W} x {DOOR_H} m in the plinth's -Y face (centre x=0, y~-6.8), "
                         "steps descend inside; sockets: socket_entrance (door threshold, trigger/teleport), socket_eye_L/R "
                         "(glow FX), socket_spirit (Warden voice/spirit FX), socket_light (warm light over the door). "
                         f"LOD0 {C.tri_count([objs[0]])} tris, LOD1 {C.tri_count([objs[1]])} tris.",
                   render_kw=dict(pitch=6, yaw=-28, fov=40), figure=(2.6, -10.0))


def rubble(asset_id, seed, kind="tine"):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    if kind == "tine":
        pts = [V((-1.6, 0, 0.35)), V((-0.5, 0.1, 0.45)), V((0.6, -0.1, 0.5)), V((1.5, 0.2, 0.9)), V((1.9, 0.3, 1.5))]
        b.add(C.bm_tube(pts, [0.32, 0.28, 0.22, 0.14, 0.05], segs=9, uv_metres=2.0, rough=0.1, seed=seed, tip_point=True),
              "M_Stone", uv="keep", smooth=True, moss=(0.4, 0.8, seed, "M_Moss", 0.35))
        b.add(C.bm_tube([pts[1], pts[1] + V((0.3, -0.5, 0.9))], [0.14, 0.03], segs=7, uv_metres=2.0, tip_point=True), "M_Stone",
              uv="keep", smooth=True, moss=(0.5, 0.8, seed, "M_Moss", 0.3))
        note = "fallen antler tine (stone) ~3.5 m"
    else:
        for k in range(4):
            st = C.bm_box((rnd.uniform(0.9, 1.6), rnd.uniform(0.8, 1.2), rnd.uniform(0.5, 0.8)), bevel=0.08)
            for v in st.verts:
                v.co += noise.noise_vector(v.co * 2.0 + V((k, seed, 0))) * 0.07
            C.transform(st, loc=(rnd.uniform(-1.2, 1.2), rnd.uniform(-1.0, 1.0), 0.25 + 0.2 * (k == 3)),
                        rot=(rnd.uniform(-0.2, 0.2), rnd.uniform(-0.25, 0.25), rnd.uniform(0, 3)))
            b.add(st, "M_StoneBlocks", smooth=40, moss=(0.5, 0.6, seed + k, "M_Moss", 0.3))
        note = "tumbled plinth blocks ~3 m cluster"
    ob = b.build(ao_dist=0.8)
    col = C.collider_hull([ob])
    C.finish_asset([ob, col], CAT, asset_id, notes=note, render_kw=dict(pitch=22))


ASSETS = {
    "Warden_Statue": lambda: statue(),
    "Warden_Rubble_A": lambda: rubble("Warden_Rubble_A", 11, "tine"),
    "Warden_Rubble_B": lambda: rubble("Warden_Rubble_B", 12, "blocks"),
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=3, cell=400)


if __name__ == "__main__":
    main()
