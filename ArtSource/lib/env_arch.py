"""Hand-made architecture parts for the village / field / dungeon kits.

Every helper adds to an env_core.Builder. Wood is built along a local X axis, UV-mapped there
(grain runs along the piece) and then oriented, so grain always follows planks, posts and beams.
Small random warps, tilts and per-piece tints keep things from looking machine-made.
"""
import math
import random

import bmesh
from mathutils import Matrix, Vector, noise

import env_core as C
import env_materials as EM

V = C.V
RND = random.Random(1234)


def seed(s):
    RND.seed(s)


def jitter_tint(amt=0.08):
    w = RND.uniform(-amt, amt)
    return (1 + w, 1 + w * 0.85, 1 + w * 0.6)


def _orient(p0, p1, up=(0, 0, 1)):
    """Matrix mapping local X -> p0->p1 direction, local Z -> `up` (orthogonalised)."""
    p0, p1 = V(p0), V(p1)
    x = (p1 - p0)
    L = x.length
    x.normalize()
    u = V(up)
    if abs(x.dot(u.normalized())) > 0.98:
        u = V((0, 1, 0)) if abs(x.y) < 0.9 else V((1, 0, 0))
    z = (u - x * u.dot(x)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = (p0 + p1) / 2
    return m, L


def warp_bm(bm, amount, scale, s):
    off = V((s * 1.3, s * 2.1, s * 0.7))
    for v in bm.verts:
        v.co += noise.noise_vector(v.co * scale + off) * amount


def plank(b, p0, p1, w, t, mat="M_Wood", up=(0, 0, 1), bevel=0.012, warp=0.008, tint=None, roll=0.0, moss=None):
    """Board from p0 to p1 (centre line), width w (side), thickness t (along up)."""
    m, L = _orient(p0, p1, up)
    bm = C.bm_box((L, w, t), bevel=bevel, segs=1)
    # subdivide along the length a little so warping bends the board
    if L > 0.8:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0))
    if warp:
        warp_bm(bm, warp, 0.8, RND.random() * 100)
    C.box_uv(bm, EM.metres(mat), (RND.random(), RND.random()))
    if roll:
        bm.transform(Matrix.Rotation(roll, 4, "X"))
    bm.transform(m)
    b.add(bm, mat, uv="keep", smooth=40, tint=tint or jitter_tint(), moss=moss)


def beam(b, p0, p1, size, mat="M_WoodDark", up=(0, 0, 1), bevel=0.02, warp=0.01):
    plank(b, p0, p1, size, size, mat, up, bevel, warp)


def log(b, p0, p1, r, mat="M_WoodDark", segs=8, rough=0.06, r2=None, bark=False):
    """Round pole/log. Wood grain along the length (uv swapped); bark materials keep V along."""
    p0, p1 = V(p0), V(p1)
    pts = [p0.lerp(p1, i / 3) for i in range(4)]
    r2 = r if r2 is None else r2
    radii = [r + (r2 - r) * i / 3 for i in range(4)]
    bm = C.bm_tube(pts, radii, segs=segs, uv_metres=EM.metres(mat), rough=rough, seed=RND.randint(0, 999),
                   uv_swap=not bark)
    b.add(bm, mat, uv="keep", smooth=True, tint=jitter_tint(0.06))


def post(b, base, height, r=0.09, mat="M_WoodDark", lean=0.02):
    p0 = V(base) - V((0, 0, 0.15))
    p1 = V(base) + V((RND.uniform(-lean, lean), RND.uniform(-lean, lean), height))
    log(b, p0, p1, r, mat, segs=8, r2=r * 0.92)
    return p1


def deck(b, x0, x1, y0, y1, z, board_w=0.22, t=0.05, along="x", mat="M_Wood", gap=0.012, frame=True):
    """Plank floor over a rectangle (top at z)."""
    if along == "x":
        n = max(1, int(round((y1 - y0) / board_w)))
        bw = (y1 - y0) / n
        for i in range(n):
            y = y0 + bw * (i + 0.5)
            ext = RND.uniform(-0.04, 0.06)
            plank(b, (x0 - ext, y, z - t / 2), (x1 + ext, y, z - t / 2), bw - gap, t, mat, warp=0.006)
    else:
        n = max(1, int(round((x1 - x0) / board_w)))
        bw = (x1 - x0) / n
        for i in range(n):
            x = x0 + bw * (i + 0.5)
            ext = RND.uniform(-0.04, 0.06)
            plank(b, (x, y0 - ext, z - t / 2), (x, y1 + ext, z - t / 2), bw - gap, t, mat, warp=0.006)
    if frame:
        jz = z - t - 0.08
        for yy in (y0 + 0.08, y1 - 0.08):
            beam(b, (x0, yy, jz), (x1, yy, jz), 0.14, "M_WoodDark")
        for xx in (x0 + 0.08, x1 - 0.08):
            beam(b, (xx, y0, jz), (xx, y1, jz), 0.14, "M_WoodDark")


def railing(b, pts, h=1.0, post_r=0.06, mat="M_WoodDark", rails=2, skip_first=False):
    """Posts at every point + rails between. skip_first: the first post already exists (shared
    corner with another railing), so don't build a second, z-fighting copy."""
    pts = [V(p) for p in pts]
    for p in (pts[1:] if skip_first else pts):
        log(b, p - V((0, 0, 0.02)), p + V((0, 0, h + 0.05)), post_r, mat, segs=7, r2=post_r * 0.85)
    for i in range(len(pts) - 1):
        a, c = pts[i], pts[i + 1]
        for k in range(rails):
            z = h * (k + 1) / rails
            log(b, a + V((0, 0, z)), c + V((0, 0, z + RND.uniform(-0.02, 0.02))), post_r * 0.6, mat, segs=6)


def ladder(b, base, height, width=0.55, rung=0.3, mat="M_WoodDark", lean=0.12, facing=(0, -1, 0)):
    """Ladder leaning back against something on the +facing side; base centre at `base`."""
    f = V(facing).normalized()
    side = f.cross(V((0, 0, 1))).normalized()
    base = V(base)
    top = base - f * (height * lean) + V((0, 0, height))
    for s in (-1, 1):
        log(b, base + side * width / 2 * s, top + side * width / 2 * s * 0.95, 0.04, mat, segs=6)
    n = int(height / rung)
    for i in range(1, n + 1):
        t = i / (n + 0.5)
        p = base.lerp(top, t)
        log(b, p - side * width / 2, p + side * width / 2, 0.022, mat, segs=6)
    return top


def catenary(p0, p1, sag, n=12):
    p0, p1 = V(p0), V(p1)
    return [p0.lerp(p1, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


def rope(b, p0, p1, sag=0.2, r=0.02, n=12, mat="M_Rope"):
    pts = catenary(p0, p1, sag, n)
    bm = C.bm_tube(pts, [r] * len(pts), segs=6, uv_metres=EM.metres(mat), cap_start=False, cap_end=False)
    b.add(bm, mat, uv="keep", smooth=True)
    return pts


def iron_strap(b, p0, p1, w=0.05, t=0.012):
    plank(b, p0, p1, w, t, "M_Iron", up=(0, -1, 0), bevel=0.004, warp=0.0, tint=(1, 1, 1))


def door(b, center_bottom, w=1.0, h=2.0, facing=(0, -1, 0), mat="M_WoodRed", arch=True, frame_mat="M_WoodDark",
         studs=True, frame=True, depth=0.06):
    """Plank door (vertical boards) with an arched top, iron straps, ring handle and a frame.
    Facing = outward normal. Returns the door's centre point."""
    f = V(facing).normalized()
    side = V((0, 0, 1)).cross(f).normalized()   # right when looking at the door from outside
    cb = V(center_bottom)
    nb = max(3, int(round(w / 0.2)))
    bw = w / nb
    for i in range(nb):
        x = -w / 2 + bw * (i + 0.5)
        top = h
        if arch:
            r = w / 2
            top = h - r + math.sqrt(max(0.0, r * r - x * x)) * 0.98
        p0 = cb + side * x + f * (depth / 2) + V((0, 0, 0.02))
        plank(b, p0, p0 + V((0, 0, top - 0.02)), bw - 0.008, depth, mat, up=f, warp=0.004)
    for z in (0.35, h * 0.62):
        iron_strap(b, cb + side * (-w / 2 + 0.05) + f * (depth + 0.006) + V((0, 0, z)),
                   cb + side * (w / 2 - 0.12) + f * (depth + 0.006) + V((0, 0, z)), w=0.06)
    # ring handle
    hp = cb + side * (w * 0.32) + f * (depth + 0.02) + V((0, 0, h * 0.45))
    b.add(C.bm_sphere(0.025, hp, subd=2), "M_Iron", uv="box", smooth=True)
    pts = [hp + V((0, 0, -0.07)) + side * math.cos(a) * 0.06 + V((0, 0, math.sin(a) * 0.06)) for a in [i * math.tau / 12 for i in range(13)]]
    b.add(C.bm_tube(pts, [0.009] * 13, segs=5, cap_start=False, cap_end=False), "M_Iron", uv="box", smooth=True)
    if studs:
        for z in (0.35, h * 0.62):
            for x in (-w / 2 + 0.1, 0.0, w / 2 - 0.2):
                b.add(C.bm_sphere(0.018, cb + side * x + f * (depth + 0.016) + V((0, 0, z)), (1, 1, 1), subd=2), "M_Iron", smooth=True)
    if frame:
        fw = 0.12
        pts = []
        for i in range(13):
            if arch:
                a = math.pi * i / 12
                r = w / 2 + fw / 2
                pts.append(cb + side * (math.cos(a) * r) + V((0, 0, h - w / 2 + math.sin(a) * r)) + f * (depth + 0.02))
        posts = [(-w / 2 - fw / 2), (w / 2 + fw / 2)]
        for x in posts:
            p0 = cb + side * x + f * (depth + 0.02)
            beam(b, p0 - V((0, 0, 0.02)), p0 + V((0, 0, (h - w / 2) if arch else h)), fw, frame_mat)
        if arch:
            bm = C.bm_tube(pts, [fw * 0.55] * len(pts), segs=6, cap_start=True, cap_end=True, uv_metres=1.0, uv_swap=True)
            b.add(bm, frame_mat, uv="keep", smooth=True)
        else:
            p0 = cb + f * (depth + 0.02) + V((0, 0, h + fw / 2))
            beam(b, p0 - side * (w / 2 + fw), p0 + side * (w / 2 + fw), fw, frame_mat)
    return cb + V((0, 0, h / 2))


def round_window(b, center, r=0.35, facing=(0, -1, 0), frame_mat="M_WoodDark", glow=True, depth=0.05):
    f = V(facing).normalized()
    side = V((0, 0, 1)).cross(f).normalized()
    c = V(center)
    pts = [c + side * math.cos(a) * r + V((0, 0, math.sin(a) * r)) + f * depth for a in [i * math.tau / 20 for i in range(21)]]
    b.add(C.bm_tube(pts, [0.06] * 21, segs=6, cap_start=False, cap_end=False, uv_metres=1.0, uv_swap=True), frame_mat, uv="keep", smooth=True)
    # pane disc
    bm = bmesh.new()
    ring = [bm.verts.new(c + side * math.cos(a) * r + V((0, 0, math.sin(a) * r)) + f * (depth - 0.01)) for a in [i * math.tau / 20 for i in range(20)]]
    pane = bm.faces.new(ring)
    bm.normal_update()
    if pane.normal.dot(f) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    b.add(bm, "M_WindowGlow" if glow else "M_WoodDark", uv="box", smooth=False, ao=False)
    # mullions (cross)
    log(b, c - side * r + f * (depth + 0.01), c + side * r + f * (depth + 0.01), 0.022, frame_mat, segs=5)
    log(b, c - V((0, 0, r)) + f * (depth + 0.01), c + V((0, 0, r)) + f * (depth + 0.01), 0.022, frame_mat, segs=5)


def lantern(b, hang_point, scale=1.0, sockets=None):
    """Hanging iron lantern with a glowing core; returns the light position (socket_light)."""
    hp = V(hang_point)
    s = scale
    top = hp - V((0, 0, 0.08 * s))
    b.add(C.bm_tube([hp, top], [0.008 * s, 0.008 * s], segs=5), "M_Iron", uv="box")
    cap = C.bm_lathe([(0.12 * s, 0), (0.1 * s, 0.03 * s), (0.04 * s, 0.09 * s), (0.015 * s, 0.11 * s)], segs=8, uv_metres=0.5)
    C.transform(cap, loc=top - V((0, 0, 0.11 * s)))
    b.add(cap, "M_Iron", uv="box", smooth=30)
    body_c = top - V((0, 0, 0.24 * s))
    glow = C.bm_lathe([(0.0, -0.12 * s), (0.075 * s, -0.11 * s), (0.085 * s, 0.0), (0.075 * s, 0.11 * s), (0.0, 0.12 * s)], segs=8, uv_metres=0.5)
    C.transform(glow, loc=body_c)
    b.add(glow, "M_Flame", uv="box", smooth=True, ao=False)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        d = V((math.cos(a), math.sin(a), 0)) * 0.095 * s
        log(b, body_c + d - V((0, 0, 0.13 * s)), body_c + d + V((0, 0, 0.13 * s)), 0.008 * s, "M_Iron", segs=4)
    base = C.bm_cyl(0.1 * s, 0.03 * s, segs=8, center=body_c - V((0, 0, 0.15 * s)))
    b.add(base, "M_Iron", uv="box", smooth=30)
    return body_c


def chimney(b, base, height, r=0.28, mat="M_Stone"):
    """Stacked-stone chimney with a cap stone; returns the top (socket_smoke)."""
    base = V(base)
    z = 0.0
    k = 0
    while z < height:
        sh = RND.uniform(0.18, 0.28)
        ring_r = r * RND.uniform(0.95, 1.08)
        for j in range(5):
            a = j / 5 * math.tau + k * 0.6 + RND.uniform(-0.15, 0.15)
            c = base + V((math.cos(a) * ring_r * 0.75, math.sin(a) * ring_r * 0.75, z + sh / 2))
            st = C.bm_rock(1.0, seed=RND.randint(0, 9999), scale=(r * 0.62, r * 0.45, sh * 0.55), subd=2, facets=6, facet_depth=0.2,
                           roughness=0.1, flat_bottom=False)
            C.transform(st, loc=c, rot=(0, 0, a + math.pi / 2))
            b.add(st, mat, smooth=35, tint=jitter_tint(0.1))
        z += sh * 0.92
        k += 1
    capb = C.bm_box((r * 2.5, r * 2.5, 0.1), center=base + V((0, 0, z + 0.01)), bevel=0.02)
    b.add(capb, mat, smooth=40)
    return base + V((0, 0, z + 0.1))


def cone_roof(b, center, r_eave, z_eave, height, mat="M_Thatch", thick=0.25, segs=24, droop=0.25, lump=0.08, tilt=(0, 0),
              seed_=0, ring_eave_r=None):
    """Conical (witch-hat-ish) roof, eave ring at z_eave, with thickness and a lumpy drooping
    edge. Profile runs eave -> apex so V points up-slope (shingles/thatch convention)."""
    c = V(center)
    prof = []
    n = 8
    for i in range(n + 1):
        t = i / n
        r = r_eave * (1 - t) ** 1.15
        z = z_eave + height * (t ** 0.9) + (droop * (1 - t) ** 3 * -1)
        prof.append((max(r, 0.001), z))
    # underside (back towards the centre): inner ring
    under = [(r_eave * 0.97, z_eave - droop + thick * 0.2), (r_eave * 0.7, z_eave + thick * 0.4 - droop * 0.4)]
    full = list(reversed(under)) + [(r_eave * 1.0, z_eave - droop - thick * 0.15)] + prof[1:]
    bm = C.bm_lathe(full, segs=segs, uv_metres=EM.metres(mat), close_bottom=True, close_top=False)
    off = V((seed_ * 1.1, seed_ * 2.3, 0.5))
    for v in bm.verts:
        p = v.co
        rr = math.hypot(p.x, p.y)
        a = math.atan2(p.y, p.x)
        k = noise.fractal(V((math.cos(a) * 1.5, math.sin(a) * 1.5, p.z * 0.6)) + off, 0.5, 2.0, 3)
        scale_r = 1 + lump * k * min(1, rr / max(r_eave, 0.1) * 1.4)
        v.co.x, v.co.y = p.x * scale_r, p.y * scale_r
        v.co.z += lump * 0.8 * noise.noise(V((math.cos(a) * 3, math.sin(a) * 3, 1)) + off) * (rr / max(r_eave, 0.1)) ** 2
        # tilt / crooked tip
        h = (v.co.z - z_eave) / max(height, 0.1)
        if h > 0:
            v.co.x += tilt[0] * h * h * height
            v.co.y += tilt[1] * h * h * height
    C.transform(bm, loc=c)
    b.add(bm, mat, uv="keep", smooth=50)
    # rolled, lumpy eave
    n = segs * 2
    pts = []
    for i in range(n + 1):
        a = i / n * math.tau
        k = noise.fractal(V((math.cos(a) * 1.5, math.sin(a) * 1.5, z_eave * 0.6)) + off, 0.5, 2.0, 3)
        rr = r_eave * (1 + lump * k * 0.9) * 0.99
        pts.append(c + V((math.cos(a) * rr, math.sin(a) * rr, z_eave - droop - thick * 0.05 + lump * 0.6 * noise.noise(V((math.cos(a) * 3, math.sin(a) * 3, 1)) + off))))
    pts[-1] = pts[0].copy()
    rad = [thick * (0.55 + 0.3 * noise.noise(V((i * 0.9, 0, 2)))) for i in range(n + 1)]
    rad[-1] = rad[0]
    eave = C.bm_tube(pts, rad, segs=8, cap_start=False, cap_end=False, uv_metres=EM.metres(mat), uv_swap=True)
    b.add(eave, mat, uv="keep", smooth=True)
    # tip knot
    tip = c + V((tilt[0] * height, tilt[1] * height, z_eave + height))
    b.add(C.bm_sphere(thick * 0.9, tip, (1, 1, 1.3), subd=2), mat, smooth=True)


def gable_roof(b, x0, x1, y0, y1, z_eave, ridge_h, mat="M_Thatch", thick=0.22, overhang=0.35, sag=0.06):
    """Gable roof with the ridge along X. Each slope is a thick slab; V runs up-slope."""
    yc = (y0 + y1) / 2
    half = (y1 - y0) / 2 + overhang
    xs0, xs1 = x0 - overhang, x1 + overhang
    for side in (-1, 1):
        # the two slopes overlap at the ridge: stagger their gable-end faces so they never z-fight
        xs0, xs1 = (x0 - overhang - 0.012, x1 + overhang + 0.012) if side < 0 else (x0 - overhang, x1 + overhang)
        nx = 8
        ny = 5
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.verify()
        top, bot = [], []
        m = EM.metres(mat)
        for j in range(ny + 1):
            rowt, rowb = [], []
            t = j / ny          # 0 eave -> 1 ridge
            for i in range(nx + 1):
                u = i / nx
                x = xs0 + (xs1 - xs0) * u
                y = yc + side * half * (1 - t)
                z = z_eave + ridge_h * t - sag * math.sin(math.pi * u) * (1 - abs(2 * t - 1))
                z += noise.noise(V((x * 0.7, y * 0.7, 3))) * 0.04 * (1 - t)
                nrm = V((0, side * ridge_h, half)).normalized()
                pt = V((x, y, z))
                rowt.append(bm.verts.new(pt + nrm * thick / 2))
                rowb.append(bm.verts.new(pt - nrm * thick / 2))
            top.append(rowt)
            bot.append(rowb)
        L = math.hypot(half, ridge_h)
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
                f2 = bm.faces.new((bot[j][i + 1], bot[j][i], bot[j + 1][i], bot[j + 1][i + 1]))
                for ff in (f, f2):
                    for loop in ff.loops:
                        co = loop.vert.co
                        uu = (co.x - xs0) / m
                        tt = 1 - abs(co.y - yc) / half
                        loop[uvl].uv = (uu, tt * L / m)
        # edges: eave, gable ends
        for i in range(nx):
            bm.faces.new((bot[0][i], bot[0][i + 1], top[0][i + 1], top[0][i]))
        for j in range(ny):
            bm.faces.new((top[j][0], top[j + 1][0], bot[j + 1][0], bot[j][0]))
            bm.faces.new((bot[j][nx], bot[j + 1][nx], top[j + 1][nx], top[j][nx]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, mat, uv="keep", smooth=50)
    # ridge cap
    xs0, xs1 = x0 - overhang, x1 + overhang
    log(b, (xs0 - 0.05, yc, z_eave + ridge_h + thick * 0.35), (xs1 + 0.05, yc, z_eave + ridge_h + thick * 0.35), thick * 0.7,
        mat if mat == "M_Thatch" else "M_WoodDark", segs=8)


def timber_wall(b, p0, p1, z0, h, thick=0.18, infill="M_Plaster", frame="M_WoodDark", windows=(), door_gap=None,
                center=None, door_w=1.0, end_studs=(True, True)):
    """Half-timbered wall segment between p0 and p1 (base line). The timber frame and windows sit
    on the OUTWARD face: by default outward = right of p0->p1 (Z x dir); pass `center` (a point
    inside the building) to pick the side facing away from it. windows: list of (u along, z centre,
    r). Studs and braces never cross a window or the door gap (u = door_gap, width door_w)."""
    p0, p1 = V(p0), V(p1)
    d = (p1 - p0)
    L = d.length
    d.normalize()
    out = d.cross(V((0, 0, 1))).normalized()   # right-hand side
    if center is not None:
        mid = (p0 + p1) / 2
        to = V((mid.x - center[0], mid.y - center[1], 0))
        if to.dot(out) < 0:
            out = -out
    # infill slab
    bm = C.bm_box((L, thick * 0.8, h), center=(0, 0, h / 2))
    rh = d.cross(V((0, 0, 1))).normalized()       # keep a right-handed basis (normals stay outward)
    bm.transform(Matrix((d, -rh, V((0, 0, 1)))).transposed().to_4x4())
    bmesh.ops.translate(bm, vec=(p0 + p1) / 2 + V((0, 0, z0)), verts=bm.verts)
    b.add(bm, infill, smooth=False, tint=jitter_tint(0.05))
    # frame
    fo = out * (thick * 0.42)
    for z in (z0 + 0.06, z0 + h - 0.06):
        beam(b, p0 + V((0, 0, z)) + fo, p1 + V((0, 0, z)) + fo, 0.16, frame)

    def blocked(u0, u1, z0_, z1_):
        """Does the band u0..u1 x z0_..z1_ (wall-local) hit a window or the door gap?"""
        for u, zc, r in windows:
            if u1 > u - r - 0.1 and u0 < u + r + 0.1 and z1_ > zc - r - 0.1 and z0_ < zc + r + 0.1:
                return (u, zc, r)
        if door_gap is not None and u1 > door_gap - door_w / 2 - 0.12 and u0 < door_gap + door_w / 2 + 0.12:
            return (door_gap, 0, 0)
        return None

    n = max(2, int(L / 1.2))
    for i in range(n + 1):
        u = L * i / n
        p = p0.lerp(p1, i / n) + fo
        if (i == 0 and not end_studs[0]) or (i == n and not end_studs[1]):
            continue        # the neighbouring wall (or a post) already stands on this corner: no doubled, z-fighting stud
        hit = blocked(u - 0.075, u + 0.075, 0, h)
        if hit is None or i in (0, n):
            beam(b, p + V((0, 0, z0)), p + V((0, 0, z0 + h)), 0.15, frame)
        elif hit[2] > 0:   # stud interrupted by a window: below + above it
            u_, zc, r = hit
            if zc - r - 0.12 > 0.15:
                beam(b, p + V((0, 0, z0)), p + V((0, 0, z0 + zc - r - 0.1)), 0.15, frame)
            if zc + r + 0.1 < h - 0.15:
                beam(b, p + V((0, 0, z0 + zc + r + 0.1)), p + V((0, 0, z0 + h)), 0.15, frame)
    for i in range(n):
        ua, uc = L * i / n, L * (i + 1) / n
        if blocked(ua, uc, 0.1, h * 0.55) is not None:
            continue
        a = p0.lerp(p1, i / n) + fo
        c = p0.lerp(p1, (i + 1) / n) + fo
        if RND.random() < 0.6:
            beam(b, a + V((0, 0, z0 + 0.1)), c + V((0, 0, z0 + h * 0.55)), 0.11, frame)
    for u, zc, r in windows:
        wc = p0 + d * u + V((0, 0, z0 + zc))
        round_window(b, wc, r, facing=out, depth=thick * 0.5)
        # sill + little head board so the window sits in the frame
        sp = wc + out * (thick * 0.42 + 0.03) - V((0, 0, r + 0.07))
        plank(b, sp - d * (r + 0.12), sp + d * (r + 0.12), 0.12, 0.06, frame, up=(0, 0, 1))
    return out


def gable_end(b, x, y0, y1, z_base, z_fn, outward, thick=0.144, infill="M_Plaster", frame="M_WoodDark", vent=True):
    """Solid gable infill at x (gable faces +-X) from y0..y1, base z_base, top edge z_fn(y) (the roof
    underside, plus a little so it tucks into the roof). Timber king post + collar + an optional
    round vent window on the outward face."""
    sgn = 1 if outward > 0 else -1
    ys = [y0 + (y1 - y0) * i / 8 for i in range(9)]
    outline = [(y0, z_base)] + [(y, max(z_base + 0.01, z_fn(y))) for y in ys] + [(y1, z_base)]
    bm = bmesh.new()
    A_ = [bm.verts.new((x - thick / 2, y, z)) for y, z in outline]
    B_ = [bm.verts.new((x + thick / 2, y, z)) for y, z in outline]
    n = len(outline)
    bm.faces.new(A_)
    bm.faces.new(list(reversed(B_)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((A_[i], A_[j], B_[j], B_[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
    b.add(bm, infill, smooth=False, tint=jitter_tint(0.05))
    xf = x + sgn * (thick / 2 + 0.035)
    ym = (y0 + y1) / 2
    ztop = z_fn(ym) - 0.08
    zc = z_base + (ztop - z_base) * 0.36
    beam(b, (xf, ym, z_base), (xf, ym, zc), 0.13, frame)
    for s in (-1, 1):   # raking braces under the roof line
        yy = ym + s * (y1 - y0) * 0.36
        beam(b, (xf, ym + s * 0.3, zc), (xf, yy, z_fn(yy) - 0.1), 0.1, frame)
    beam(b, (xf, ym - (y1 - y0) * 0.3, zc), (xf, ym + (y1 - y0) * 0.3, zc), 0.12, frame)
    if vent and ztop - zc > 0.7:
        round_window(b, V((x, ym, zc + 0.12 + min(0.22, (ztop - zc) * 0.3) + 0.04)), min(0.22, (ztop - zc) * 0.3),
                     facing=(sgn, 0, 0), depth=thick / 2 + 0.02)


def gable_roof_underside(z_eave, ridge_h, y0, y1, overhang, thick=0.22):
    """z of the gable roof's underside at y (matches gable_roof)."""
    yc = (y0 + y1) / 2
    half = (y1 - y0) / 2 + overhang
    cosang = half / math.hypot(half, ridge_h)

    def fn(y):
        t = 1 - min(1.0, abs(y - yc) / half)
        return z_eave + ridge_h * t - thick / 2 / cosang
    return fn


def gable_eave_for_wall(wall_top, ridge_h, y0, y1, overhang, thick=0.22):
    """z_eave for gable_roof so that the roof underside meets the eave walls' top exactly."""
    half = (y1 - y0) / 2 + overhang
    cosang = half / math.hypot(half, ridge_h)
    return wall_top - ridge_h * (overhang / half) + thick / 2 / cosang


# ============================================================================ dressing pass: reliefs, wheels, carts, rails

def frame_matrix(center, normal, up):
    """Local frame on a surface: X = right (up x normal), Y = up (projected onto the surface), Z = normal (out)."""
    n = V(normal).normalized()
    u = V(up)
    u = u - n * u.dot(n)
    if u.length < 1e-4:
        u = n.orthogonal()
    u.normalize()
    r = u.cross(n).normalized()
    m = Matrix((r, u, n)).transposed().to_4x4()
    m.translation = V(center)
    return m


def relief_poly(b, outline, center, normal, up, depth=0.025, embed=0.012, mat="M_StoneWarm", tint=None, smooth=False, bevel=0.0):
    """Raised relief: a 2D outline [(x, y), ...] (x = right, y = up, metres) extruded `depth` out of the
    surface at `center`, embedded `embed` into it so it never floats."""
    m = frame_matrix(center, normal, up)
    bm = C.bm_extrude(outline, -embed, depth, bevel=bevel)
    bm.transform(m)
    C.box_uv(bm, EM.metres(mat) or 1.0, (RND.random(), RND.random()))
    b.add(bm, mat, uv="keep", smooth=smooth, tint=tint or jitter_tint(0.04))


def leaf_outline(size, width=0.4, steps=14):
    """Pointed leaf outline (centre at the origin, tip up), `size` long."""
    right = [(math.sin(math.pi * (i / steps) ** 0.9) * size * width * 0.5, (i / steps) * size - size / 2) for i in range(steps + 1)]
    return right + [(-x, y) for x, y in reversed(right[1:-1])]


def emblem_relief(b, center, normal, up, size=0.5, mat="M_StoneWarm", depth=0.025, antlers=True, tint=None):
    """The Warden's leaf-and-antler emblem as a raised relief: a pointed leaf with a midrib and side
    veins, flanked by two antler beams curling up and out. `center` lies on the carved surface,
    `normal` points out of it, `size` = leaf length (the whole emblem is ~1.3 x 1.1 size)."""
    m = frame_matrix(center, normal, up)
    relief_poly(b, leaf_outline(size), center, normal, up, depth, mat=mat, tint=tint)
    rib = C.bm_box((size * 0.035, size * 0.8, depth * 0.6), center=(0, -size * 0.04, depth + depth * 0.25))
    rib.transform(m)
    b.add(rib, mat, uv="box", smooth=False, tint=tint)
    for k in range(1, 5):
        y = -size * 0.32 + size * 0.16 * k
        for s in (-1, 1):
            vein = C.bm_box((size * 0.02, size * 0.17, depth * 0.5), center=(0, size * 0.085, 0))
            vein.transform(Matrix.Rotation(-s * 0.75, 4, "Z"))
            vein.transform(Matrix.Translation((s * size * 0.03, y, depth + depth * 0.2)))
            vein.transform(m)
            b.add(vein, mat, uv="box", smooth=False, tint=tint)
    if antlers:
        um = EM.metres(mat) or 1.0
        for s in (-1, 1):
            pts = [V((s * 0.34, -0.12, 0)), V((s * 0.5, 0.1, 0)), V((s * 0.62, 0.4, 0)), V((s * 0.58, 0.66, 0)), V((s * 0.44, 0.84, 0))]
            pts = [p * size + V((0, 0, depth * 0.35)) for p in pts]
            rad = [size * r for r in (0.05, 0.045, 0.036, 0.026, 0.012)]
            sp, sr = C.smooth_path(pts, rad, sub=3)
            beam_ = C.bm_tube(sp, sr, segs=7, cap_start=True, uv_metres=um, tip_point=True)
            beam_.transform(m)
            b.add(beam_, mat, uv="keep", smooth=True, tint=tint)
            for i, (dx, dy) in ((1, (-0.22, 0.3)), (2, (0.28, 0.24)), (3, (-0.2, 0.26))):
                p = pts[i]
                tine = C.bm_tube([p, p + V((s * dx * size, dy * size, 0))], [sr[i * 3] * 0.8, size * 0.01], segs=6, cap_start=False,
                                 uv_metres=um, tip_point=True)
                tine.transform(m)
                b.add(tine, mat, uv="keep", smooth=True, tint=tint)


def spoked_wheel(b, center, R=0.55, width=0.08, spokes=8, rim="M_WoodDark", spoke="M_Wood", tyre=True, rot=(0, 0, 0)):
    """Spoked cart wheel in the YZ plane (axle along X) centred at `center`; `rot` (Euler) tilts it
    about its centre (a wheel lying on the ground: rot=(0, pi/2, 0))."""
    from mathutils import Euler
    M_ = Matrix.Translation(V(center)) @ Euler(rot).to_matrix().to_4x4()
    n = 28
    ring = [V((0, math.cos(a) * R, math.sin(a) * R)) for a in [i * math.tau / n for i in range(n + 1)]]
    rb = C.bm_tube(ring, [width * 0.55] * (n + 1), segs=6, cap_start=False, cap_end=False, uv_metres=EM.metres(rim), uv_swap=True)
    rb.transform(M_)
    b.add(rb, rim, uv="keep", smooth=True, tint=jitter_tint(0.06))
    if tyre:
        rr = R + width * 0.35
        tb = C.bm_tube([V((0, math.cos(a) * rr, math.sin(a) * rr)) for a in [i * math.tau / n for i in range(n + 1)]],
                       [width * 0.22] * (n + 1), segs=5, cap_start=False, cap_end=False, uv_metres=1.0)
        tb.transform(M_)
        b.add(tb, "M_Iron", uv="keep", smooth=True)
    for k in range(spokes):
        a = k / spokes * math.tau
        L = R - width * 0.3
        sp = C.bm_box((width * 0.55, width * 0.5, L), center=(0, 0, L / 2 + width * 0.25), bevel=0.006, segs=1)
        sp.transform(Matrix.Rotation(a, 4, "X"))
        C.box_uv(sp, EM.metres(spoke), (RND.random(), RND.random()))
        sp.transform(M_)
        b.add(sp, spoke, uv="keep", smooth=30, tint=jitter_tint(0.06))
    hub = C.bm_cyl(width * 1.3, width * 2.6, segs=10, center=(0, 0, -width * 1.3), bevel=0.012)
    hub.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
    hub.transform(M_)
    b.add(hub, rim, uv="box", smooth=30, tint=jitter_tint(0.05))


def hand_cart(b, rnd, broken=False, mossy=False, bed_w=1.0, bed_l=1.6, R=0.55):
    """Two-wheeled wooden hand cart facing -Y (~3 m long): plank bed with low side boards, an axle
    with two spoked wheels under it, two shafts with a crossbar handle towards -Y and a pair of prop
    legs under the front. broken: the +X wheel is off (it lies beside the cart), the cart tips onto
    its bare axle end, the +X shaft is snapped and a bed plank is missing. Returns the loose wheel's
    position (or None)."""
    z_bed = R + 0.1
    moss = (0.62, 1.2, 7, "M_Moss", 0.3) if mossy else None
    y0, y1 = -bed_l / 2, bed_l / 2
    for x in (-bed_w / 2 + 0.08, bed_w / 2 - 0.08):
        beam(b, (x, y0 - 0.05, z_bed - 0.07), (x, y1 + 0.05, z_bed - 0.07), 0.09)
    for y in (y0 + 0.1, 0.0, y1 - 0.1):
        beam(b, (-bed_w / 2 - 0.15, y, z_bed - 0.07), (bed_w / 2 + 0.15, y, z_bed - 0.07), 0.08)
    n = 5
    bw = bed_w / n
    for i in range(n):
        if broken and i == 2:
            continue
        x = -bed_w / 2 + bw * (i + 0.5)
        plank(b, (x, y0, z_bed - 0.02), (x, y1, z_bed - 0.02), bw - 0.015, 0.035, "M_Wood", moss=moss)
    for sx in (-1, 1):
        x = sx * (bed_w / 2 + 0.02)
        plank(b, (x, y0, z_bed + 0.16), (x, y1, z_bed + 0.16), 0.3, 0.03, "M_Wood", up=(1, 0, 0), moss=moss)
        for y in (y0 + 0.08, y1 - 0.08):
            beam(b, (x + sx * 0.03, y, z_bed - 0.05), (x + sx * 0.03, y, z_bed + 0.36), 0.06)
    plank(b, (-bed_w / 2 - 0.04, y1 + 0.02, z_bed + 0.16), (bed_w / 2 + 0.04, y1 + 0.02, z_bed + 0.16), 0.3, 0.03, "M_Wood", up=(0, 1, 0),
          moss=moss)
    log(b, (-bed_w / 2 - 0.25, 0, R), (bed_w / 2 + 0.25, 0, R), 0.045, "M_WoodDark", segs=8)
    wx = bed_w / 2 + 0.16
    spoked_wheel(b, (-wx, 0, R), R, 0.08)
    if not broken:
        spoked_wheel(b, (wx, 0, R), R, 0.08)
    for sx in (-1, 1):
        p0 = V((sx * (bed_w / 2 - 0.06), y0 + 0.2, z_bed - 0.1))
        p1 = V((sx * 0.3, y0 - 1.3, z_bed))
        if broken and sx > 0:
            p1 = p0 + (p1 - p0) * 0.45
            bm = C.bm_tube([p0, p1], [0.035, 0.03], segs=7, uv_metres=EM.metres("M_WoodDark"), rough=0.08, seed=3, tip_point=True,
                           uv_swap=True)
            b.add(bm, "M_WoodDark", uv="keep", smooth=True, tint=jitter_tint(0.06))
        else:
            log(b, p0, p1, 0.035, "M_WoodDark", segs=7, r2=0.03)
        log(b, V((sx * 0.3, y0 + 0.12, z_bed - 0.1)), V((sx * 0.3, y0 + 0.12, -0.02)), 0.03, "M_WoodDark", segs=6)
    if not broken:
        log(b, V((-0.3, y0 - 1.3, z_bed)), V((0.3, y0 - 1.3, z_bed)), 0.03, "M_WoodDark", segs=6)
    wheel_pos = None
    if broken:
        th = 0.0
        while th < 1.2 and R * math.cos(th) - 2 * wx * math.sin(th) > 0.05:   # tip until the bare axle end is 5 cm off the ground
            th += 0.005
        piv = V((-wx, 0, 0))
        M_ = Matrix.Translation(piv) @ Matrix.Rotation(th, 4, "Y") @ Matrix.Translation(-piv)
        for v in b.bm.verts:
            v.co = M_ @ v.co
        wheel_pos = V((wx + 0.9, y0 + 0.3, 0.1))
        spoked_wheel(b, wheel_pos, R, 0.08, rot=(0, math.pi / 2 - 0.12, 0.5))
        piece0 = V((0.7, y0 - 0.5, 0.03))
        bm = C.bm_tube([piece0, piece0 + V((-0.2, -0.65, 0.0))], [0.03, 0.03], segs=7, uv_metres=EM.metres("M_WoodDark"), rough=0.08,
                       seed=5, tip_point=True, uv_swap=True)
        b.add(bm, "M_WoodDark", uv="keep", smooth=True, tint=jitter_tint(0.06))
    return wheel_pos


def split_rail(b, p0, p1, r=0.055, mat="M_WoodDark", seed=0):
    """Rough split rail (flattened, uneven) between p0 and p1."""
    p0, p1 = V(p0), V(p1)
    pts = [p0.lerp(p1, i / 4) for i in range(5)]
    rad = [r * (0.92 + 0.12 * math.sin(i * 1.7 + seed)) for i in range(5)]
    bm = C.bm_tube(pts, rad, segs=7, uv_metres=EM.metres(mat), rough=0.12, seed=seed, flat=0.65, uv_swap=True)
    b.add(bm, mat, uv="keep", smooth=True, tint=jitter_tint(0.09))
