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
    while z < h:
        x = -L / 2 + (0.3 if row % 2 else 0)
        while x < L / 2 - 0.1:
            bl = rnd.uniform(0.6, 1.1)
            x1 = min(L / 2, x + bl)
            xm = (x + x1) / 2
            top = prof[min(8, int((xm + L / 2) / L * 8 + 0.5))]
            if z + course * 0.5 < top and rnd.random() > 0.04:
                block(b, (xm, rnd.uniform(-0.03, 0.03), z + course / 2), (x1 - x - 0.03, t * rnd.uniform(0.92, 1.0), course - 0.02),
                      rot=(0, 0, rnd.uniform(-0.03, 0.03)), seed=rnd.randint(0, 9999))
            x = x1 + 0.01
        z += course
        row += 1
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


def stone_bridge(asset_id="StoneBridge", span=12.0, width=3.6, rise=3.6):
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
        rows.append([vault.verts.new((math.cos(a) * R, y, spring + math.sin(a) * rise)) for y in (-width / 2 + 0.6, width / 2 - 0.6)])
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


def standing_stone(asset_id, seed, h=3.2, glow=False):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    bm = C.bm_rock(1.0, seed=seed, scale=(0.55 * h / 3, 0.35 * h / 3, h / 2), subd=4, facets=9, facet_depth=0.12, roughness=0.12,
                   sink=0.05)
    b.add(bm, "M_Stone", smooth=40, moss=(0.35, 0.8, seed, "M_Moss", 0.4), tint=A.jitter_tint(0.06))
    # carved spiral + rune marks on the -Y face (raised strips)
    for k in range(5 if glow else 3):
        g = rune_strip(rnd, 0.22)
        C.transform(g, loc=(rnd.uniform(-0.2, 0.2), -0.35 * h / 3 * 0.95 - 0.02, h * (0.3 + 0.12 * k)), rot=(math.pi / 2, 0, 0))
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
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=5, cell=300)


if __name__ == "__main__":
    main()
