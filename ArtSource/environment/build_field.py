"""Greenreach field ruins -> Assets/Game/Art/Environment/Field/*.fbx

    blender -b -P ArtSource/environment/build_field.py -- [asset ids...]

Weathered dry-stone ruins built block by block (bevelled, chipped, tinted, mossy tops), a stone
bridge spanning a 12 m river, standing stones and a field signpost. Fronts face -Y, pivots at the
ground centre.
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

V = C.V
CAT = "Field"


def block(b, center, size, rot=(0, 0, 0), mat="M_StoneWarm", seed=0, chip=0.05, moss=True, bevel=0.05):
    sx, sy, sz = size
    bm = C.bm_box((sx, sy, sz), bevel=min(bevel, min(size) * 0.3), segs=2)
    off = V((seed * 0.37, seed * 1.1, seed * 0.53))
    for v in bm.verts:
        v.co += noise.noise_vector(v.co * 2.2 + off) * chip
    C.box_uv(bm, EM.metres(mat), (random.random(), random.random()))
    C.transform(bm, loc=center, rot=rot)
    b.add(bm, mat, uv="keep", smooth=35, tint=A.jitter_tint(0.09),
          moss=(0.62, 0.7, seed, "M_Moss", 0.3) if moss else None)


def arch_blocks(b, rnd, cx, span, spring_z, depth, thick, n=11, mat="M_StoneWarm", keep=None, y=0.0):
    """Semicircular arch of voussoirs; keep(i) -> bool to drop broken stones."""
    r = span / 2 + thick / 2
    for i in range(n):
        if keep is not None and not keep(i):
            continue
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        c = V((cx + math.cos(am) * r, y, spring_z + math.sin(am) * r))
        L = r * (a1 - a0) * 0.97
        block(b, c, (L, depth, thick), rot=(0, -(am - math.pi / 2) + 0, 0), mat=mat, seed=rnd.randint(0, 999), chip=0.03)
    return r


def pier(b, rnd, x, z0, z1, w, depth, mat="M_StoneWarm", y=0.0, course=0.5):
    z = z0
    k = 0
    while z < z1 - 0.05:
        h = min(course * rnd.uniform(0.85, 1.15), z1 - z)
        if k % 2 == 0:
            block(b, (x, y, z + h / 2), (w, depth, h), mat=mat, seed=rnd.randint(0, 999))
        else:
            for s in (-1, 1):
                block(b, (x + s * w / 4, y, z + h / 2), (w / 2 - 0.02, depth, h), mat=mat, seed=rnd.randint(0, 999))
        z += h + 0.012
        k += 1


def ruin_arch(asset_id, seed, span=3.0, h=3.2, broken=False):
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    w, depth = 1.0, 1.0
    for s in (-1, 1):
        top = h if not (broken and s > 0) else h * 0.55
        pier(b, rnd, s * (span / 2 + w / 2), 0, top, w, depth)
        block(b, (s * (span / 2 + w / 2), 0, 0.15), (w + 0.25, depth + 0.25, 0.3), seed=rnd.randint(0, 99))
    keep = (lambda i: i >= 5) if broken else None
    r = arch_blocks(b, rnd, 0, span, h, depth * 0.95, 0.7, 11, keep=keep)
    if not broken:
        # keystone + a cap course
        block(b, (0, 0, h + r + 0.2), (0.8, depth * 1.05, 0.5), seed=7)
        for s in (-1, 1):
            block(b, (s * (span / 2 + w / 2), 0, h + 0.85), (w, depth * 0.95, 1.2), seed=rnd.randint(0, 99))
    else:
        for k in range(4):  # fallen voussoirs
            block(b, (rnd.uniform(1.0, 3.0), rnd.uniform(-1.5, 1.5), 0.25), (0.8, 0.9, 0.5),
                  rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3)), seed=rnd.randint(0, 999))
    # ivy tumbling down one pier
    sx = -1
    pts = [V((sx * (span / 2 + w / 2), -depth / 2 - 0.03, h + 0.8 - 0.8 * t)) for t in range(5)]
    for k, xo in enumerate((-0.15,)):
        strip = P.bm_strip([p + V((xo, 0, -k * 0.4)) for p in pts], [0.6, 0.7, 0.6, 0.5, 0.3], (0, 0, 1, 1), side=V((1, 0, 0)))
        b.add(strip, "M_Vines", uv="keep", wind=lambda co: (0.1, 0.3, 0.2), normal_fn=lambda co: (0, -1, 0.3), normal_blend=0.5)
    ob = b.build(ao_dist=1.0)
    cols = [C.collider_box((w, depth, h + 1.5 if not broken else h), (-(span / 2 + w / 2), 0, (h + 1.5) / 2), "collider"),
            C.collider_box((w, depth, h if not broken else h * 0.55), ((span / 2 + w / 2), 0, (h if not broken else h * 0.55) / 2),
                           "collider_pier_R")]
    C.finish_asset([ob] + cols, CAT, asset_id,
                   notes=f"ruined stone arch, opening {span} m wide, spring at {h} m" + ("; collapsed right side + fallen voussoirs" if broken else ""),
                   render_kw=dict(pitch=10), figure=(0.4, -2.0))


def ruin_wall(asset_id, seed, L=5.0, h=2.6, t=0.7):
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    # irregular broken top profile
    prof = []
    for i in range(9):
        x = -L / 2 + L * i / 8
        prof.append(h * (0.35 + 0.65 * abs(math.sin(i * 0.9 + seed))) * (1 - 0.4 * (i in (0, 8))))
    z = 0
    course = 0.42
    row = 0
    below = None                        # x-intervals laid in the previous course (nothing may float)
    while z < h:
        x = -L / 2 + (0.3 if row % 2 else 0)
        laid = []
        while x < L / 2 - 0.1:
            bl = rnd.uniform(0.6, 1.1)
            x1 = min(L / 2, x + bl)
            xm = (x + x1) / 2
            top = prof[min(8, int((xm + L / 2) / L * 8 + 0.5))]
            support = (x1 - x) if below is None else sum(max(0.0, min(x1, b1) - max(x, b0)) for b0, b1 in below)
            if z + course * 0.5 < top and rnd.random() > 0.04 and support > 0.45 * (x1 - x):
                laid.append((x, x1))
                block(b, (xm, rnd.uniform(-0.03, 0.03), z + course / 2), (x1 - x - 0.03, t * rnd.uniform(0.92, 1.0), course - 0.02),
                      rot=(0, 0, rnd.uniform(-0.03, 0.03)), seed=rnd.randint(0, 9999))
            x = x1 + 0.01
        z += course
        row += 1
        below = laid
    for k in range(3):
        block(b, (rnd.uniform(-L / 2, L / 2), -t - rnd.uniform(0.2, 0.8), 0.18), (0.7, 0.5, 0.36),
              rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3)), seed=rnd.randint(0, 999))
    ob = b.build(ao_dist=0.9)
    col = C.collider_box((L, t, max(prof) * 0.85), (0, 0, max(prof) * 0.85 / 2))
    C.finish_asset([ob, col], CAT, asset_id, notes=f"ruined dry-stone wall {L} m along X, up to {max(prof):.1f} m tall, {t} m thick",
                   render_kw=dict(pitch=14), figure=(0.5, -1.6))


def pillar(asset_id, seed, h=4.0, r=0.42, broken_h=None, fallen=False):
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    hh = broken_h or h
    # base plinth + torus moulding
    block(b, (0, 0, 0.2), (r * 2.8, r * 2.8, 0.4), seed=1, bevel=0.06)
    base = C.bm_lathe([(r * 1.25, 0.4), (r * 1.25, 0.5), (r * 1.1, 0.62), (r * 1.02, 0.7)], segs=20, uv_metres=2.0, close_bottom=False)
    b.add(base, "M_StoneWarm", uv="keep", smooth=40)
    # fluted drums (stacked)
    z = 0.7
    k = 0
    while z < hh - 0.05:
        dh = min(rnd.uniform(0.8, 1.1), hh - z)
        drum = C.bm_tube([V((0, 0, z)), V((0, 0, z + dh))], [r, r * 0.985], segs=24, uv_metres=2.0, flutes=(12, 0.08),
                         rough=0.02, seed=seed + k)
        if z + dh >= hh - 0.06 and broken_h:
            # jagged broken top
            for v in drum.verts:
                if v.co.z > z + dh - 0.01:
                    v.co.z += noise.noise(V((v.co.x * 3, v.co.y * 3, seed))) * 0.25 - 0.1
        b.add(drum, "M_StoneWarm", uv="keep", smooth=30, tint=A.jitter_tint(0.05), moss=(0.6, 1.0, seed + k, "M_Moss", 0.3))
        z += dh + 0.008
        k += 1
    if not broken_h:
        cap = C.bm_lathe([(r * 0.98, hh), (r * 1.15, hh + 0.12), (r * 1.4, hh + 0.3)], segs=20, uv_metres=2.0)
        b.add(cap, "M_StoneWarm", uv="keep", smooth=40)
        block(b, (0, 0, hh + 0.45), (r * 3.0, r * 3.0, 0.3), seed=3, moss=True)
    else:
        for i in range(2):  # fallen drums nearby
            a = rnd.uniform(0, math.tau)
            d = V((math.cos(a), math.sin(a), 0))
            c = d * rnd.uniform(1.4, 2.4) + V((0, 0, r * 0.95))
            drum = C.bm_tube([c - d.cross(V((0, 0, 1))) * 0.45, c + d.cross(V((0, 0, 1))) * 0.45], [r, r], segs=20, uv_metres=2.0,
                             flutes=(12, 0.08), rough=0.03, seed=seed + 10 + i)
            b.add(drum, "M_StoneWarm", uv="keep", smooth=30, moss=(0.55, 1.0, seed + i, "M_Moss", 0.3))
    ob = b.build(ao_dist=0.8)
    col = C.collider_from_bm(C.bm_cyl(r * 1.2, hh, segs=10), "collider")
    C.finish_asset([ob, col], CAT, asset_id, notes=f"stone column r {r} m, {'broken at ' + str(broken_h) if broken_h else 'intact'} "
                                                f"{hh:.1f} m" + (" with fallen drums" if broken_h else ""),
                   render_kw=dict(pitch=12), figure=(1.4, -1.2))


def stone_bridge(asset_id="StoneBridge", span=12.0, width=3.6, rise=2.4):
    """Single-arch stone bridge spanning X (river 12 m wide). Deck ends at z=0 at x=+-(span/2+2.5);
    the deck humps to ~0.9 m at the centre. Arch springs at z=-2.6 (river bed / water ~-1.6)."""
    rnd = random.Random(91)
    A.seed(91)
    b = C.Builder(asset_id)
    L = span + 5.0
    spring = -2.6
    R = span / 2
    # voussoir ring on both faces + barrel vault under the deck
    for y in (-width / 2 + 0.3, width / 2 - 0.3):
        n = 17
        for i in range(n):
            a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
            am = (a0 + a1) / 2
            rr = R + 0.35
            c = V((math.cos(am) * rr, y, spring + math.sin(am) * rr * (rise / R)))
            block(b, c, (R * (a1 - a0) * 1.02, 0.6, 0.72), rot=(0, -(am - math.pi / 2) * 0.9, 0), seed=rnd.randint(0, 999),
                  chip=0.03, moss=False)
    vault = bmesh.new()
    rows = []
    for i in range(25):
        a = math.pi * i / 24
        rows.append([vault.verts.new((math.cos(a) * R, y, spring + math.sin(a) * rise)) for y in (-width / 2 + 0.5, width / 2 - 0.5)])
    for i in range(24):
        vault.faces.new((rows[i][1], rows[i + 1][1], rows[i + 1][0], rows[i][0]))
    vault.normal_update()
    b.add(vault, "M_StoneBlocks", smooth=30, tint=(0.75, 0.75, 0.72))
    # spandrel walls (faces of the bridge) built as a profile slab per side
    def deck_z(x):
        return 0.9 * math.cos(math.pi * x / L) ** 1.5 if abs(x) < L / 2 else 0.0

    for side in (-1, 1):
        y0 = side * (width / 2 - 0.0)
        outline = []
        xs = [(-L / 2) + L * i / 30 for i in range(31)]
        for x in xs:
            outline.append((x, deck_z(x) - 0.25))
        for i in range(0, 25):
            a = math.pi * i / 24
            outline.append((math.cos(a) * (R + 0.7), spring + math.sin(a) * (rise + 0.7)))
        outline_full = outline
        bm = bmesh.new()
        vs_a = [bm.verts.new((x, y0 - side * 0.0, z)) for x, z in outline_full]
        vs_b = [bm.verts.new((x, y0 - side * 0.55, z)) for x, z in outline_full]
        n = len(outline_full)
        # extrude-like: build the face polygon on both planes, then sides
        f1 = bm.faces.new(vs_a)
        f2 = bm.faces.new(list(reversed(vs_b)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((vs_a[i], vs_a[j], vs_b[j], vs_b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
        b.add(bm, "M_StoneBlocks", smooth=30)
        # abutment ends down into the banks
        for sx in (-1, 1):
            block(b, (sx * (R + 1.6), y0 - side * 0.3, spring + 1.0), (2.6, 0.7, 3.4), seed=rnd.randint(0, 99), moss=False)
    # deck paving + parapets
    n = 26
    for i in range(n):
        x0, x1 = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
        xm = (x0 + x1) / 2
        z0, z1 = deck_z(x0), deck_z(x1)
        A.plank(b, (x0, 0, (z0 + z1) / 2 - 0.12), (x1, 0, (z0 + z1) / 2 - 0.12), width - 1.0, 0.24, "M_StoneFloor",
                up=(-(z1 - z0), 0, x1 - x0), bevel=0.03, warp=0.01)
    for side in (-1, 1):
        y = side * (width / 2 - 0.3)
        for i in range(n):
            x0, x1 = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
            if rnd.random() < 0.08 and 3 < i < n - 3:
                continue  # missing parapet stone
            z0, z1 = deck_z(x0), deck_z(x1)
            block(b, ((x0 + x1) / 2, y, (z0 + z1) / 2 + 0.3), (x1 - x0 - 0.02, 0.5, 0.6),
                  rot=(0, -math.atan2(z1 - z0, x1 - x0), 0), seed=rnd.randint(0, 9999), chip=0.025)
        for x in (-L / 2, L / 2):
            block(b, (x, y, 0.55), (0.65, 0.65, 1.1), seed=rnd.randint(0, 99))
    ob = b.build(ao_dist=1.5, ao_samples=14)
    deck = bmesh.new()
    rows = [[deck.verts.new((-L / 2 + L * i / 20, -width / 2 + 0.6, deck_z(-L / 2 + L * i / 20))),
             deck.verts.new((-L / 2 + L * i / 20, width / 2 - 0.6, deck_z(-L / 2 + L * i / 20)))] for i in range(21)]
    for i in range(20):
        deck.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
    cols = [C.collider_from_bm(deck, "collider"),
            C.collider_box((L, 0.5, 1.2), (0, -width / 2 + 0.3, 0.9), "collider_parapet_L"),
            C.collider_box((L, 0.5, 1.2), (0, width / 2 - 0.3, 0.9), "collider_parapet_R"),
            C.collider_box((L - 2, width, 2.2), (0, 0, -1.4), "collider_body")]
    C.finish_asset([ob] + cols, CAT, asset_id,
                   notes=f"single-arch stone bridge along X: {L:.0f} m long, {width} m wide, clear span {span} m (river), deck ends at z=0 "
                         f"(x=+-{L / 2:.1f}), deck crown +0.9 m; arch springs at z={spring}; collider = walkable deck + parapets",
                   render_kw=dict(pitch=12, yaw=-35, ground=False), figure=(-L / 2 + 1.0, -width / 2 - 1.0))


def ruin_tower(asset_id="Ruin_Tower", seed=131, W=4.0, H=7.0):
    """Crumbling square watch-tower, W x W m, flat walkable top at EXACTLY H. The -Y face is covered
    by a climbable vine lattice (sockets on that face); broken parapet stubs stand on the other three
    edges only, so the climb tops out onto open floor. Missing facing blocks, quoins, a blocked
    doorway at the back, arrow slits and fallen blocks at the foot."""
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    h2 = W / 2
    # masonry core (world-aligned block texture: courses run continuously round the corners)
    core = C.bm_box((W, W, H), center=(0, 0, H / 2 - 0.1))          # z -0.1 .. H-0.1 (under the floor slabs)
    C.box_uv(core, EM.metres("M_StoneBlocks"), (0.0, 0.0))
    b.add(core, "M_StoneBlocks", uv="keep", smooth=False, tint=lambda co: (0.95 - 0.12 * max(0, 1 - co.z / 1.5),
                                                                              0.93 - 0.06 * max(0, 1 - co.z / 1.5),
                                                                              0.88 - 0.14 * max(0, 1 - co.z / 1.5)),
          max_edge=0.8)
    # top floor: flagstones, top face exactly at H
    for i in range(2):
        for j in range(2):
            fw = (W - 0.26) / 2                       # floor sits inside the cornice ring (no coplanar overlap)
            bm = C.bm_box((fw - 0.02, fw - 0.02, 0.14), bevel=0.02, segs=1)
            top_vs = [v for v in bm.verts if v.co.z > 0.069]
            for v in bm.verts:
                v.co.x += noise.noise(v.co * 3 + V((i, j, 0))) * 0.006
            C.box_uv(bm, 2.0, (rnd.random(), rnd.random()))
            C.transform(bm, loc=(-fw / 2 + fw * i, -fw / 2 + fw * j, H - 0.07))
            for v in top_vs:
                v.co.z = H
            b.add(bm, "M_StoneFloor", uv="keep", smooth=30, tint=A.jitter_tint(0.06))
    # quoins: alternating long/short corner stones, proud 4 cm
    for cx in (-1, 1):
        for cy in (-1, 1):
            z = 0.15
            k = 0
            while z < H - 0.55:
                hh = 0.5
                long_x = (k + (cx * cy > 0)) % 2 == 0
                sx, sy = (0.95, 0.55) if long_x else (0.55, 0.95)
                if rnd.random() < 0.07 and z > 2.0:
                    z += hh
                    k += 1
                    continue                   # a missing quoin
                block(b, (cx * (h2 - sx / 2 + 0.04), cy * (h2 - sy / 2 + 0.04), z + hh / 2), (sx, sy, hh - 0.025),
                      seed=rnd.randint(0, 9999), chip=0.03, moss=False)
                z += hh
                k += 1
    # plinth course and a string course at mid-height (all four faces)
    for z, hh, proud in ((0.0, 0.45, 0.12), (H * 0.52, 0.28, 0.07)):
        for side in range(4):
            a = side * math.pi / 2
            n = V((math.sin(a), -math.cos(a), 0))
            t = V((math.cos(a), math.sin(a), 0))
            lim = h2 + proud if side % 2 == 0 else h2 - 0.1      # +-X courses butt into the +-Y ones at the corners
            x = -lim
            while x < lim - 0.05:
                L = min(rnd.uniform(0.7, 1.2), lim - x)
                c = n * (h2 + proud / 2 - 0.05) + t * (x + L / 2) + V((0, 0, z + hh / 2))
                block(b, c, (L - 0.02, proud + 0.1, hh - 0.02), rot=(0, 0, a), seed=rnd.randint(0, 9999), chip=0.025,
                      moss=z < 0.1)
                x += L
    # cornice course just under the top, on all four faces, top flush with H
    for side in range(4):
        a = side * math.pi / 2
        n = V((math.sin(a), -math.cos(a), 0))
        t = V((math.cos(a), math.sin(a), 0))
        lim = h2 + 0.17 if side % 2 == 0 else h2 - 0.13
        x = -lim
        while x < lim - 0.05:
            L = min(rnd.uniform(0.8, 1.2), lim - x)
            c = n * (h2 + 0.02) + t * (x + L / 2) + V((0, 0, H - 0.2))
            bm = C.bm_box((L - 0.02, 0.3, 0.4), bevel=0.04, segs=2)
            top_vs = [v for v in bm.verts if v.co.z > 0.199]
            off = V((rnd.random() * 9, rnd.random() * 9, 0))
            for v in bm.verts:
                v.co += noise.noise_vector(v.co * 2.2 + off) * 0.02
            C.box_uv(bm, EM.metres("M_StoneWarm"), (rnd.random(), rnd.random()))
            C.transform(bm, loc=c, rot=(0, 0, a))
            for v in bm.verts:
                v.co.z = min(v.co.z, H)
            for v in top_vs:
                v.co.z = H
            b.add(bm, "M_StoneWarm", uv="keep", smooth=35, tint=A.jitter_tint(0.08))
            x += L
    # missing facing blocks (dark recesses) + arrow slits on the side and back faces
    for side, (u, z, w_, h_) in ((1, (-0.6, 3.3, 0.18, 0.9)), (1, (0.7, 5.4, 0.18, 0.8)), (2, (0.3, 4.4, 0.18, 0.9)),
                                 (3, (-0.4, 2.9, 0.18, 0.9)), (3, (0.5, 5.6, 0.18, 0.7))):
        a = side * math.pi / 2
        n = V((math.sin(a), -math.cos(a), 0))
        t = V((math.cos(a), math.sin(a), 0))
        slit = C.bm_box((w_, 0.06, h_), center=(0, 0, 0))
        C.transform(slit, loc=n * (h2 + 0.002) + t * u + V((0, 0, z)), rot=(0, 0, a))
        b.add(slit, "M_StoneBlocks", smooth=False, tint=(0.08, 0.07, 0.06), ao=False)
        for sgn in (-1, 1):   # lintel + sill stones
            block(b, n * (h2 + 0.03) + t * u + V((0, 0, z + sgn * (h_ / 2 + 0.1))), (0.6, 0.12, 0.2), rot=(0, 0, a),
                  seed=rnd.randint(0, 999), chip=0.015, moss=False)
    for side, u, z in ((1, 0.9, 1.6), (2, -1.1, 3.9), (3, 1.0, 4.6), (2, 0.8, 6.1)):
        a = side * math.pi / 2
        n = V((math.sin(a), -math.cos(a), 0))
        t = V((math.cos(a), math.sin(a), 0))
        hole = C.bm_box((0.7, 0.08, 0.38), center=(0, 0, 0))
        C.transform(hole, loc=n * (h2 - 0.03) + t * u + V((0, 0, z)), rot=(0, 0, a))
        b.add(hole, "M_StoneBlocks", smooth=False, tint=(0.25, 0.23, 0.2))
        for sgn in (-1, 1):       # the neighbours of a missing block stand slightly proud
            block(b, n * (h2 + 0.02) + t * (u + sgn * 0.75) + V((0, 0, z)), (0.75, 0.1, 0.38), rot=(0, 0, a),
                  seed=rnd.randint(0, 999), chip=0.02, moss=False)
    # blocked doorway at the back (+Y face): arched frame + rubble fill
    n = V((0, 1, 0))
    for sx in (-1, 1):
        for k in range(4):
            block(b, (sx * 0.75, h2 + 0.06, 0.45 + k * 0.45 + 0.22), (0.34, 0.16, 0.43), seed=rnd.randint(0, 999), chip=0.02, moss=False)
    arch_blocks(b, rnd, 0, 1.2, 2.25, 0.16, 0.3, 7, y=h2 + 0.06)
    for k in range(9):
        block(b, (rnd.uniform(-0.5, 0.5), h2 + 0.02, 0.6 + k * 0.2), (rnd.uniform(0.3, 0.45), 0.08, 0.2),
              rot=(0, rnd.uniform(-0.3, 0.3), 0), seed=rnd.randint(0, 999), chip=0.03, moss=False)
    # broken parapet stubs on the +X, -X and +Y edges (never on the -Y climb edge)
    stubs = [((h2 - 0.25, 1.2), (0.5, 1.1), 0.75), ((h2 - 0.25, -0.6), (0.5, 0.8), 0.45), ((-h2 + 0.25, 0.9), (0.5, 1.5), 0.9),
             ((0.3, h2 - 0.25), (1.6, 0.5), 0.55), ((-1.4, h2 - 0.25), (1.0, 0.5), 0.35), ((h2 - 0.3, h2 - 0.3), (0.6, 0.6), 1.05)]
    cols_extra = []
    for i, ((x, y), (sx, sy), hh) in enumerate(stubs):
        zc = H
        while zc < H + hh - 0.05:
            ch = min(0.32, H + hh - zc)
            block(b, (x + rnd.uniform(-0.02, 0.02), y + rnd.uniform(-0.02, 0.02), zc + ch / 2), (sx, sy, ch - 0.02),
                  rot=(0, 0, rnd.uniform(-0.04, 0.04)), seed=rnd.randint(0, 9999), chip=0.04)
            zc += ch
        cols_extra.append(C.collider_box((sx, sy, hh), (x, y, H + hh / 2), f"collider_parapet_{i}"))
    # rubble: fallen blocks and a broken quoin at the foot (clear of the climb face's centre)
    for k in range(7):
        a = rnd.uniform(0, math.tau)
        d = V((math.cos(a), math.sin(a), 0))
        p = d * rnd.uniform(h2 + 0.5, h2 + 1.6)
        if p.y < -h2 and abs(p.x) < 1.6:
            continue
        block(b, (p.x, p.y, 0.16), (rnd.uniform(0.4, 0.8), rnd.uniform(0.3, 0.5), 0.32),
              rot=(rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), rnd.uniform(0, 3)), seed=rnd.randint(0, 999), chip=0.05)
    # --- climbable vine face (-Y): vine mat + woody stems lattice, climb area x -1.6..1.6, z 0..H
    fy = -h2 - 0.18             # clear of the plinth / string / cornice courses
    mat_ = bmesh.new()
    uvl = mat_.loops.layers.uv.verify()
    nx, nz = 4, 12
    rows = []
    for j in range(nz + 1):
        z = 0.05 + (H - 0.05) * j / nz
        rows.append([mat_.verts.new((-1.75 + 3.5 * i / nx, fy - 0.04 * math.sin(i * 1.7 + j), z)) for i in range(nx + 1)])
    for j in range(nz):
        for i in range(nx):
            f = mat_.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
            for loop in f.loops:
                co = loop.vert.co
                loop[uvl].uv = ((co.x + 1.75) / 1.75, co.z / 1.75)
    b.add(mat_, "M_Vines", uv="keep", wind=lambda co: (0.08, 0.5, 0.15), normal_fn=lambda co: (0, -1, 0), normal_blend=0.8)
    um = EM.metres("M_RootBark")
    for k in range(5):
        x = -1.6 + k * 0.8
        pts = [V((x + math.sin(j * 0.8 + k) * 0.22, fy - 0.06, min(H - 0.06, 0.0 + j * 0.62))) for j in range(12)]
        b.add(C.bm_tube(C.smooth_path(pts, sub=2), 0.075, segs=6, uv_metres=um, rough=0.12, seed=k, cap_start=False),
              "M_RootBark", uv="keep", smooth=True)
    for j in range(8):
        z = 0.55 + j * 0.82
        pts = [V((-1.8 + 3.6 * i / 6, fy - 0.1, z + math.sin(i + j) * 0.1)) for i in range(7)]
        b.add(C.bm_tube(C.smooth_path(pts, sub=2), 0.05, segs=6, uv_metres=um, rough=0.1, seed=20 + j), "M_RootBark", uv="keep",
              smooth=True)
    # vines spilling over the climb edge onto the top floor's lip (so the top reads as part of the climb)
    for k in range(4):
        x = -1.4 + k * 0.95
        pts = [V((x, fy - 0.06, H - 0.4)), V((x, -h2 - 0.04, H + 0.03)), V((x + 0.1, -h2 + 0.35, H + 0.02))]
        b.add(C.bm_tube(pts, [0.06, 0.05, 0.02], segs=6, uv_metres=um, tip_point=True, cap_start=False), "M_RootBark", uv="keep",
              smooth=True)
    # trailing ivy down the other corners (cards)
    for k, (x, y, nrm) in enumerate(((h2 + 0.05, 1.3, (1, 0, 0)), (-h2 - 0.05, -0.9, (-1, 0, 0)), (-0.8, h2 + 0.05, (0, 1, 0)))):
        top = V((x, y, H - 0.1))
        side = V(nrm).cross(V((0, 0, 1)))
        strip = P.bm_strip([top, top - V((0, 0, 1.5)), top - V((0, 0, 3.2))], [0.9, 0.8, 0.5], (0, 0, 1, 1), side=side)
        b.add(strip, "M_Vines", uv="keep", wind=lambda co: (0.12, 0.4, 0.2), normal_fn=lambda co, n_=nrm: n_, normal_blend=0.7)
    ob = b.build(ao_dist=1.0, ao_samples=14)
    C.socket("socket_climb_bottom", (0, -h2 - 0.5, 0.0), ob)
    C.socket("socket_climb_top", (0, -h2 + 0.3, H), ob)
    cols = [C.collider_box((W, W, H), (0, 0, H / 2), "collider")] + cols_extra
    C.finish_asset([ob] + cols, CAT, asset_id,
                   notes=f"crumbling square ruin tower {W} x {W} m (plinth course 0.12 m proud), flat walkable top at exactly z={H} "
                         "(flagstones); CLIMBABLE vine lattice on the -Y face (climb area x -1.6..1.6, z 0..7, vine mat 0.18 m in front of the face): "
                         "socket_climb_bottom (in front of the face at the ground) / socket_climb_top (on the top, 0.3 m in from "
                         "the -Y edge); the -Y edge is open (no parapet). collider = 4 x 4 x 7 box; collider_parapet_0..5 = broken "
                         "parapet stubs on the +X/-X/+Y edges (0.35-1.05 m tall)",
                   render_kw=dict(pitch=12, yaw=-30), figure=(1.2, -h2 - 1.4))


def standing_stone(asset_id, seed, h=3.2, glow=False):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    bm = C.bm_rock(1.0, seed=seed, scale=(0.55 * h / 3, 0.35 * h / 3, h / 2), subd=4, facets=9, facet_depth=0.12, roughness=0.12,
                   sink=0.05)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromBMesh(bm)
    b.add(bm, "M_Stone", smooth=40, moss=(0.35, 0.8, seed, "M_Moss", 0.4), tint=A.jitter_tint(0.06))
    # carved spiral + rune marks on the -Y face (raised strips), projected onto the stone surface
    for k in range(5 if glow else 3):
        g = rune_strip(rnd, 0.22)
        C.transform(g, loc=(rnd.uniform(-0.2, 0.2), -0.35 * h / 3 * 0.95 - 0.02, h * (0.3 + 0.12 * k)), rot=(math.pi / 2, 0, 0))
        for i, f in enumerate(g.faces):
            for v in f.verts:
                hit, nrm, _, _ = tree.ray_cast(V((v.co.x, -h * 2, v.co.z)), V((0, 1, 0)), h * 4)
                if hit is not None:
                    v.co = hit - V((0, 1, 0)) * (0.006 + 0.0015 * i)
        b.add(g, "M_SpiritGlow" if glow else "M_StoneWarm", smooth=False, ao=not glow)
    ob = b.build(ao_dist=0.8)
    col = C.collider_hull([ob], shrink=0.02)
    C.finish_asset([ob, col], CAT, asset_id, notes=f"standing stone {h} m" + ("; glowing runes on the -Y face (waystone)" if glow else ""),
                   render_kw=dict(pitch=12), figure=(1.0, -1.0))


def rune_strip(rnd, s):
    bm = bmesh.new()
    for i in range(rnd.randint(2, 3)):
        x0, y0 = rnd.uniform(-1, 1) * s * 0.5, rnd.uniform(-1, 1) * s
        x1, y1 = rnd.uniform(-1, 1) * s * 0.5, rnd.uniform(-1, 1) * s
        if i == 0:
            x0, y0, x1, y1 = 0, -s, 0, s
        d = V((x1 - x0, y1 - y0, 0))
        if d.length < 1e-3:
            continue
        nrm = V((-d.y, d.x, 0)).normalized() * s * 0.08
        vs = [bm.verts.new(V((x0, y0, 0)) + nrm), bm.verts.new(V((x1, y1, 0)) + nrm), bm.verts.new(V((x1, y1, 0)) - nrm),
              bm.verts.new(V((x0, y0, 0)) - nrm)]
        f = bm.faces.new(vs)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    return bm


def field_signpost(asset_id="Signpost_Field"):
    A.seed(97)
    rnd = random.Random(97)
    b = C.Builder(asset_id)
    A.post(b, (0, 0, 0), 2.5, 0.09, "M_WoodDark", 0.03)
    for k, (ang, L) in enumerate(((0.2, 1.0), (math.pi - 0.3, 0.9), (1.8, 0.8))):
        z = 2.15 - k * 0.36
        d = V((math.cos(ang), math.sin(ang), 0))
        A.plank(b, d * 0.08 + V((0, 0, z)), d * (0.08 + L) + V((0, 0, z)), 0.24, 0.04, "M_Wood", up=d.cross(V((0, 0, 1))))
    A.gable_roof(b, -0.25, 0.25, -0.25, 0.25, 2.5, 0.25, mat="M_Shingles", thick=0.06, overhang=0.12, sag=0.0)
    for k in range(3):  # stones around the foot
        st = C.bm_rock(1.0, seed=k, scale=(0.25, 0.2, 0.15), subd=2, facets=5)
        C.transform(st, loc=(math.cos(k * 2.1) * 0.3, math.sin(k * 2.1) * 0.3, 0))
        b.add(st, "M_Rock", smooth=35)
    ob = b.build(ao_dist=0.5)
    col = C.collider_box((0.25, 0.25, 2.5), (0, 0, 1.25))
    C.finish_asset([ob, col], CAT, asset_id, notes="field signpost 2.8 m with three arrow boards and a little shingle cap",
                   render_kw=dict(pitch=10), figure=(1.0, -0.8))


def paving(asset_id="Ruin_Paving", s=6.0, seed=101):
    rnd = random.Random(seed)
    A.seed(seed)
    b = C.Builder(asset_id)
    n = 6
    for i in range(n):
        for j in range(n):
            if rnd.random() < 0.18:
                continue
            x = -s / 2 + s * (i + 0.5) / n + rnd.uniform(-0.05, 0.05)
            y = -s / 2 + s * (j + 0.5) / n + rnd.uniform(-0.05, 0.05)
            d = math.hypot(x, y) / (s / 2)
            if d > 1.05 and rnd.random() < 0.6:
                continue
            block(b, (x, y, -0.06 + rnd.uniform(-0.03, 0.04)), (s / n - 0.05, s / n - 0.05, 0.2),
                  rot=(rnd.uniform(-0.04, 0.04), rnd.uniform(-0.04, 0.04), rnd.uniform(-0.05, 0.05)), mat="M_StoneFloor",
                  seed=rnd.randint(0, 9999), chip=0.02, moss=False)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((s, s, 0.1), (0, 0, -0.01))
    C.finish_asset([ob, col], CAT, asset_id, notes=f"ruined flagstone paving ~{s} m square, top ~z=0.04 (lay over terrain)",
                   render_kw=dict(pitch=35))


ASSETS = {
    "Ruin_Arch_A": lambda: ruin_arch("Ruin_Arch_A", 1),
    "Ruin_Arch_B": lambda: ruin_arch("Ruin_Arch_B", 2, broken=True),
    "Ruin_Wall_A": lambda: ruin_wall("Ruin_Wall_A", 3, 5.0, 2.6),
    "Ruin_Wall_B": lambda: ruin_wall("Ruin_Wall_B", 4, 3.5, 1.8),
    "Ruin_Wall_C": lambda: ruin_wall("Ruin_Wall_C", 5, 6.0, 3.2, 0.8),
    "Pillar_A": lambda: pillar("Pillar_A", 11, 4.2),
    "Pillar_Broken_A": lambda: pillar("Pillar_Broken_A", 12, 4.2, broken_h=2.4),
    "Pillar_Broken_B": lambda: pillar("Pillar_Broken_B", 13, 4.2, broken_h=1.3),
    "StoneBridge": lambda: stone_bridge(),
    "StandingStone_A": lambda: standing_stone("StandingStone_A", 21, 3.2),
    "StandingStone_B": lambda: standing_stone("StandingStone_B", 22, 4.2),
    "StandingStone_C": lambda: standing_stone("StandingStone_C", 23, 2.4),
    "Waystone": lambda: standing_stone("Waystone", 24, 2.8, glow=True),
    "Signpost_Field": lambda: field_signpost(),
    "Ruin_Paving": lambda: paving(),
    "Ruin_Tower": lambda: ruin_tower(),
}


def main():
    import build_field_props as FP  # noqa: E402   (field dressing: fences, shrine, dead tree, cart, haycock, boulder, cairn, lantern)
    ALL = dict(ASSETS)
    ALL.update(FP.ASSETS)
    want = C.args() or list(ALL)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ALL[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=5, cell=300)


if __name__ == "__main__":
    main()
