"""Mossbrook village kit -> Assets/Game/Art/Environment/Village/*.fbx

    blender -b -P ArtSource/environment/build_village.py -- [asset ids...]

Homes built into giant stumps, stilt houses, Pell's shop, Ysolde's house, and the village
props. Real-world scale (doors 2.1 m). Every building faces -Y (front door towards -Y), pivot at
the ground centre. Lanterns carry `socket_light` empties; chimneys `socket_smoke`; animated parts
are separate child objects with their pivot on the axis (see notes per asset).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import env_arch as A  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402

V = C.V
CAT = "Village"


# ============================================================================ shared bits

def stump_radius(r, z):
    return r * (1 + 0.32 * math.exp(-max(z, 0) / 1.1))


def stump_body(b, r, h, seed, cut_door=None, cut_windows=(), roots=6, door_dir=-math.pi / 2):
    """Giant hollowed stump shell (bark), with boolean-carved doorway / window recesses."""
    n = 10
    pts = [V((0, 0, -0.6 + (h + 0.6) * i / n)) for i in range(n + 1)]
    rad = [stump_radius(r, p.z) for p in pts]
    tube = C.bm_tube(pts, rad, segs=32, cap_start=True, cap_end=True, uv_metres=EM.metres("M_BarkAncient"), rough=0.05,
                     seed=seed, flutes=(8, 0.12))
    cutters = []
    if cut_door:
        w, hh, z0 = cut_door
        cb = C.bm_box((w, r * 0.9, hh), center=(0, -(r * 1.0), z0 + hh / 2))
        # arched top: add a cylinder
        cyl = C.bm_cyl(w / 2, r * 0.9, segs=16, center=(0, 0, 0))
        C.transform(cyl, loc=(0, -(r * 1.0) + r * 0.45, z0 + hh), rot=(math.pi / 2, 0, 0))
        for cbm in (cb, cyl):
            C.box_uv(cbm, 1.5)
            cutters.append(cbm)
    for (ang, z, wr) in cut_windows:
        d = V((math.cos(ang), math.sin(ang), 0))
        cyl = C.bm_cyl(wr, r * 0.5, segs=16)
        rot = V((0, 0, 1)).rotation_difference(d).to_euler()
        C.transform(cyl, loc=d * (stump_radius(r, z) - r * 0.25) + V((0, 0, z)), rot=rot)
        C.box_uv(cyl, 1.5)
        cutters.append(cyl)
    if cutters:
        tube = C.boolean(tube, cutters)
    excl = (lambda c: abs(c.x) < cut_door[0] * 0.7 + 0.2 and c.y < 0 and c.z < cut_door[1] + cut_door[2] + 0.8) if cut_door else None
    b.add(tube, "M_BarkAncient", uv="keep", smooth=45, moss=(0.62, 0.5, seed, "M_Moss", 0.3), moss_exclude=excl)
    rnd = random.Random(seed)
    low_wins = [ang for (ang, z, wr) in cut_windows if z < 2.8]
    nroots = roots + 3
    for k in range(nroots):
        a = door_dir + (k + 0.5) / nroots * math.tau + rnd.uniform(-0.15, 0.15)
        if abs(((a - door_dir + math.pi) % math.tau) - math.pi) < 0.6:
            continue
        if any(abs(((a - wa + math.pi) % math.tau) - math.pi) < 0.32 for wa in low_wins):
            continue        # never run a root up across a window
        big = k % 2 == 0
        d = V((math.cos(a), math.sin(a), 0))
        side = V((-d.y, d.x, 0))
        reach = rnd.uniform(1.5, 2.4) if big else rnd.uniform(0.9, 1.5)
        z0 = rnd.uniform(1.3, 1.9) if big else rnd.uniform(0.8, 1.2)
        rp, rr = [], []
        for i in range(9):
            t = i / 8
            rp.append(d * (r * 0.72 + (reach + r * 0.38) * t) + side * math.sin(t * 2.0 + k) * 0.12
                      + V((0, 0, z0 * (1 - t) ** 1.8 - 0.3 * t)))
            rr.append(r * (0.24 if big else 0.15) * (1 - t * 0.72))
        b.add(C.bm_tube(rp, rr, segs=12, cap_start=False, uv_metres=EM.metres("M_BarkAncient"), rough=0.08, seed=seed + k,
                        flat=0.72, flat_axis="b", tip_point=True), "M_BarkAncient", uv="keep",
              moss=(0.62, 0.6, seed + k, "M_Moss", 0.3))


def steps(b, front_y, n=2, w=1.4, step_h=0.16, depth=0.38, z_top=None):
    for i in range(n):
        z = step_h * (n - i)
        y = front_y - depth * (i + 0.5)
        st = C.bm_rock(1.0, seed=A.RND.randint(0, 9999), scale=(w / 2 + i * 0.1, depth * 0.62, step_h * 0.75), subd=2, facets=6,
                       facet_depth=0.12, roughness=0.06, flat_bottom=True, sink=0.3)
        C.transform(st, loc=(A.RND.uniform(-0.05, 0.05), y, z - step_h * 1.1))
        b.add(st, "M_Stone", smooth=35, tint=A.jitter_tint(0.08))


def wall_lantern(b, at, facing, objs_sockets):
    """Iron bracket + hanging lantern on a wall; appends the light position."""
    f = V(facing).normalized()
    at = V(at)
    arm_end = at + f * 0.45
    A.log(b, at, arm_end, 0.018, "M_Iron", segs=5)
    A.log(b, at - V((0, 0, 0.3)), at + f * 0.3, 0.012, "M_Iron", segs=4)
    c = A.lantern(b, arm_end - V((0, 0, 0.02)), 0.85)
    objs_sockets.append(c)


def flower_box(b, at, facing, w=0.9, seed=0):
    f = V(facing).normalized()
    side = V((0, 0, 1)).cross(f).normalized()
    at = V(at)
    A.plank(b, at - side * w / 2 + f * 0.12, at + side * w / 2 + f * 0.12, 0.26, 0.2, "M_WoodGreen", up=(0, 0, 1))
    rnd = random.Random(seed)
    for k in range(3):
        p = at + side * (-w / 3 + w / 3 * k) + f * 0.12 + V((0, 0, 0.08))
        a = rnd.random() * math.pi
        nrm = V((math.cos(a), math.sin(a), 0))
        b.add(C.bm_card(p, 0.42, 0.38, EM.ATLAS4[rnd.choice([0, 2])], normal=nrm, bend=0.03, segs_v=1), "M_Flowers", uv="keep",
              wind=C.wind_grass(0.4, rnd.random(), 0.3), normal_fn=lambda co: (0, 0, 1), normal_blend=0.6)


def make_sockets(parent, lights=(), smokes=()):
    for i, p in enumerate(lights):
        C.socket("socket_light" if i == 0 else f"socket_light_{i}", p, parent)
    for i, p in enumerate(smokes):
        C.socket("socket_smoke" if i == 0 else f"socket_smoke_{i}", p, parent)


# ============================================================================ stump houses

def stump_house(asset_id, seed, r=2.8, h=4.6, roof="M_Thatch", door_mat="M_WoodRed", upper=False, notes="",
                ysolde=False):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    lights, smokes = [], []
    door_w, door_h, door_z = 1.15, 2.15, 0.32
    wins = [(-math.pi / 2 + 0.75, 1.75, 0.36), (-math.pi / 2 - 0.85, 1.6, 0.3), (0.3, 1.8, 0.33),
            (math.pi / 2 + 0.75, 1.7, 0.3), (math.pi / 2 - 0.45, 2.15, 0.26)]     # back windows too
    if upper:
        wins += [(-math.pi / 2 + 0.25, h - 1.3, 0.3), (math.pi * 0.85, h - 1.1, 0.28)]
    stump_body(b, r, h, seed, cut_door=(door_w + 0.2, door_h + 0.05, door_z), cut_windows=wins)
    # door set in the recess
    dy = -(stump_radius(r, 1.0) * 0.86)
    A.door(b, (0, dy, door_z), door_w, door_h, facing=(0, -1, 0), mat=door_mat, frame=True)
    # threshold & stone steps
    steps(b, dy - 0.3, n=2)
    for (ang, z, wr) in wins:
        d = V((math.cos(ang), math.sin(ang), 0))
        A.round_window(b, d * (stump_radius(r, z) * 0.93) + V((0, 0, z)), wr, facing=d, depth=0.04)
        if z < 2.5 and rnd.random() < 0.6:
            flower_box(b, d * (stump_radius(r, z) * 0.95) + V((0, 0, z - wr - 0.12)), d, wr * 2.6, seed + int(z * 10))
    # roof
    eave = r * 1.32
    rh = r * (1.15 if not ysolde else 0.75)
    A.cone_roof(b, (0, 0, 0), eave, h - 0.1, rh, mat=roof, thick=0.3, droop=0.35, lump=0.09,
                tilt=(rnd.uniform(-0.12, 0.12), rnd.uniform(-0.1, 0.1)), seed_=seed)
    # chimney poking out of the roof
    ca = rnd.uniform(0.3, 1.2)
    cpos = V((math.cos(ca) * r * 0.55, math.sin(ca) * r * 0.55, h - 0.4))
    smokes.append(A.chimney(b, cpos, rh * 0.75 + 0.8, 0.3))
    # lantern by the door
    wall_lantern(b, V((door_w / 2 + 0.55, dy + 0.05, 2.3)), (0, -1, 0), lights)
    # little extras: firewood stack and a barrel beside the house
    wa = -math.pi / 2 - 1.35
    rad_d = V((math.cos(wa), math.sin(wa), 0))
    tan_d = V((-rad_d.y, rad_d.x, 0))
    c0 = rad_d * (stump_radius(r, 0.3) * 1.04 + 0.55)
    for i in range(3):
        for j in range(4 - i):
            p = c0 + tan_d * (-0.3 + j * 0.2 + i * 0.1) + V((0, 0, 0.1 + i * 0.18))
            A.log(b, p - rad_d * 0.35, p + rad_d * 0.35, 0.09, "M_BarkOak", segs=7, bark=True)
    if ysolde:
        # balcony ring on brackets, glowing seed-pod lanterns, antler emblem
        zb = 3.4
        ring_r = stump_radius(r, zb) + 0.9
        for k in range(10):
            a0, a1 = k / 10 * math.tau, (k + 1) / 10 * math.tau
            if abs(((a0 + 0.3 + math.pi / 2 + math.pi) % math.tau) - math.pi) < 0.5:
                continue
            for rr_ in (ring_r - 0.65, ring_r - 0.3, ring_r + 0.05):
                pa = V((math.cos(a0) * rr_, math.sin(a0) * rr_, zb))
                pc = V((math.cos(a1) * rr_, math.sin(a1) * rr_, zb))
                A.plank(b, pa, pc, 0.3, 0.06, "M_Wood")
            pa = V((math.cos(a0) * ring_r, math.sin(a0) * ring_r, zb))
            A.log(b, pa, pa + V((0, 0, 0.95)), 0.05, "M_WoodDark", segs=6)
            pc = V((math.cos(a1) * ring_r, math.sin(a1) * ring_r, zb))
            A.log(b, pa + V((0, 0, 0.95)), pc + V((0, 0, 0.95)), 0.04, "M_WoodDark", segs=6)
            inner = V((math.cos(a0) * (ring_r - 1.1), math.sin(a0) * (ring_r - 1.1), zb - 1.0))
            A.log(b, inner, pa - V((0, 0, 0.08)), 0.06, "M_WoodDark", segs=6)
        for k in range(3):
            a = -math.pi / 2 + (k - 1) * 0.9
            hp = V((math.cos(a) * (ring_r + 0.05), math.sin(a) * (ring_r + 0.05), zb + 0.95))
            pod = C.bm_lathe([(0, -0.16), (0.07, -0.1), (0.09, 0.02), (0.05, 0.12), (0, 0.15)], segs=10, uv_metres=0.3)
            C.transform(pod, loc=hp - V((0, 0, 0.35)))
            b.add(pod, "M_SpiritGlow", uv="keep", smooth=True, ao=False)
            A.log(b, hp, hp - V((0, 0, 0.2)), 0.008, "M_Rope", segs=4)
            lights.append(hp - V((0, 0, 0.35)))
        # antler emblem above the door
        top = V((0, dy - 0.1, door_z + door_h + 0.45))
        for s in (-1, 1):
            pts = [top + V((s * 0.08, 0, 0)), top + V((s * 0.35, -0.05, 0.25)), top + V((s * 0.55, -0.05, 0.6)), top + V((s * 0.5, -0.04, 0.85))]
            b.add(C.bm_tube(pts, [0.05, 0.04, 0.03, 0.012], segs=6, uv_metres=0.5, tip_point=True, uv_swap=True), "M_Wood", uv="keep")
            for t, ln in ((1, 0.25), (2, 0.2)):
                p = pts[t]
                b.add(C.bm_tube([p, p + V((s * 0.12, -0.03, 0.22 * ln / 0.2))], [0.025, 0.008], segs=5, tip_point=True, uv_swap=True),
                      "M_Wood", uv="keep")
        # ladder up to the balcony
        A.ladder(b, V((ring_r * 0.65, -ring_r * 0.75 - 0.3, 0)), zb + 0.1, facing=(0.6, -0.8, 0))
    ob = b.build(ao_dist=1.6, ao_samples=16)
    make_sockets(ob, lights, smokes)
    # colliders: stump cylinder + roof cone hull
    col = C.collider_from_bm(C.bm_cyl(stump_radius(r, 0.5), h, segs=16, center=(0, 0, 0)), "collider")
    C.finish_asset([ob, col], CAT, asset_id,
                   notes=notes or f"stump home: stump r {r} m (base {stump_radius(r, 0) * 2:.1f} m wide), roof eave r {eave:.1f} m, "
                                  f"ridge {h + rh:.1f} m; door 1.15 x 2.15 m facing -Y at y={dy:.2f}",
                   render_kw=dict(pitch=14, yaw=-28), figure=(2.2, dy - 1.6))


# ============================================================================ stilt houses

def stilt_house(asset_id, seed, w=4.2, d=3.6, deck_h=2.7, roof="M_Thatch", door_mat="M_WoodBlue"):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    lights, smokes = [], []
    porch = 1.2
    x0, x1, y0, y1 = -w / 2 - 0.3, w / 2 + 0.3, -d / 2 - porch, d / 2 + 0.3
    # stilts with bracing
    posts = []
    for x in (x0 + 0.15, 0, x1 - 0.15):
        for y in (y0 + 0.15, y1 - 0.15):
            if x == 0 and y < 0:
                continue
            posts.append(A.post(b, (x, y, 0), deck_h, 0.13, "M_BarkOak" if False else "M_WoodDark", 0.04))
            # stone footing
            st = C.bm_rock(1.0, seed=rnd.randint(0, 999), scale=(0.3, 0.3, 0.18), subd=2, facets=5, flat_bottom=True)
            C.transform(st, loc=(x, y, 0))
            b.add(st, "M_Stone", smooth=35)
    for y in (y0 + 0.15, y1 - 0.15):
        A.beam(b, (x0 + 0.15, y, 0.6), (x1 - 0.15, y, deck_h - 0.4), 0.1)
    for x in (x0 + 0.15, x1 - 0.15):
        A.beam(b, (x, y0 + 0.15, deck_h - 0.4), (x, y1 - 0.15, 0.6), 0.1)
    A.deck(b, x0, x1, y0, y1, deck_h, along="y")
    # house walls (timber frame + plaster), door on front
    hx0, hx1, hy0, hy1 = -w / 2, w / 2, -d / 2, d / 2
    wall_h = 2.5
    zf = deck_h
    door_w = 1.0
    ctr = (0, 0)
    one = (True, False)        # closed loop: every corner gets exactly one stud (the next wall's start stud)
    A.timber_wall(b, (hx1, hy0, 0), (hx0, hy0, 0), zf, wall_h, windows=[(0.8, 1.45, 0.3), (w - 0.8, 1.45, 0.3)], door_gap=w / 2,
                  center=ctr, door_w=door_w, end_studs=one)
    A.timber_wall(b, (hx0, hy0, 0), (hx0, hy1, 0), zf, wall_h, windows=[(d / 2, 1.5, 0.32)], center=ctr, end_studs=one)
    A.timber_wall(b, (hx0, hy1, 0), (hx1, hy1, 0), zf, wall_h, windows=[(w * 0.3, 1.5, 0.32), (w * 0.72, 1.45, 0.26)], center=ctr,
                  end_studs=one)
    A.timber_wall(b, (hx1, hy1, 0), (hx1, hy0, 0), zf, wall_h, windows=[(d / 2, 1.5, 0.32)], center=ctr, end_studs=one)
    # door set into the plaster (its frame touches the wall face)
    A.door(b, (0, hy0 - 0.052, zf), door_w, 2.05, facing=(0, -1, 0), mat=door_mat, arch=False)
    # roof sits ON the eave walls (underside meets the wall top) and the gables are solid infill up to it
    wall_top = zf + wall_h
    ridge = 1.9
    z_eave = A.gable_eave_for_wall(wall_top - 0.04, ridge, hy0, hy1, 0.5)
    A.gable_roof(b, hx0, hx1, hy0, hy1, z_eave, ridge, mat=roof, overhang=0.5)
    under = A.gable_roof_underside(z_eave, ridge, hy0, hy1, 0.5)
    for x, sgn in ((hx0, -1), (hx1, 1)):
        A.gable_end(b, x, hy0, hy1, wall_top, lambda y: under(y) + 0.07, sgn)
    # porch railing (front), leave a gap for the ladder on the right
    A.railing(b, [(x0 + 0.1, y0 + 0.08, deck_h), (x0 + 0.1, hy0 - 0.1, deck_h)], 0.95)
    A.railing(b, [(x0 + 0.1, y0 + 0.08, deck_h), (x1 - 1.0, y0 + 0.08, deck_h)], 0.95, skip_first=True)
    top = A.ladder(b, V((x1 - 0.5, y0 - 0.9, 0)), deck_h + 0.15, facing=(0, -1, 0), lean=0.3)
    wall_lantern(b, V((-door_w / 2 - 0.45, hy0 - 0.1, zf + 2.0)), (0, -1, 0), lights)
    smokes.append(A.chimney(b, V((hx1 - 0.6, hy1 - 0.6, zf + wall_h)), 2.4, 0.26))
    # barrels and a crate on the porch
    for k in range(2):
        barrel(b, V((x0 + 0.45 + k * 0.62, hy0 - 0.65 + k * 0.1, deck_h)), 0.28, 0.8)
    ob = b.build(ao_dist=1.4, ao_samples=14)
    make_sockets(ob, lights, smokes)
    cols = [C.collider_box((x1 - x0, y1 - y0, 0.2), ((x0 + x1) / 2, (y0 + y1) / 2, deck_h - 0.1), "collider"),
            C.collider_box((w, d, wall_h + 1.9), (0, 0, zf + (wall_h + 1.9) / 2), "collider_house")]
    for i, p in enumerate(posts):
        cols.append(C.collider_box((0.26, 0.26, deck_h), (p.x, p.y, deck_h / 2), f"collider_post{i}"))
    C.finish_asset([ob] + cols, CAT, asset_id,
                   notes=f"stilt house: deck {x1 - x0:.1f} x {y1 - y0:.1f} m at {deck_h} m (porch on -Y), house {w} x {d} m, "
                         f"door at y={hy0:.2f}; ladder at x={x1 - 0.5:.1f}, y={y0 - 0.9:.1f} (climbable, lean 0.3)",
                   render_kw=dict(pitch=16, yaw=-32), figure=(x0 - 0.8, y0 - 1.5))


# ============================================================================ props used in buildings

def barrel(b, base, r=0.3, h=0.85, mat="M_Wood", lid=True):
    base = V(base)
    prof = [(r * 0.84, 0), (r * 0.95, h * 0.2), (r, h * 0.5), (r * 0.95, h * 0.8), (r * 0.84, h)]
    staves = 14
    for k in range(staves):
        a0 = k / staves * math.tau
        a1 = (k + 0.94) / staves * math.tau
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.verify()
        rows = []
        for (rr, z) in prof:
            rows.append([bm.verts.new(base + V((math.cos(a) * rr, math.sin(a) * rr, z))) for a in (a0, a1)] +
                        [bm.verts.new(base + V((math.cos(a) * (rr - 0.025), math.sin(a) * (rr - 0.025), z))) for a in (a1, a0)])
        for i in range(len(rows) - 1):
            for j in range(4):
                f = bm.faces.new((rows[i][j], rows[i][(j + 1) % 4], rows[i + 1][(j + 1) % 4], rows[i + 1][j]))
        for loop_face in bm.faces:
            for loop in loop_face.loops:
                co = loop.vert.co - base
                loop[uvl].uv = (co.z / 1.5 + k * 0.37, (math.atan2(co.y, co.x) * r) / 1.5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, mat, uv="keep", smooth=30, tint=A.jitter_tint(0.07))
    for z in (h * 0.12, h * 0.88, h * 0.4, h * 0.6):
        rr = r * (0.9 if z in (h * 0.12, h * 0.88) else 0.99) + 0.012
        pts = [base + V((math.cos(a) * rr, math.sin(a) * rr, z)) for a in [i * math.tau / 24 for i in range(25)]]
        b.add(C.bm_tube(pts, [0.016] * 25, segs=4, cap_start=False, cap_end=False, flat=0.4), "M_Iron", uv="box", smooth=True)
    if lid:
        b.add(C.bm_cyl(r * 0.84, 0.03, segs=16, center=base + V((0, 0, h - 0.05))), "M_WoodDark", smooth=30)


def crate(b, center_bottom, s=0.6, mat="M_Wood", rot=0.0, open_top=False):
    cb = V(center_bottom)
    c, sn = math.cos(rot), math.sin(rot)

    def P(x, y, z):
        return cb + V((x * c - y * sn, x * sn + y * c, z))
    # corner posts
    t = 0.07
    for x in (-1, 1):
        for y in (-1, 1):
            A.plank(b, P(x * (s / 2 - t / 2), y * (s / 2 - t / 2), 0), P(x * (s / 2 - t / 2), y * (s / 2 - t / 2), s), t, t,
                    "M_WoodDark", up=(0, 1, 0), bevel=0.008)
    # side boards (3 per side)
    for side in range(4):
        for k in range(3):
            z = s * (k + 0.5) / 3
            ang = side * math.pi / 2
            ca, sa = math.cos(ang), math.sin(ang)
            off = s / 2 - 0.012
            pa = (-s / 2 + t, off)
            pb = (s / 2 - t, off)
            A.plank(b, P(pa[0] * ca - pa[1] * sa, pa[0] * sa + pa[1] * ca, z), P(pb[0] * ca - pb[1] * sa, pb[0] * sa + pb[1] * ca, z),
                    s / 3 - 0.02, 0.025, mat, up=(ca * 0 - sa * 1, sa * 0 + ca * 1, 0), bevel=0.006)
    if open_top:   # floor boards inside, no lid
        for k in range(4):
            y = -s / 2 + t + (s - 2 * t) * (k + 0.5) / 4
            A.plank(b, P(-s / 2 + t, y, s * 0.7), P(s / 2 - t, y, s * 0.7), (s - 2 * t) / 4 + 0.004, 0.025, "M_WoodDark", bevel=0.006)
        return
    # top boards
    for k in range(4):
        y = -s / 2 + s * (k + 0.5) / 4
        A.plank(b, P(-s / 2, y, s - 0.012), P(s / 2, y, s - 0.012), s / 4 - 0.015, 0.025, mat, bevel=0.006)


# ============================================================================ Pell's shop

def pell_shop(asset_id="Shop_Pell", seed=301):
    A.seed(seed)
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    lights, smokes = [], []
    w, d, wall_h = 5.2, 4.2, 2.7
    hx0, hx1, hy0, hy1 = -w / 2, w / 2, -d / 2, d / 2
    # stone plinth
    plinth = C.bm_box((w + 0.3, d + 0.3, 0.35), center=(0, 0, 0.12), bevel=0.05)
    b.add(plinth, "M_StoneBlocks", smooth=40)
    zf = 0.3
    # front wall has a big shop window/counter opening between x=-1.9..0.9 and the door at x=1.6
    ctr = (0, 0)
    A.timber_wall(b, (hx0, hy0, 0), (hx0, hy1, 0), zf, wall_h, windows=[(d / 2, 1.5, 0.32)], center=ctr, end_studs=(False, True))
    A.timber_wall(b, (hx0, hy1, 0), (hx1, hy1, 0), zf, wall_h, windows=[(1.3, 1.5, 0.3), (w - 1.3, 1.5, 0.3)], center=ctr,
                  end_studs=(False, True))
    A.timber_wall(b, (hx1, hy1, 0), (hx1, hy0, 0), zf, wall_h, windows=[(d / 2, 1.5, 0.32)], center=ctr, end_studs=(False, False))
    # front: posts + lintel + low wall under the counter
    for x in (hx0, -2.0, 1.0, 2.15, hx1):
        A.beam(b, (x, hy0, zf), (x, hy0, zf + wall_h), 0.16)
    A.beam(b, (hx0, hy0, zf + wall_h - 0.05), (hx1, hy0, zf + wall_h - 0.05), 0.18)
    A.beam(b, (hx0, hy0, zf + 2.15), (hx1, hy0, zf + 2.15), 0.14)
    # plaster above the lintel
    bm = C.bm_box((w, 0.14, wall_h - 2.25), center=(0, hy0 + 0.05, zf + 2.2 + (wall_h - 2.25) / 2))
    b.add(bm, "M_Plaster", smooth=False)
    A.timber_wall(b, (hx0, hy0, 0), (-2.0, hy0, 0), zf, 2.1, center=ctr, end_studs=(False, False))   # the front posts stand there
    A.timber_wall(b, (2.15, hy0, 0), (hx1, hy0, 0), zf, 2.1, center=ctr, end_studs=(False, False))
    # interior seen through the counter opening: plank floor, shelves of wares on the back wall
    A.deck(b, hx0 + 0.08, hx1 - 0.08, hy0 + 0.08, hy1 - 0.08, zf + 0.04, along="x", frame=False)
    for k, zs in enumerate((1.25, 1.8, 2.3)):
        A.plank(b, (-2.2, hy1 - 0.3, zf + zs), (0.9, hy1 - 0.3, zf + zs), 0.34, 0.05, "M_WoodDark")
        for x in (-2.0, 0.7):
            A.beam(b, (x, hy1 - 0.25, zf + zs - 0.03), (x, hy1 - 0.12, zf + zs - 0.25), 0.05)
        for j in range(5):
            x = -2.0 + j * 0.62 + rnd.uniform(-0.08, 0.08)
            if (j + k) % 3 == 0:
                b.add(C.bm_sphere(0.1, (x, hy1 - 0.3, zf + zs + 0.025 + 0.075), (1, 1, 0.75), subd=2),
                      ["M_ClothYellow", "M_ClothGreen", "M_ClothBlue"][j % 3], smooth=True)
            else:
                pot(b, V((x, hy1 - 0.3, zf + zs + 0.025)), rnd.uniform(0.07, 0.1), rnd.uniform(0.18, 0.26),
                    "M_Clay" if (j + k) % 2 else "M_ClayDark")
    # counter: low plank wall + thick top
    for k in range(4):
        z = zf + 0.12 + k * 0.22
        A.plank(b, (-2.0, hy0, z), (1.0, hy0, z), 0.22, 0.05, "M_Wood", up=(0, -1, 0))
    A.plank(b, (-2.1, hy0 - 0.12, zf + 1.02), (1.1, hy0 - 0.12, zf + 1.02), 0.55, 0.08, "M_WoodDark")
    A.door(b, (1.58, hy0 - 0.03, zf), 0.95, 2.1, facing=(0, -1, 0), mat="M_WoodGreen", arch=False, frame=False)
    # striped awning over the counter
    stripes = 9
    for k in range(stripes):
        x0_ = -2.3 + 3.6 * k / stripes
        x1_ = -2.3 + 3.6 * (k + 1) / stripes
        mat = "M_ClothRed" if k % 2 == 0 else "M_Cloth"
        bm = bmesh.new()
        rows = []
        for j in range(5):
            t = j / 4
            y = hy0 - 1.4 * t
            z = zf + 2.6 - 0.75 * t - 0.08 * math.sin(math.pi * t)
            rows.append([bm.verts.new((x0_, y, z)), bm.verts.new((x1_, y, z))])
        for j in range(4):
            bm.faces.new((rows[j][0], rows[j + 1][0], rows[j + 1][1], rows[j][1]))
        # scalloped valance
        tip = bm.verts.new(((x0_ + x1_) / 2, hy0 - 1.43, zf + 2.6 - 0.75 - 0.28))
        bm.faces.new((rows[4][0], tip, rows[4][1]))
        bm.normal_update()
        b.add(bm, mat, smooth=True)
    for x in (-2.3, 1.3):
        A.log(b, (x, hy0 - 1.4, 0.0), (x, hy0 - 1.4, zf + 1.85), 0.05, "M_WoodDark", segs=6)
    A.log(b, (-2.3, hy0 - 1.4, zf + 1.85), (1.3, hy0 - 1.4, zf + 1.85), 0.04, "M_WoodDark", segs=6)
    # roof (shingles) + chimney
    wall_top = zf + wall_h
    z_eave = A.gable_eave_for_wall(wall_top - 0.04, 1.8, hy0, hy1, 0.45)
    A.gable_roof(b, hx0, hx1, hy0, hy1, z_eave, 1.8, mat="M_Shingles", overhang=0.45)
    under = A.gable_roof_underside(z_eave, 1.8, hy0, hy1, 0.45)
    for x, sgn in ((hx0, -1), (hx1, 1)):
        A.gable_end(b, x, hy0, hy1, wall_top, lambda y: under(y) + 0.07, sgn)
    smokes.append(A.chimney(b, V((hx0 + 0.7, hy1 - 0.5, zf + wall_h - 0.2)), 2.6, 0.3))
    # wares on the counter and in front
    for k in range(5):
        x = -1.8 + k * 0.6
        if k % 2 == 0:
            pot(b, V((x, hy0 - 0.15, zf + 1.06)), 0.11, 0.24, "M_Clay" if k != 2 else "M_ClayDark")
        else:
            b.add(C.bm_sphere(0.09, (x, hy0 - 0.2, zf + 1.06 + 0.068), (1, 1, 0.8), subd=2), "M_ClothYellow", smooth=True)
    crate(b, V((-2.9, hy0 - 0.9, 0)), 0.6, rot=0.2, open_top=True)
    crate(b, V((-3.25, hy0 + 0.25, 0)), 0.5, rot=-0.3)
    for k in range(14):  # apples heaped in the open crate
        rr_ = rnd.uniform(0, 0.17)
        aa_ = rnd.uniform(0, math.tau)
        b.add(C.bm_sphere(0.055, (-2.9 + math.cos(aa_) * rr_, hy0 - 0.9 + math.sin(aa_) * rr_, 0.6 * 0.7 + 0.065 + 0.06 * (1 - rr_ / 0.17) + 0.03 * (k % 3)),
                          subd=2), "M_HeartRed", smooth=True)
    barrel(b, V((2.95, hy0 - 0.75, 0)), 0.3, 0.85)
    barrel(b, V((3.1, hy0 + 0.05, 0)), 0.28, 0.8)
    # hanging sign with a glimmer gem
    sp = V((hx1 + 0.05, hy0 - 0.1, zf + 2.5))
    A.log(b, sp, sp + V((0.9, 0, 0)), 0.03, "M_Iron", segs=5)
    for dx in (0.25, 0.75):
        A.log(b, sp + V((dx, 0, 0)), sp + V((dx, 0, -0.28)), 0.006, "M_Iron", segs=4)
    A.plank(b, sp + V((0.05, 0, -0.55)), sp + V((0.95, 0, -0.55)), 0.55, 0.05, "M_WoodDark", up=(0, -1, 0))
    gem = glimmer_bm(0.16)
    C.transform(gem, loc=sp + V((0.5, -0.05, -0.55)), rot=(math.pi / 2, 0, 0))
    b.add(gem, "M_GlimmerGreen", uv="box", smooth=False)
    wall_lantern(b, V((-2.0, hy0 - 0.12, zf + 2.0)), (0, -1, 0), lights)
    ob = b.build(ao_dist=1.4, ao_samples=14)
    make_sockets(ob, lights, smokes)
    C.socket("socket_npc_shopkeeper", (-0.5, hy0 + 0.6, zf), ob)
    cols = [C.collider_box((w + 0.3, d + 0.3, wall_h + 0.3), (0, 0, (wall_h + 0.3) / 2), "collider"),
            C.collider_box((3.2, 0.6, 1.1), (-0.5, hy0 - 0.12, 0.55), "collider_counter")]
    C.finish_asset([ob] + cols, CAT, asset_id,
                   notes=f"Pell's shop {w} x {d} m on a stone plinth; counter faces -Y (counter top z={zf + 1.06:.2f}); "
                         "socket_npc_shopkeeper = Pell's stand point behind the counter; door at x=1.58",
                   render_kw=dict(pitch=14, yaw=-30), figure=(-0.5, hy0 - 2.2))


def pot(b, base, r=0.18, h=0.4, mat="M_Clay"):
    prof = [(r * 0.55, 0), (r * 0.9, h * 0.15), (r, h * 0.45), (r * 0.8, h * 0.75), (r * 0.48, h * 0.86),
            (r * 0.55, h * 0.95), (r * 0.6, h), (r * 0.5, h * 1.0), (r * 0.45, h * 0.9)]
    bm = C.bm_lathe(prof, segs=24, uv_metres=EM.metres(mat), close_bottom=True, close_top=False)
    C.transform(bm, loc=base)
    b.add(bm, mat, uv="keep", smooth=True, tint=A.jitter_tint(0.06))


def glimmer_bm(size=0.2):
    """Cut gem crystal: a hexagonal bipyramid with a crown table (one mesh, flat-shaded facets)."""
    bm = bmesh.new()
    n = 6
    rc, rt = size * 0.5, size * 0.3
    top = [bm.verts.new((math.cos(a) * rt, math.sin(a) * rt, size * 0.55)) for a in [i * math.tau / n + math.pi / n for i in range(n)]]
    mid = [bm.verts.new((math.cos(a) * rc, math.sin(a) * rc, size * 0.35)) for a in [i * math.tau / n for i in range(n)]]
    bot = bm.verts.new((0, 0, -size * 0.45))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((mid[i], mid[j], top[i]))
        bm.faces.new((top[i], mid[j], top[j]) if False else (mid[j], top[j], top[i]))
        bm.faces.new((mid[j], mid[i], bot))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


ASSETS = {
    "House_Stump_A": lambda: stump_house("House_Stump_A", 201, 2.8, 4.4, "M_Thatch", "M_WoodRed"),
    "House_Stump_B": lambda: stump_house("House_Stump_B", 202, 3.1, 6.2, "M_Shingles", "M_WoodGreen", upper=True),
    "House_Stump_C": lambda: stump_house("House_Stump_C", 203, 3.4, 4.8, "M_Thatch", "M_WoodBlue"),
    "House_Ysolde": lambda: stump_house("House_Ysolde", 204, 3.8, 7.0, "M_Shingles", "M_WoodGreen", upper=True, ysolde=True,
                                        notes="Ysolde's house: tallest stump (r 3.8 m), balcony ring at 3.4 m with a ladder, "
                                              "glowing seed-pod lanterns (socket_light_*), antler emblem over the door"),
    "House_Stilt_A": lambda: stilt_house("House_Stilt_A", 211, roof="M_Thatch"),
    "House_Stilt_B": lambda: stilt_house("House_Stilt_B", 212, 4.6, 3.8, 3.2, roof="M_Shingles", door_mat="M_WoodRed"),
    "Shop_Pell": lambda: pell_shop(),
}


if __name__ == "__main__":
    import build_village_props as VP  # noqa: E402
    ALL = dict(ASSETS)
    ALL.update(VP.ASSETS)
    want = C.args() or list(ALL)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ALL[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=6, cell=300)
