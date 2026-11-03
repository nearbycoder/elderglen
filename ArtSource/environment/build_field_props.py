"""Greenreach field dressing (imported by build_field.py, which runs these too) -> Environment/Field/

Split-rail fences, a wayside shrine, a dead tree, a wrecked cart, a haycock, a mossy boulder, a cairn
and the grove's stone lantern. Fronts face -Y, pivots at the ground centre.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import Matrix, noise  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402
from build_field import block  # noqa: E402

V = C.V
CAT = "Field"


def done(objs, asset_id, notes, pitch=14, yaw=-32, figure=None, **kw):
    C.finish_asset(objs, CAT, asset_id, notes=notes, render_kw=dict(pitch=pitch, yaw=yaw, **kw), figure=figure)


def grass_tufts(b, rnd, spots, size=0.55):
    for (x, y) in spots:
        cell = rnd.randrange(4)
        for j in range(2):
            ang = rnd.random() * math.pi
            b.add(C.bm_card((x, y, 0), size * 1.2, size, EM.ATLAS4[cell], normal=(math.cos(ang), math.sin(ang), 0), bend=0.05, segs_v=2),
                  "M_GrassCards", uv="keep", wind=C.wind_grass(size, rnd.random(), 0.25), normal_fn=lambda co: (0, 0, 1), normal_blend=0.6)


# ----------------------------------------------------------------------------- fences

def fence_post(b, x, h, seed, y=0.0):
    rnd = random.Random(seed)
    p0 = V((x, y, -0.2))
    p1 = V((x + rnd.uniform(-0.03, 0.03), y + rnd.uniform(-0.03, 0.03), h))
    bm = C.bm_tube([p0, p0.lerp(p1, 0.5), p1], [0.085, 0.08, 0.07], segs=5, uv_metres=EM.metres("M_WoodDark"), rough=0.12,
                   seed=seed, uv_swap=True, twist=0.2, cap_end=True)
    b.add(bm, "M_WoodDark", uv="keep", smooth=35, tint=A.jitter_tint(0.08))
    return p1


def fence_rail(asset_id="Fence_Rail_4m", seed=211):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    L = 4.0
    for x in (-L / 2, L / 2):
        fence_post(b, x, 1.3 + rnd.uniform(-0.05, 0.05), seed + int(x * 7))
    for k, z in enumerate((0.38, 0.78, 1.16)):
        y = 0.05 * (1 if k % 2 else -1)
        A.split_rail(b, (-L / 2 - 0.22 + rnd.uniform(-0.05, 0.05), y, z + rnd.uniform(-0.02, 0.02)),
                     (L / 2 + 0.22 + rnd.uniform(-0.05, 0.05), -y, z + rnd.uniform(-0.03, 0.03)), r=0.055, seed=seed + k)
    grass_tufts(b, rnd, [(-L / 2 + 0.3, -0.25), (L / 2 - 0.25, 0.3), (0.6, -0.3)])
    ob = b.build(ao_dist=0.5)
    col = C.collider_box((L + 0.4, 0.22, 1.3), (0, 0, 0.65))
    done([ob, col], asset_id, f"rustic split-rail fence {L:.0f} m along X (posts at x=+-{L / 2:.0f}, 1.3 m tall, three rails through "
                              "the posts, rail ends overhang 0.2 m so sections butt together)", figure=(0.6, -0.9))


def fence_rail_broken(asset_id="Fence_Rail_Broken", seed=212):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    L = 4.0
    fence_post(b, -L / 2, 1.32, seed)
    # the +X post snapped at 0.45 m; its top lies on the ground
    p0 = V((L / 2, 0, -0.2))
    bm = C.bm_tube([p0, V((L / 2, 0, 0.3)), V((L / 2 + 0.02, 0.01, 0.48))], [0.085, 0.08, 0.06], segs=5, uv_metres=1.5, rough=0.14, seed=seed + 1,
                   uv_swap=True, tip_point=True)
    b.add(bm, "M_WoodDark", uv="keep", smooth=35, tint=A.jitter_tint(0.08))
    q0 = V((L / 2 + 0.35, 0.45, 0.07))
    q1 = q0 + V((0.75, 0.3, 0.0))
    bm = C.bm_tube([q0, q0.lerp(q1, 0.5), q1], [0.07, 0.075, 0.08], segs=5, uv_metres=1.5, rough=0.12, seed=seed + 2, uv_swap=True,
                   tip_point=True)
    b.add(bm, "M_WoodDark", uv="keep", smooth=35, tint=A.jitter_tint(0.08))
    # rails: one still in the standing post, sloping to the ground; one flat on the ground; one leaning on the post
    A.split_rail(b, (-L / 2 - 0.2, -0.04, 1.16), (L / 2 - 0.3, 0.25, 0.06), r=0.055, seed=seed + 3)
    A.split_rail(b, (-L / 2 + 0.6, 0.55, 0.05), (L / 2 + 0.5, 0.25, 0.05), r=0.055, seed=seed + 4)
    A.split_rail(b, (-L / 2 + 0.05, -0.12, 0.78), (-L / 2 + 1.9, -0.85, 0.05), r=0.055, seed=seed + 5)
    grass_tufts(b, rnd, [(-L / 2 + 0.35, 0.3), (0.4, 0.5), (1.4, 0.2), (L / 2 - 0.2, -0.3), (-0.3, -0.6)])
    ob = b.build(ao_dist=0.5)
    cols = [C.collider_box((0.2, 0.2, 1.3), (-L / 2, 0, 0.65), "collider"),
            C.collider_box((L + 0.6, 1.6, 0.2), (0.2, 0.0, 0.1), "collider_fallen")]
    done([ob] + cols, asset_id, "collapsed 4 m split-rail section: the -X post stands (x=-2), the +X post is snapped, its top and two "
                                "rails lie on the ground, one rail still sits in the standing post; collider = standing post, "
                                "collider_fallen = low box over the fallen pile", figure=(0.6, -1.2))


# ----------------------------------------------------------------------------- shrine

def shrine(asset_id="Shrine_Roadside", seed=221):
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    mat = "M_StoneWarm"
    block(b, (0, 0, 0.07), (1.0, 0.8, 0.14), seed=1, chip=0.03, bevel=0.03)
    block(b, (0, 0, 0.24), (0.74, 0.58, 0.2), seed=2, chip=0.02, bevel=0.03)
    # body with a niche cut into the -Y face
    body = C.bm_box((0.62, 0.5, 0.82), center=(0, 0, 0.34 + 0.41), bevel=0.02, segs=1)
    C.box_uv(body, EM.metres(mat), (0.1, 0.3))
    cut = C.bm_box((0.36, 0.34, 0.44), center=(0, -0.25 + 0.17 - 0.02, 0.34 + 0.06 + 0.22))
    C.box_uv(cut, EM.metres(mat), (0.5, 0.5))
    body = C.boolean(body, [cut])
    b.add(body, mat, uv="keep", smooth=35, tint=A.jitter_tint(0.05), moss=(0.75, 1.0, seed, "M_Moss", 0.25))
    # the Warden's emblem carved above the niche
    A.emblem_relief(b, (0, -0.252, 1.0), (0, -1, 0), (0, 0, 1), size=0.16, mat=mat, depth=0.018)
    # gabled stone roof (ridge along Y so the gable faces the road), gable infill, finial
    zt = 1.16
    for s in (-1, 1):
        slab = C.bm_box((0.54, 0.84, 0.07), bevel=0.012, segs=1)
        C.box_uv(slab, EM.metres(mat), (rnd.random(), rnd.random()))
        C.transform(slab, loc=(s * 0.2, 0, zt + 0.18 + 0.015), rot=(0, s * 0.73, 0))
        b.add(slab, mat, uv="keep", smooth=35, tint=A.jitter_tint(0.06), moss=(0.78, 1.6, seed + s, "M_Moss", 0.35))
    gable = C.bm_extrude([(-0.24, zt - 0.01), (0.24, zt - 0.01), (0, zt + 0.21)], -0.24, 0.24)
    gable.transform(Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    C.box_uv(gable, EM.metres(mat), (0.3, 0.1))
    b.add(gable, mat, uv="keep", smooth=False, tint=A.jitter_tint(0.05))
    b.add(C.bm_sphere(0.045, (0, 0, zt + 0.41), (1, 1, 1.2), subd=2), mat, smooth=True)
    # candle on the niche floor; socket_light at its flame
    b.add(C.bm_cyl(0.025, 0.11, segs=8, center=(0, -0.13, 0.4)), "M_Plaster", smooth=True, tint=(1.0, 0.98, 0.92))
    b.add(C.bm_cyl(0.004, 0.02, segs=4, center=(0, -0.13, 0.51)), "M_WoodDark", smooth=False)
    # a dried flower offering and small stones at the foot
    b.add(C.bm_card((0.08, -0.12, 0.4), 0.14, 0.13, EM.ATLAS4[0], normal=(0.3, -1, 0), bend=0.02), "M_Flowers", uv="keep",
          wind=C.wind_grass(0.13, 0.3, 0.1), normal_fn=lambda co: (0, -1, 0.5), normal_blend=0.6)
    for k in range(3):
        st = C.bm_rock(1.0, seed=seed + k, scale=(0.14, 0.11, 0.07), subd=2, facets=5)
        C.transform(st, loc=(rnd.uniform(-0.6, 0.6), -0.55 - rnd.uniform(0, 0.25), 0))
        b.add(st, "M_Rock", smooth=35)
    grass_tufts(b, rnd, [(-0.65, -0.3), (0.62, 0.15), (0.2, -0.62)], 0.4)
    ob = b.build(ao_dist=0.6)
    C.socket("socket_light", (0, -0.13, 0.55), ob)
    col = C.collider_box((1.0, 0.8, 1.6), (0, 0, 0.8))
    done([ob, col], asset_id, "stone wayside shrine 1.6 m (base 1.0 x 0.8 m): niche 0.36 x 0.44 m in the -Y face (floor at z=0.4) with a "
                              "candle, socket_light at the flame; the leaf-and-antler emblem carved above the niche; mossy stone gable roof",
         figure=(0.9, -0.7))


# ----------------------------------------------------------------------------- dead tree

def dead_tree(asset_id="DeadTree_A", seed=231, height=7.6, trunk_r=0.38):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    mat = "M_BarkDead"
    um = EM.metres(mat)
    n = 12
    pts, rad = [], []
    for i in range(n + 1):
        t = i / n
        z = height * 0.72 * t
        pts.append(V((0.35 * math.sin(t * 2.6 + seed) * t, 0.3 * math.cos(t * 1.9) * t, z)))
        rad.append(trunk_r * (1 - 0.6 * t) * (1 + 0.7 * math.exp(-z / 0.9)))
    pts[0] = pts[0] - V((0, 0, 0.3))
    sp, sr = C.smooth_path(pts, rad, sub=2)
    b.add(C.bm_tube(sp, sr, segs=14, cap_start=True, cap_end=True, uv_metres=um, rough=0.1, seed=seed, twist=0.09, flutes=(6, 0.22),
                    tip_point=True), mat, uv="keep", smooth=True)
    Pl = dict(segs=[6, 4], ring=[8, 5], wiggle=[0.35, 0.5], up=[0.25, 0.1], taper=[0.7, 0.8], max_depth=1, children=[3],
              child_t=[(0.2, 0.9)], angle=[(30, 70)], len_ratio=[0.45], rad_ratio=[0.5], gravity=-0.05, min_r=0.015, wiggle_freq=0.5)
    limbs = []
    for k in range(6):
        t = 0.45 + 0.5 * k / 6
        i = min(int(t * len(sp)), len(sp) - 1)
        a = k / 6 * math.tau + rnd.uniform(-0.4, 0.4)
        d = V((math.cos(a), math.sin(a), rnd.uniform(0.3, 1.0)))
        P.grow(rnd, sp[i], d, rnd.uniform(1.8, 3.4) * (1.35 if k % 3 == 0 else 1.0), sr[i] * 0.5, 0, Pl, limbs)
    for br in limbs:
        b.add(C.bm_tube(br.pts, br.radii, segs=Pl["ring"][br.depth], cap_start=False, uv_metres=um, rough=0.1 if br.depth == 0 else 0.0,
                        seed=seed + 3, tip_point=True), mat, uv="keep", smooth=True)
    for k in range(4):      # broken stubs
        i = rnd.randrange(4, len(sp) - 2)
        a = rnd.uniform(0, math.tau)
        d = V((math.cos(a), math.sin(a), rnd.uniform(-0.3, 0.4))).normalized()
        b.add(C.bm_tube([sp[i], sp[i] + d * (sr[i] + 0.25), sp[i] + d * (sr[i] + 0.45)], [sr[i] * 0.35, sr[i] * 0.28, 0.02], segs=6,
                        cap_start=False, uv_metres=um, tip_point=True), mat, uv="keep", smooth=True)
    for k in range(5):      # surface roots
        a = k / 5 * math.tau + rnd.uniform(-0.3, 0.3)
        d = V((math.cos(a), math.sin(a), 0))
        rp = [V((0, 0, trunk_r * 1.1)) + d * trunk_r * 0.3, d * (trunk_r * 1.2 + 0.3) + V((0, 0, 0.18)), d * (trunk_r + 1.0) + V((0, 0, 0.0)),
              d * (trunk_r + 1.5) + V((0, 0, -0.2))]
        b.add(C.bm_tube(rp, [trunk_r * 0.5, trunk_r * 0.38, trunk_r * 0.22, trunk_r * 0.1], segs=8, cap_start=False, uv_metres=um, rough=0.12,
                        seed=seed + 50 + k, flat=0.55, tip_point=True), mat, uv="keep", smooth=True)
    ob = b.build(ao_dist=1.5, ao_samples=14)
    col = C.collider_from_bm(C.bm_tube(sp[:9], [r * 1.0 for r in sr[:9]], segs=8), "collider")
    done([ob, col], asset_id, "bare gnarled dead tree (twisted fluted trunk, 6 reaching limbs, broken stubs, surface roots), silvered "
                              "dead-wood material M_BarkDead; collider = trunk", pitch=8, figure=(1.6, -1.4))


# ----------------------------------------------------------------------------- cart, haycock, boulder, cairn

def cart_broken(asset_id="Cart_Broken", seed=241):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    A.hand_cart(b, rnd, broken=True, mossy=True)
    grass_tufts(b, rnd, [(-0.9, 0.6), (0.9, -0.9), (0.3, 1.1), (1.9, 0.0)], 0.45)
    ob = b.build(ao_dist=0.6)
    col = C.collider_hull([ob], shrink=0.03)
    done([ob, col], asset_id, "abandoned wooden hand cart ~3 m (handles towards -Y), tipped onto its bare axle end: the +X wheel is off "
                              "and lies beside it, a shaft snapped, a bed plank missing, moss on the boards; collider = convex hull",
         figure=(-1.6, -1.2))


def haycock(asset_id="Haycock_A", seed=251):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    prof = [(0.78, 0.0), (0.82, 0.22), (0.74, 0.68), (0.56, 1.12), (0.32, 1.44), (0.1, 1.6), (0.0, 1.62)]
    bm = C.bm_lathe(prof, segs=22, uv_metres=EM.metres("M_Hay"), close_bottom=True, close_top=False)
    C.noise_displace(bm, 0.07, 2.4, seed)
    b.add(bm, "M_Hay", uv="keep", smooth=True)
    A.log(b, (0.02, 0, 1.2), (0.05, 0.02, 1.95), 0.03, "M_WoodDark", segs=6)       # the pole the hay was stacked around
    for k in range(10):     # loose straw at the foot
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.75, 1.1)
        b.add(C.bm_card((math.cos(a) * r, math.sin(a) * r, 0), 0.5, 0.3, EM.ATLAS4[1], normal=(math.cos(a + 1.3), math.sin(a + 1.3), 0),
                        bend=0.08, segs_v=2), "M_GrassCards", uv="keep", wind=C.wind_grass(0.3, rnd.random(), 0.2),
              normal_fn=lambda co: (0, 0, 1), normal_blend=0.7)
    ob = b.build(ao_dist=0.6)
    col = C.collider_from_bm(C.bm_cyl(0.78, 1.55, segs=12, r2=0.2), "collider")
    done([ob, col], asset_id, "hay heap 1.6 m tall (1.6 m across) around a pole, loose straw at the foot", figure=(1.3, -0.8))


def boulder_mossy(asset_id="Boulder_Mossy_A", seed=261):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    bm = C.bm_rock(1.55, seed=seed, scale=(1.0, 0.85, 0.72), subd=4, facets=9, facet_depth=0.15, roughness=0.14)
    b.add(bm, "M_Rock", smooth=40, tint=A.jitter_tint(0.05),
          moss_fn=lambda c, _s=seed: (c.z / 1.9 + 0.22 * noise.fractal(c * 0.8 + V((_s, 0, 0)), 0.5, 2.0, 2)) > 0.62
          or (c.z > 0.5 and c.y > 0.3 and 0.2 * noise.fractal(c * 1.1 + V((0, _s, 0)), 0.5, 2.0, 2) + c.y / 1.6 > 0.72),
          moss=(0, 0, seed, "M_Moss"))
    for k in range(4):
        a = rnd.uniform(0, math.tau)
        st = C.bm_rock(1.0, seed=seed + 1 + k, scale=(0.3, 0.24, 0.16), subd=2, facets=6)
        C.transform(st, loc=(math.cos(a) * 1.55, math.sin(a) * 1.4, 0), rot=(0, 0, a))
        b.add(st, "M_Rock", smooth=35, moss=(0.7, 1.5, k, "M_Moss", 0.3))
    grass_tufts(b, rnd, [(1.6, -0.9), (-1.5, 0.7), (0.4, -1.5)], 0.5)
    ob = b.build(ao_dist=0.8)
    col = C.collider_hull([ob], shrink=0.03)
    done([ob, col], asset_id, "mossy boulder ~3 m wide, 2 m tall (moss on the top and shaded sides), small stones around it; "
                              "collider = convex hull", figure=(2.2, -1.2))


def cairn(asset_id="Cairn_A", seed=271):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    z = 0.0
    n = 8
    for i in range(n):
        s = 1 - i * 0.09
        th = 0.1 + 0.03 * s
        st = C.bm_rock(1.0, seed=seed + i, scale=(0.3 * s, 0.25 * s, th * 0.55), subd=2, facets=6, facet_depth=0.15, roughness=0.1,
                       flat_bottom=True, sink=0.2)
        h = max(v.co.z for v in st.verts)
        C.transform(st, loc=(rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), z - 0.01), rot=(rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06),
                                                                                           rnd.uniform(0, math.tau)))
        b.add(st, "M_Rock", smooth=35, tint=A.jitter_tint(0.08), moss=(0.78, 1.5, i, "M_Moss", 0.25))
        z += h - 0.012
    top = C.bm_rock(1.0, seed=seed + 20, scale=(0.08, 0.06, 0.12), subd=2, facets=5, flat_bottom=True)
    C.transform(top, loc=(0, 0, z - 0.01))
    b.add(top, "M_Rock", smooth=35)
    ob = b.build(ao_dist=0.4)
    col = C.collider_from_bm(C.bm_cyl(0.3, z + 0.2, segs=8), "collider")
    done([ob, col], asset_id, f"cairn: {n} flat stones stacked to ~{z + 0.22:.1f} m with a marker stone on top", pitch=16, figure=(0.7, -0.5))


# ----------------------------------------------------------------------------- grove stone lantern

def stone_lantern(asset_id="Grove_StoneLantern", seed=281):
    A.seed(seed)
    b = C.Builder(asset_id)
    mat = "M_Stone"
    um = EM.metres(mat)
    moss = (0.68, 1.2, seed, "M_Moss", 0.3)
    base = C.bm_lathe([(0.34, 0.0), (0.34, 0.1), (0.28, 0.17), (0.2, 0.22), (0.16, 0.26)], segs=8, uv_metres=um, phase=math.pi / 8)
    b.add(base, mat, uv="keep", smooth=False, moss=moss, tint=A.jitter_tint(0.05))
    post = C.bm_lathe([(0.11, 0.25), (0.12, 0.5), (0.1, 0.95), (0.13, 1.0)], segs=8, uv_metres=um, phase=math.pi / 8)
    b.add(post, mat, uv="keep", smooth=False, tint=A.jitter_tint(0.05))
    plat = C.bm_lathe([(0.14, 0.99), (0.3, 1.04), (0.31, 1.1), (0.24, 1.13)], segs=8, uv_metres=um, phase=math.pi / 8)
    b.add(plat, mat, uv="keep", smooth=False, moss=moss)
    ch = C.bm_box((0.36, 0.36, 0.36), center=(0, 0, 1.13 + 0.18), bevel=0.012, segs=1)
    C.box_uv(ch, um, (0.2, 0.2))
    c1 = C.bm_box((0.18, 0.6, 0.2), center=(0, 0, 1.13 + 0.19))
    c2 = C.bm_box((0.6, 0.18, 0.2), center=(0, 0, 1.13 + 0.19))
    C.box_uv(c1, um)
    C.box_uv(c2, um)
    ch = C.boolean(ch, [c1, c2])
    b.add(ch, mat, uv="keep", smooth=False, tint=A.jitter_tint(0.05))
    roof = C.bm_lathe([(0.2, 1.47), (0.46, 1.5), (0.47, 1.55), (0.36, 1.6), (0.2, 1.68), (0.1, 1.73), (0.06, 1.76)], segs=6, uv_metres=um,
                      phase=math.pi / 6)
    b.add(roof, mat, uv="keep", smooth=False, moss=(0.82, 2.5, seed + 1, "M_Moss", 0.35), tint=A.jitter_tint(0.05))
    b.add(C.bm_sphere(0.045, (0, 0, 1.775), subd=2), mat, smooth=True)
    rnd = random.Random(seed)
    grass_tufts(b, rnd, [(0.45, -0.3), (-0.4, 0.35)], 0.35)
    ob = b.build(ao_dist=0.5)
    C.socket("socket_light", (0, 0, 1.31), ob)
    col = C.collider_box((0.7, 0.7, 1.82), (0, 0, 0.91))
    done([ob, col], asset_id, "mossy stone lantern 1.8 m: octagonal base and post, light chamber (0.36 m cube, open on four sides) at "
                              "1.13-1.49 m with socket_light inside (0, 0, 1.31), six-sided roof with upturned eaves", figure=(0.9, -0.6))


ASSETS = {
    "Fence_Rail_4m": lambda: fence_rail(),
    "Fence_Rail_Broken": lambda: fence_rail_broken(),
    "Shrine_Roadside": lambda: shrine(),
    "DeadTree_A": lambda: dead_tree(),
    "Cart_Broken": lambda: cart_broken(),
    "Haycock_A": lambda: haycock(),
    "Boulder_Mossy_A": lambda: boulder_mossy(),
    "Cairn_A": lambda: cairn(),
    "Grove_StoneLantern": lambda: stone_lantern(),
}
