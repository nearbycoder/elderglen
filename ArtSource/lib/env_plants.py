"""Plant generators: branching trees, leaf blobs, curved strips (fronds, reeds, blades).

All geometry is returned as bmesh parts and added to an env_core.Builder by the caller.
"""
import math
import random

import bmesh
from mathutils import Matrix, Quaternion, Vector, noise

import env_core as C
import env_materials as EM

V = C.V


def bm_strip(points, widths, rect, side=None, uv_flip=False):
    """Ribbon along `points` (base -> tip) with per-point width, textured with an atlas `rect`
    (u0, v0, u1, v1): v runs base->tip. `side` is the ribbon's width direction (per point list or
    single vector); defaults to horizontal perpendicular to the path."""
    pts = [V(p) for p in points]
    n = len(pts)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    L = [0.0]
    for i in range(1, n):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    tot = L[-1] or 1
    rows = []
    for i, p in enumerate(pts):
        if side is None:
            t = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
            s = t.cross(V((0, 0, 1)))
            if s.length < 1e-3:
                s = V((1, 0, 0))
            s.normalize()
        elif isinstance(side, (list, tuple)) and len(side) == n and not isinstance(side[0], (int, float)):
            s = V(side[i]).normalized()
        else:
            s = V(side).normalized()
        w = widths[i] if hasattr(widths, "__len__") else widths
        rows.append((bm.verts.new(p - s * w / 2), bm.verts.new(p + s * w / 2)))
    u0, v0, u1, v1 = rect
    if uv_flip:
        u0, u1 = u1, u0
    for i in range(n - 1):
        f = bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
        ta, tb = L[i] / tot, L[i + 1] / tot
        for loop, uv in zip(f.loops, ((u0, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * ta),
                                      (u1, v0 + (v1 - v0) * tb), (u0, v0 + (v1 - v0) * tb))):
            loop[uvl].uv = uv
    bm.normal_update()
    return bm


def bm_card_oriented(center, w, h, rect, normal, up_hint=(0, 0, 1), roll=0.0):
    """Centered card facing `normal`, rotated by `roll` around it."""
    nrm = V(normal).normalized()
    up = V(up_hint)
    up = (up - nrm * up.dot(nrm))
    if up.length < 1e-3:
        up = V((1, 0, 0)) - nrm * nrm.x
    up.normalize()
    if roll:
        q = Quaternion(nrm, roll)
        up = q @ up
    right = up.cross(nrm).normalized()
    c = V(center)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    vs = [bm.verts.new(c - right * w / 2 - up * h / 2), bm.verts.new(c + right * w / 2 - up * h / 2),
          bm.verts.new(c + right * w / 2 + up * h / 2), bm.verts.new(c - right * w / 2 + up * h / 2)]
    f = bm.faces.new(vs)
    u0, v0, u1, v1 = rect
    for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        loop[uvl].uv = uv
    bm.normal_update()
    return bm


# ============================================================================ branching

class Branch:
    def __init__(self, pts, radii, depth):
        self.pts, self.radii, self.depth = pts, radii, depth


def grow(rnd, start, direction, length, radius, depth, P, out, parent_up=None):
    """Recursive branch growth. P = params dict. Appends Branch objects to `out`."""
    segs = max(3, int(P["segs"][min(depth, len(P["segs"]) - 1)]))
    d = V(direction).normalized()
    pts = [V(start)]
    radii = [radius]
    seed_off = V((rnd.random() * 100, rnd.random() * 100, rnd.random() * 100))
    step = length / segs
    for i in range(1, segs + 1):
        t = i / segs
        wig = noise.noise_vector(pts[-1] * P.get("wiggle_freq", 0.35) + seed_off) * P["wiggle"][min(depth, len(P["wiggle"]) - 1)]
        d = (d + wig + V((0, 0, P["up"][min(depth, len(P["up"]) - 1)])) * 0.15).normalized()
        if P.get("gravity") and depth > 0:
            d = (d - V((0, 0, P["gravity"] * t))).normalized()
        pts.append(pts[-1] + d * step)
        radii.append(radius * (1 - t * P["taper"][min(depth, len(P["taper"]) - 1)]) + P.get("min_r", 0.01))
    out.append(Branch(pts, radii, depth))
    if depth >= P["max_depth"]:
        return
    nchild = P["children"][depth]
    nchild = rnd.randint(max(1, nchild - 1), nchild + 1)
    az = rnd.random() * math.tau
    for k in range(nchild):
        t = P["child_t"][depth][0] + (P["child_t"][depth][1] - P["child_t"][depth][0]) * (k + rnd.random() * 0.8) / nchild
        t = min(0.97, t)
        idx = t * segs
        i0 = min(int(idx), segs - 1)
        f = idx - i0
        p = pts[i0].lerp(pts[i0 + 1], f)
        pr = radii[i0] * (1 - f) + radii[i0 + 1] * f
        par_d = (pts[i0 + 1] - pts[i0]).normalized()
        az += 2.39996 + rnd.uniform(-0.3, 0.3)  # golden angle phyllotaxis
        ang = math.radians(rnd.uniform(*P["angle"][depth]))
        perp = par_d.orthogonal().normalized()
        perp = Quaternion(par_d, az) @ perp
        cd = (par_d * math.cos(ang) + perp * math.sin(ang)).normalized()
        cl = length * P["len_ratio"][depth] * (1 - t * P.get("len_falloff", 0.4)) * rnd.uniform(0.8, 1.15)
        cr = max(P.get("min_r", 0.01), pr * P["rad_ratio"][depth])
        grow(rnd, p - par_d * pr * 0.2, cd, cl, cr, depth + 1, P, out)


def branches_to_builder(b, branches, material, P, rough=0.06, seed=0, uv_m=1.6, root_flare=None):
    for i, br in enumerate(branches):
        segs = P["ring"][min(br.depth, len(P["ring"]) - 1)]
        radii = list(br.radii)
        pts = list(br.pts)
        if br.depth == 0 and root_flare:
            # flare the trunk base and push the first ring slightly below ground
            fl, fh = root_flare
            radii = [r * (1 + fl * math.exp(-(p.z - pts[0].z) / fh)) for r, p in zip(radii, pts)]
            pts[0] = pts[0] - V((0, 0, 0.15))
        part = C.bm_tube(pts, radii, segs=segs, cap_start=br.depth == 0, cap_end=True, uv_metres=uv_m,
                         rough=rough if br.depth < 2 else 0.0, seed=seed + i, tip_point=br.depth > 0)
        b.add(part, material, uv="keep", smooth=True)


def leaf_blobs(branches, P, rnd):
    """Blob centres for leaf clusters: ends and outer points of the finest branches."""
    blobs = []
    md = max(br.depth for br in branches)
    for br in branches:
        if br.depth >= md - (1 if P.get("blob_parent_depth") else 0) and br.depth >= P.get("blob_min_depth", 1):
            n = len(br.pts)
            picks = [n - 1] + ([n // 2] if n > 4 and rnd.random() < P.get("mid_blob", 0.5) else [])
            for idx in picks:
                blobs.append((br.pts[idx].copy(), (br.pts[-1] - br.pts[0]).normalized()))
    return blobs


def canopy_cards(b, blobs, crown_c, material, rects, P, rnd, wind_fn):
    """Cards around each blob, facing out from the crown centre (reads as a full canopy)."""
    count = 0
    for bc, bdir in blobs:
        nc = rnd.randint(*P["cards_per_blob"])
        phase = rnd.random()
        for k in range(nc):
            off = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.7))) * P["blob_r"] * 0.45
            c = bc + off
            out = (c - crown_c)
            out.z *= P.get("flatten", 0.7)
            out = out.normalized() if out.length > 1e-3 else V((0, 0, 1))
            nrm = (out * P.get("outward", 0.65) + V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * 0.55).normalized()
            s = P["card"] * rnd.uniform(0.8, 1.2)
            rect = rects[rnd.randrange(len(rects))]
            up_hint = (bdir + V((0, 0, 0.6))).normalized()
            card = bm_card_oriented(c, s, s, rect, nrm, up_hint, roll=rnd.uniform(-0.6, 0.6))
            wf = wind_fn(phase)
            b.add(card, material, uv="keep", wind=wf, smooth=True)
            count += 1
    return count


TREE_PRESETS = {
    "oak": dict(segs=[8, 5, 4, 3], ring=[16, 9, 6, 4], wiggle=[0.08, 0.3, 0.45, 0.5], up=[0.8, 0.35, 0.2, 0.1],
                taper=[0.6, 0.7, 0.75, 0.8], max_depth=3, children=[6, 3, 3], child_t=[(0.5, 0.97), (0.25, 0.95), (0.2, 0.95)],
                angle=[(45, 72), (25, 60), (25, 55)], len_ratio=[0.72, 0.6, 0.5], rad_ratio=[0.6, 0.55, 0.6],
                gravity=0.08, min_r=0.012, card=1.35, blob_r=1.6, cards_per_blob=(7, 9), flatten=0.55, mid_blob=0.6,
                len_falloff=0.5),
    "birch": dict(segs=[10, 5, 3], ring=[12, 6, 4], wiggle=[0.04, 0.2, 0.3], up=[1.4, 0.5, 0.1],
                  taper=[0.75, 0.7, 0.8], max_depth=2, children=[13, 5], child_t=[(0.32, 0.98), (0.15, 0.95)],
                  angle=[(28, 50), (25, 55)], len_ratio=[0.42, 0.55], rad_ratio=[0.45, 0.6],
                  gravity=0.3, min_r=0.008, card=1.15, blob_r=1.1, cards_per_blob=(5, 7), flatten=0.9, mid_blob=0.9,
                  shape=0.4),
    "pine": dict(segs=[12, 3], ring=[12, 5], wiggle=[0.02, 0.08], up=[2.0, -0.05],
                 taper=[0.92, 0.7], max_depth=1, children=[26], child_t=[(0.18, 0.98)],
                 angle=[(70, 95)], len_ratio=[0.24], rad_ratio=[0.22], len_falloff=0.95,
                 gravity=0.15, min_r=0.01),
}
