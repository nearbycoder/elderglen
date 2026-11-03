"""Rootdeep Hollow dressing (imported by build_dungeon.py, which runs these too) -> Environment/Dungeon/

Rubble piles, a corner cobweb, moss cards, the carved Warden plaque, a hanging chain, a torn banner
and a floor puddle. Pivots: rubble / puddle / moss at the base centre (lay on a floor), cobweb on the
inner corner line at mounting height, plaque on its back face (mount flush on a wall face), chain and
banner at their top (hang from the ceiling / a bracket).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import noise  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
from build_dungeon import CAT, damp_tint, sblock  # noqa: E402

V = C.V


def done(objs, asset_id, notes, pitch=14, yaw=-30, figure=None, **kw):
    C.finish_asset(objs, CAT, asset_id, notes=notes, render_kw=dict(pitch=pitch, yaw=yaw, **kw), figure=figure)


def quad(b, mat, verts, uvs, **kw):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    vs = [bm.verts.new(V(p)) for p in verts]
    f = bm.faces.new(vs)
    for loop, uv in zip(f.loops, uvs):
        loop[uvl].uv = uv
    bm.normal_update()
    b.add(bm, mat, uv="keep", smooth=True, ao=False, **kw)


# ----------------------------------------------------------------------------- rubble

def rubble(asset_id, seed, size=2.0):
    """Heap of broken masonry: a low mound of dust and grit almost buried under chipped blocks of
    every size (big ones at the bottom, small chunks on top and spilling round the foot), a couple
    of carved cornice fragments; damp-tinted like the walls, a little moss in the hollows."""
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    R = size / 2
    hm = R * 0.3
    mound = C.bm_rock(1.0, seed=seed, scale=(R * 0.78, R * 0.68, hm), subd=3, facets=5, facet_depth=0.08, roughness=0.14, sink=0.1)
    b.add(mound, "M_StoneFloor", smooth=40, tint=(0.5, 0.47, 0.43), moss=(0.86, 2.0, seed, "M_Moss", 0.25))

    def zc(x, y):
        return hm * 1.6 * math.sqrt(max(0.0, 1 - (x / (R * 0.78)) ** 2 - (y / (R * 0.68)) ** 2))

    n = int(32 * size)
    for i in range(n):
        f = i / n                                          # 0 = big blocks low down .. 1 = small chunks on top
        a = rnd.uniform(0, math.tau)
        d = rnd.uniform(0, R * 0.95) * (1 - 0.35 * f) if f < 0.85 else rnd.uniform(R * 0.8, R * 1.2)   # the last ones spill round the foot
        c = V((math.cos(a) * d, math.sin(a) * d, 0))
        sx = rnd.uniform(0.28, 0.6) * (1 - 0.55 * f)
        sy = rnd.uniform(0.22, 0.45) * (1 - 0.5 * f)
        sz = rnd.uniform(0.16, 0.3) * (1 - 0.45 * f)
        z = zc(c.x, c.y) * (0.85 if f < 0.85 else 0.0) + sz * 0.28
        sblock(b, (c.x, c.y, z), (sx, sy, sz), rot=(rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), rnd.uniform(0, math.tau)),
               chip=0.03, seed=rnd.randint(0, 9999), moss=(0.72, 1.2, i, "M_Moss", 0.25) if rnd.random() < 0.3 else None, tint=damp_tint)
    for i in range(2):      # chunks of carved cornice among the rubble
        a = rnd.uniform(0, math.tau)
        c = V((math.cos(a) * R * 0.45, math.sin(a) * R * 0.45, 0))
        sblock(b, (c.x, c.y, zc(c.x, c.y) + 0.12), (0.7, 0.3, 0.3), mat="M_Stone", rot=(rnd.uniform(-0.6, 0.6), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 6)),
               chip=0.01, bevel=0.05, seed=rnd.randint(0, 999), tint=(0.72, 0.7, 0.66))
    for i in range(int(10 * size)):      # grit
        a = rnd.uniform(0, math.tau)
        d = rnd.uniform(R * 0.5, R * 1.25)
        st = C.bm_rock(1.0, seed=seed + 100 + i, scale=(0.08, 0.06, 0.045), subd=1, facets=4)
        C.transform(st, loc=(math.cos(a) * d, math.sin(a) * d, 0), rot=(0, 0, a))
        b.add(st, "M_StoneBlocks", smooth=False, tint=(0.5, 0.48, 0.45))
    ob = b.build(ao_dist=0.6)
    col = C.collider_hull([ob], shrink=0.05)
    done([ob, col], asset_id, f"pile of broken masonry ~{size:.1f} m across, ~{hm * 1.6 + 0.3:.1f} m tall (dust mound buried under chipped "
                              "blocks and chunks, two carved cornice fragments, grit); collider = convex hull (walkable mound)",
         figure=(R + 0.6, -R - 0.3))


# ----------------------------------------------------------------------------- cobweb corner

def cobweb_corner(asset_id="Dng_Cobweb_Corner", seed=311):
    """Pivot = the corner line at mounting height (~2 m up). Wall faces: the plane y=0 (face looking -Y)
    and the plane x=0 (face looking -X); the room is the -X/-Y quadrant."""
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    m = "M_Cobweb"
    # top sheet across the corner (the web's centre at the corner)
    quad(b, m, [(-0.02, -0.02, 0.42), (-1.05, -0.02, 0.28), (-0.62, -0.62, 0.12), (-0.02, -1.05, 0.28)],
         [(0.5, 0.5), (0.0, 0.5), (0.0, 0.0), (0.5, 0.0)])
    # diagonal vertical sheet between the walls
    quad(b, m, [(-0.9, -0.02, 0.05), (-0.02, -0.9, 0.05), (-0.02, -0.55, -0.6), (-0.55, -0.02, -0.6)],
         [(0, 1), (1, 1), (1, 0), (0, 0)])
    # small webs flat on each wall
    quad(b, m, [(-1.3, -0.015, -0.35), (-0.45, -0.015, -0.35), (-0.45, -0.015, 0.3), (-1.3, -0.015, 0.3)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    quad(b, m, [(-0.015, -0.4, -0.5), (-0.015, -1.25, -0.5), (-0.015, -1.25, 0.15), (-0.015, -0.4, 0.15)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    # strands from the corner
    for k in range(6):
        a = rnd.uniform(0.1, math.pi / 2 - 0.1)
        L = rnd.uniform(0.8, 1.5)
        end = V((-math.cos(a) * L, -math.sin(a) * L, rnd.uniform(-0.7, 0.5)))
        top = V((-0.01, -0.01, rnd.uniform(0.3, 0.55)))
        side = (end - top).normalized().cross(V((0, 0, 1))).normalized() * 0.012
        quad(b, m, [top - side, top + side, end + side, end - side], [(0.49, 0.5), (0.51, 0.5), (0.51, 1.0), (0.49, 1.0)])
    ob = b.build(ao=False)
    done([ob], asset_id, "cobweb for a 90 deg inner corner: pivot on the corner line at mounting height (~2 m); wall faces = the planes "
                         "y=0 (looking -Y) and x=0 (looking -X), the room is the -X/-Y quadrant; sheets reach 1.3 m along each wall, "
                         "0.42 m up and 0.6 m down; no collider", pitch=12, yaw=-50, ground=False)


# ----------------------------------------------------------------------------- moss cards

def moss_patch(asset_id, cells, sizes, seed):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    z = 0.006
    for i, (cell, s) in enumerate(zip(cells, sizes)):
        if i == 0:
            ox, oy, rot = 0.0, 0.0, 0.0
        else:
            a = rnd.uniform(0, math.tau)
            ox, oy, rot = math.cos(a) * (sizes[0] * 0.5 + s * 0.2), math.sin(a) * (sizes[0] * 0.5 + s * 0.2), rnd.uniform(0, math.tau)
        u0, v0, u1, v1 = EM.ATLAS4[cell]
        pts = []
        for (px, py) in ((-s / 2, -s / 2), (s / 2, -s / 2), (s / 2, s / 2), (-s / 2, s / 2)):
            pts.append((ox + px * math.cos(rot) - py * math.sin(rot), oy + px * math.sin(rot) + py * math.cos(rot), z + 0.002 * i))
        quad(b, "M_MossPatch", pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], tint=(1, 1, 1))
    ob = b.build(ao=False)
    done([ob], asset_id, f"flat moss card(s) {sizes[0]:.1f} m (+ a {sizes[1]:.1f} m satellite), MossPatch atlas cells {cells}, raised 6 mm "
                         "above z=0 (lay on a floor; rotate 90 deg about X for a wall); no collider", pitch=60, yaw=-20)


# ----------------------------------------------------------------------------- carved plaque

def relief_stag(asset_id="Dng_Relief_Stag", seed=321):
    """2 x 2.4 m wall plaque of the Antlered Warden: pivot on the BACK face (y=0), 0.15 m deep, the carved
    face looks -Y. Mount flush on a Dng_Wall_Plain inner face (the wall pivot + (0, 0, z))."""
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    W, H, D = 2.0, 2.4, 0.15
    mat = "M_Stone"
    um = EM.metres(mat)
    yf = -0.09                               # the recessed field's plane
    slab = C.bm_box((W, -yf, H), center=(0, yf / 2, H / 2))
    C.box_uv(slab, um, (0.0, 0.0))
    b.add(slab, mat, uv="keep", smooth=False, tint=lambda co: tuple(c * 0.82 for c in damp_tint(co)), max_edge=0.6)
    fw = 0.14
    for (cx, cz, sx, sz) in ((0, fw / 2, W, fw), (0, H - fw / 2, W, fw), (-W / 2 + fw / 2, H / 2, fw, H - 2 * fw), (W / 2 - fw / 2, H / 2, fw, H - 2 * fw)):
        sblock(b, (cx, yf - (D + yf) / 2, cz), (sx, D + yf, sz), mat="M_StoneWarm", chip=0.004, bevel=0.03, seed=rnd.randint(0, 999),
               tint=(0.9, 0.88, 0.84))
    # the stag: tapered neck, head with cheeks, a long muzzle angled down and forward, brow, ears, eyes
    def blob(center, scale, tint=None, subd=3, rot=None):
        bm = C.bm_sphere(1.0, (0, 0, 0), scale, subd=subd)
        C.transform(bm, loc=center, rot=rot or (0, 0, 0))
        b.add(bm, mat, smooth=True, tint=tint or A.jitter_tint(0.03))
    neck = C.bm_lathe([(0.34, 0.42), (0.3, 0.7), (0.24, 1.0), (0.2, 1.25), (0.17, 1.4)], segs=16, uv_metres=um, close_bottom=True, close_top=True)
    for v in neck.verts:
        v.co.y = v.co.y * 0.2 + yf          # stays in front of the back face (y <= -0.02): nothing pokes into the wall
    b.add(neck, mat, uv="keep", smooth=True, tint=A.jitter_tint(0.03))
    blob((0, yf + 0.012, 1.5), (0.2, 0.085, 0.23))                                   # skull
    blob((0, yf + 0.03, 1.27), (0.105, 0.075, 0.2), rot=(0.25, 0, 0))               # muzzle, tilted forward
    blob((0, yf - 0.035, 1.1), (0.055, 0.045, 0.04), (0.5, 0.48, 0.46), 2)           # nose
    blob((0, yf + 0.0, 1.66), (0.15, 0.065, 0.08))                                    # brow
    for s in (-1, 1):
        blob((s * 0.15, yf + 0.02, 1.42), (0.08, 0.06, 0.09))                         # cheek
        blob((s * 0.1, yf - 0.005, 1.6), (0.07, 0.04, 0.035))                         # brow ridge
        blob((s * 0.25, yf + 0.01, 1.64), (0.075, 0.045, 0.17), rot=(0, -s * 0.6, 0))  # ear, swept out
        blob((s * 0.09, yf + 0.05, 1.555), (0.042, 0.035, 0.034), (0.28, 0.26, 0.25), 2)   # eye
        rim = [V((s * 0.09 + math.cos(a) * 0.058, yf + 0.04, 1.555 + math.sin(a) * 0.05)) for a in [k * math.tau / 12 for k in range(13)]]
        b.add(C.bm_tube(rim, [0.011] * 13, segs=5, cap_start=False, cap_end=False), mat, uv="box", smooth=True)
        # antler: beam curling out and up, three tines
        pts = [V((s * 0.12, yf + 0.015, 1.7)), V((s * 0.32, yf + 0.012, 1.8)), V((s * 0.52, yf + 0.012, 1.95)), V((s * 0.62, yf + 0.012, 2.1)),
               V((s * 0.54, yf + 0.012, 2.22))]
        rad = [0.05, 0.045, 0.038, 0.028, 0.012]
        sp, sr = C.smooth_path(pts, rad, sub=3)
        b.add(C.bm_tube(sp, sr, segs=7, cap_start=True, uv_metres=um, tip_point=True), mat, uv="keep", smooth=True)
        for i, (dx, dz, L) in ((1, (-0.3, 1.0, 0.22)), (2, (0.9, 0.5, 0.2)), (3, (-0.5, 0.9, 0.18)), (2, (-0.6, 0.8, 0.16))):
            p = pts[i]
            d = V((s * dx, 0, dz)).normalized()
            b.add(C.bm_tube([p, p + d * L], [sr[i * 3] * 0.8, 0.01], segs=6, cap_start=False, uv_metres=um, tip_point=True), mat, uv="keep",
                  smooth=True)
    A.emblem_relief(b, (0, yf, 0.36), (0, -1, 0), (0, 0, 1), size=0.26, mat=mat, depth=0.03, antlers=False)
    # chiselled dots along the frame's inner edge
    for k in range(14):
        for s in (-1, 1):
            z = fw + 0.1 + (H - 2 * fw - 0.2) * k / 13
            blob((s * (W / 2 - fw - 0.05), yf, z), (0.02, 0.02, 0.02), (0.6, 0.58, 0.56), 1)
    ob = b.build(ao_dist=0.5, ao_samples=16, ground=False)
    col = C.collider_box((W, D, H), (0, -D / 2, H / 2))
    done([ob, col], asset_id, f"carved wall plaque {W} x {H} m, {D} m deep: the Antlered Warden's head in relief (antlers, eyes with rims) "
                              "over the leaf emblem, bevelled frame; pivot = bottom centre of the BACK face (y=0), carved face looks -Y; "
                              "mount flush on a Dng_Wall_Plain inner face", pitch=4, yaw=-20, ground=False, figure=(1.6, -0.9))


# ----------------------------------------------------------------------------- chain, banner, puddle

def chain_hanging(asset_id="Dng_Chain_Hanging", L=2.5):
    b = C.Builder(asset_id)
    b.add(C.bm_cyl(0.1, 0.025, segs=10, center=(0, 0, -0.025)), "M_Iron", smooth=30)
    for k in range(4):
        a = k / 4 * math.tau + math.pi / 4
        b.add(C.bm_sphere(0.012, (math.cos(a) * 0.07, math.sin(a) * 0.07, -0.027), subd=1), "M_Iron", smooth=True)
    ring = [V((math.cos(a) * 0.06, 0, -0.085 + math.sin(a) * 0.06)) for a in [i * math.tau / 12 for i in range(13)]]
    b.add(C.bm_tube(ring, [0.012] * 12 + [0.012], segs=5, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
    pitch_ = 0.105
    z = -0.19
    i = 0
    while z > -(L - 0.3):
        nn = V((0, 1, 0)) if i % 2 else V((1, 0, 0))
        p = V((0, 0, z))
        lk = [p + V((0, 0, math.cos(a) * 0.07)) + nn * math.sin(a) * 0.038 for a in [k * math.tau / 10 for k in range(11)]]
        b.add(C.bm_tube(lk, [0.011] * 11, segs=5, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
        z -= pitch_
        i += 1
    # hook: a J of tube hanging from the last link
    zt = z + pitch_ - 0.06
    hook = [V((0, 0, zt)), V((0, 0, zt - 0.12)), V((0.03, 0, zt - 0.2)), V((0.09, 0, zt - 0.22)), V((0.14, 0, zt - 0.16)), V((0.15, 0, zt - 0.08))]
    sp, sr = C.smooth_path(hook, [0.018, 0.02, 0.02, 0.019, 0.016, 0.01], sub=3)
    b.add(C.bm_tube(sp, sr, segs=7, cap_start=True, tip_point=True), "M_Iron", uv="box", smooth=True)
    ob = b.build(ao=False)
    done([ob], asset_id, f"iron chain {L} m: ceiling plate + ring at the top (pivot, z=0), interlocking links, a hook at the bottom "
                         f"(tip at z~{zt - 0.22:.2f}); no collider", pitch=4, ground=False)


def banner_torn(asset_id="Dng_Banner_Torn", seed=341):
    A.seed(seed)
    b = C.Builder(asset_id)
    Wb, Hb = 0.8, 3.0
    A.log(b, (-0.5, 0, -0.03), (0.5, 0, -0.03), 0.02, "M_Iron", segs=6)
    for x in (-0.5, 0.5):
        b.add(C.bm_sphere(0.035, (x, 0, -0.03), subd=2), "M_Iron", smooth=True)
    for x in (-0.3, 0.3):       # hanging rings
        ring = [V((x, math.cos(a) * 0.03, 0.0 + math.sin(a) * 0.03)) for a in [i * math.tau / 10 for i in range(11)]]
        b.add(C.bm_tube(ring, [0.006] * 11, segs=4, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    nx, nz = 8, 30
    rows = []
    for j in range(nz + 1):
        t = j / nz
        z = -0.05 - Hb * t
        row = []
        for i in range(nx + 1):
            u = i / nx
            x = -Wb / 2 + Wb * u
            y = 0.03 + math.sin(u * math.pi * 2 + t * 3) * 0.02 * t + math.sin(t * 5) * 0.03 * t
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((rows[j][i], rows[j + 1][i], rows[j + 1][i + 1], rows[j][i + 1]))
            for loop, (uu, tt) in zip(f.loops, ((i / nx, j / nz), (i / nx, (j + 1) / nz), ((i + 1) / nx, (j + 1) / nz), ((i + 1) / nx, j / nz))):
                loop[uvl].uv = (uu, 1 - tt)
    bm.normal_update()
    b.add(bm, "M_BannerTorn", uv="keep", smooth=True, wind=lambda co: (min(1.0, -co.z / Hb) ** 1.3 * 0.7, 0.4, 0.35))
    ob = b.build(ao=False)
    done([ob], asset_id, f"torn cloth banner {Wb} x {Hb} m (M_BannerTorn: leaf emblem, ragged hem) on an iron rod; pivot at the top "
                         "centre (rod at z=-0.03, hanging rings at z=0), cloth faces -Y and is double-sided; wind in vertex colour "
                         "(0 at the rod, 0.7 at the hem); no collider", pitch=2, ground=False)


def puddle(asset_id="Dng_Puddle_A", seed=351, R=1.0):
    b = C.Builder(asset_id)
    bm = bmesh.new()
    z = 0.005
    centre = bm.verts.new((0, 0, z))
    segs = 28
    ring = []
    for k in range(segs):
        a = k / segs * math.tau
        r = R * (0.78 + 0.22 * noise.noise(V((math.cos(a) * 1.8, math.sin(a) * 1.8, seed))))
        ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
    mid = [bm.verts.new((v.co.x * 0.55, v.co.y * 0.55, z)) for v in ring]
    for k in range(segs):
        k2 = (k + 1) % segs
        bm.faces.new((centre, mid[k], mid[k2]))
        bm.faces.new((mid[k], ring[k], ring[k2], mid[k2]))
    bm.normal_update()
    b.add(bm, "M_Puddle", smooth=True, ao=False, tint=lambda co: (0.5 + 0.5 * math.hypot(co.x, co.y) / R,) * 3)
    ob = b.build(ao=False)
    done([ob], asset_id, f"flat dark reflective puddle ~{2 * R:.0f} m across (M_Puddle, smoothness 0.96), 5 mm above the floor, lighter towards "
                         "the rim; no collider", pitch=50, yaw=-20)


ASSETS = {
    "Dng_Rubble_A": lambda: rubble("Dng_Rubble_A", 301, 1.5),
    "Dng_Rubble_B": lambda: rubble("Dng_Rubble_B", 302, 2.5),
    "Dng_Cobweb_Corner": lambda: cobweb_corner(),
    "Dng_Moss_Patch_A": lambda: moss_patch("Dng_Moss_Patch_A", (0, 2), (1.5, 0.7), 331),
    "Dng_Moss_Patch_B": lambda: moss_patch("Dng_Moss_Patch_B", (1, 3), (1.4, 0.6), 332),
    "Dng_Relief_Stag": lambda: relief_stag(),
    "Dng_Chain_Hanging": lambda: chain_hanging(),
    "Dng_Banner_Torn": lambda: banner_torn(),
    "Dng_Puddle_A": lambda: puddle(),
}
