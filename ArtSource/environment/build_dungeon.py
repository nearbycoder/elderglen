"""Rootdeep Hollow dungeon kit (4 m grid) -> Assets/Game/Art/Environment/Dungeon/*.fbx

    blender -b -P ArtSource/environment/build_dungeon.py -- [asset ids...]

Grid (DESIGN 3.5): floors 4 x 4 m with the top at Z=0 (pivot at the tile centre). Walls 4 m wide,
6 m tall, 0.6 m thick, pivot at the bottom centre of the INNER face; the wall body extends +Y,
so the inner face looks -Y. Door openings 2.4 x 3.2 m. Doors, gates and switches have their pivot
at the bottom centre of the opening on the wall's inner face (same as the wall pivot).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, noise  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402

V = C.V
CAT = "Dungeon"
WW, WH, WT = 4.0, 6.0, 0.6
DW, DH = 2.4, 3.2


def done(objs, asset_id, notes, pitch=14, yaw=-30, figure=None, **kw):
    C.finish_asset(objs, CAT, asset_id, notes=notes, render_kw=dict(pitch=pitch, yaw=yaw, **kw), figure=figure)


def child(builder, parent, pivot, ao=True):
    ob = builder.build(ao=ao, ao_dist=0.6)
    ob.data.transform(Matrix.Translation(-V(pivot)))
    ob.location = V(pivot)
    ob.parent = parent
    return ob


def sblock(b, center, size, mat="M_StoneBlocks", rot=(0, 0, 0), chip=0.02, bevel=0.04, seed=None, moss=None, tint=None, top=None):
    """Chipped, bevelled masonry block. top=z snaps the block's top face to exactly z (flat wall caps)."""
    bm = C.bm_box(size, bevel=min(bevel, min(size) * 0.3), segs=2)
    s = seed if seed is not None else A.RND.randint(0, 9999)
    top_vs = [v for v in bm.verts if v.co.z > size[2] / 2 - 1e-5]
    for v in bm.verts:
        v.co += noise.noise_vector(v.co * 2.5 + V((s * 0.3, s * 0.7, 0))) * chip
    C.box_uv(bm, EM.metres(mat), (A.RND.random(), A.RND.random()))
    C.transform(bm, loc=center, rot=rot)
    if top is not None:
        for v in bm.verts:
            v.co.z = min(v.co.z, top)
        for v in top_vs:
            v.co.z = top
    b.add(bm, mat, uv="keep", smooth=35, tint=tint or A.jitter_tint(0.08), moss=moss)


# ============================================================================ walls

def clamp_mesh(ob, half_w=None, zmax=None, half_d=None):
    """Hard limits for grid kit pieces: |x| <= half_w (neighbours along a wall line never overlap),
    z <= zmax (flat cap for a ceiling slab), |y| <= half_d. Applied to the built mesh."""
    for v in ob.data.vertices:
        c = v.co
        if half_w is not None:
            c.x = max(-half_w, min(half_w, c.x))
        if half_d is not None:
            c.y = max(-half_d, min(half_d, c.y))
        if zmax is not None:
            c.z = min(zmax, c.z)
    ob.data.update()


def damp_tint(co):
    """Vertical colour gradient for dungeon masonry: damp, mossy-green and darker at the foot,
    slightly warmer mid-wall, cooler and darker towards the ceiling."""
    z = co.z
    foot = max(0.0, 1 - z / 1.6)
    top = max(0.0, (z - 4.0) / 2.0)
    r = 0.95 - 0.22 * foot - 0.12 * top
    g = 0.95 - 0.12 * foot - 0.1 * top
    bl = 0.92 - 0.25 * foot - 0.06 * top
    return (r, g, bl)


def wall_body(b, w=WW, h=WH, t=WT, opening=None, seed=0):
    """Masonry slab: inner face at y=0 looking -Y, body to +Y. Base course, cornice and a few
    proud blocks for relief. `opening` = (width, height) cut at the bottom centre."""
    rnd = random.Random(seed)
    slab = C.bm_box((w, t, h), center=(0, t / 2, h / 2))
    C.box_uv(slab, EM.metres("M_StoneBlocks"), (0, 0))
    if opening:
        ow, oh = opening
        cut = C.bm_box((ow, t * 3, oh), center=(0, t / 2, oh / 2 - 0.01))
        C.box_uv(cut, EM.metres("M_StoneBlocks"), (0, 0))
        slab = C.boolean(slab, [cut])
    b.add(slab, "M_StoneBlocks", uv="keep", smooth=False, tint=damp_tint)
    # base course (skirting) and cornice, as separate bevelled blocks
    xs = [-w / 2]
    while xs[-1] < w / 2 - 0.3:
        xs.append(min(w / 2, xs[-1] + rnd.uniform(0.7, 1.3)))
    xs[-1] = w / 2
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if opening and (x1 > -opening[0] / 2 and x0 < opening[0] / 2):
            continue
        sblock(b, ((x0 + x1) / 2, -0.06, 0.25), (x1 - x0 - 0.02, 0.2, 0.5), seed=rnd.randint(0, 999),
               moss=(0.6, 1.5, i, "M_Moss", 0.25))
    xs = [-w / 2]
    while xs[-1] < w / 2 - 0.3:
        xs.append(min(w / 2, xs[-1] + rnd.uniform(0.9, 1.6)))
    xs[-1] = w / 2
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        # cornice: front 0.24 m proud, back flush with the inner face, top EXACTLY at the wall top (flat cap for ceilings)
        sblock(b, ((x0 + x1) / 2, -0.12, h - 0.2), (x1 - x0 - 0.02, 0.24, 0.4), seed=rnd.randint(0, 999),
               moss=(0.6, 1.5, i + 30, "M_Moss", 0.2), top=h)
    # proud blocks aligned with the 0.4 m courses (never two overlapping in one course)
    used = {}
    for k in range(rnd.randint(4, 7)):
        course = rnd.randint(2, 12)
        z = course * 0.4 + 0.2
        x = rnd.uniform(-w / 2 + 0.6, w / 2 - 0.6)
        bw = rnd.uniform(0.6, 1.0)
        if opening and abs(x) < opening[0] / 2 + 0.6 and z < opening[1] + 0.4:
            continue
        if any(abs(x - x2) < (bw + w2) / 2 + 0.05 for x2, w2 in used.get(course, [])):
            continue
        used.setdefault(course, []).append((x, bw))
        sblock(b, (x, -0.02, z), (bw, 0.08, 0.38), seed=rnd.randint(0, 999), chip=0.015)


def wall(asset_id, kind="plain", seed=1):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    if kind == "cracked":
        # bombable: the middle is loose, displaced blocks over a dark void with crack lines
        wall_body(b, opening=(2.6, 3.4), seed=seed)
        back = C.bm_box((2.7, 0.1, 3.5), center=(0, WT - 0.05, 1.75))
        b.add(back, "M_StoneBlocks", smooth=False, tint=(0.15, 0.14, 0.13))
        z = 0
        row = 0
        while z < 3.4 - 0.05:
            x = -1.3 + (0.25 if row % 2 else 0)
            first = True
            while x < 1.3 - 0.05:
                L = min(rnd.uniform(0.5, 0.9), 1.3 - x)
                if first and row % 2:
                    L = 0.25
                first = False
                cx = x + L / 2
                d = math.hypot(cx, z - 1.6)
                push = max(0.0, 0.12 - d * 0.06) + rnd.uniform(0, 0.03)
                rot = (rnd.uniform(-0.04, 0.04), rnd.uniform(-0.04, 0.04), rnd.uniform(-0.05, 0.05)) if d < 1.2 else (0, 0, 0)
                sblock(b, (cx, WT / 2 - push, z + 0.2), (L - 0.04 - (0.03 if d < 1.0 else 0), WT * 0.96, 0.36), rot=rot,
                       seed=rnd.randint(0, 9999), chip=0.03 if d < 1.1 else 0.015)
                x += L
            z += 0.4
            row += 1
        # crack lines radiating from the weak spot (thin dark geometry on the surface)
        for k in range(7):
            a = k / 7 * math.tau + rnd.uniform(-0.2, 0.2)
            pts = [V((0, -0.03, 1.6))]
            for j in range(4):
                a += rnd.uniform(-0.4, 0.4)
                pts.append(pts[-1] + V((math.cos(a) * 0.35, 0, math.sin(a) * 0.35)))
            strip = P.bm_strip(pts, [0.05, 0.04, 0.03, 0.02, 0.01], (0, 0, 1, 1), side=V((0, 0, 1)))
            for v in strip.verts:
                v.co.y = -0.035
            b.add(strip, "M_StoneBlocks", uv="box", smooth=False, tint=(0.08, 0.07, 0.06), ao=False)
        note = ("BOMBABLE cracked wall: the 2.6 x 3.4 m centre is loose blocks + crack lines; swap for "
                "Dng_Wall_Cracked_Open (same pivot) when blown up")
    elif kind == "cracked_open":
        wall_body(b, opening=(2.4, 3.0), seed=seed)
        # ragged edge stones and rubble on the floor
        for k in range(14):
            a = math.pi * k / 13
            c = V((math.cos(a) * 1.35, rnd.uniform(0.05, WT - 0.3), 1.5 + math.sin(a) * 1.6))
            sblock(b, c, (rnd.uniform(0.3, 0.55), rnd.uniform(0.3, 0.5), rnd.uniform(0.25, 0.4)),
                   rot=(rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5)), chip=0.04)
        for k in range(10):
            sblock(b, (rnd.uniform(-1.6, 1.6), rnd.uniform(-1.6, 0.2), 0.15), (rnd.uniform(0.25, 0.6), rnd.uniform(0.25, 0.5), 0.3),
                   rot=(rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3)), chip=0.04)
        note = "blown-open cracked wall: ragged 2.4 x 3.0 m hole + rubble (replace Dng_Wall_Cracked after the bomb)"
    elif kind == "door":
        wall_body(b, opening=(DW, DH), seed=seed)
        # jamb stones + carved lintel with an arch relief
        for sx in (-1, 1):
            z = 0
            k = 0
            while z < DH - 0.05:
                hh = 0.4 if k % 2 == 0 else 0.6
                hh = min(hh, DH - z)
                sblock(b, (sx * (DW / 2 + 0.22), -0.05, z + hh / 2), (0.5 if k % 2 == 0 else 0.4, 0.2, hh - 0.02), chip=0.015)
                z += hh
                k += 1
        sblock(b, (0, -0.07, DH + 0.3), (DW + 1.0, 0.24, 0.6), mat="M_Stone", chip=0.01)
        for k in range(7):
            a = math.pi * (k + 0.5) / 7
            c = V((math.cos(a) * 1.55, -0.1, DH + 0.15 + math.sin(a) * 0.9))
            sblock(b, c, (0.42, 0.22, 0.5), mat="M_Stone", rot=(0, -(a - math.pi / 2), 0), chip=0.01)
        note = f"wall with a {DW} x {DH} m door opening (place Dng_Door_* at the same pivot)"
    elif kind == "low":
        h = 1.2
        slab = C.bm_box((WW, 0.5, h), center=(0, 0.25, h / 2), bevel=0.03)
        C.box_uv(slab, EM.metres("M_StoneBlocks"), (0, 0))
        b.add(slab, "M_StoneBlocks", uv="keep", smooth=40)
        x = -WW / 2
        while x < WW / 2 - 0.05:
            L = min(rnd.uniform(0.8, 1.2), WW / 2 - x)
            sblock(b, (x + L / 2, 0.25, h + 0.12), (L - 0.02, 0.64, 0.24), mat="M_Stone", seed=rnd.randint(0, 999),
                   moss=(0.6, 1.5, int(x * 10), "M_Moss", 0.25))
            x += L
        note = "low parapet wall 4 m x 1.36 m (railing for ledges/balconies), same pivot convention, 0.5 m thick"
    else:
        wall_body(b, seed=seed)
        note = "plain masonry wall 4 x 6 x 0.6 m"
    if kind == "roots":
        um = EM.metres("M_RootBark")
        for k in range(5):
            # roots creep out from under the cornice and run down the face; they stay inside x +-2.0
            # (neighbours along a wall line never overlap) and their tops are flat at <= 6.0
            r0 = rnd.uniform(0.12, 0.26)
            lim = WW / 2 - r0 - 0.12
            x0 = rnd.uniform(-lim + 0.3, lim - 0.3)
            pts = [V((x0, -0.1, WH - r0 * 0.6))]
            for j in range(6):
                p = pts[-1]
                nx = max(-lim, min(lim, p.x + rnd.uniform(-0.6, 0.6)))
                pts.append(V((nx, -0.08 - rnd.uniform(0, 0.12), p.z - rnd.uniform(0.7, 1.2))))
                if pts[-1].z < 0.05:
                    pts[-1].z = 0.05
                    pts[-1].y -= 0.25
                    break
            sp, sr = C.smooth_path(pts, [r0 * (1 - 0.6 * i / len(pts)) for i in range(len(pts))], sub=4)
            b.add(C.bm_tube(sp, sr, segs=9, uv_metres=um, rough=0.12, seed=seed + k, cap_start=True, tip_point=True),
                  "M_RootBark", uv="keep", smooth=True, moss=(0.6, 1.0, k, "M_Moss", 0.3))
        for k in range(3):
            x = rnd.uniform(-1.5, 1.5)
            L = rnd.uniform(1.5, 3.0)
            top = V((x, -0.25, WH - 0.4))
            strip = P.bm_strip([top, top - V((0, 0.05, L / 2)), top - V((0, 0.1, L))], [0.9, 0.8, 0.6], EM.ATLAS2[k % 2],
                               side=V((1, 0, 0)))
            uvl = strip.loops.layers.uv.active
            for f in strip.faces:
                for loop in f.loops:
                    loop[uvl].uv.y = 1 - loop[uvl].uv.y
            b.add(strip, "M_HangingRoots", uv="keep", wind=lambda co, z0=top.z, L=L: (min(1, (z0 - co.z) / L), 0.4, 0.2),
                  normal_fn=lambda co: (0, -1, 0.2), normal_blend=0.6)
        note = "root-covered masonry wall 4 x 6 m (roots on the inner face + hanging root cards)"
    if kind == "vines":
        # climbable vine mat on the inner face (x -1.6..1.6, z 0..5.6) + a root lattice
        mat_ = bmesh.new()
        uvl = mat_.loops.layers.uv.verify()
        nx, nz = 4, 7
        rows = []
        for j in range(nz + 1):
            z = 0.1 + 5.6 * j / nz
            rows.append([mat_.verts.new((-1.6 + 3.2 * i / nx, -0.1 - 0.04 * math.sin(i * 1.7 + j), z)) for i in range(nx + 1)])
        for j in range(nz):
            for i in range(nx):
                f = mat_.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uvl].uv = ((co.x + 1.6) / 1.6, co.z / 1.6)
        b.add(mat_, "M_Vines", uv="keep", wind=lambda co: (0.08, 0.5, 0.15), normal_fn=lambda co: (0, -1, 0), normal_blend=0.8)
        um = EM.metres("M_RootBark")
        for k in range(4):
            x = -1.5 + k
            pts = [V((x + math.sin(j * 0.9 + k) * 0.25, -0.16, 0.0 + j * 0.7)) for j in range(9)]
            b.add(C.bm_tube(pts, [0.09] * 9, segs=6, uv_metres=um, rough=0.15, seed=k), "M_RootBark", uv="keep", smooth=True)
        for j in range(5):
            z = 0.6 + j * 1.1
            pts = [V((-1.7 + 3.4 * i / 6, -0.19, z + math.sin(i + j) * 0.12)) for i in range(7)]
            b.add(C.bm_tube(pts, [0.06] * 7, segs=6, uv_metres=um, rough=0.12, seed=10 + j), "M_RootBark", uv="keep", smooth=True)
        note = "CLIMBABLE root-vine wall: vine mat + root lattice on the inner face, climb area x -1.6..1.6, z 0..5.7"
    ob = b.build(ao_dist=0.6, ao_samples=14, ao_strength=0.8)
    if kind != "low":
        clamp_mesh(ob, WW / 2, WH)
        for v in ob.data.vertices:          # nothing pokes out of the hidden back face either
            v.co.y = min(v.co.y, WT)
        ob.data.update()
    cols = []
    if kind in ("cracked_open", "door"):
        ow = 2.4
        cols.append(C.collider_box(((WW - ow) / 2, WT, WH), (-(WW + ow) / 4, WT / 2, WH / 2), "collider"))
        cols.append(C.collider_box(((WW - ow) / 2, WT, WH), ((WW + ow) / 4, WT / 2, WH / 2), "collider_R"))
        top = DH if kind == "door" else 3.0
        cols.append(C.collider_box((ow, WT, WH - top), (0, WT / 2, (WH + top) / 2), "collider_top"))
    elif kind == "low":
        cols.append(C.collider_box((WW, 0.64, 1.36), (0, 0.25, 0.68)))
    else:
        cols.append(C.collider_box((WW, WT, WH), (0, WT / 2, WH / 2)))
    if kind == "cracked":
        C.socket("socket_bomb", (0, -0.1, 1.6), ob)
    if kind == "vines":
        C.socket("socket_climb_bottom", (0, -0.35, 0.0), ob)
        C.socket("socket_climb_top", (0, 0.3, WH), ob)
    done([ob] + cols, asset_id, note, figure=(1.3, -1.6))


def corner(asset_id, seed=21, kind="outer"):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    s = 1.0
    z = 0
    k = 0
    while z < WH - 0.05:
        hh = 0.4
        rotk = 0 if k % 2 == 0 else math.pi / 2
        sblock(b, (0, 0, z + hh / 2), (s + (0.06 if k % 2 else 0), s - (0.0 if k % 2 else 0.06), hh - 0.015), rot=(0, 0, rotk),
               seed=rnd.randint(0, 9999), chip=0.015)
        z += hh
        k += 1
    sblock(b, (0, 0, 0.3), (s + 0.25, s + 0.25, 0.6), seed=1, moss=(0.6, 1.5, 1, "M_Moss", 0.25))
    sblock(b, (0, 0, WH - 0.2), (s + 0.3, s + 0.3, 0.4), seed=2, mat="M_Stone", top=WH)
    ob = b.build(ao_dist=0.8)
    clamp_mesh(ob, None, WH)
    col = C.collider_box((s + 0.3, s + 0.3, WH), (0, 0, WH / 2))
    done([ob, col], asset_id, "corner pillar 1 x 1 x 6 m: pivot at the grid corner (covers wall-end seams for inner and outer corners)",
         figure=(1.2, -1.2))


def pillar(asset_id, seed=31, h=WH, rooty=False):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    sblock(b, (0, 0, 0.25), (1.5, 1.5, 0.5), seed=1, mat="M_Stone", moss=(0.6, 1.5, 1, "M_Moss", 0.25))
    sblock(b, (0, 0, 0.6), (1.25, 1.25, 0.2), seed=2, mat="M_Stone")
    shaft = C.bm_tube([V((0, 0, 0.7)), V((0, 0, h - 0.7))], [0.48, 0.45], segs=8, uv_metres=2.0, flutes=(8, 0.0), rough=0.02, seed=seed)
    b.add(shaft, "M_Stone", uv="keep", smooth=30)
    # carved bands
    for z in (1.6, h - 1.4):
        ring = C.bm_tube([V((0, 0, z - 0.12)), V((0, 0, z + 0.12))], [0.53, 0.53], segs=8, uv_metres=2.0)
        b.add(ring, "M_Stone", uv="keep", smooth=30)
    sblock(b, (0, 0, h - 0.6), (1.25, 1.25, 0.2), seed=3, mat="M_Stone")
    sblock(b, (0, 0, h - 0.25), (1.5, 1.5, 0.5), seed=4, mat="M_Stone", top=h)
    if rooty:
        um = EM.metres("M_RootBark")
        for k in range(3):
            ph = k / 3 * math.tau
            pts = [V((math.cos(ph + t * 0.4) * 0.6, math.sin(ph + t * 0.4) * 0.6, h - 0.3 - t * 0.58)) for t in range(10)]
            b.add(C.bm_tube(pts, [0.16 - t * 0.012 for t in range(10)], segs=7, uv_metres=um, rough=0.15, seed=k, tip_point=True),
                  "M_RootBark", uv="keep", smooth=True, moss=(0.6, 1.0, k, "M_Moss", 0.3))
    ob = b.build(ao_dist=0.8)
    clamp_mesh(ob, None, h)
    col = C.collider_box((1.0, 1.0, h), (0, 0, h / 2))
    done([ob, col], asset_id, f"free-standing octagonal pillar {h} m" + (" wrapped in roots" if rooty else ""), figure=(1.4, -1.0))


def arch(asset_id="Dng_Arch", seed=41):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    span = 3.0
    spring = 3.4
    for sx in (-1, 1):
        x = sx * (span / 2 + 0.25)
        z = 0
        k = 0
        while z < spring - 0.05:
            hh = 0.4
            sblock(b, (x, 0.3, z + hh / 2), (0.5 if k % 2 == 0 else 0.6, 0.6, hh - 0.015), seed=rnd.randint(0, 9999), chip=0.015)
            z += hh
            k += 1
    r = span / 2 + 0.25
    n = 11
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        c = V((math.cos(am) * r, 0.3, spring + math.sin(am) * r))
        sblock(b, c, (r * (a1 - a0) * 0.97, 0.62, 0.55), mat="M_Stone", rot=(0, -(am - math.pi / 2), 0), seed=rnd.randint(0, 999),
               chip=0.01)
    # spandrel fill up to 6 m with masonry
    outline = [(-WW / 2, spring), (-WW / 2, WH), (WW / 2, WH), (WW / 2, spring)]
    for i in range(0, 17):
        a = math.pi * i / 16
        outline.append((math.cos(a) * (r + 0.27), spring + math.sin(a) * (r + 0.27)))
    bm = bmesh.new()
    va = [bm.verts.new((x, 0.02, z)) for x, z in outline]
    vb = [bm.verts.new((x, 0.58, z)) for x, z in outline]
    nv = len(outline)
    bm.faces.new(va)
    bm.faces.new(list(reversed(vb)))
    for i in range(nv):
        j = (i + 1) % nv
        bm.faces.new((va[i], va[j], vb[j], vb[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
    C.box_uv(bm, 2.0, (0, 0))
    b.add(bm, "M_StoneBlocks", uv="keep", smooth=False)
    for sx in (-1, 1):   # end blocks, recessed 4 cm behind the pier faces (no coplanar fronts)
        sblock(b, (sx * (WW / 2 - 0.12), 0.32, spring / 2), (0.25, 0.56, spring), seed=sx + 50)
    ob = b.build(ao_dist=0.8)
    clamp_mesh(ob, WW / 2, WH)
    cols = [C.collider_box((0.75, 0.6, WH), (-(span / 2 + 0.37), 0.3, WH / 2), "collider"),
            C.collider_box((0.75, 0.6, WH), ((span / 2 + 0.37), 0.3, WH / 2), "collider_R"),
            C.collider_box((span, 0.6, WH - spring - r * 0.7), (0, 0.3, (WH + spring + r * 0.7) / 2), "collider_top")]
    done([ob] + cols, asset_id, f"arch wall piece 4 x 6 x 0.6 m with a {span} m wide round-arched opening (spring {spring} m); "
                                "same pivot as walls (fits the wall grid)", figure=(0.0, -1.6))


# ============================================================================ floors

def floor(asset_id, seed=51, roots=False):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    # 2 x 2 big slabs, slightly uneven, over a base block
    base = C.bm_box((WW, WW, 0.5), center=(0, 0, -0.3))
    C.box_uv(base, 2.0, (0, 0))
    b.add(base, "M_StoneBlocks", uv="keep", smooth=False, tint=(0.6, 0.6, 0.6))
    for i in range(2):
        for j in range(2):
            c = V((-1 + 2 * i, -1 + 2 * j, -0.1 + rnd.uniform(-0.015, 0.0)))
            bm = C.bm_box((1.97, 1.97, 0.2), bevel=0.035, segs=2)
            for v in bm.verts:
                v.co += noise.noise_vector(v.co * 1.5 + V((i, j, seed))) * 0.012
            C.box_uv(bm, 2.0, (0, 0))
            C.transform(bm, loc=c, rot=(rnd.uniform(-0.006, 0.006), rnd.uniform(-0.006, 0.006), 0))
            b.add(bm, "M_StoneFloor", uv="keep", smooth=30, tint=A.jitter_tint(0.06))
    if roots:
        um = EM.metres("M_RootBark")
        for k in range(3):
            a = rnd.uniform(0, math.pi)
            d = V((math.cos(a), math.sin(a), 0))
            off = d.cross(V((0, 0, 1))) * rnd.uniform(-1.2, 1.2)
            pts = [off - d * 2.6 + V((0, 0, -0.2))]
            for j in range(1, 7):
                t = j / 6
                pts.append(off - d * 2.6 + d * 5.2 * t + d.cross(V((0, 0, 1))) * math.sin(t * 3 + k) * 0.35 + V((0, 0, 0.02)))
            pts[-1].z = -0.2
            r0 = rnd.uniform(0.12, 0.22)
            b.add(C.bm_tube(pts, [r0] * len(pts), segs=8, uv_metres=um, rough=0.15, seed=k, flat=0.55, cap_start=False, cap_end=False),
                  "M_RootBark", uv="keep", smooth=True)
        for k in range(4):
            c = V((rnd.uniform(-1.6, 1.6), rnd.uniform(-1.6, 1.6), 0))
            sc = rnd.uniform(0.5, 0.9)
            for jj in range(2):
                ang = rnd.random() * math.pi
                b.add(C.bm_card(c, 0.6 * sc, 0.45 * sc, EM.ATLAS4[0], normal=(math.cos(ang), math.sin(ang), 0), bend=0.05, segs_v=1),
                      "M_GrassCards", uv="keep", wind=C.wind_grass(0.45, rnd.random(), 0.2), normal_fn=lambda co: (0, 0, 1),
                      normal_blend=0.6)
    ob = b.build(ao_dist=0.8, ground=False)
    col = C.collider_box((WW, WW, 0.5), (0, 0, -0.25))
    done([ob, col], asset_id, "floor tile 4 x 4 m, top at z=0, pivot at the tile centre" + (" (roots + tufts)" if roots else ""),
         pitch=40, ground=False)


def ceiling(asset_id="Dng_Ceiling", seed=55, roots=True):
    """Ceiling tile meant to be laid edge to edge over a whole room at 6.0 m. Underside at z=0 (pivot),
    a THIN 0.25 m soffit above it. Everything that crosses the tile edge is periodic over 4 m (the
    stone rib along X at y=0 and the roots), so neighbouring tiles continue each other seamlessly;
    the soffit's block texture is world-aligned (2 m tile -> exactly 2 repeats per 4 m)."""
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    T = 0.25
    slab = C.bm_box((WW, WW, T), center=(0, 0, T / 2))
    C.box_uv(slab, 2.0, (0, 0))
    b.add(slab, "M_StoneBlocks", uv="keep", smooth=False, tint=(0.62, 0.6, 0.58), max_edge=0.7)
    # stone rib along X through the middle: four 1 m voussoir blocks, chamfered, hanging 0.32 m
    for i in range(4):
        x = -WW / 2 + 0.5 + i
        sblock(b, (x, 0, -0.14), (0.985, 0.5, 0.32), mat="M_Stone", chip=0.008, bevel=0.05, seed=seed + i,
               tint=(0.72, 0.7, 0.66))
    if not roots:          # Dng_Ceiling_Plain: just the slab and the rib
        ob = b.build(ao=True, ao_dist=0.5, ao_samples=12, ground=False)
        clamp_mesh(ob, WW / 2 + 0.02, T, WW / 2)
        done([ob], asset_id, "plain ceiling tile 4 x 4 m (same pivot and grid as Dng_Ceiling: underside at z=0, place at the wall top "
                             "6.0 m): thin 0.25 m soffit + the stone rib along X at y=0 hanging 0.32 m, nothing else; mix with "
                             "Dng_Ceiling. No collider", pitch=-25, ground=False)
        return
    # cross ribs (half on each tile edge would double up; instead two thin joists along Y between the rib and the edges)
    for sx in (-1, 1):
        for y0, y1 in ((-WW / 2, -0.25), (0.25, WW / 2)):
            sblock(b, (sx * 1.0, (y0 + y1) / 2, -0.09), (0.28, y1 - y0 - 0.01, 0.2), mat="M_Stone", chip=0.006, bevel=0.035,
                   seed=seed + 20 + int(sx * 3 + y0), tint=(0.66, 0.64, 0.6))
    um = EM.metres("M_RootBark")
    # periodic roots creeping across the soffit (same y/z/radius at x=-2 and x=+2 -> continuous across tiles)
    for k, (y0, amp, r0) in enumerate(((-1.45, 0.22, 0.13), (1.3, 0.3, 0.16), (0.65, 0.18, 0.09))):
        n = 16
        pts = [V((-WW / 2 - 0.02 + (WW + 0.04) * i / n,
                  y0 + amp * math.sin(math.tau * i / n + k),
                  -r0 * 0.55 - 0.04 * (1 - math.cos(math.tau * i / n)) * 0.5)) for i in range(n + 1)]
        b.add(C.bm_tube(pts, [r0] * (n + 1), segs=8, uv_metres=um, rough=0.0, seed=seed + k, cap_start=False, cap_end=False, flat=0.8),
              "M_RootBark", uv="keep", smooth=True)
    # tangles that come down out of the soffit and go back up (self-contained, never cross an edge)
    for k in range(3):
        c = V((rnd.uniform(-1.3, 1.3), rnd.choice([-1, 1]) * rnd.uniform(0.7, 1.5), 0))
        d = V((math.cos(k * 2.1), math.sin(k * 2.1), 0))
        L = rnd.uniform(0.9, 1.4)
        pts = [c - d * L / 2 + V((0, 0, 0.05))] + [c + d * (L * (t / 4 - 0.5)) + V((0, 0, -0.35 * math.sin(math.pi * t / 4))) for t in range(1, 4)] \
            + [c + d * L / 2 + V((0, 0, 0.05))]
        b.add(C.bm_tube(pts, [0.07, 0.09, 0.08, 0.07, 0.06], segs=7, uv_metres=um, rough=0.15, seed=seed + 10 + k, cap_start=False,
                        cap_end=False), "M_RootBark", uv="keep", smooth=True)
    # hanging root curtains (cards) from the roots and the rib
    for k in range(6):
        top = V((rnd.uniform(-1.6, 1.6), rnd.choice([-1.45, 1.3, 0.0]) + rnd.uniform(-0.15, 0.15), -0.12))
        L = rnd.uniform(0.8, 1.9)
        ang = rnd.random() * math.pi
        strip = P.bm_strip([top, top - V((0, 0, L / 2)), top - V((0, 0, L))], [0.75, 0.65, 0.45], EM.ATLAS2[k % 2],
                           side=V((math.cos(ang), math.sin(ang), 0)))
        uvl = strip.loops.layers.uv.active
        for f in strip.faces:
            for loop in f.loops:
                loop[uvl].uv.y = 1 - loop[uvl].uv.y
        b.add(strip, "M_HangingRoots", uv="keep", wind=lambda co, L=L, z0=top.z: (min(1, (z0 - co.z) / L), 0.3, 0.2))
    ob = b.build(ao=True, ao_dist=0.5, ao_samples=12, ground=False)
    clamp_mesh(ob, WW / 2 + 0.02, T, WW / 2)
    done([ob], asset_id, "ceiling tile 4 x 4 m for laying edge to edge over a room: underside at z=0 (pivot) -> place at the wall top "
                         "(6.0 m); thin 0.25 m soffit, a stone rib along X at y=0 and joists along Y hang up to 0.32 m below, periodic "
                         "roots cross the tile edges seamlessly, root curtains hang to ~-2 m. No collider (ceilings are out of reach)",
         pitch=-25, ground=False)


def stairs(asset_id="Dng_Stairs", seed=61):
    A.seed(seed)
    b = C.Builder(asset_id)
    n = 10
    rise = 2.0 / n
    run = 4.0 / n
    for i in range(n):
        y = -2.0 + run * (i + 0.5)
        z = rise * (i + 1)
        sblock(b, (0, y + 0.02, z - 0.11), (WW - 0.1, run + 0.06, 0.22), mat="M_StoneFloor", chip=0.012, bevel=0.03)
    side = bmesh.new()
    for sx in (-1, 1):
        pass
    body = C.bm_hull([(-WW / 2, -2.0, 0), (WW / 2, -2.0, 0), (-WW / 2, 2.0, 0), (WW / 2, 2.0, 0), (-WW / 2, 2.0, 1.85), (WW / 2, 2.0, 1.85),
                      (-WW / 2, -2.0, 0.0), (WW / 2, -2.0, 0.0), (-WW / 2, -1.8, 0.0)])
    C.box_uv(body, 2.0, (0, 0))
    b.add(body, "M_StoneBlocks", uv="keep", smooth=False, tint=(0.8, 0.8, 0.8))
    ob = b.build(ao_dist=0.6)
    ramp = bmesh.new()
    vs = [ramp.verts.new(p) for p in ((-WW / 2, -2.0, 0), (WW / 2, -2.0, 0), (WW / 2, 2.0, 2.0), (-WW / 2, 2.0, 2.0))]
    ramp.faces.new(vs)
    col = C.collider_from_bm(ramp, "collider")
    done([ob, col], asset_id, "stairs 4 m wide, rise 2 m over 4 m along +Y (10 steps); pivot at the bottom centre of the footprint "
                              "(footprint y -2..2); collider = smooth ramp surface", pitch=25, yaw=-40)


def ramp(asset_id="Dng_Ramp", seed=63):
    A.seed(seed)
    b = C.Builder(asset_id)
    body = C.bm_hull([(-WW / 2, -2.0, 0), (WW / 2, -2.0, 0), (-WW / 2, 2.0, 0), (WW / 2, 2.0, 0), (-WW / 2, 2.0, 2.0), (WW / 2, 2.0, 2.0)])
    C.box_uv(body, 2.0, (0, 0))
    b.add(body, "M_StoneFloor", uv="keep", smooth=False)
    for sx in (-1, 1):    # curbs that follow the slope (outer face 1 cm inside the ramp's side -> no z-fight)
        A.plank(b, (sx * (WW / 2 - 0.15), -2.0, 0.0), (sx * (WW / 2 - 0.15), 2.0, 2.0), 0.28, 0.16, "M_StoneBlocks",
                up=(0, -0.447, 0.894), bevel=0.02, warp=0.0)
    ob = b.build(ao_dist=0.6)
    col = C.collider_from_bm(C.bm_hull([(-WW / 2, -2.0, 0), (WW / 2, -2.0, 0), (-WW / 2, 2.0, 0), (WW / 2, 2.0, 0), (-WW / 2, 2.0, 2.0),
                                        (WW / 2, 2.0, 2.0)]), "collider")
    done([ob, col], asset_id, "ramp 4 x 4 m rising 2 m along +Y (same footprint/pivot as stairs)", pitch=25, yaw=-40)


def platform(asset_id="Dng_Platform", h=2.0, seed=65):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    body = C.bm_box((WW, WW, h - 0.25), center=(0, 0, (h - 0.25) / 2))
    C.box_uv(body, 2.0, (0, 0))
    b.add(body, "M_StoneBlocks", uv="keep", smooth=False)
    for i in range(2):
        for j in range(2):
            sblock(b, (-1 + 2 * i, -1 + 2 * j, h - 0.125), (1.98, 1.98, 0.25), mat="M_StoneFloor", chip=0.01, bevel=0.03)
    # edge lip stones on the -Y face
    x = -WW / 2
    while x < WW / 2 - 0.05:
        L = min(rnd.uniform(0.8, 1.3), WW / 2 - x)
        sblock(b, (x + L / 2, -WW / 2 - 0.05, h - 0.3), (L - 0.02, 0.15, 0.3), seed=rnd.randint(0, 999), chip=0.01)
        x += L
    ob = b.build(ao_dist=0.8)
    col = C.collider_box((WW, WW, h), (0, 0, h / 2))
    done([ob, col], asset_id, f"solid platform block 4 x 4 m, top at z={h} (pivot bottom centre); stack or sink into floors",
         figure=(2.6, -2.4))


def ledge(asset_id="Dng_Ledge", seed=67):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    D = 1.4
    slab = C.bm_box((WW, D, 0.4), center=(0, -D / 2, -0.2), bevel=0.04)
    C.box_uv(slab, 2.0, (0, 0))
    b.add(slab, "M_StoneFloor", uv="keep", smooth=40)
    for x in (-1.4, 0.0, 1.4):
        cb = C.bm_hull([(x - 0.25, 0, -0.4), (x + 0.25, 0, -0.4), (x - 0.25, -D * 0.8, -0.4), (x + 0.25, -D * 0.8, -0.4),
                        (x - 0.2, 0, -1.4), (x + 0.2, 0, -1.4)], bevel=0.02)
        C.box_uv(cb, 2.0, (0, 0))
        b.add(cb, "M_Stone", uv="keep", smooth=40)
    ob = b.build(ao_dist=0.6, ground=False)
    col = C.collider_box((WW, D, 0.4), (0, -D / 2, -0.2))
    done([ob, col], asset_id, f"wall ledge 4 m wide x {D} m deep, walkable top at z=0; pivot on the wall's inner face line (y=0) - "
                              "place at the wall pivot plus the desired height; corbels underneath", pitch=20, ground=False)


# ============================================================================ doors & gates

def door_wood(asset_id="Dng_Door_Wood", locked=False, seed=71):
    A.seed(seed)
    b = C.Builder(asset_id)
    n = 9
    for i in range(n):
        x = -DW / 2 + DW * (i + 0.5) / n
        A.plank(b, (x, -0.1, 0.0), (x, -0.1, DH - 0.02), DW / n - 0.008, 0.12, "M_WoodDark", up=(0, -1, 0), warp=0.004)
    for z in (0.5, DH / 2, DH - 0.5):
        A.plank(b, (-DW / 2 + 0.05, -0.19, z), (DW / 2 - 0.05, -0.19, z), 0.18, 0.04, "M_Iron", up=(0, -1, 0), bevel=0.006, warp=0)
        for x in (-1.0, -0.4, 0.2, 0.8):
            b.add(C.bm_sphere(0.03, (x, -0.215, z), subd=2), "M_Iron", smooth=True)
    cols = [C.collider_box((DW, 0.25, DH), (0, -0.1, DH / 2))]
    note = (f"wooden dungeon door {DW} x {DH} m, slides UP into the wall to open (animate +Z by {DH} m); pivot = bottom centre of the "
            "opening on the wall's inner face")
    if locked:
        # chains crossing + padlock child `lock`
        for sgn in (-1, 1):
            a0 = V((sgn * DW / 2 * 0.95, -0.25, DH * 0.85))
            a1 = V((-sgn * DW / 2 * 0.95, -0.25, DH * 0.12))
            t_dir = (a1 - a0).normalized()
            L = (a1 - a0).length
            pitch_ = 0.105                    # link inner length -> consecutive links interlock
            nl = int(L / pitch_)
            n_face = V((0, -1, 0))
            n_side = t_dir.cross(n_face).normalized()
            for i in range(nl + 1):
                t = i / nl
                p = a0.lerp(a1, t) + V((0, -0.05 * math.sin(math.pi * t) - (0.012 if sgn > 0 else 0.0), 0))
                nn = n_face if i % 2 else n_side           # alternate link planes
                ring = [p + t_dir * math.cos(a) * 0.072 + nn * math.sin(a) * 0.038 for a in [k * math.tau / 10 for k in range(11)]]
                b.add(C.bm_tube(ring, [0.011] * 11, segs=5, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
            for end in (a0, a1):            # wall staples the chain hangs from
                b.add(C.bm_box((0.12, 0.05, 0.12), center=end + V((0, 0.07, 0)), bevel=0.01), "M_Iron", smooth=40)
        ob = b.build(ao_dist=0.5)
        lb = C.Builder("lock")
        body = C.bm_box((0.36, 0.14, 0.32), center=(0, -0.42, DH * 0.42), bevel=0.04)
        lb.add(body, "M_Iron", smooth=40)
        shackle = [V((math.cos(a) * 0.12, -0.42, DH * 0.42 + 0.16 + math.sin(a) * 0.14)) for a in [k * math.pi / 10 for k in range(11)]]
        lb.add(C.bm_tube(shackle, [0.025] * 11, segs=6), "M_Iron", uv="box", smooth=True)
        lb.add(C.bm_cyl(0.035, 0.02, segs=8, center=(0, -0.5, DH * 0.42 - 0.05)), "M_Gold", smooth=30)
        child(lb, ob, (0, -0.42, DH * 0.42))
        note = ("LOCKED door: same as Dng_Door_Wood plus crossing chains; child `lock` (padlock, pivot at its centre) - "
                "play the unlock animation on `lock`, hide chains+lock, then slide the door up")
        objs = [ob] + cols
        done(objs, asset_id, note, figure=(1.7, -1.0))
        return
    ob = b.build(ao_dist=0.5)
    done([ob] + cols, asset_id, note, figure=(1.7, -1.0))


def door_bars(asset_id="Dng_Door_Bars", seed=73):
    A.seed(seed)
    b = C.Builder(asset_id)
    for i in range(9):
        x = -DW / 2 + 0.13 + (DW - 0.26) * i / 8
        A.log(b, (x, -0.12, 0.0), (x, -0.12, DH - 0.05), 0.035, "M_Iron", segs=6, rough=0.0)
        tip = C.bm_lathe([(0.05, 0), (0.0, 0.12)], segs=6, uv_metres=0.5)
        C.transform(tip, loc=(x, -0.12, DH - 0.05))
    for z in (0.3, DH / 2, DH - 0.25):
        A.plank(b, (-DW / 2 + 0.05, -0.12, z), (DW / 2 - 0.05, -0.12, z), 0.1, 0.06, "M_Iron", up=(0, -1, 0), bevel=0.01, warp=0)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((DW, 0.2, DH), (0, -0.12, DH / 2))
    done([ob, col], asset_id, f"barred iron gate {DW} x {DH} m (rises into the wall: animate +Z); same pivot as doors", figure=(1.7, -1.0))


def door_boss(asset_id="Dng_Door_Boss", seed=77):
    """Ornate boss door: stone-framed double leaf of dark wood with gold thorn/antler filigree and
    a big ornate lock (child `lock`, glowing gem)."""
    A.seed(seed)
    b = C.Builder(asset_id)
    for i in range(10):
        x = -DW / 2 + DW * (i + 0.5) / 10
        A.plank(b, (x, -0.1, 0.0), (x, -0.1, DH - 0.02), DW / 10 - 0.008, 0.14, "M_WoodDark", up=(0, -1, 0), warp=0.003,
                tint=(0.7, 0.62, 0.6))
    # gold border + vine filigree
    for z in (0.08, DH - 0.08):
        A.plank(b, (-DW / 2, -0.2, z), (DW / 2, -0.2, z), 0.12, 0.04, "M_Gold", up=(0, -1, 0), bevel=0.01, warp=0)
    for x in (-DW / 2 + 0.06, DW / 2 - 0.06, 0.0):
        A.plank(b, (x, -0.2, 0.05), (x, -0.2, DH - 0.05), 0.1 if x else 0.12, 0.04, "M_Gold", up=(0, -1, 0), bevel=0.01, warp=0)
    rnd = random.Random(seed)
    for sx in (-1, 1):
        for k in range(3):
            base = V((sx * 0.6, -0.22, 0.6 + k * 0.95))
            pts = [base + V((sx * 0.4 * math.sin(t * 1.4), 0, t * 0.28 - 0.2)) for t in range(6)]
            b.add(C.bm_tube(pts, [0.025] * 6, segs=5, tip_point=True), "M_Gold", uv="box", smooth=True)
            for t in (1, 3):
                p = pts[t]
                leaf = C.bm_sphere(0.07, p + V((sx * 0.06, 0, 0.03)), (1.4, 0.3, 0.7), subd=2)
                b.add(leaf, "M_Gold", smooth=True)
    # antler crest at the top centre
    top = V((0, -0.24, DH - 0.35))
    for s in (-1, 1):
        pts = [top + V((s * 0.05, 0, 0)), top + V((s * 0.3, 0, 0.12)), top + V((s * 0.5, 0, 0.32)), top + V((s * 0.48, 0, 0.5))]
        b.add(C.bm_tube(pts, [0.04, 0.035, 0.025, 0.008], segs=6, tip_point=True), "M_Gold", uv="box", smooth=True)
    ob = b.build(ao_dist=0.5)
    lb = C.Builder("lock")
    lc = V((0, -0.32, DH * 0.45))
    plate = C.bm_cyl(0.42, 0.08, segs=20)
    C.transform(plate, loc=lc + V((0, -0.04, 0)), rot=(math.pi / 2, 0, 0))
    lb.add(plate, "M_Gold", smooth=30)
    ring = [lc + V((math.cos(a) * 0.46, -0.1, math.sin(a) * 0.46)) for a in [k * math.tau / 24 for k in range(25)]]
    lb.add(C.bm_tube(ring, [0.04] * 25, segs=6, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
    for k in range(8):
        a = k / 8 * math.tau
        p = lc + V((math.cos(a) * 0.46, -0.12, math.sin(a) * 0.46))
        lb.add(C.bm_tube([p, p + V((math.cos(a) * 0.14, -0.02, math.sin(a) * 0.14))], [0.03, 0.005], segs=5, tip_point=True), "M_Iron",
               uv="box", smooth=True)
    gem = C.bm_sphere(0.12, lc + V((0, -0.16, 0.05)), (1, 0.6, 1.2), subd=2)
    lb.add(gem, "M_EyeAmber", smooth=False, ao=False)
    lb.add(C.bm_box((0.06, 0.04, 0.18), center=lc + V((0, -0.16, -0.18))), "M_WoodDark", smooth=False)  # keyhole
    child(lb, ob, lc)
    col = C.collider_box((DW, 0.3, DH), (0, -0.12, DH / 2))
    done([ob, col], asset_id, f"BOSS door {DW} x {DH} m: gold filigree, antler crest; child `lock` (big ornate lock with a glowing amber "
                              "gem, pivot at its centre) - animate/hide on boss-key use, then slide the door up", figure=(1.7, -1.0))


# ============================================================================ puzzle props

def rune_glyphs(b, rnd, center, normal, up, size, mat="M_RuneGlow", count=3):
    n = V(normal).normalized()
    u = V(up).normalized()
    r = u.cross(n).normalized()
    for k in range(count):
        for i in range(rnd.randint(2, 3)):
            x0, y0 = rnd.uniform(-1, 1) * size * 0.4, rnd.uniform(-1, 1) * size
            x1, y1 = rnd.uniform(-1, 1) * size * 0.4, rnd.uniform(-1, 1) * size
            if i == 0:
                x0, y0, x1, y1 = 0, -size, 0, size
            off = (k - (count - 1) / 2) * size * 1.3
            lift = 0.012 + 0.0015 * i          # strokes of one glyph never share a plane
            p0 = V(center) + r * (x0 + off) + u * y0 + n * lift
            p1 = V(center) + r * (x1 + off) + u * y1 + n * lift
            d = p1 - p0
            if d.length < 1e-3:
                continue
            w = d.cross(n).normalized() * size * 0.08
            bm = bmesh.new()
            vs = [bm.verts.new(p0 + w), bm.verts.new(p1 + w), bm.verts.new(p1 - w), bm.verts.new(p0 - w)]
            f = bm.faces.new(vs)
            bm.normal_update()
            if f.normal.dot(n) < 0:
                f.normal_flip()
            b.add(bm, mat, uv="box", smooth=False, ao=False)


def push_block(asset_id="Dng_PushBlock", seed=81):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    s = 2.0
    body = C.bm_box((s, s, s), center=(0, 0, s / 2), bevel=0.08, segs=3)
    for v in body.verts:
        v.co += noise.noise_vector(v.co * 1.5 + V((seed, 0, 0))) * 0.02
    C.box_uv(body, 2.0, (0.2, 0.3))
    b.add(body, "M_Stone", uv="keep", smooth=40, moss=(0.85, 1.0, seed, "M_Moss", 0.25))
    # carved border bands + rune panels on all four sides
    for k in range(4):
        a = k * math.pi / 2
        n = V((math.sin(a), -math.cos(a), 0))
        c = n * (s / 2 + 0.005) + V((0, 0, s / 2))
        rune_glyphs(b, rnd, c, n, (0, 0, 1), 0.22, count=3)
        side = n.cross(V((0, 0, 1)))
        for z in (0.25, s - 0.25):
            A.plank(b, c - side * (s / 2 - 0.12) + V((0, 0, z - s / 2)), c + side * (s / 2 - 0.12) + V((0, 0, z - s / 2)), 0.08, 0.04,
                    "M_StoneWarm", up=n, warp=0, bevel=0.01, tint=(0.9, 0.9, 0.9))
    ob = b.build(ao_dist=0.6)
    col = C.collider_box((s, s, s), (0, 0, s / 2))
    done([ob, col], asset_id, "push block 2 m cube with carved glowing runes (M_RuneGlow) on all sides; pivot bottom centre; "
                              "slides on the 2 m half-grid", figure=(1.8, -1.5))


def floor_switch(asset_id="Dng_FloorSwitch", seed=83):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    ring = C.bm_lathe([(1.0, -0.1), (1.0, 0.04), (0.92, 0.07), (0.72, 0.07), (0.7, 0.0)], segs=8, uv_metres=2.0, close_bottom=False)
    b.add(ring, "M_Stone", uv="keep", smooth=30)
    ob = b.build(ao_dist=0.4, ground=False)
    pb = C.Builder("plate")
    plate = C.bm_cyl(0.68, 0.12, segs=8, center=(0, 0, -0.04), bevel=0.02)
    pb.add(plate, "M_StoneWarm", smooth=30)
    rune_glyphs(pb, rnd, V((0, 0, 0.081)), (0, 0, 1), (0, 1, 0), 0.18, count=1)
    # leaf emblem ring
    pts = [V((math.cos(a) * 0.5, math.sin(a) * 0.5, 0.085)) for a in [k * math.tau / 24 for k in range(25)]]
    pb.add(C.bm_tube(pts, [0.02] * 25, segs=4, cap_start=False, cap_end=False, flat=0.4), "M_RuneGlow", uv="box", smooth=True, ao=False)
    child(pb, ob, (0, 0, 0.08))
    col = C.collider_from_bm(C.bm_cyl(1.0, 0.1, segs=8, center=(0, 0, -0.04)), "collider")
    done([ob, col], asset_id, "floor pressure plate (octagonal, 2 m): child `plate` (pivot at its top centre, z=0.08) moves down 0.07 m "
                              "when pressed; glow ring lights when active", pitch=40, ground=False)


def eye_switch(asset_id="Dng_EyeSwitch", seed=85):
    """Carved stone eye target mounted on a wall (pivot = back centre on the wall face, eye looks -Y).
    Children: `iris` (amber emissive, spin/flash on hit) and `lids` (close when activated)."""
    A.seed(seed)
    b = C.Builder(asset_id)
    zc = 0.0
    frame = C.bm_lathe([(0.75, 0.0), (0.75, 0.12), (0.62, 0.22), (0.5, 0.2)], segs=20, uv_metres=2.0, close_bottom=True, close_top=True)
    C.transform(frame, loc=(0, 0, 0), rot=(math.pi / 2, 0, 0))
    b.add(frame, "M_Stone", smooth=40)
    # almond eye socket ridges
    for sgn in (-1, 1):
        pts = [V((-0.6 + 1.2 * t / 10, -0.24, sgn * 0.32 * math.sin(math.pi * t / 10))) for t in range(11)]
        b.add(C.bm_tube(pts, [0.06] * 11, segs=6), "M_StoneWarm", uv="box", smooth=True)
    # carved rays
    for k in range(10):
        a = k / 10 * math.tau
        p0 = V((math.cos(a) * 0.78, -0.08, math.sin(a) * 0.78))
        p1 = V((math.cos(a) * 1.0, -0.04, math.sin(a) * 1.0))
        A.plank(b, p0, p1, 0.06, 0.06, "M_StoneWarm", up=(0, -1, 0), warp=0, bevel=0.01)
    ob = b.build(ao_dist=0.4, ground=False)
    ib = C.Builder("iris")
    ball = C.bm_sphere(0.28, (0, -0.16, 0), (1, 0.55, 1), subd=3)
    ib.add(ball, "M_Stone", smooth=True, tint=(0.9, 0.88, 0.85))
    iris = C.bm_cyl(0.16, 0.02, segs=16)
    C.transform(iris, loc=(0, -0.31, 0), rot=(math.pi / 2, 0, 0))
    ib.add(iris, "M_EyeAmber", smooth=False, ao=False)
    pupil = C.bm_box((0.05, 0.02, 0.22), center=(0, -0.33, 0))
    ib.add(pupil, "M_Iron", smooth=False, ao=False)
    child(ib, ob, (0, -0.16, 0))
    lb = C.Builder("lids")
    for sgn in (-1, 1):
        lid = C.bm_sphere(0.31, (0, -0.15, 0), (1.02, 0.6, 1.02), subd=3)
        bmesh.ops.bisect_plane(lid, geom=lid.verts[:] + lid.edges[:] + lid.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, sgn),
                               clear_inner=True)
        lb.add(lid, "M_StoneWarm", smooth=True)
    lids = child(lb, ob, (0, -0.15, 0))
    lids.scale = (1, 1, 0.08)   # open: squashed into the socket rims; animate scale Z -> 1 to close
    col = C.collider_from_bm(C.bm_cyl(0.75, 0.35, segs=10, center=(0, 0, 0)), "collider")
    col.data.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    done([ob, col], asset_id, "EYE SWITCH (sling target): mount on a wall at ~3 m, pivot = back centre on the wall surface, looks -Y. "
                              "Children: `iris` (amber glow; hit target) and `lids` (stored at scale Z 0.08 = open; scale Z to 1 to close "
                              "after a hit)", pitch=5, yaw=-20, ground=False, target=(0, 0, 0))


def torch_wall(asset_id="Dng_Torch_Wall", seed=87):
    A.seed(seed)
    b = C.Builder(asset_id)
    plate = C.bm_box((0.22, 0.04, 0.35), center=(0, -0.02, 0.0), bevel=0.01)
    b.add(plate, "M_Iron", smooth=40)
    A.log(b, (0, -0.02, 0.05), (0, -0.32, 0.2), 0.022, "M_Iron", segs=6)
    cup = C.bm_lathe([(0.04, 0), (0.08, 0.1), (0.075, 0.12)], segs=8, uv_metres=0.5, close_top=False)
    C.transform(cup, loc=(0, -0.34, 0.15))
    b.add(cup, "M_Iron", uv="keep", smooth=30)
    A.log(b, (0, -0.34, 0.05), (0, -0.36, 0.55), 0.035, "M_WoodDark", segs=7, r2=0.045)
    wrap = C.bm_tube([V((0, -0.36, 0.45)), V((0, -0.365, 0.6))], [0.055, 0.05], segs=8)
    b.add(wrap, "M_Cloth", uv="box", smooth=True, tint=(0.35, 0.3, 0.25))
    ob = b.build(ao_dist=0.3, ground=False)
    eb = C.Builder("embers")
    eb.add(C.bm_sphere(0.05, (0, -0.365, 0.62), (1, 1, 0.7), subd=2), "M_Flame", smooth=True, ao=False)
    child(eb, ob, (0, -0.365, 0.62), ao=False)
    C.socket("socket_light", (0, -0.37, 0.72), ob)
    done([ob], asset_id, "wall torch: pivot = mounting point on the wall face (looks -Y); mount ~2.2 m up. socket_light = flame origin; "
                         "child `embers` (glowing cap) - hide when unlit (Ember Branch puzzles)", pitch=10, ground=False)


def brazier(asset_id="Dng_Brazier", seed=89):
    A.seed(seed)
    b = C.Builder(asset_id)
    for k in range(3):
        a = k / 3 * math.tau
        p0 = V((math.cos(a) * 0.45, math.sin(a) * 0.45, 0.0))
        p1 = V((math.cos(a) * 0.25, math.sin(a) * 0.25, 0.85))
        A.log(b, p0, p1, 0.035, "M_Iron", segs=6)
        b.add(C.bm_sphere(0.06, p0 + V((0, 0, 0.03)), (1.2, 1.2, 0.6), subd=2), "M_Iron", smooth=True)
    bowl = C.bm_lathe([(0.12, 0.8), (0.35, 0.86), (0.52, 1.0), (0.55, 1.12), (0.5, 1.1), (0.32, 0.95), (0.0, 0.92)], segs=16,
                      uv_metres=1.0, close_bottom=False, close_top=False)
    b.add(bowl, "M_Iron", uv="keep", smooth=40)
    ob = b.build(ao_dist=0.4)
    eb = C.Builder("embers")
    for k in range(9):
        a = k * 2.4
        r = 0.05 + 0.035 * k
        lump = C.bm_rock(1.0, seed=k, scale=(0.1, 0.08, 0.06), subd=2, facets=4)
        inner = 0.92 + 0.03 * r / 0.32 if r < 0.32 else 0.95 + 0.15 * (r - 0.32) / 0.18     # bowl's inner surface
        C.transform(lump, loc=(math.cos(a) * r, math.sin(a) * r, inner - 0.02 + 0.012 * (k % 3)))
        eb.add(lump, "M_Flame", smooth=30, ao=False)
    child(eb, ob, (0, 0, 1.0), ao=False)
    col = C.collider_from_bm(C.bm_cyl(0.55, 1.12, segs=8), "collider")
    C.socket("socket_light", (0, 0, 1.25), ob)
    done([ob, col], asset_id, "standing iron brazier 1.12 m (lightable with the Ember Branch): socket_light above the bowl; child `embers` "
                              "(glowing coals) - hide when unlit", figure=(0.9, -0.7))


def chest(asset_id, big=False, seed=91):
    """Chest with a separate `lid` object whose pivot is the hinge (back top edge, lid rotates
    around X; open = rotate about -100 degrees)."""
    A.seed(seed)
    w, d, h = (1.5, 0.95, 0.75) if big else (0.95, 0.6, 0.5)
    lid_h = 0.3 if big else 0.2
    trim = "M_Gold" if big else "M_Iron"
    wood = "M_WoodRed" if big else "M_Wood"
    b = C.Builder(asset_id)
    # box body of planks
    nb = 5 if big else 4
    for i in range(nb):
        z = h * (i + 0.5) / nb
        for y, up in ((-d / 2, (0, -1, 0)), (d / 2, (0, 1, 0))):
            A.plank(b, (-w / 2 + 0.03, y, z), (w / 2 - 0.03, y, z), h / nb - 0.008, 0.05, wood, up=up)
        for x, up in ((-w / 2, (-1, 0, 0)), (w / 2, (1, 0, 0))):
            A.plank(b, (x, -d / 2 + 0.03, z), (x, d / 2 - 0.03, z), h / nb - 0.008, 0.05, wood, up=up)
    bottom = C.bm_box((w, d, 0.06), center=(0, 0, 0.03))
    b.add(bottom, wood, smooth=False)
    # metal corners and bands
    for x in (-w / 2, w / 2):
        for y in (-d / 2, d / 2):
            b.add(C.bm_box((0.1, 0.1, h + 0.01), center=(x, y, h / 2), bevel=0.012), trim, smooth=40)
    for x in (-w * 0.28, w * 0.28):
        A.plank(b, (x, -d / 2 - 0.03, 0.02), (x, -d / 2 - 0.03, h), 0.08, 0.02, trim, up=(0, -1, 0), warp=0, bevel=0.005)
    # lock plate on the front
    b.add(C.bm_box((0.18 if big else 0.12, 0.03, 0.2 if big else 0.14), center=(0, -d / 2 - 0.035, h - 0.1), bevel=0.01), trim, smooth=40)
    if big:
        for sx in (-1, 1):  # ornate side handles
            ring = [V((sx * (w / 2 + 0.06), math.cos(a) * 0.1, h * 0.6 + math.sin(a) * 0.1)) for a in [k * math.tau / 12 for k in range(13)]]
            b.add(C.bm_tube(ring, [0.015] * 13, segs=5, cap_start=False, cap_end=False), trim, uv="box", smooth=True)
    ob = b.build(ao_dist=0.4)
    # lid: half-barrel
    lb = C.Builder("lid")
    hinge = V((0, d / 2, h))
    segs = 8
    for i in range(segs):
        a0, a1 = math.pi * i / segs, math.pi * (i + 1) / segs
        am = (a0 + a1) / 2
        c = V((0, -math.cos(am) * d / 2 * 0.98, h + math.sin(am) * lid_h))
        up = V((0, -math.cos(am), math.sin(am) * (d / 2) / lid_h)).normalized()
        A.plank(lb, c - V((w / 2 - 0.02, 0, 0)), c + V((w / 2 - 0.02, 0, 0)), math.hypot(d / 2 * (math.cos(a0) - math.cos(a1)),
                                                                                         lid_h * (math.sin(a1) - math.sin(a0))) + 0.01,
                0.05, wood, up=up)
    for x in (-w / 2 + 0.02, w / 2 - 0.02):
        cap = bmesh.new()
        vs = [cap.verts.new((x, -math.cos(math.pi * i / 12) * d / 2, h + math.sin(math.pi * i / 12) * lid_h)) for i in range(13)]
        cap.faces.new(vs)
        cap.normal_update()
        if cap.faces[:][0].normal.x * x < 0:
            cap.faces[:][0].normal_flip()
        lb.add(cap, wood, smooth=False)
    for x in (-w * 0.28, w * 0.28, -w / 2 + 0.03, w / 2 - 0.03):
        pts = [V((x, -math.cos(math.pi * i / 10) * (d / 2 + 0.02), h + math.sin(math.pi * i / 10) * (lid_h + 0.02))) for i in range(11)]
        lb.add(C.bm_tube(pts, [0.03] * 11, segs=4, flat=0.4, cap_start=False, cap_end=False), trim, uv="box", smooth=True)
    hasp = C.bm_box((0.1 if big else 0.07, 0.03, 0.16), center=(0, -d / 2 - 0.04, h + 0.02), bevel=0.01)
    lb.add(hasp, trim, smooth=40)
    if big:
        gem = C.bm_sphere(0.07, (0, -d / 2 - 0.02, h + lid_h * 0.7), (1, 0.6, 1.2), subd=2)
        lb.add(gem, "M_GlimmerRed", smooth=False)
        # antler motif on the lid
        for s in (-1, 1):
            pts = [V((s * 0.05, -d * 0.3, h + lid_h * 0.95)), V((s * 0.22, -d * 0.25, h + lid_h * 1.0)),
                   V((s * 0.36, -d * 0.18, h + lid_h * 1.0))]
            lb.add(C.bm_tube(pts, [0.025, 0.02, 0.008], segs=5, tip_point=True), trim, uv="box", smooth=True)
    child(lb, ob, hinge)
    C.socket("socket_item", (0, 0, h + 0.2), ob)
    col = C.collider_box((w + 0.05, d + 0.05, h + lid_h), (0, 0, (h + lid_h) / 2))
    done([ob, col], asset_id, f"{'BIG ornate' if big else 'small'} treasure chest {w} x {d} x {h + lid_h:.2f} m, front -Y. Child `lid` "
                              f"pivots on the hinge (back top edge, y={d / 2}, z={h}); open = rotate about X by -100 deg. "
                              "socket_item = where the item appears", pitch=20, figure=(1.0, -0.9) if big else None)


def dpot(asset_id, seed, r, h):
    import build_village as BV
    A.seed(seed)
    b = C.Builder(asset_id)
    BV.pot(b, V((0, 0, 0)), r, h, "M_ClayDark")
    for z in (h * 0.3, h * 0.62):
        rr = r * (0.98 if z < h * 0.5 else 0.92) + 0.004
        pts = [V((math.cos(a) * rr, math.sin(a) * rr, z)) for a in [i * math.tau / 24 for i in range(25)]]
        b.add(C.bm_tube(pts, [0.012] * 25, segs=4, cap_start=False, cap_end=False, flat=0.3), "M_Clay", uv="box", smooth=True)
    ob = b.build(ao_dist=0.3)
    col = C.collider_from_bm(C.bm_cyl(r * 0.95, h, segs=10), "collider")
    done([ob, col], asset_id, f"breakable dungeon pot r {r} m, h {h} m (liftable/throwable)", pitch=20)


def bridge_wood(asset_id="Dng_Bridge_Wood", L=4.0, w=2.0):
    A.seed(93)
    b = C.Builder(asset_id)
    for sy in (-1, 1):
        A.beam(b, (-L / 2 - 0.3, sy * (w / 2 - 0.2), -0.18), (L / 2 + 0.3, sy * (w / 2 - 0.2), -0.18), 0.22)
    n = int(L / 0.2)
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        A.plank(b, (x, -w / 2, -0.03), (x, w / 2, -0.03), 0.18, 0.06, "M_Wood", warp=0.006)
    for sy in (-1, 1):
        for x in (-L / 2, 0, L / 2):
            A.log(b, (x, sy * (w / 2 + 0.03), -0.3), (x, sy * (w / 2 + 0.03), 1.05), 0.06, "M_WoodDark", segs=6)
        A.rope(b, (-L / 2, sy * (w / 2 + 0.03), 1.0), (L / 2, sy * (w / 2 + 0.03), 1.0), 0.12, 0.025, 10)
    ob = b.build(ao_dist=0.4, ground=False)
    cols = [C.collider_box((L + 0.6, w, 0.15), (0, 0, -0.075))]
    done([ob] + cols, asset_id, f"wooden plank bridge {L} m (X) x {w} m over a pit; deck top z=0, pivot centre; rope rails",
         pitch=25, ground=False)


def hanging_roots(asset_id, seed, n=6, L=(2.0, 4.0)):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    um = EM.metres("M_RootBark")
    for k in range(n):
        top = V((rnd.uniform(-1.0, 1.0), rnd.uniform(-1.0, 1.0), 0))
        ln = rnd.uniform(*L)
        ang = rnd.random() * math.pi
        strip = P.bm_strip([top, top - V((0, 0, ln / 2)), top - V((0, 0, ln))], [1.0, 0.8, 0.5], EM.ATLAS2[k % 2],
                           side=V((math.cos(ang), math.sin(ang), 0)))
        uvl = strip.loops.layers.uv.active
        for f in strip.faces:
            for loop in f.loops:
                loop[uvl].uv.y = 1 - loop[uvl].uv.y
        b.add(strip, "M_HangingRoots", uv="keep", wind=lambda co, ln=ln: (min(1, -co.z / ln), rnd.random(), 0.2))
    for k in range(3):
        top = V((rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), 0.1))
        ln = rnd.uniform(1.2, 2.6)
        pts = [top + V((math.sin(t) * 0.15, math.cos(t * 1.3) * 0.15, -ln * t / 6)) for t in range(7)]
        b.add(C.bm_tube(pts, [0.09 - t * 0.012 for t in range(7)], segs=6, uv_metres=um, rough=0.15, seed=k, tip_point=True),
              "M_RootBark", uv="keep", smooth=True)
    ob = b.build(ao=False)
    done([ob], asset_id, f"hanging roots cluster: pivot at the top (attach to the ceiling), hangs down to -{L[1]:.0f} m; root cards sway",
         pitch=0, ground=False)


def spike_trap(asset_id="Dng_SpikeTrap"):
    A.seed(95)
    b = C.Builder(asset_id)
    s = 2.0
    plate = C.bm_box((s, s, 0.1), center=(0, 0, -0.05), bevel=0.02)
    b.add(plate, "M_Iron", smooth=40, tint=(0.8, 0.8, 0.8))
    for i in range(5):
        for j in range(5):
            x = -s / 2 + s * (i + 0.5) / 5
            y = -s / 2 + s * (j + 0.5) / 5
            hole = C.bm_cyl(0.07, 0.012, segs=8, center=(x, y, -0.005))
            b.add(hole, "M_StoneBlocks", smooth=False, tint=(0.1, 0.1, 0.1), ao=False)
    ob = b.build(ao=False, ground=False)
    sb = C.Builder("spikes")
    for i in range(5):
        for j in range(5):
            x = -s / 2 + s * (i + 0.5) / 5
            y = -s / 2 + s * (j + 0.5) / 5
            sp = C.bm_lathe([(0.06, -0.72), (0.06, -0.15), (0.0, -0.08)], segs=6, uv_metres=0.5)
            C.transform(sp, loc=(x, y, 0))
            sb.add(sp, "M_Iron", uv="keep", smooth=30)
    sp_ob = child(sb, ob, (0, 0, 0), ao=False)
    col = C.collider_box((s, s, 0.1), (0, 0, -0.05))
    done([ob, col], asset_id, "spike trap 2 x 2 m floor plate (top z=0). Child `spikes` (pivot z=0) is stored RETRACTED (tips at "
                              "z=-0.08, under the plate): animate local +Z 0.68 m to thrust (tips 0.6 m above the floor), back to 0 to retract",
         pitch=30, ground=False)


def root_column(asset_id, seed, h=10.0, r=1.4):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    um = EM.metres("M_RootBark")
    strands = 5
    from mathutils.bvhtree import BVHTree
    surf = bmesh.new()
    for k in range(strands):
        ph = k / strands * math.tau
        pts, rad = [], []
        for t in range(15):
            tt = t / 14
            a = ph + tt * math.tau * 0.55
            flare = 1 + 1.4 * math.exp(-tt * 9) + 1.0 * math.exp(-(1 - tt) * 9)
            rr = r * 0.55 * flare
            pts.append(V((math.cos(a) * rr, math.sin(a) * rr, -0.3 + (h + 0.6) * tt)))
            rad.append(r * 0.48 * (1 + 0.3 * math.sin(tt * 7 + k)))
        tube = C.bm_tube(pts, rad, segs=10, uv_metres=um, rough=0.18, seed=seed + k, cap_start=True, cap_end=True)   # capped: seen from above
        tmp = bpy.data.meshes.new("_t")
        tube.to_mesh(tmp)
        surf.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
        b.add(tube, "M_RootBark", uv="keep", smooth=True, moss=(0.5, 0.6, seed + k, "M_Moss", 0.3))
    core = C.bm_tube([V((0, 0, 0)), V((0, 0, h))], [r * 0.6, r * 0.6], segs=10, uv_metres=um, rough=0.1, seed=seed)
    b.add(core, "M_RootBark", uv="keep", smooth=True, tint=(0.6, 0.6, 0.6))
    # glowing mushroom clusters growing ON the strands (ray-cast onto the surface, stem along the normal)
    tree = BVHTree.FromBMesh(surf)
    surf.free()
    for k in range(5):
        a = rnd.uniform(0, math.tau)
        z = rnd.uniform(0.4, 2.2)
        d = V((math.cos(a), math.sin(a), 0))
        hit = tree.ray_cast(d * r * 4 + V((0, 0, z)), -d, r * 5)
        if hit[0] is None:
            continue
        p0, nrm = hit[0], hit[1].normalized()
        upn = (nrm + V((0, 0, 0.9))).normalized()
        for j in range(rnd.randint(2, 3)):
            off = V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 0.5))) * 0.1
            base = p0 + off - nrm * 0.04
            cr = rnd.uniform(0.1, 0.17)
            stem = C.bm_tube([base, base + upn * cr * 1.3], [cr * 0.3, cr * 0.25], segs=6, cap_start=False)
            b.add(stem, "M_Mushroom", smooth=True)
            cap = C.bm_lathe([(cr * 0.25, 0), (cr, cr * 0.15), (cr * 0.85, cr * 0.5), (0.0, cr * 0.7)], segs=10, uv_metres=0.4)
            q = V((0, 0, 1)).rotation_difference(upn)
            cap.transform(Matrix.Translation(base + upn * cr * 1.2) @ q.to_matrix().to_4x4())
            b.add(cap, "M_MushroomGlow", uv="keep", smooth=True, ao=False)
    ob = b.build(ao_dist=1.5)
    col = C.collider_from_bm(C.bm_cyl(r * 1.1, h, segs=10), "collider")
    done([ob, col], asset_id, f"giant root column {h} m tall, ~{r * 2:.1f} m thick, flared base/top (floor-to-ceiling); pivot at the floor",
         figure=(r * 1.8, -r * 1.6))


def boss_arena(asset_id="Dng_BossArena", R=12.0, H=12.0, seed=99):
    """Gorrath's lair: round chamber ~24 m across. Objects: `Dng_BossArena` (floor), children
    `walls` (ring wall with the -Y entrance) and `ceiling_web` (dome of webs + roots)."""
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    # floor: concentric rings of flagstones + carved central seal
    rings = 5
    for ri in range(rings):
        r0 = R * ri / rings
        r1 = R * (ri + 1) / rings
        n = max(6, int(2 * math.pi * (r0 + r1) / 2 / 2.2))
        for k in range(n):
            a0, a1 = k / n * math.tau, (k + 1) / n * math.tau
            outline = []
            for t in range(5):
                a = a0 + (a1 - a0) * t / 4
                outline.append((math.cos(a) * (r1 - 0.03), math.sin(a) * (r1 - 0.03)))
            for t in range(4, -1, -1):
                a = a0 + (a1 - a0) * t / 4
                outline.append((math.cos(a) * (r0 + 0.03), math.sin(a) * (r0 + 0.03)))
            if ri == 0:
                outline = [(0, 0)] + outline[:5]
            slab = C.bm_extrude(outline, -0.25, -0.01 + rnd.uniform(-0.02, 0.0), bevel=0.0)
            C.box_uv(slab, 2.0, (rnd.random(), rnd.random()))
            b.add(slab, "M_StoneFloor", uv="keep", smooth=30, tint=A.jitter_tint(0.07))
    base = C.bm_cyl(R + 0.5, 0.5, segs=40, center=(0, 0, -0.75))
    b.add(base, "M_StoneBlocks", smooth=False, tint=(0.4, 0.4, 0.4))
    # carved seal: ring of runes around the centre
    for k in range(12):
        a = k / 12 * math.tau
        c = V((math.cos(a) * 2.6, math.sin(a) * 2.6, 0.0))
        rune_glyphs(b, rnd, c, (0, 0, 1), (math.cos(a), math.sin(a), 0), 0.25, mat="M_EyeAmber", count=1)
    # thorny roots across the floor
    um = EM.metres("M_RootBark")
    for k in range(7):
        a = rnd.uniform(0, math.tau)
        if -2.0 < a < -1.1:
            continue
        d = V((math.cos(a), math.sin(a), 0))
        pts = [d * (R + 0.5) + V((0, 0, 0.6))]
        for j in range(1, 6):
            t = j / 5
            pts.append(d * (R - 5.5 * t) + d.cross(V((0, 0, 1))) * math.sin(t * 3 + k) * 0.8 + V((0, 0, 0.05)))
        pts[-1].z = -0.3
        r0 = rnd.uniform(0.3, 0.5)
        b.add(C.bm_tube(pts, [r0 * (1 - 0.6 * j / 6) for j in range(len(pts))], segs=9, uv_metres=um, rough=0.18, seed=k, flat=0.6,
                        cap_start=False, tip_point=True), "M_RootBark", uv="keep", smooth=True)
        for j in range(1, len(pts) - 1):  # thorns (rooted inside the local root radius)
            p = pts[j]
            rj = r0 * (1 - 0.6 * j / 6)
            for s2 in (-1, 1):
                dd = (d.cross(V((0, 0, 1))) * s2 + V((0, 0, 0.8))).normalized()
                b.add(C.bm_tube([p + dd * rj * 0.3, p + dd * (rj + 0.35)], [min(0.07, rj * 0.4), 0.005], segs=5, tip_point=True),
                      "M_RootBark", uv="box", smooth=True)
    floor_ob = b.build(ao_dist=1.5, ground=False)
    # walls ring
    wb = C.Builder("walls")
    nseg = 24
    gap = 0.22   # half-angle of the entrance gap (radians) at -Y
    for k in range(nseg):
        a0, a1 = k / nseg * math.tau, (k + 1) / nseg * math.tau
        am = (a0 + a1) / 2
        ent = abs(((am - (-math.pi / 2)) + math.pi) % math.tau - math.pi) < gap
        outline = []
        for t in range(4):
            a = a0 + (a1 - a0) * t / 3
            outline.append((math.cos(a) * R, math.sin(a) * R))
        for t in range(3, -1, -1):
            a = a0 + (a1 - a0) * t / 3
            outline.append((math.cos(a) * (R + 1.0), math.sin(a) * (R + 1.0)))
        zb = DH + 0.4 if ent else 0.0
        seg = C.bm_extrude(outline, zb, H, bevel=0.0)
        C.box_uv(seg, 2.0, (0, 0))
        wb.add(seg, "M_StoneBlocks", uv="keep", smooth=False)
        # buttress ribs
        if k % 3 == 0:
            c = V((math.cos(a0) * (R - 0.25), math.sin(a0) * (R - 0.25), 0))
            rib = C.bm_box((0.9, 0.7, H), bevel=0.05)
            C.transform(rib, loc=c + V((0, 0, H / 2)), rot=(0, 0, a0 + math.pi / 2))
            C.box_uv(rib, 2.0)
            wb.add(rib, "M_Stone", uv="keep", smooth=35, tint=A.jitter_tint(0.06))
    # entrance frame
    for sx in (-1, 1):
        sblock(wb, (sx * (DW / 2 + 0.3), -R - 0.4, DH / 2), (0.6, 1.4, DH), mat="M_Stone")
    sblock(wb, (0, -R - 0.4, DH + 0.2), (DW + 1.2, 1.4, 0.5), mat="M_Stone")
    # wall roots + hanging roots
    for k in range(10):
        a = rnd.uniform(0, math.tau)
        if -2.0 < a < -1.1:
            continue
        d = V((math.cos(a), math.sin(a), 0))
        pts = [d * (R - 0.15) + V((0, 0, H))]
        for j in range(1, 7):
            pts.append(d * (R - 0.25 - 0.1 * j) + d.cross(V((0, 0, 1))) * math.sin(j + k) * 0.6 + V((0, 0, H - H * j / 6)))
        wb.add(C.bm_tube(pts, [0.3 - 0.03 * j for j in range(len(pts))], segs=8, uv_metres=um, rough=0.15, seed=k + 20, cap_start=False),
               "M_RootBark", uv="keep", smooth=True)
    walls = wb.build(ao_dist=1.5, ground=False)
    walls.parent = floor_ob
    # ceiling: dome of root ribs with web cards between them
    cb = C.Builder("ceiling_web")
    ribs = 10
    for k in range(ribs):
        a = k / ribs * math.tau
        pts = [V((math.cos(a) * R * (1 - t / 8) ** 0.8, math.sin(a) * R * (1 - t / 8) ** 0.8, H + 3.5 * math.sin(math.pi / 2 * t / 8)))
               for t in range(9)]
        cb.add(C.bm_tube(pts, [0.55 - 0.04 * t for t in range(9)], segs=8, uv_metres=um, rough=0.15, seed=k + 40), "M_RootBark",
               uv="keep", smooth=True)
    # web sheets: big triangles spanning neighbouring ribs, sagging
    for k in range(ribs):
        a0, a1 = k / ribs * math.tau, (k + 1) / ribs * math.tau
        web = bmesh.new()
        uvl = web.loops.layers.uv.verify()
        grid = []
        nn = 5
        for i in range(nn + 1):
            row = []
            t = i / nn
            rr = R * (1 - t * 0.98)
            for j in range(nn + 1):
                u = j / nn
                a = a0 + (a1 - a0) * u
                sag = 1.2 * math.sin(math.pi * u) * (1 - t)
                row.append(web.verts.new((math.cos(a) * rr * 0.98, math.sin(a) * rr * 0.98, H + 3.5 * math.sin(math.pi / 2 * t) - sag - 0.3)))
            grid.append(row)
        for i in range(nn):
            for j in range(nn):
                f = web.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
                for loop, (uu, vv) in zip(f.loops, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))):
                    loop[uvl].uv = (uu / nn * 2.0, vv / nn * 2.0)
        cb.add(web, "M_Cobweb", uv="keep", ao=False, smooth=True)
    # a few hanging egg-sacs/web strands under the dome (Gorrath's lair dressing)
    for k in range(6):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(3, 9)
        top = V((math.cos(a) * r, math.sin(a) * r, H + 2.5))
        ln = rnd.uniform(2.0, 4.0)
        cb.add(C.bm_tube([top, top - V((0, 0, ln))], [0.02, 0.02], segs=4), "M_Cloth", uv="box", smooth=True, tint=(0.9, 0.9, 0.85), ao=False)
        sac = C.bm_sphere(0.35, top - V((0, 0, ln + 0.3)), (1, 1, 1.4), subd=3)
        C.noise_displace(sac, 0.05, 4, k)
        cb.add(sac, "M_Cloth", smooth=True, tint=(0.85, 0.85, 0.78), ao=False)
    ceil = cb.build(ao=False)
    ceil.parent = floor_ob
    C.socket("socket_boss_ceiling", (0, 0, H + 3.2), floor_ob)
    C.socket("socket_boss_floor", (0, 0, 0), floor_ob)
    C.socket("socket_entrance", (0, -R + 0.5, 0), floor_ob)
    cols = [C.collider_from_bm(C.bm_cyl(R + 0.2, 0.3, segs=24, center=(0, 0, -0.3)), "collider")]
    for k in range(nseg):
        am = (k + 0.5) / nseg * math.tau
        if abs(((am - (-math.pi / 2)) + math.pi) % math.tau - math.pi) < gap:
            continue
        cols.append(C.collider_box((2 * math.pi * R / nseg + 0.3, 1.0, H), (math.cos(am) * (R + 0.5), math.sin(am) * (R + 0.5), H / 2),
                                   f"collider_wall_{k}", rot=(0, 0, am + math.pi / 2)))
    done([floor_ob] + cols, asset_id,
         f"BOSS ARENA (Gorrath's lair): round chamber {2 * R:.0f} m across, walls {H:.0f} m, webbed dome to ~{H + 3.5:.1f} m. Objects: "
         "Dng_BossArena (floor with amber rune seal + thorny roots), children `walls` (ring with the -Y entrance, 2.4 x 3.2 m at y=-12) "
         "and `ceiling_web` (root ribs + M_Cobweb sheets, hide for top-down cameras). Sockets: socket_boss_ceiling (Gorrath's "
         "ceiling perch), socket_boss_floor (drop point), socket_entrance.", pitch=35, yaw=-20, ground=False, fov=50)


ASSETS = {
    "Dng_Floor_Stone": lambda: floor("Dng_Floor_Stone", 51),
    "Dng_Floor_Roots": lambda: floor("Dng_Floor_Roots", 52, roots=True),
    "Dng_Ceiling": lambda: ceiling(),
    "Dng_Ceiling_Plain": lambda: ceiling("Dng_Ceiling_Plain", 56, roots=False),
    "Dng_Wall_Plain": lambda: wall("Dng_Wall_Plain", "plain", 1),
    "Dng_Wall_Plain_B": lambda: wall("Dng_Wall_Plain_B", "plain", 2),
    "Dng_Wall_Roots": lambda: wall("Dng_Wall_Roots", "roots", 3),
    "Dng_Wall_Cracked": lambda: wall("Dng_Wall_Cracked", "cracked", 4),
    "Dng_Wall_Cracked_Open": lambda: wall("Dng_Wall_Cracked_Open", "cracked_open", 5),
    "Dng_Wall_Door": lambda: wall("Dng_Wall_Door", "door", 6),
    "Dng_Wall_Low": lambda: wall("Dng_Wall_Low", "low", 7),
    "Dng_Wall_Vines": lambda: wall("Dng_Wall_Vines", "vines", 8),
    "Dng_Corner_Pillar": lambda: corner("Dng_Corner_Pillar"),
    "Dng_Pillar": lambda: pillar("Dng_Pillar", 31),
    "Dng_Pillar_Roots": lambda: pillar("Dng_Pillar_Roots", 32, rooty=True),
    "Dng_Arch": lambda: arch(),
    "Dng_Stairs": lambda: stairs(),
    "Dng_Ramp": lambda: ramp(),
    "Dng_Platform_2m": lambda: platform("Dng_Platform_2m", 2.0),
    "Dng_Platform_4m": lambda: platform("Dng_Platform_4m", 4.0, 66),
    "Dng_Ledge": lambda: ledge(),
    "Dng_Door_Wood": lambda: door_wood(),
    "Dng_Door_Locked": lambda: door_wood("Dng_Door_Locked", locked=True, seed=72),
    "Dng_Door_Bars": lambda: door_bars(),
    "Dng_Door_Boss": lambda: door_boss(),
    "Dng_PushBlock": lambda: push_block(),
    "Dng_FloorSwitch": lambda: floor_switch(),
    "Dng_EyeSwitch": lambda: eye_switch(),
    "Dng_Torch_Wall": lambda: torch_wall(),
    "Dng_Brazier": lambda: brazier(),
    "Dng_Chest_Small": lambda: chest("Dng_Chest_Small", False, 91),
    "Dng_Chest_Big": lambda: chest("Dng_Chest_Big", True, 92),
    "Dng_Pot_A": lambda: dpot("Dng_Pot_A", 101, 0.22, 0.48),
    "Dng_Pot_B": lambda: dpot("Dng_Pot_B", 102, 0.28, 0.4),
    "Dng_Bridge_Wood": lambda: bridge_wood(),
    "Dng_HangingRoots_A": lambda: hanging_roots("Dng_HangingRoots_A", 111),
    "Dng_HangingRoots_B": lambda: hanging_roots("Dng_HangingRoots_B", 112, 9, (1.5, 3.0)),
    "Dng_SpikeTrap": lambda: spike_trap(),
    "Dng_RootColumn_A": lambda: root_column("Dng_RootColumn_A", 121, 10.0, 1.4),
    "Dng_RootColumn_B": lambda: root_column("Dng_RootColumn_B", 122, 6.0, 1.0),
    "Dng_BossArena": lambda: boss_arena(),
}


def main():
    import build_dungeon_dressing as DD  # noqa: E402   (rubble, cobweb, moss cards, plaque, chain, banner, puddle)
    ALL = dict(ASSETS)
    ALL.update(DD.ASSETS)
    want = C.args() or list(ALL)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ALL[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=6, cell=300)


if __name__ == "__main__":
    main()
