"""Pickups -> Assets/Game/Art/Environment/Pickups/*.fbx

    blender -b -P ArtSource/environment/build_pickups.py -- [asset ids...]

Pickups float and spin in game, so their pivot is the visual CENTRE (not the base). Front faces -Y.
  Glimmer         one mesh (oval brilliant-cut crystal) with M_GlimmerGreen; swap to M_GlimmerBlue /
                  M_GlimmerRed / M_GlimmerViolet for the 5 / 20 / 50 values
  Heart, HeartContainer, HeartPiece, SmallKey, BossKey, MapScroll, Compass, SeedBag
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
from mathutils import Matrix, Vector, noise  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

V = C.V
CAT = "Pickups"


def done(objs, asset_id, notes, **kw):
    kw.setdefault("pitch", 12)
    kw.setdefault("yaw", -25)
    kw.setdefault("ground", False)
    C.finish_asset(objs, CAT, asset_id, notes=notes, render_kw=kw)


def gem_bm(h=0.34, w=0.24, girdle=10, flat=0.55):
    """Oval brilliant cut standing upright: the girdle is an oval in the XZ plane (facing -Y), a
    crown with a table on the -Y side and a pointed pavilion on +Y; flattened along Y."""
    bm = bmesh.new()
    n = girdle
    gir = [V((math.cos(a) * w / 2, 0, math.sin(a) * h / 2)) for a in [k * math.tau / n for k in range(n)]]
    crown_d = w * 0.22 * flat
    table = [V((p.x * 0.55, -crown_d, p.z * 0.55)) for p in [V((math.cos(a + math.pi / n) * w / 2, 0, math.sin(a + math.pi / n) * h / 2))
                                                           for a in [k * math.tau / n for k in range(n)]]]
    gv = [bm.verts.new(p) for p in gir]
    tv = [bm.verts.new(p) for p in table]
    culet = bm.verts.new(V((0, w * 0.55 * flat, 0)))
    bm.faces.new(list(reversed(tv)))
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((gv[k], gv[j], tv[k]))
        bm.faces.new((tv[k], gv[j], tv[j]))
        bm.faces.new((gv[j], gv[k], culet))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def glimmer():
    b = C.Builder("Glimmer")
    b.add(gem_bm(), "M_GlimmerGreen", smooth=False, ao=False)
    ob = b.build(ao=False)
    done([ob], "Glimmer", "glimmer crystal 0.24 x 0.13 x 0.34 m (oval brilliant cut, table faces -Y), pivot at the centre. ONE mesh: "
                          "material M_GlimmerGreen (1); swap to M_GlimmerBlue (5), M_GlimmerRed (20), M_GlimmerViolet (50)")


def heart_bm(s=0.32, depth=0.14, segs=24):
    """Plump heart (two lobes + point) as a lofted, bevel-rounded slab in XZ, front -Y."""
    pts = []
    for i in range(segs * 2):
        t = i / (segs * 2) * math.tau
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x / 17 * s / 2, z / 17 * s / 2 + s * 0.06))
    # puffy: stack scaled outlines along Y (front/back domes)
    bm = bmesh.new()
    layers = 7
    rings = []
    for l in range(layers):
        u = -1 + 2 * l / (layers - 1)
        sc = math.sqrt(max(0.0, 1 - u * u)) * 0.92 + 0.08
        y = u * depth / 2
        rings.append([bm.verts.new((x * sc, y, z * sc + (1 - sc) * s * 0.02)) for x, z in pts])
    n = len(pts)
    for l in range(layers - 1):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((rings[l][k], rings[l][j], rings[l + 1][j], rings[l + 1][k]))
    c0 = bm.verts.new((0, -depth / 2 - 0.004, s * 0.06))
    c1 = bm.verts.new((0, depth / 2 + 0.004, s * 0.06))
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((rings[0][j], rings[0][k], c0))
        bm.faces.new((rings[-1][k], rings[-1][j], c1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def heart():
    b = C.Builder("Heart")
    b.add(heart_bm(0.3, 0.14), "M_HeartRed", smooth=True, ao=False)
    ob = b.build(ao=False)
    done([ob], "Heart", "recovery heart 0.3 m, pivot at the centre, front -Y")


def gold_leaf(b, base, direction, L=0.12, w=0.06):
    d = V(direction).normalized()
    side = d.cross(V((0, -1, 0))).normalized()
    bm = bmesh.new()
    pts = []
    for i in range(9):
        t = i / 8
        ww = math.sin(math.pi * t) * w / 2
        pts.append((t, ww))
    outline = [V(base) + d * (t * L) + side * ww for t, ww in pts] + [V(base) + d * (t * L) - side * ww for t, ww in reversed(pts[1:-1])]
    vs = [bm.verts.new(p) for p in outline]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    bmesh.ops.translate(bm, vec=(0, 0.015, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, "M_HeartGold", smooth=False, ao=False)


def heart_container():
    b = C.Builder("HeartContainer")
    b.add(heart_bm(0.42, 0.2), "M_HeartRed", smooth=True, ao=False)
    # gold rim around the heart outline + two gold leaves sprouting from the top cleft
    s = 0.42
    pts = []
    for i in range(48):
        t = i / 48 * math.tau
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append(V((x / 17 * s / 2 * 1.04, 0, z / 17 * s / 2 * 1.04 + s * 0.06)))
    pts.append(pts[0].copy())
    b.add(C.bm_tube(pts, [0.016] * len(pts), segs=6, cap_start=False, cap_end=False), "M_HeartGold", uv="box", smooth=True, ao=False)
    top = V((0, 0, s * 0.06 + 5 / 17 * s / 2 * 1.04))
    gold_leaf(b, top, (-0.6, 0, 1), 0.13, 0.07)
    gold_leaf(b, top, (0.6, 0, 1), 0.13, 0.07)
    b.add(C.bm_tube([top - V((0, 0, 0.02)), top + V((0, 0, 0.06))], [0.012, 0.008], segs=5), "M_HeartGold", uv="box", ao=False)
    ob = b.build(ao=False)
    done([ob], "HeartContainer", "heart container 0.42 m: red heart with a gold rim and two gold leaves; pivot at the centre")


def heart_piece():
    b = C.Builder("HeartPiece")
    bm = heart_bm(0.42, 0.2)
    zc = 0.42 * 0.06
    # keep the upper-left quarter (cut at x=0 and z=centre)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zc), plane_no=(0, 0, -1), clear_outer=True)
    # close the cut faces
    edges = [e for e in bm.edges if len(e.link_faces) == 1]
    bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    vs = [v.co for v in bm.verts]
    c = sum(vs, V((0, 0, 0))) / len(vs)
    b.add(bm, "M_HeartRed", smooth=30, ao=False)
    # gold rim along the outer curve and the two cut edges (reads as a quarter of the container)
    s = 0.42
    rim = []
    for i in range(49):
        t = i / 48 * math.tau
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        p = V((x / 17 * s / 2 * 1.04, 0, z / 17 * s / 2 * 1.04 + s * 0.06))
        if p.x <= 0.001 and p.z >= zc - 0.001:
            rim.append(p)
    rim.sort(key=lambda p: math.atan2(p.z - zc, p.x))
    loop = [V((0, 0, zc))] + rim + [V((0, 0, zc))]
    b.add(C.bm_tube(loop, [0.016] * len(loop), segs=6, cap_start=False, cap_end=False), "M_HeartGold", uv="box", smooth=True, ao=False)
    b.bm.transform(Matrix.Translation(-c))
    ob = b.build(ao=False)
    done([ob], "HeartPiece", "heart piece: one quarter (upper-left) of the heart container, flat-shaded cut faces; pivot at its centre")


def key(asset_id, big=False):
    A.seed(5 if big else 4)
    b = C.Builder(asset_id)
    mat = "M_Gold" if big else "M_Iron"
    L = 0.55 if big else 0.32
    r_shaft = 0.028 if big else 0.016
    # shaft along -Z from the bow down to the bit
    top = V((0, 0, L * 0.2))
    bot = V((0, 0, -L * 0.62))
    b.add(C.bm_tube([top, bot], [r_shaft, r_shaft], segs=10), mat, uv="box", smooth=30, ao=False)
    # bit (teeth)
    for k, (dz, w) in enumerate(((0.0, 0.09), (0.05, 0.06), (0.1, 0.075))):
        s = 1.0 if not big else 1.6
        b.add(C.bm_box((w * s * 0.9, r_shaft * 1.4, 0.035 * s), center=(w * s * 0.45, 0, bot.z + 0.02 + dz * s)), mat, smooth=40, ao=False)
    collar = C.bm_tube([top - V((0, 0, 0.01)), top + V((0, 0, 0.02))], [r_shaft * 1.8, r_shaft * 1.8], segs=10)
    b.add(collar, mat, uv="box", smooth=30, ao=False)
    if not big:
        # leaf-shaped bow
        c = top + V((0, 0, 0.09))
        ring = [c + V((math.cos(a) * 0.07 * (1 - 0.25 * abs(math.sin(a))), 0, math.sin(a) * 0.09)) for a in [k * math.tau / 20 for k in range(21)]]
        b.add(C.bm_tube(ring, [0.016] * 21, segs=6, cap_start=False, cap_end=False), mat, uv="box", smooth=True, ao=False)
        b.add(C.bm_tube([c - V((0, 0, 0.08)), c + V((0, 0, 0.08))], [0.008, 0.008], segs=5), mat, uv="box", ao=False)
        note = "small key 0.33 m (iron, leaf-shaped bow), pivot at the centre"
    else:
        # antler-crowned bow with an amber gem
        c = top + V((0, 0, 0.14))
        ring = [c + V((math.cos(a) * 0.11, 0, math.sin(a) * 0.11)) for a in [k * math.tau / 24 for k in range(25)]]
        b.add(C.bm_tube(ring, [0.024] * 25, segs=7, cap_start=False, cap_end=False), mat, uv="box", smooth=True, ao=False)
        b.add(C.bm_sphere(0.06, c, (1, 0.6, 1.2), subd=2), "M_EyeAmber", smooth=False, ao=False)
        for s in (-1, 1):
            pts = [c + V((s * 0.08, 0, 0.08)), c + V((s * 0.16, 0, 0.18)), c + V((s * 0.2, 0, 0.3)), c + V((s * 0.17, 0, 0.38))]
            b.add(C.bm_tube(pts, [0.02, 0.017, 0.012, 0.004], segs=6, tip_point=True), mat, uv="box", smooth=True, ao=False)
            for t in (1, 2):
                p = pts[t]
                b.add(C.bm_tube([p, p + V((s * 0.06, 0, 0.08))], [0.011, 0.003], segs=5, tip_point=True), mat, uv="box", smooth=True, ao=False)
        note = "BOSS key 0.8 m (gold, antler-crowned bow, amber gem), pivot at the centre"
    ob = b.build(ao=False)
    # recentre
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    mn = V((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = V((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    ob.data.transform(Matrix.Translation(-(mn + mx) / 2))
    done([ob], asset_id, note)


def map_scroll():
    A.seed(9)
    b = C.Builder("MapScroll")
    L, r = 0.42, 0.06
    # rolled parchment (a spiral sheet) along X
    turns = 2.4
    n = 40
    pts = []
    for i in range(n + 1):
        t = i / n
        a = t * turns * math.tau
        rr = r * (0.35 + 0.65 * t)
        pts.append((math.cos(a) * rr, math.sin(a) * rr))
    sheet = bmesh.new()
    uvl = sheet.loops.layers.uv.verify()
    rows = [[sheet.verts.new((x, py, pz)) for x in (-L / 2, L / 2)] for py, pz in pts]
    for i in range(n):
        f = sheet.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
        for loop, uv in zip(f.loops, ((0, i / n), (1, i / n), (1, (i + 1) / n), (0, (i + 1) / n))):
            loop[uvl].uv = (uv[0] * 0.7, uv[1] * 2.0)
    # a little flap unrolled at the end
    end = rows[-1]
    flap = [sheet.verts.new((x, pts[-1][0] + 0.04, pts[-1][1] - 0.05)) for x in (-L / 2, L / 2)]
    sheet.faces.new((end[0], end[1], flap[1], flap[0]))
    sheet.normal_update()
    b.add(sheet, "M_Parchment", uv="keep", smooth=True, ao=False)
    # ribbon tie
    ring = [V((0.0, math.cos(a) * (r + 0.006), math.sin(a) * (r + 0.006))) for a in [k * math.tau / 20 for k in range(21)]]
    b.add(C.bm_tube(ring, [0.012] * 21, segs=4, flat=0.3, cap_start=False, cap_end=False), "M_ClothRed", uv="box", smooth=True, ao=False)
    for s in (-1, 1):
        b.add(C.bm_tube([V((0, 0, -r)), V((s * 0.04, -0.01, -r - 0.07)), V((s * 0.05, -0.02, -r - 0.12))], [0.012, 0.012, 0.012], segs=4,
                        flat=0.25), "M_ClothRed", uv="box", smooth=True, ao=False)
    # wax seal
    seal = C.bm_cyl(0.025, 0.01, segs=12)
    C.transform(seal, loc=(0.0, -r - 0.012, 0.0), rot=(math.pi / 2, 0, 0))
    b.add(seal, "M_HeartRed", smooth=30, ao=False)
    ob = b.build(ao=False)
    done([ob], "MapScroll", "dungeon map: rolled parchment 0.42 m with a red ribbon and wax seal; pivot at the centre", yaw=-15, pitch=20)


def compass():
    A.seed(11)
    b = C.Builder("Compass")
    R = 0.14
    case = C.bm_lathe([(0.0, -0.025), (R * 0.95, -0.025), (R, -0.015), (R, 0.02), (R * 0.9, 0.028), (R * 0.88, 0.012)], segs=32,
                      uv_metres=0.5, close_bottom=True, close_top=False)
    C.transform(case, rot=(math.pi / 2, 0, 0))
    b.add(case, "M_Gold", uv="keep", smooth=40, ao=False)
    face = C.bm_cyl(R * 0.88, 0.004, segs=32)
    C.transform(face, loc=(0, -0.008, 0), rot=(math.pi / 2, 0, 0))
    b.add(face, "M_Parchment", smooth=False, ao=False)
    # cardinal ticks + needle
    for k in range(16):
        a = k / 16 * math.tau
        L = 0.03 if k % 4 == 0 else 0.015
        p0 = V((math.cos(a) * (R * 0.8 - L), -0.012, math.sin(a) * (R * 0.8 - L)))
        p1 = V((math.cos(a) * R * 0.8, -0.012, math.sin(a) * R * 0.8))
        A.plank(b, p0, p1, 0.006, 0.003, "M_Iron", up=(0, -1, 0), warp=0, bevel=0.0, tint=(1, 1, 1))
    for s, m in ((1, "M_HeartRed"), (-1, "M_ClothBlue")):
        nb = bmesh.new()
        vs = [nb.verts.new(p) for p in (V((-0.016, -0.016, 0)), V((0.016, -0.016, 0)), V((0, -0.02, s * R * 0.7)))]
        nb.faces.new(vs if s > 0 else vs[::-1])
        nb.normal_update()
        if nb.faces[:][0].normal.y > 0:
            nb.faces[:][0].normal_flip()
        b.add(nb, m, smooth=False, ao=False)
    b.add(C.bm_sphere(0.012, (0, -0.022, 0), subd=2), "M_Gold", smooth=True, ao=False)
    # hinge ring + chain loop on top
    ring = [V((math.cos(a) * 0.022, 0, R + 0.03 + math.sin(a) * 0.022)) for a in [k * math.tau / 14 for k in range(15)]]
    b.add(C.bm_tube(ring, [0.007] * 15, segs=5, cap_start=False, cap_end=False), "M_Gold", uv="box", smooth=True, ao=False)
    b.add(C.bm_cyl(0.015, 0.03, segs=10, center=(0, 0, R - 0.005)), "M_Gold", smooth=30, ao=False)
    ob = b.build(ao=False)
    done([ob], "Compass", "brass compass 0.3 m (face towards -Y, red needle north/up); pivot at the centre", yaw=-10, pitch=8)


def seed_bag():
    A.seed(13)
    b = C.Builder("SeedBag")
    prof = [(0.0, 0.0), (0.09, 0.005), (0.13, 0.04), (0.14, 0.1), (0.12, 0.16), (0.06, 0.2), (0.045, 0.215), (0.07, 0.25), (0.06, 0.27),
            (0.03, 0.26)]
    bag = C.bm_lathe(prof, segs=20, uv_metres=0.4, close_bottom=False, close_top=False)
    for v in bag.verts:
        a = math.atan2(v.co.y, v.co.x)
        f = 1 + 0.08 * math.sin(a * 5) * (v.co.z / 0.27) + noise.noise(v.co * 15) * 0.04
        v.co.x *= f
        v.co.y *= f
    b.add(bag, "M_Leather", uv="keep", smooth=True, ao=False, tint=(1.15, 1.05, 0.9))
    ring = [V((math.cos(a) * 0.052, math.sin(a) * 0.052, 0.208)) for a in [k * math.tau / 16 for k in range(17)]]
    b.add(C.bm_tube(ring, [0.01] * 17, segs=5, cap_start=False, cap_end=False), "M_Rope", uv="box", smooth=True, ao=False)
    b.add(C.bm_tube([V((0.05, -0.02, 0.208)), V((0.07, -0.06, 0.16)), V((0.065, -0.07, 0.11))], [0.008] * 3, segs=4), "M_Rope", uv="box", ao=False)
    rnd = random.Random(13)
    for k in range(6):
        a = rnd.uniform(0, math.tau)
        sd = C.bm_sphere(0.016, (math.cos(a) * 0.03, math.sin(a) * 0.03, 0.27 + rnd.uniform(0, 0.01)), (1, 1, 0.75), subd=2)
        b.add(sd, "M_MushroomBrown", smooth=True, ao=False)
    ob = b.build(ao=False)
    ob.data.transform(Matrix.Translation((0, 0, -0.135)))
    done([ob], "SeedBag", "seed bag (sling ammo refill) 0.28 m, leather sack with a rope tie and seeds; pivot at the centre")


ASSETS = {
    "Glimmer": glimmer, "Heart": heart, "HeartContainer": heart_container, "HeartPiece": heart_piece,
    "SmallKey": lambda: key("SmallKey"), "BossKey": lambda: key("BossKey", True), "MapScroll": map_scroll,
    "Compass": compass, "SeedBag": seed_bag,
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio(ground=False)
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=5, cell=280)


if __name__ == "__main__":
    main()
