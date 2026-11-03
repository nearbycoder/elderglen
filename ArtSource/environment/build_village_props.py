"""Mossbrook village props (imported by build_village.py, which runs them).

Each prop faces -Y, pivot at the ground centre unless noted. Animated or interactive parts are
separate child objects named in the notes (pivot on the hinge / axle).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import Matrix  # noqa: E402

import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402
from build_village import barrel, crate, glimmer_bm, make_sockets, pot  # noqa: E402

V = C.V
CAT = "Village"


def done(objs, asset_id, notes, pitch=18, yaw=-32, figure=None, **kw):
    C.finish_asset(objs, CAT, asset_id, notes=notes, render_kw=dict(pitch=pitch, yaw=yaw, **kw), figure=figure)


def child(builder, parent, pivot):
    """Build `builder` as a child object of `parent` whose origin sits at `pivot`."""
    ob = builder.build(ao_dist=0.6)
    ob.data.transform(__import__("mathutils").Matrix.Translation(-V(pivot)))
    ob.location = V(pivot)
    ob.parent = parent
    return ob


# ----------------------------------------------------------------------------- simple props

def ladder(asset_id, h):
    A.seed(hash(asset_id) % 1000)
    b = C.Builder(asset_id)
    top = A.ladder(b, V((0, 0, 0)), h, facing=(0, -1, 0), lean=0.0)
    ob = b.build(ao=False)
    col = C.collider_box((0.6, 0.12, h), (0, 0, h / 2))
    done([ob, col], asset_id, f"vertical ladder {h} m (0.55 m wide); stand it against a wall on its +Y side; climb surface = -Y face",
         pitch=12, figure=(0.9, -0.6))


def barrel_prop(asset_id, r=0.3, h=0.85, seed=1):
    A.seed(seed)
    b = C.Builder(asset_id)
    barrel(b, V((0, 0, 0)), r, h)
    ob = b.build(ao_dist=0.4)
    col = C.collider_from_bm(C.bm_cyl(r, h, segs=10), "collider")
    done([ob, col], asset_id, f"barrel r {r} m, h {h} m (liftable/breakable prop)", pitch=22)


def crate_prop(asset_id, s=0.6, seed=2):
    A.seed(seed)
    b = C.Builder(asset_id)
    crate(b, V((0, 0, 0)), s)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((s, s, s), (0, 0, s / 2))
    done([ob, col], asset_id, f"crate {s} m cube (breakable/liftable)", pitch=22)


def pot_prop(asset_id, r, h, mat, seed, deco=True):
    A.seed(seed)
    b = C.Builder(asset_id)
    pot(b, V((0, 0, 0)), r, h, mat)
    if deco:  # painted band
        for z in (h * 0.42, h * 0.5):
            rr = r * (0.99 if z == h * 0.42 else 0.97) + 0.004
            pts = [V((math.cos(a) * rr, math.sin(a) * rr, z)) for a in [i * math.tau / 24 for i in range(25)]]
            b.add(C.bm_tube(pts, [0.008] * 25, segs=4, cap_start=False, cap_end=False, flat=0.3), "M_ClayDark", uv="box", smooth=True)
    ob = b.build(ao_dist=0.3)
    col = C.collider_from_bm(C.bm_cyl(r * 0.95, h, segs=10), "collider")
    done([ob, col], asset_id, f"breakable clay pot r {r} m, h {h} m (liftable; shatter VFX in Unity)", pitch=20)


def fence(asset_id, length=2.0, picket=False, seed=5):
    A.seed(seed)
    b = C.Builder(asset_id)
    for x in (-length / 2, length / 2):
        A.post(b, (x, 0, 0), 1.15, 0.07, "M_WoodDark", 0.03)
    if picket:
        A.beam(b, (-length / 2, 0.06, 0.35), (length / 2, 0.06, 0.35), 0.06)
        A.beam(b, (-length / 2, 0.06, 0.85), (length / 2, 0.06, 0.85), 0.06)
        n = int(length / 0.16)
        for i in range(n):
            x = -length / 2 + (i + 0.5) * length / n
            top = 1.0 + A.RND.uniform(-0.05, 0.05)
            A.plank(b, (x, 0.0, 0.05), (x, 0.0, top), 0.1, 0.025, "M_Wood", up=(0, -1, 0))
            tip = C.bm_hull([(x - 0.05, -0.012, top), (x + 0.05, -0.012, top), (x, -0.012, top + 0.07),
                             (x - 0.05, 0.012, top), (x + 0.05, 0.012, top), (x, 0.012, top + 0.07)])
            b.add(tip, "M_Wood", smooth=False)
    else:
        for z in (0.45, 0.9):
            A.log(b, (-length / 2 - 0.045, 0, z + A.RND.uniform(-0.03, 0.03)), (length / 2 + 0.045, 0, z + A.RND.uniform(-0.03, 0.03)),
                  0.045, "M_WoodDark", segs=6)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((length, 0.15, 1.1), (0, 0, 0.55))
    done([ob, col], asset_id, f"fence segment {length} m along X (posts at x=+-{length / 2})", figure=(0.5, -0.8))


def palisade(asset_id, length=4.0, h=3.4, seed=7):
    A.seed(seed)
    b = C.Builder(asset_id)
    n = int(length / 0.32)
    for i in range(n):
        x = -length / 2 + (i + 0.5) * length / n
        hh = h + A.RND.uniform(-0.2, 0.2)
        r = A.RND.uniform(0.14, 0.17)
        base = V((x, A.RND.uniform(-0.03, 0.03), -0.3))
        top = base + V((A.RND.uniform(-0.03, 0.03), 0, hh + 0.3))
        b.add(C.bm_tube([base, top], [r, r * 0.95], segs=8, cap_start=False, cap_end=False, uv_metres=EM.metres("M_BarkOak"),
                        rough=0.05, seed=i), "M_BarkOak", uv="keep", smooth=True, tint=A.jitter_tint(0.08))
        tip = C.bm_lathe([(r * 0.95, 0), (r * 0.5, 0.18), (0.01, 0.38)], segs=8, uv_metres=1.0, close_bottom=False)
        C.transform(tip, loc=top)
        b.add(tip, "M_WoodDark", uv="keep", smooth=30)
    for z in (0.8, 2.4):      # rails pressed against the back of the logs
        A.beam(b, (-length / 2, 0.19, z), (length / 2, 0.19, z), 0.13)
    ob = b.build(ao_dist=0.7)
    col = C.collider_box((length, 0.4, h), (0, 0, h / 2))
    done([ob, col], asset_id, f"sharpened log palisade {length} m along X, {h} m tall (village wall infill)", figure=(0.6, -1.0))


def signpost(asset_id, seed=11, arrows=3):
    A.seed(seed)
    b = C.Builder(asset_id)
    A.post(b, (0, 0, 0), 2.2, 0.075, "M_WoodDark", 0.02)
    rnd = random.Random(seed)
    for k in range(arrows):
        z = 1.95 - k * 0.32
        ang = rnd.uniform(-1.2, 1.2) + (math.pi if k % 2 else 0)
        d = V((math.cos(ang), math.sin(ang), 0))
        L = rnd.uniform(0.7, 0.9)
        p0 = d * 0.06 + V((0, 0, z))
        p1 = p0 + d * L
        A.plank(b, p0, p1, 0.2, 0.035, "M_Wood", up=d.cross(V((0, 0, 1))))
        tipb = C.bm_hull([p1 + V((0, 0, 0.1)), p1 - V((0, 0, 0.1)), p1 + d * 0.15,
                          p1 + V((0, 0, 0.1)) + d.cross(V((0, 0, 1))) * 0.018, p1 - V((0, 0, 0.1)) + d.cross(V((0, 0, 1))) * 0.018,
                          p1 + d * 0.15 + d.cross(V((0, 0, 1))) * 0.018,
                          p1 + V((0, 0, 0.1)) - d.cross(V((0, 0, 1))) * 0.018, p1 - V((0, 0, 0.1)) - d.cross(V((0, 0, 1))) * 0.018,
                          p1 + d * 0.15 - d.cross(V((0, 0, 1))) * 0.018])
        b.add(tipb, "M_Wood", smooth=False)
    b.add(C.bm_lathe([(0.1, 0), (0.12, 0.05), (0.0, 0.14)], segs=8, uv_metres=0.5), "M_Shingles", uv="keep", smooth=30)
    ob = b.build(ao_dist=0.4)
    ob.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0)))
    # cap on top of the post
    col = C.collider_box((0.2, 0.2, 2.2), (0, 0, 1.1))
    done([ob, col], asset_id, f"signpost 2.3 m with {arrows} arrow boards (text/icons are a decal in Unity if needed)", figure=(0.8, -0.6))


def lantern_post(asset_id="LanternPost", seed=13):
    A.seed(seed)
    b = C.Builder(asset_id)
    top = A.post(b, (0, 0, 0), 2.5, 0.08, "M_WoodDark", 0.0)
    arm = V((0, -0.55, 2.35))
    A.log(b, V((0, 0, 2.35)), arm, 0.035, "M_WoodDark", segs=6)
    A.log(b, V((0, 0, 1.95)), V((0, -0.35, 2.35)), 0.025, "M_WoodDark", segs=6)
    c = A.lantern(b, arm - V((0, 0, 0.03)), 1.0)
    st = C.bm_rock(1.0, seed=seed, scale=(0.3, 0.3, 0.15), subd=2, facets=5)
    b.add(st, "M_Stone", smooth=35)
    ob = b.build(ao_dist=0.5)
    C.socket("socket_light", c, ob)
    col = C.collider_box((0.2, 0.2, 2.5), (0, 0, 1.25))
    done([ob, col], asset_id, "lantern post 2.6 m; lantern hangs on the -Y arm; socket_light at the flame", figure=(0.8, -0.6))


def lantern_hanging(asset_id="Lantern_Hanging"):
    A.seed(17)
    b = C.Builder(asset_id)
    c = A.lantern(b, V((0, 0, 0.6)), 1.0)
    b.add(C.bm_tube([V((0, 0, 0.6)), V((0, 0, 0.75))], [0.012, 0.012], segs=5), "M_Iron", uv="box")
    pts = [V((0, 0, 0.75)) + V((math.cos(a) * 0.04, 0, math.sin(a) * 0.04 + 0.04)) for a in [i * math.tau / 10 for i in range(11)]]
    b.add(C.bm_tube(pts, [0.008] * 11, segs=4, cap_start=False, cap_end=False), "M_Iron", uv="box")
    ob = b.build(ao=False)
    C.socket("socket_light", c, ob)
    done([ob], asset_id, "hanging lantern: pivot at the floor below it; hook ring at z=0.8 (hang from beams/bridges); socket_light",
         pitch=10)


def water_wheel(asset_id="WaterWheel", R=1.7, w=0.9):
    """Undershot water-wheel. Child object `wheel` (pivot on the axle, rotates around X)."""
    A.seed(19)
    b = C.Builder(asset_id)
    axle_z = R + 0.2
    # frame: two A-frames either side (x = +-(w/2 + 0.35))
    for sx in (-1, 1):
        x = sx * (w / 2 + 0.35)
        A.log(b, (x, -1.1, -0.2), (x, 0, axle_z + 0.15), 0.1, "M_WoodDark", segs=7)
        A.log(b, (x, 1.1, -0.2), (x, 0, axle_z + 0.15), 0.1, "M_WoodDark", segs=7)
        A.beam(b, (x, -0.8, 0.5), (x, 0.8, 0.5), 0.1)
    # flume (trough) delivering water to the top of the wheel from +Y
    for k in range(6):
        y = 0.4 + k * 0.5
        A.plank(b, (-0.35, y, axle_z + R + 0.25), (0.35, y, axle_z + R + 0.25), 0.5, 0.05, "M_WoodDark") if False else None
    A.plank(b, (0, 0.2, axle_z + R + 0.3), (0, 3.2, axle_z + R + 0.45), 0.7, 0.05, "M_WoodDark", up=(0, 0, 1))
    for sx in (-1, 1):
        A.plank(b, (sx * 0.36, 0.2, axle_z + R + 0.42), (sx * 0.36, 3.2, axle_z + R + 0.57), 0.25, 0.04, "M_WoodDark",
                up=(1, 0, 0))
    for y in (1.2, 2.8):
        A.log(b, (0.4, y, -0.2), (0.4, y, axle_z + R + 0.3), 0.07, "M_WoodDark", segs=6)
        A.log(b, (-0.4, y, -0.2), (-0.4, y, axle_z + R + 0.3), 0.07, "M_WoodDark", segs=6)
    base = b.build(ao_dist=0.8)
    # wheel
    wb = C.Builder("wheel")
    axle = V((0, 0, axle_z))
    A.log(wb, axle - V((w / 2 + 0.5, 0, 0)), axle + V((w / 2 + 0.5, 0, 0)), 0.09, "M_WoodDark", segs=8)
    for sx in (-1, 1):
        x = sx * w / 2
        ring = [axle + V((x, math.cos(a) * R, math.sin(a) * R)) for a in [i * math.tau / 24 for i in range(25)]]
        wb.add(C.bm_tube(ring, [0.07] * 25, segs=6, cap_start=False, cap_end=False, uv_metres=1.5, uv_swap=True, flat=0.6),
               "M_WoodDark", uv="keep", smooth=True)
        for k in range(8):
            a = k / 8 * math.tau
            A.plank(wb, axle + V((x, 0, 0)), axle + V((x, math.cos(a) * R, math.sin(a) * R)), 0.1, 0.06, "M_Wood", up=(1, 0, 0))
    for k in range(16):  # paddles
        a = k / 16 * math.tau
        d = V((0, math.cos(a), math.sin(a)))
        p = axle + d * (R - 0.15)
        A.plank(wb, p - V((w / 2 + 0.05, 0, 0)), p + V((w / 2 + 0.05, 0, 0)), 0.42, 0.04, "M_Wood", up=d.cross(V((1, 0, 0))))
    wheel = child(wb, base, axle)
    col = C.collider_box((w + 1.0, 2.4, axle_z * 2), (0, 0, axle_z))
    done([base, col], asset_id, f"water-wheel: child `wheel` pivots on the axle at z={axle_z:.2f} and turns around X; "
                                f"wheel radius {R} m, {w} m wide; flume runs back along +Y at z~{axle_z + R + 0.35:.1f}; "
                                "base sits in the brook (water surface ~0.3 m)", figure=(1.6, -1.6))


def footbridge(asset_id="Footbridge", L=5.0, w=1.5, rise=0.55, seed=23, posts_every=2):
    """Arched plank bridge spanning X (-L/2..L/2). Deck top z=0 at the ends. Planks sit ON two
    curved stringers; rail posts stand on the stringers; collider = walkable deck surface."""
    A.seed(seed)
    b = C.Builder(asset_id)
    n = int(L / 0.18)
    pt = 0.05                                   # plank thickness

    def zc(t):                                  # deck top line
        return rise * math.sin(math.pi * t)
    for i in range(n):
        t = (i + 0.5) / n
        x = -L / 2 + L * t
        z = zc(t) - pt / 2 - 0.012
        A.plank(b, (x, -w / 2 - 0.03, z), (x, w / 2 + 0.03, z), 0.16, pt, "M_Wood", up=(-math.cos(math.pi * t) * rise * math.pi / L, 0, 1))
    sr = 0.09 if L <= 5.5 else 0.11             # stringer radius (flattened vertically to 0.6)
    ns = 12 if L <= 5.5 else 16
    for sy in (-1, 1):
        pts = [V((-L / 2 - 0.05 + (L + 0.1) * i / ns, sy * (w / 2 - 0.08), zc(i / ns) - pt - 0.012 - sr * 0.6 + 0.01)) for i in range(ns + 1)]
        b.add(C.bm_tube(pts, [sr] * (ns + 1), segs=8, uv_metres=1.5, uv_swap=True, flat=0.6), "M_WoodDark", uv="keep", smooth=True)
        rail = [V((p.x, sy * (w / 2 + 0.02), zc(i / ns) + 0.95)) for i, p in enumerate(pts)]
        for i in range(0, ns + 1, posts_every):
            A.log(b, V((pts[i].x, sy * (w / 2 + 0.02), pts[i].z - 0.08)), rail[i] + V((0, 0, 0.03)), 0.05, "M_WoodDark", segs=6)
        b.add(C.bm_tube(rail, [0.045] * (ns + 1), segs=6, uv_metres=1.5, uv_swap=True), "M_WoodDark", uv="keep", smooth=True)
        mid = [V((p.x, sy * (w / 2 + 0.02), zc(i / ns) + 0.48)) for i, p in enumerate(pts)]
        b.add(C.bm_tube(mid, [0.03] * (ns + 1), segs=5, uv_metres=1.5, uv_swap=True), "M_WoodDark", uv="keep", smooth=True)
    if L > 5.5:
        # cross-bracing under the crown so the longer span reads as supported
        for i in (ns // 3, ns // 2, 2 * ns // 3):
            t = i / ns
            x = -L / 2 + L * t
            z = zc(t) - pt - 0.012 - sr * 1.1
            A.beam(b, (x, -w / 2 + 0.02, z), (x, w / 2 - 0.02, z), 0.1)
    ob = b.build(ao_dist=0.6)
    deck = bmesh.new()
    rows = []
    for i in range(ns + 1):
        t = i / ns
        rows.append([deck.verts.new((-L / 2 + L * t, -w / 2, zc(t))), deck.verts.new((-L / 2 + L * t, w / 2, zc(t)))])
    for i in range(ns):
        deck.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
    col = C.collider_from_bm(deck, "collider")
    rails = C.collider_box((L, 0.12, 1.0), (0, -w / 2, rise + 0.5), "collider_rail_L")
    rails2 = C.collider_box((L, 0.12, 1.0), (0, w / 2, rise + 0.5), "collider_rail_R")
    done([ob, col, rails, rails2], asset_id, f"arched footbridge {L} m along X x {w} m; deck top z=0 at the ends (x=+-{L / 2}), rises {rise} m "
                                             "at the middle; collider = walkable deck surface (single-sided, faces up), collider_rail_L/R",
         figure=(0.5, -1.6))


def rope_bridge(asset_id="RopeBridge_6m", L=6.0, w=1.2, sag=0.45):
    """Rope bridge segment spanning X from -L/2 to +L/2, deck ends at z=0, posts at both ends."""
    A.seed(29)
    b = C.Builder(asset_id)
    n = int(L / 0.22)
    pts_c = A.catenary((-L / 2, 0, 0), (L / 2, 0, 0), sag, n)
    for i in range(1, n):
        p = pts_c[i]
        A.plank(b, p + V((0, -w / 2, -0.03)), p + V((0, w / 2, -0.03)), 0.17, 0.045, "M_Wood", up=(0, 0, 1))
    for sy in (-1, 1):
        A.rope(b, (-L / 2, sy * (w / 2 - 0.08), -0.06), (L / 2, sy * (w / 2 - 0.08), -0.06), sag, 0.025, n)
        hand = A.rope(b, (-L / 2, sy * (w / 2 + 0.02), 1.05), (L / 2, sy * (w / 2 + 0.02), 1.05), sag * 0.8, 0.028, n)
        low = A.catenary((-L / 2, sy * (w / 2 - 0.08), -0.06), (L / 2, sy * (w / 2 - 0.08), -0.06), sag, n)
        for i in range(2, n - 1, 3):
            A.rope(b, low[i], hand[i], 0.0, 0.012, 2)
        for x in (-L / 2, L / 2):
            A.post(b, (x + (0.12 if x < 0 else -0.12) * 0, sy * (w / 2 + 0.05), -0.4), 1.6, 0.08, "M_WoodDark", 0.02)
    ob = b.build(ao_dist=0.5)
    deck = bmesh.new()
    rows = [[deck.verts.new(p + V((0, -w / 2, 0))), deck.verts.new(p + V((0, w / 2, 0)))] for p in pts_c]
    for i in range(n):
        deck.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
    col = C.collider_from_bm(deck, "collider")
    done([ob, col], asset_id, f"rope bridge segment {L} m along X, {w} m wide, sags {sag} m; deck ends at z=0 (attach to platforms); "
                              "collider = deck surface; chain segments end to end", pitch=22, figure=(0, -1.5))


def deck_platform(asset_id="Deck_Platform", s=4.0, h=2.6):
    A.seed(31)
    b = C.Builder(asset_id)
    for x in (-s / 2 + 0.2, s / 2 - 0.2):
        for y in (-s / 2 + 0.2, s / 2 - 0.2):
            A.post(b, (x, y, 0), h, 0.12, "M_WoodDark", 0.03)
            st = C.bm_rock(1.0, seed=int(x * 10 + y), scale=(0.28, 0.28, 0.16), subd=2, facets=5)
            C.transform(st, loc=(x, y, 0))
            b.add(st, "M_Stone", smooth=35)
    for x in (-s / 2 + 0.2, s / 2 - 0.2):
        A.beam(b, (x, -s / 2 + 0.2, 0.5), (x, s / 2 - 0.2, h - 0.4), 0.09)
    A.deck(b, -s / 2, s / 2, -s / 2, s / 2, h, along="x")
    A.railing(b, [(-s / 2 + 0.08, -s / 2 + 0.08, h), (-s / 2 + 0.08, s / 2 - 0.08, h), (s / 2 - 0.08, s / 2 - 0.08, h),
                  (s / 2 - 0.08, -s / 2 + 0.08, h)], 0.95)
    A.ladder(b, V((0, -s / 2 - 0.55, 0)), h + 0.1, facing=(0, -1, 0), lean=0.2)
    ob = b.build(ao_dist=0.8)
    cols = [C.collider_box((s, s, 0.2), (0, 0, h - 0.1)),
            C.collider_box((0.1, s, 1.0), (-s / 2 + 0.08, 0, h + 0.5), "collider_rail_W"),
            C.collider_box((0.1, s, 1.0), (s / 2 - 0.08, 0, h + 0.5), "collider_rail_E"),
            C.collider_box((s, 0.1, 1.0), (0, s / 2 - 0.08, h + 0.5), "collider_rail_N")]
    done([ob] + cols, asset_id, f"raised deck {s} x {s} m at {h} m on posts, railing on 3 sides, open front (-Y) with a ladder at y={-s / 2 - 0.55:.2f}; "
                                "attach rope bridges to the open sides by removing rails in Unity if needed", figure=(1.5, -3.2))


def walkway(asset_id="Deck_Walkway_4m", L=4.0, w=1.5):
    A.seed(37)
    b = C.Builder(asset_id)
    A.deck(b, -L / 2, L / 2, -w / 2, w / 2, 0.0, along="y", frame=True)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((L, w, 0.1), (0, 0, -0.05))
    done([ob, col], asset_id, f"plank walkway {L} m (X) x {w} m, top at z=0 (pivot), joists below", pitch=30)


def village_gate(asset_id="VillageGate", opening=3.6, h=4.6):
    """Big log gateposts with a roofed carved lintel and double doors. Children `door_L` / `door_R`
    pivot on their hinge posts (rotate around Z; open inwards to +Y)."""
    A.seed(41)
    b = C.Builder(asset_id)
    px = opening / 2 + 0.3
    for sx in (-1, 1):
        b.add(C.bm_tube([V((sx * px, 0, -0.5)), V((sx * px, 0, h * 0.5)), V((sx * px, 0, h))], [0.36, 0.33, 0.3], segs=12,
                        uv_metres=EM.metres("M_BarkOak"), rough=0.06, seed=sx + 3), "M_BarkOak", uv="keep", smooth=True)
        st = C.bm_rock(1.0, seed=sx + 7, scale=(0.6, 0.6, 0.35), subd=3, facets=7)
        C.transform(st, loc=(sx * px, 0, 0))
        b.add(st, "M_Stone", smooth=35, moss=(0.6, 0.8, sx, "M_Moss", 0.3))
        # carved band rings
        for z in (1.1, 3.4):
            ring = [V((sx * px + math.cos(a) * 0.36, math.sin(a) * 0.36, z)) for a in [i * math.tau / 16 for i in range(17)]]
            b.add(C.bm_tube(ring, [0.04] * 17, segs=5, cap_start=False, cap_end=False), "M_Rope", uv="box", smooth=True)
    # lintel beams and roof
    A.beam(b, (-px - 0.6, 0, h - 0.25), (px + 0.6, 0, h - 0.25), 0.34, "M_WoodDark", bevel=0.04)
    A.beam(b, (-px + 0.3, -0.05, h - 0.85), (px - 0.3, -0.05, h - 0.85), 0.22, "M_Wood", bevel=0.03)
    A.gable_roof(b, -px - 0.8, px + 0.8, -0.55, 0.55, h - 0.05, 0.7, mat="M_Shingles", thick=0.14, overhang=0.25, sag=0.05)
    # antler crest on the lintel (Warden motif)
    top = V((0, -0.2, h + 0.2))
    for s in (-1, 1):
        pts = [top + V((s * 0.1, 0, 0)), top + V((s * 0.5, 0, 0.35)), top + V((s * 0.8, 0, 0.8)), top + V((s * 0.75, 0, 1.15))]
        b.add(C.bm_tube(pts, [0.08, 0.06, 0.045, 0.015], segs=7, uv_metres=0.6, tip_point=True, uv_swap=True), "M_Wood", uv="keep")
        for t, ln in ((1, 0.35), (2, 0.3)):
            p = pts[t]
            b.add(C.bm_tube([p, p + V((s * 0.2, 0, ln))], [0.04, 0.012], segs=6, tip_point=True, uv_swap=True), "M_Wood", uv="keep")
    lights = []
    for sx in (-1, 1):
        arm = V((sx * (px + 0.1), -0.75, h - 1.0))
        A.log(b, V((sx * px, -0.3, h - 1.0)), arm, 0.03, "M_Iron", segs=5)
        lights.append(A.lantern(b, arm - V((0, 0, 0.02)), 0.9))
    base = b.build(ao_dist=1.0)
    make_sockets(base, lights)
    # doors
    dw = opening / 2
    dh = h - 1.15
    for side, sx in (("door_L", -1), ("door_R", 1)):
        db = C.Builder(side)
        hinge = V((sx * (px - 0.36), 0.05, 0))
        n = 7
        for i in range(n):
            x = sx * (px - 0.36) - sx * (dw * (i + 0.5) / n)
            top_ = dh - 0.25 + 0.25 * math.sin(math.pi * (abs(x) / (px - 0.36)))
            A.plank(db, (x, 0.05, 0.05), (x, 0.05, top_), dw / n - 0.01, 0.08, "M_Wood", up=(0, -1, 0))
        for z in (0.6, dh * 0.5, dh - 0.6):
            A.plank(db, (sx * (px - 0.4), -0.02, z), (sx * (px - 0.36 - dw + 0.08), -0.02, z), 0.16, 0.06, "M_WoodDark", up=(0, -1, 0))
            A.iron_strap(db, (sx * (px - 0.38), -0.06, z), (sx * (px - 0.36 - dw * 0.55), -0.06, z), 0.07)
        A.plank(db, (sx * (px - 0.45), -0.03, 0.6), (sx * (px - 0.36 - dw + 0.1), -0.03, dh * 0.5), 0.14, 0.05, "M_WoodDark", up=(0, -1, 0))
        child(db, base, hinge)
    cols = [C.collider_box((0.8, 0.8, h), (-px, 0, h / 2), "collider_post_L"),
            C.collider_box((0.8, 0.8, h), (px, 0, h / 2), "collider_post_R"),
            C.collider_box((opening, 0.2, dh), (0, 0.05, dh / 2), "collider_doors")]
    done([base] + cols, asset_id, f"village gate: opening {opening} m wide, {h} m to the lintel; children door_L/door_R pivot at their hinge "
                                  f"(x=+-{px - 0.36:.2f}, y=0.05), rotate around Z (open towards +Y = into the village? flip in Unity as needed); "
                                  "collider_doors = remove when open; lanterns socket_light/_1",
         pitch=10, yaw=-20, figure=(1.2, -2.0))


def well(asset_id="Well"):
    A.seed(43)
    b = C.Builder(asset_id)
    R = 0.85
    z = 0
    k = 0
    rnd = random.Random(43)
    while z < 0.85:
        sh = 0.2
        n = 12
        for j in range(n):
            a = (j + 0.5 * (k % 2)) / n * math.tau
            c = V((math.cos(a) * R, math.sin(a) * R, z + sh / 2))
            st = C.bm_rock(1.0, seed=rnd.randint(0, 9999), scale=(0.26, 0.17, sh * 0.55), subd=2, facets=6, facet_depth=0.15,
                           roughness=0.08, flat_bottom=False)
            C.transform(st, loc=c, rot=(0, 0, a + math.pi / 2))
            b.add(st, "M_Stone", smooth=35, tint=A.jitter_tint(0.1), moss=(0.7, 2.0, j + k, "M_Moss", 0.3))
        z += sh * 0.95
        k += 1
    rim = C.bm_lathe([(R + 0.15, z), (R + 0.17, z + 0.06), (R - 0.18, z + 0.08), (R - 0.2, z)], segs=24, uv_metres=2.0)
    b.add(rim, "M_Stone", uv="keep", smooth=40)
    water = bmesh.new()
    ring = [water.verts.new((math.cos(a) * (R - 0.15), math.sin(a) * (R - 0.15), 0.25)) for a in [i * math.tau / 20 for i in range(20)]]
    water.faces.new(ring)
    b.add(water, "M_WindowGlow" if False else "M_WoodDark", smooth=False, ao=False)
    for sx in (-1, 1):
        A.log(b, (sx * (R + 0.05), 0, 0.2), (sx * (R + 0.05), 0, 2.4), 0.08, "M_WoodDark", segs=7)
    A.gable_roof(b, -R - 0.35, R + 0.35, -0.75, 0.75, 2.2, 0.75, mat="M_Shingles", thick=0.12, overhang=0.15, sag=0.03)
    A.log(b, (-R - 0.25, 0, 1.55), (R + 0.35, 0, 1.55), 0.06, "M_WoodDark", segs=7)
    A.log(b, (R + 0.35, 0, 1.55), (R + 0.35, -0.3, 1.55), 0.025, "M_Iron", segs=5)
    A.log(b, (R + 0.35, -0.3, 1.55), (R + 0.35, -0.3, 1.3), 0.025, "M_Iron", segs=5)
    A.rope(b, (0.1, 0, 1.5), (0.1, 0, 1.05), 0.0, 0.015, 3)
    bk = C.bm_lathe([(0.12, 0), (0.14, 0.22), (0.13, 0.24), (0.11, 0.02)], segs=12, uv_metres=0.5, close_top=False)
    C.transform(bk, loc=(0.1, 0, 0.82))
    b.add(bk, "M_Wood", uv="keep", smooth=True)
    ob = b.build(ao_dist=0.8)
    col = C.collider_from_bm(C.bm_cyl(R + 0.2, 1.0, segs=12), "collider")
    done([ob, col], asset_id, "stone well (r 1 m, rim 0.9 m) with roof, crank and bucket", figure=(1.6, -1.2))


def laundry_line(asset_id="LaundryLine", L=5.0):
    A.seed(47)
    b = C.Builder(asset_id)
    for x in (-L / 2, L / 2):
        A.post(b, (x, 0, 0), 2.1, 0.06, "M_WoodDark", 0.04)
        A.log(b, (x, -0.35, 2.0), (x, 0.35, 2.0), 0.04, "M_WoodDark", segs=6)
    pts = A.rope(b, (-L / 2, 0, 1.98), (L / 2, 0, 1.98), 0.25, 0.012, 16)
    rnd = random.Random(47)
    mats = ["M_Cloth", "M_ClothBlue", "M_ClothRed", "M_Cloth", "M_ClothYellow", "M_ClothGreen"]
    i = 2
    k = 0
    while i < len(pts) - 3:
        p0, p1 = pts[i], pts[i + 2]
        w = (p1 - p0).length
        hh = rnd.uniform(0.5, 0.9)
        bm = bmesh.new()
        rows = []
        for j in range(5):
            t = j / 4
            sway = math.sin(t * 2.5 + k) * 0.06 * t
            rows.append([bm.verts.new(p0 + V((0, sway, -hh * t))), bm.verts.new(p1 + V((0, sway, -hh * t * rnd.uniform(0.9, 1.05))))])
        for j in range(4):
            bm.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
        bm.normal_update()
        b.add(bm, mats[k % len(mats)], smooth=True, wind=None)
        for p in (p0, p1):
            A.log(b, p + V((0, 0, 0.03)), p - V((0, 0, 0.06)), 0.012, "M_Wood", segs=4)
        i += 3
        k += 1
    ob = b.build(ao=False)
    done([ob], asset_id, f"laundry line {L} m along X with hanging cloths (cloth materials are double-sided)", figure=(0, -1.4))


def training_dummy(asset_id="TrainingDummy", seed=53):
    A.seed(seed)
    b = C.Builder(asset_id)
    A.post(b, (0, 0, 0), 1.75, 0.07, "M_WoodDark", 0.0)
    A.log(b, (-0.55, 0, 1.3), (0.55, 0, 1.3), 0.05, "M_WoodDark", segs=6)
    body = C.bm_sphere(1.0, (0, 0, 1.05), (0.28, 0.24, 0.42), subd=3)
    C.noise_displace(body, 0.03, 6.0, seed)
    b.add(body, "M_Thatch", smooth=True)
    sack = C.bm_sphere(1.0, (0, 0, 1.62), (0.17, 0.16, 0.19), subd=3)
    C.noise_displace(sack, 0.012, 8.0, seed + 1)
    b.add(sack, "M_Cloth", smooth=True, tint=(0.85, 0.75, 0.6))
    for z in (0.82, 1.25, 1.4):          # rope bindings hug the straw body
        sc_ = math.sqrt(max(0.0, 1 - ((z - 1.05) / 0.42) ** 2))
        ring = [V((math.cos(a) * (0.28 * sc_ + 0.006), math.sin(a) * (0.24 * sc_ + 0.006), z)) for a in [i * math.tau / 16 for i in range(17)]]
        b.add(C.bm_tube(ring, [0.018] * 17, segs=4, cap_start=False, cap_end=False), "M_Rope", uv="box", smooth=True)
    # painted target on the chest
    for r_, m in ((0.16, "M_ClothRed"), (0.11, "M_Cloth"), (0.05, "M_ClothRed")):
        disc = C.bm_cyl(r_, 0.01, segs=16, center=(0, 0, 0))
        C.transform(disc, loc=(0, -0.235 - (0.16 - r_) * 0.05, 1.12), rot=(math.pi / 2, 0, 0))
        b.add(disc, m, smooth=False)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((0.6, 0.5, 1.8), (0, 0, 0.9))
    done([ob, col], asset_id, "training dummy (1.8 m): straw body on a post with a target; Kit's swing_practice prop", figure=(0.8, -0.8))


def bunting(asset_id="Bunting_6m", L=6.0):
    A.seed(59)
    b = C.Builder(asset_id)
    pts = A.rope(b, (-L / 2, 0, 0), (L / 2, 0, 0), 0.45, 0.01, 24)
    cols = ["M_ClothRed", "M_ClothYellow", "M_ClothBlue", "M_ClothGreen", "M_Cloth"]
    for i in range(1, 23, 1):
        p0, p1 = pts[i], pts[i + 1]
        m = (p0 + p1) / 2
        bm = bmesh.new()
        vs = [bm.verts.new(p0 + V((0.01, 0, 0))), bm.verts.new(p1 - V((0.01, 0, 0))), bm.verts.new(m + V((0, 0.03, -0.28)))]
        bm.faces.new(vs)
        bm.normal_update()
        b.add(bm, cols[i % len(cols)], smooth=False, wind=lambda co, z0=m.z: (min(1, (z0 - co.z) / 0.28 + 0.2), (i * 0.13) % 1, 0.9))
    ob = b.build(ao=False)
    done([ob], asset_id, f"bunting {L} m: pivot at the middle of the line, end points at x=+-{L / 2} z=0 (attach to posts/houses); "
                         "flags carry wind vertex colours if Unity uses a cloth/foliage shader", pitch=8, ground=False)


def banner_pole(asset_id="BannerPole", h=4.2):
    A.seed(61)
    b = C.Builder(asset_id)
    A.post(b, (0, 0, 0), h, 0.06, "M_WoodDark", 0.0)
    A.log(b, (0, 0, h - 0.25), (0.9, 0, h - 0.25), 0.03, "M_WoodDark", segs=6)
    b.add(C.bm_sphere(0.07, (0, 0, h + 0.03), subd=2), "M_Gold", smooth=True)
    bm = bmesh.new()
    rows = []
    for j in range(7):
        t = j / 6
        sway = math.sin(t * 3.0) * 0.05
        rows.append([bm.verts.new((0.05, sway, h - 0.28 - 1.6 * t)), bm.verts.new((0.85, sway + 0.02, h - 0.28 - 1.6 * t))])
    tip = bm.verts.new((0.45, 0.04, h - 0.28 - 1.95))
    for j in range(6):
        bm.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
    bm.faces.new((rows[6][0], rows[6][1], tip))
    bm.normal_update()
    b.add(bm, "M_ClothGreen", smooth=True)
    # gold leaf emblem (simple leaf outline) on the banner
    leaf = bmesh.new()
    pts = []
    for i in range(13):
        t = i / 12
        w = math.sin(math.pi * t) * 0.16
        pts.append((t, w))
    outline = [(0.45 + w, h - 0.55 - t * 0.7) for t, w in pts] + [(0.45 - w, h - 0.55 - t * 0.7) for t, w in reversed(pts[1:-1])]

    def on_banner(x, z):     # same surface as the banner (sway along z, slight skew along x), 6 mm in front
        tb = (h - 0.28 - z) / 1.6
        return (x, math.sin(tb * 3.0) * 0.05 + 0.02 * (x - 0.05) / 0.8 - 0.006, z)
    leaf.faces.new([leaf.verts.new(on_banner(x, z)) for x, z in outline])
    bmesh.ops.triangulate(leaf, faces=leaf.faces[:])
    leaf.normal_update()
    b.add(leaf, "M_Gold", smooth=False)
    ob = b.build(ao=False)
    col = C.collider_box((0.15, 0.15, h), (0, 0, h / 2))
    done([ob, col], asset_id, f"banner pole {h} m with a green leaf banner hanging on +X", figure=(1.2, -0.8))


def bench(asset_id="Bench"):
    A.seed(67)
    b = C.Builder(asset_id)
    L = 1.8
    for x in (-L / 2 + 0.25, L / 2 - 0.25):
        A.log(b, (x, 0, -0.05), (x, 0, 0.475), 0.13, "M_BarkOak", segs=8, bark=True)
    A.plank(b, (-L / 2, 0, 0.5), (L / 2, 0, 0.5), 0.4, 0.08, "M_Wood", bevel=0.02, warp=0.01)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((L, 0.4, 0.55), (0, 0, 0.275))
    done([ob, col], asset_id, "log bench 1.8 m, seat height 0.54 m (sit point at z=0.54)", figure=(1.3, -0.4))


def table(asset_id="Table"):
    A.seed(71)
    b = C.Builder(asset_id)
    for x in (-0.7, 0.7):
        for y in (-0.35, 0.35):
            A.log(b, (x, y, 0), (x, y, 0.72), 0.05, "M_WoodDark", segs=6)
    for y in (-0.3, -0.1, 0.1, 0.3):
        A.plank(b, (-0.9, y, 0.76), (0.9, y, 0.76), 0.19, 0.05, "M_Wood")
    pot(b, V((0.3, 0.05, 0.785)), 0.08, 0.18, "M_Clay")
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((1.8, 0.8, 0.8), (0, 0, 0.4))
    done([ob, col], asset_id, "plank table 1.8 x 0.8 m, top at 0.78 m")


def woodpile(asset_id="Woodpile"):
    A.seed(73)
    b = C.Builder(asset_id)
    for i in range(4):
        for j in range(6 - i):
            x = -0.55 + j * 0.22 + i * 0.11
            p = V((x, 0, 0.11 + i * 0.19))
            r = A.RND.uniform(0.08, 0.11)
            tube = C.bm_tube([p - V((0, 0.45, 0)), p + V((0, 0.45, 0))], [r, r], segs=12, uv_metres=1.6, rough=0.05)
            body, caps = C.split_faces(tube, lambda f: len(f.verts) > 4)
            b.add(body, "M_BarkOak", uv="keep", smooth=True)
            a, c2 = C.split_faces(caps, lambda f: f.calc_center_median().y > 0)
            C.planar_uv_disc(a, p - V((0, 0.45, 0)), r, (0, 1, 0))
            C.planar_uv_disc(c2, p + V((0, 0.45, 0)), r, (0, 1, 0))
            b.add(a, "M_EndGrain", uv="keep", smooth=False)
            b.add(c2, "M_EndGrain", uv="keep", smooth=False)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((1.4, 0.9, 0.8), (0, 0, 0.4))
    done([ob, col], asset_id, "firewood stack 1.4 x 0.9 x 0.8 m")


# ----------------------------------------------------------------------------- village charm (dressing pass)

def flowerbox(asset_id="Flowerbox", w=0.9, seed=241):
    """Window box: pivot at the BACK face (y=0 is the wall), the box hangs towards -Y on two iron brackets."""
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    d, h = 0.26, 0.22
    A.plank(b, (-w / 2, -d + 0.015, h / 2), (w / 2, -d + 0.015, h / 2), h, 0.03, "M_WoodGreen", up=(0, -1, 0))
    A.plank(b, (-w / 2, -0.015, h / 2), (w / 2, -0.015, h / 2), h - 0.02, 0.03, "M_WoodGreen", up=(0, -1, 0))
    for x in (-w / 2 + 0.015, w / 2 - 0.015):
        A.plank(b, (x, -d, h / 2), (x, 0, h / 2), h, 0.03, "M_WoodGreen", up=(1, 0, 0))
    A.plank(b, (-w / 2, -d / 2, 0.02), (w / 2, -d / 2, 0.02), d - 0.04, 0.03, "M_WoodDark")
    for x in (-w / 3, w / 3):
        A.log(b, (x, -0.01, -0.02), (x, -d + 0.02, -0.02), 0.012, "M_Iron", segs=5)
        A.log(b, (x, -0.01, -0.2), (x, -d + 0.03, -0.03), 0.01, "M_Iron", segs=5)
    soil = C.bm_box((w - 0.05, d - 0.05, 0.03), center=(0, -d / 2, h - 0.05))
    b.add(soil, "M_TerrainForestFloor", smooth=False, tint=(0.6, 0.5, 0.4))
    for k in range(5):
        x = -w / 2 + 0.12 + (w - 0.24) * k / 4 + rnd.uniform(-0.03, 0.03)
        a = rnd.uniform(-0.6, 0.6)
        nrm = V((math.sin(a) * 0.5, -math.cos(a), 0)).normalized()
        b.add(C.bm_card((x, -d / 2 + rnd.uniform(-0.04, 0.04), h - 0.04), 0.36, 0.34, EM.ATLAS4[rnd.randrange(4)], normal=nrm, bend=0.03,
                        segs_v=2), "M_Flowers", uv="keep", wind=C.wind_grass(0.34, rnd.random(), 0.35),
              normal_fn=lambda co: (0, -0.5, 1), normal_blend=0.6)
    for k in range(4):
        x = -w / 2 + 0.15 + (w - 0.3) * k / 3
        top = V((x, -d - 0.01, h - 0.02))
        strip = P.bm_strip([top, top + V((0, -0.06, -0.12)), top + V((0.03, -0.05, -0.3))], [0.14, 0.13, 0.08], EM.ATLAS4[rnd.randrange(4)],
                           side=V((1, 0, 0)))
        b.add(strip, "M_LeafBroad", uv="keep", wind=lambda co: (0.25, 0.3, 0.3), normal_fn=lambda co: (0, -1, 0.4), normal_blend=0.6)
    ob = b.build(ao_dist=0.3)
    done([ob], asset_id, f"window box {w} m wide, 0.26 m deep, 0.22 m tall: pivot at the bottom of the BACK face (y=0 = the wall, the "
                         "box hangs towards -Y on two iron brackets); flowers from the Flowers atlas, trailing leaves; no collider",
         pitch=16, ground=False)


def birdhouse_post(asset_id="Birdhouse_Post", seed=251):
    A.seed(seed)
    b = C.Builder(asset_id)
    A.post(b, (0, 0, 0), 1.85, 0.06, "M_WoodDark", 0.01)
    bx, by, bz, z0 = 0.26, 0.24, 0.28, 1.82
    house = C.bm_extrude([(-by / 2, z0), (by / 2, z0), (by / 2, z0 + bz), (0, z0 + bz + 0.12), (-by / 2, z0 + bz)], -bx / 2, bx / 2)
    house.transform(Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    C.box_uv(house, EM.metres("M_Wood"), (0.2, 0.4))
    b.add(house, "M_Wood", uv="keep", smooth=False, tint=A.jitter_tint(0.06))
    hole = C.bm_cyl(0.035, 0.012, segs=12)
    C.transform(hole, loc=(0, -by / 2 - 0.004, z0 + bz * 0.62), rot=(math.pi / 2, 0, 0))
    b.add(hole, "M_WoodDark", smooth=False, tint=(0.08, 0.07, 0.06), ao=False)
    A.log(b, (0, -by / 2, z0 + bz * 0.4), (0, -by / 2 - 0.07, z0 + bz * 0.38), 0.008, "M_WoodDark", segs=5)
    A.gable_roof(b, -bx / 2, bx / 2, -by / 2, by / 2, z0 + bz - 0.01, 0.13, mat="M_Shingles", thick=0.03, overhang=0.05, sag=0.0)
    ob = b.build(ao_dist=0.4)
    col = C.collider_box((0.3, 0.3, 2.25), (0, 0, 1.125))
    done([ob, col], asset_id, "post 1.85 m with a shingled birdhouse on top (entrance and perch facing -Y), 2.25 m overall", pitch=8,
         figure=(0.8, -0.5))


def beehive_skep(asset_id="Beehive_Skep", seed=261):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    for k in range(3):
        a = k / 3 * math.tau + 0.5
        A.log(b, (math.cos(a) * 0.2, math.sin(a) * 0.2, -0.02), (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.2), 0.03, "M_WoodDark", segs=6)
    b.add(C.bm_cyl(0.3, 0.05, segs=14, center=(0, 0, 0.19), bevel=0.01), "M_Wood", smooth=30)
    # solid straw dome under the coils (no see-through gaps), then the coils of straw rope on top of it
    dome = C.bm_lathe([(0.26, 0.24), (0.275, 0.4), (0.24, 0.56), (0.15, 0.68), (0.0, 0.73)], segs=20, uv_metres=EM.metres("M_Hay"),
                      close_bottom=True, close_top=False)
    b.add(dome, "M_Hay", uv="keep", smooth=True, tint=(0.8, 0.78, 0.72))
    z, k = 0.25, 0
    while z < 0.7:
        f = (z - 0.25) / 0.47
        r = 0.28 * math.sqrt(max(0.03, 1 - f ** 2.2))
        ring = [V((math.cos(a) * r, math.sin(a) * r, z + 0.004 * math.sin(a * 3 + k))) for a in [i * math.tau / 20 for i in range(21)]]
        rr = 0.03 * (1 - 0.3 * f)
        b.add(C.bm_tube(ring, [rr] * 21, segs=7, cap_start=False, cap_end=False, uv_metres=EM.metres("M_Hay"), rough=0.06, seed=seed + k,
                        flat=0.75), "M_Hay", uv="keep", smooth=True, tint=A.jitter_tint(0.06))
        z += rr * 1.3
        k += 1
    b.add(C.bm_sphere(0.045, (0, 0, z - rr * 1.55 + 0.015), (1, 1, 0.75), subd=2), "M_Hay", smooth=True)   # cap knob on the top coil
    hole = C.bm_box((0.07, 0.02, 0.035), center=(0, -0.275, 0.3))
    b.add(hole, "M_WoodDark", smooth=False, tint=(0.08, 0.07, 0.06), ao=False)
    ob = b.build(ao_dist=0.3)
    col = C.collider_from_bm(C.bm_cyl(0.3, 0.75, segs=10), "collider")
    done([ob, col], asset_id, "straw bee skep (coiled straw dome 0.56 m across, entrance facing -Y) on a three-legged stand, 0.76 m overall",
         pitch=14, figure=(0.7, -0.5))


def cart_hay(asset_id="Cart_Hay", seed=271):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    A.hand_cart(b, rnd, broken=False)
    z_bed = 0.65
    hay = C.bm_sphere(1.0, (0, 0.05, z_bed + 0.34), (0.66, 0.95, 0.42), subd=3)
    C.noise_displace(hay, 0.13, 3.0, seed)
    C.noise_displace(hay, 0.04, 9.0, seed + 1)
    b.add(hay, "M_Hay", smooth=True)
    for k in range(22):     # straw sticking out of the heap
        a = rnd.uniform(0, math.tau)
        el = rnd.uniform(0.1, 1.2)
        d = V((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        p = V((0, 0.05, z_bed + 0.34)) + V((d.x * 0.62, d.y * 0.9, d.z * 0.4))
        b.add(C.bm_card(p - d * 0.12, 0.28, 0.3, EM.ATLAS4[1], normal=V((-d.y, d.x, 0)).normalized() if abs(d.z) < 0.95 else (1, 0, 0),
                        up=d, bend=0.04), "M_GrassCards", uv="keep", wind=C.wind_grass(0.3, rnd.random(), 0.15),
              normal_fn=lambda co: (0, 0, 1), normal_blend=0.7)
    A.rope(b, (-0.66, 0.1, z_bed + 0.1), (0.66, 0.0, z_bed + 0.1), -0.72, 0.014, 14)
    ob = b.build(ao_dist=0.6)
    cols = [C.collider_box((1.5, 1.8, 1.3), (0, 0.05, 0.65), "collider"), C.collider_box((0.8, 1.3, 0.25), (0, -1.45, 0.6), "collider_shafts")]
    done([ob] + cols, asset_id, "intact wooden hand cart ~3 m (handles towards -Y) loaded with a roped heap of hay; collider = body, "
                                "collider_shafts = the handles", figure=(-1.5, -1.2))


def washtub(asset_id="Washtub", seed=281):
    A.seed(seed)
    b = C.Builder(asset_id)
    r0, r1, h = 0.3, 0.35, 0.4
    staves = 16
    for k in range(staves):
        a0 = k / staves * math.tau
        a1 = (k + 0.94) / staves * math.tau
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.verify()
        rows = []
        for (rr, z) in ((r0, 0.0), (r1, h + 0.02)):
            rows.append([bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, z)) for a in (a0, a1)] +
                        [bm.verts.new((math.cos(a) * (rr - 0.022), math.sin(a) * (rr - 0.022), z)) for a in (a1, a0)])
        for j in range(4):
            bm.faces.new((rows[0][j], rows[0][(j + 1) % 4], rows[1][(j + 1) % 4], rows[1][j]))
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[1])
        for f in bm.faces:
            for loop in f.loops:
                co = loop.vert.co
                loop[uvl].uv = (co.z / 1.5 + k * 0.37, (math.atan2(co.y, co.x) * r0) / 1.5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, "M_Wood", uv="keep", smooth=30, tint=A.jitter_tint(0.07))
    b.add(C.bm_cyl(r0 - 0.01, 0.03, segs=16, center=(0, 0, 0.02)), "M_WoodDark", smooth=30)
    for z in (0.08, 0.33):
        rr = r0 + (r1 - r0) * z / h + 0.012
        pts = [V((math.cos(a) * rr, math.sin(a) * rr, z)) for a in [i * math.tau / 24 for i in range(25)]]
        b.add(C.bm_tube(pts, [0.014] * 25, segs=4, cap_start=False, cap_end=False, flat=0.4), "M_Iron", uv="box", smooth=True)
    wr = r0 + (r1 - r0) * 0.3 / h - 0.025
    water = bmesh.new()
    ring = [water.verts.new((math.cos(a) * wr, math.sin(a) * wr, 0.3)) for a in [i * math.tau / 20 for i in range(20)]]
    water.faces.new(ring)
    b.add(water, "M_Puddle", smooth=False, ao=False, tint=(1.3, 1.4, 1.5))
    # washboard leaning against the +Y rim
    p0, p1 = V((0, 0.02, 0.04)), V((0, 0.33, 0.58))
    dd = (p1 - p0).normalized()
    nrm = V((0, -dd.z, dd.y))
    for x in (-0.12, 0.12):
        A.plank(b, p0 + V((x, 0, 0)), p1 + V((x, 0, 0)), 0.04, 0.03, "M_WoodDark", up=nrm)
    A.plank(b, p0 + V((0, 0, 0)) + dd * 0.05, p1 - dd * 0.05, 0.22, 0.015, "M_Wood", up=nrm)
    for i in range(9):
        q = p0 + dd * (0.12 + i * 0.045) + nrm * 0.012
        A.log(b, q - V((0.1, 0, 0)), q + V((0.1, 0, 0)), 0.008, "M_WoodDark", segs=5)
    A.plank(b, p1 - dd * 0.02 + nrm * 0.0, p1 + dd * 0.08 + nrm * 0.0, 0.22, 0.03, "M_WoodDark", up=nrm)
    ob = b.build(ao_dist=0.3)
    col = C.collider_from_bm(C.bm_cyl(r1, h, segs=12), "collider")
    done([ob, col], asset_id, "wooden washtub 0.7 m across, 0.4 m tall (staves, two iron hoops, soapy water surface = M_Puddle) with a "
                              "ridged washboard leaning on the +Y rim", pitch=22, figure=(0.7, -0.5))


ASSETS = {
    "Ladder_3m": lambda: ladder("Ladder_3m", 3.0),
    "Ladder_5m": lambda: ladder("Ladder_5m", 5.0),
    "Barrel": lambda: barrel_prop("Barrel", 0.3, 0.85, 1),
    "Barrel_Small": lambda: barrel_prop("Barrel_Small", 0.22, 0.6, 2),
    "Crate": lambda: crate_prop("Crate", 0.6, 3),
    "Crate_Large": lambda: crate_prop("Crate_Large", 0.9, 4),
    "Pot_A": lambda: pot_prop("Pot_A", 0.2, 0.45, "M_Clay", 5),
    "Pot_B": lambda: pot_prop("Pot_B", 0.26, 0.38, "M_ClayDark", 6),
    "Pot_C": lambda: pot_prop("Pot_C", 0.16, 0.55, "M_Clay", 7, deco=False),
    "Fence_2m": lambda: fence("Fence_2m"),
    "Fence_Picket_2m": lambda: fence("Fence_Picket_2m", picket=True, seed=6),
    "Palisade_4m": lambda: palisade("Palisade_4m"),
    "Signpost": lambda: signpost("Signpost"),
    "LanternPost": lambda: lantern_post(),
    "Lantern_Hanging": lambda: lantern_hanging(),
    "WaterWheel": lambda: water_wheel(),
    "Footbridge": lambda: footbridge(),
    "Footbridge_Long": lambda: footbridge("Footbridge_Long", 7.0, 1.6, 0.6, seed=24),
    "RopeBridge_6m": lambda: rope_bridge(),
    "Deck_Platform": lambda: deck_platform(),
    "Deck_Walkway_4m": lambda: walkway(),
    "VillageGate": lambda: village_gate(),
    "Well": lambda: well(),
    "LaundryLine": lambda: laundry_line(),
    "TrainingDummy": lambda: training_dummy(),
    "Bunting_6m": lambda: bunting(),
    "BannerPole": lambda: banner_pole(),
    "Bench": lambda: bench(),
    "Table": lambda: table(),
    "Woodpile": lambda: woodpile(),
    "Flowerbox": lambda: flowerbox(),
    "Birdhouse_Post": lambda: birdhouse_post(),
    "Beehive_Skep": lambda: beehive_skep(),
    "Cart_Hay": lambda: cart_hay(),
    "Washtub": lambda: washtub(),
}
