"""Trees, logs and stumps -> Assets/Game/Art/Environment/Trees/*.fbx

    blender -b -P ArtSource/environment/build_trees.py -- [asset ids...]

Trees carry <Id>_LOD0 / <Id>_LOD1 meshes, an <Id>_LOD2 impostor (two crossed cards textured with a
baked front + side view, env_impostor.py) plus a `collider` (trunk only). Leaves are alpha cards
(foliage shader, wind in vertex colour); bark is lit with baked AO in vertex colour.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
from mathutils import Quaternion, noise  # noqa: E402

import env_core as C  # noqa: E402
import env_impostor as I  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402

V = C.V
CAT = "Trees"


# ============================================================================ canopy clusters

def leaf_cluster(cards, c, s, outward, up_hint, rnd, phase, lod1=True):
    """Three crossed cards per leaf clump: a cap facing out of the crown plus an X pair whose planes
    CONTAIN the outward axis. Whatever the view direction, at least one card of the clump is seen
    at >= ~45 degrees, so the canopy never shows razor-thin edge-on slivers at the silhouette."""
    out = V(outward).normalized()
    cap_n = (out + V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))) * 0.22).normalized()
    cards.append(dict(c=c, s=s, rect=EM.ATLAS4[rnd.randrange(4)], n=cap_n, up=up_hint, roll=rnd.uniform(-0.9, 0.9),
                      phase=phase, lod1=lod1))
    t1 = out.orthogonal().normalized()
    t1 = Quaternion(out, rnd.uniform(0, math.pi)) @ t1
    t2 = out.cross(t1).normalized()
    for k, t in enumerate((t1, t2)):
        nrm = (t + out * 0.28).normalized()
        cards.append(dict(c=c + out * s * 0.1, s=s * rnd.uniform(0.78, 0.92), rect=EM.ATLAS4[rnd.randrange(4)], n=nrm, up=out,
                          roll=rnd.uniform(-0.3, 0.3), phase=phase, lod1=lod1 and k == 0))


def crown_fill(blobs, crown_c, rxy, rz, reach, count, rnd, below_bias=0.6):
    """Extra clump positions on the crown ellipsoid shell (mostly its underside) close to existing
    blobs: thickens the canopy seen from below without leaves floating away from the branches."""
    out = []
    tries = 0
    while len(out) < count and tries < count * 30:
        tries += 1
        u = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        if u.z > 0.2 and rnd.random() < below_bias:
            u.z = -abs(u.z)
        k = rnd.uniform(0.72, 0.97)
        p = crown_c + V((u.x * rxy * k, u.y * rxy * k, u.z * rz * k))
        if min((p - bc).length for bc, _ in blobs) > reach:
            continue
        nrm = V((u.x / rxy, u.y / rxy, u.z / rz)).normalized()
        out.append((p, nrm))
    return out


# ============================================================================ broadleaf / birch

def broadleaf(asset_id, seed, height, preset="oak", bark="M_BarkOak", leaf="M_LeafOak", trunk_r=0.4,
              lean=(0, 0), spread=1.0, roots=5, card_scale=1.0, notes=""):
    rnd = random.Random(seed)
    Pp = dict(P.TREE_PRESETS[preset])
    Pp["card"] *= card_scale
    if spread != 1.0:
        Pp["angle"] = [(a * spread, b * spread) for a, b in Pp["angle"]]
        Pp["len_ratio"] = [r * (1 + (spread - 1) * 0.6) for r in Pp["len_ratio"]]
    branches = []
    trunk_len = height * (0.5 if preset == "oak" else 0.8)
    P.grow(rnd, V((0, 0, 0)), V((lean[0], lean[1], 1)), trunk_len, trunk_r, 0, Pp, branches)
    # crown bounds
    pts = [p for br in branches for p in br.pts]
    zmax = max(p.z for p in pts)
    rad = max(math.hypot(p.x, p.y) for p in pts)
    crown_c = V((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), zmax * 0.62))
    blobs = P.leaf_blobs(branches, Pp, rnd)
    # shape the canopy: pull blob centres halfway onto a crown ellipsoid (rounded silhouette)
    tips = [bc for bc, _ in blobs]
    crown_bottom = trunk_len * (0.75 if preset == "oak" else 0.45)
    rz = (zmax - crown_bottom) / 2 + Pp["blob_r"] * 0.3
    crown_c = V((crown_c.x, crown_c.y, crown_bottom + rz))
    rxy = sorted(math.hypot(t.x - crown_c.x, t.y - crown_c.y) for t in tips)[int(len(tips) * 0.85)] if tips else 3
    shaped = []
    for bc, bdir in blobs:
        d = bc - crown_c
        dn = V((d.x / rxy, d.y / rxy, d.z / rz))
        L = dn.length
        if L > 1e-3:
            target = 1.0 if L > 0.55 else L
            k = Pp.get("shape", 0.55)
            dn = dn * ((L + (target - L) * k) / L)
        shaped.append((crown_c + V((dn.x * rxy, dn.y * rxy, dn.z * rz)), bdir))
    blobs = shaped
    cards = []
    cs = Pp["card"] * 0.82
    for bc, bdir in blobs:
        nclust = max(3, int(round(sum(Pp["cards_per_blob"]) / 2 / 2.2)))
        phase = rnd.random()
        for k in range(nclust):
            off = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.7))) * Pp["blob_r"] * 0.45
            c = bc + off
            out = c - crown_c
            out = V((out.x / rxy, out.y / rxy, out.z / rz))
            out = out.normalized() if out.length > 1e-3 else V((0, 0, 1))
            leaf_cluster(cards, c, cs * rnd.uniform(0.85, 1.15), out, (bdir + V((0, 0, 0.6))).normalized(), rnd, phase,
                         lod1=k % 2 == 0)
    for p, nrm in crown_fill(blobs, crown_c, rxy, rz, Pp["blob_r"] * 1.2, int(len(blobs) * 1.1), rnd):
        leaf_cluster(cards, p, cs * rnd.uniform(0.9, 1.15), nrm, V((0, 0, 1)), rnd, rnd.random(), lod1=rnd.random() < 0.5)
    crown_h = zmax
    objs = []
    for lod in (0, 1):
        b = C.Builder(f"{asset_id}_LOD{lod}")
        Pl = dict(Pp)
        if lod == 1:
            Pl["ring"] = [max(5, r // 2) for r in Pp["ring"]]
        brs = [br for br in branches if lod == 0 or br.depth < Pp["max_depth"]]
        P.branches_to_builder(b, brs, bark, Pl, rough=0.08, seed=seed, uv_m=EM.metres(bark), root_flare=(0.55, 0.7))
        # surface roots
        for k in range(roots if lod == 0 else 0):
            a = k / roots * math.tau + rnd.uniform(-0.3, 0.3)
            d = V((math.cos(a), math.sin(a), 0))
            L = trunk_r * rnd.uniform(1.6, 2.6)
            rp = [V((0, 0, trunk_r * 1.2)) + d * trunk_r * 0.3, d * (trunk_r * 0.9 + L * 0.25) + V((0, 0, trunk_r * 0.35)),
                  d * (trunk_r + L * 0.65) + V((0, 0, 0.0)), d * (trunk_r + L) + V((0, 0, -0.2))]
            b.add(C.bm_tube(rp, [trunk_r * 0.5, trunk_r * 0.4, trunk_r * 0.24, trunk_r * 0.12], segs=8, cap_start=False,
                            uv_metres=EM.metres(bark), rough=0.12, seed=seed + 50 + k, flat=0.55), bark, uv="keep")
        use = cards if lod == 0 else [cd for cd in cards if cd["lod1"]]
        sc = 1.0 if lod == 0 else 1.3
        for cd in use:
            card = P.bm_card_oriented(cd["c"], cd["s"] * sc, cd["s"] * sc, cd["rect"], cd["n"], cd["up"], cd["roll"])
            b.add(card, leaf, uv="keep", wind=C.wind_tree(0, crown_h, rad, cd["phase"], 0.8), normal_center=crown_c)
        ob = b.build(ao_dist=2.0, ao_samples=16 if lod == 0 else 8)
        objs.append(ob)
    lod2 = I.bake_impostor(objs[0], asset_id)
    trunk = branches[0]
    col_pts = [p for p in trunk.pts[: max(2, len(trunk.pts) * 2 // 3)]]
    col = C.collider_from_bm(C.bm_tube(col_pts, [trunk_r * 1.05] * len(col_pts), segs=8), "collider")
    tris = C.tri_count([objs[0]])
    C.finish_asset(objs + [lod2, col], CAT, asset_id,
                   notes=(notes or f"{preset} tree, {len(cards)} leaf cards, LOD0 {tris} tris, LOD1 {C.tri_count([objs[1]])} tris")
                   + f"; LOD2 = 2 crossed impostor cards (M_Impostor_{asset_id})",
                   render_kw=dict(pitch=10))


# ============================================================================ pine

def pine(asset_id, seed, height, trunk_r=0.35):
    """Conifer: whorls of drooping branches carrying needle sprays (three cards per station plus a
    hanging tip spray). The tiers taper towards the top, but every whorl is a little longer or
    shorter than its neighbours and the branches droop unevenly, so the silhouette is a soft, ragged
    cone instead of stacked rings; the two lowest whorls are half bare (dead, needle-less branches)
    and the lower trunk carries a couple of broken stubs."""
    rnd = random.Random(seed)
    Pp = dict(P.TREE_PRESETS["pine"])
    Pp["segs"] = [14, 3]
    branches = []
    P.grow(rnd, V((0, 0, 0)), V((0, 0, 1)), height, trunk_r, 0, Pp, branches)
    trunk = branches[0]
    branches = [trunk]
    bare = []
    whorls = int(height / 0.85)
    for w in range(whorls):
        t = 0.15 + 0.8 * w / whorls
        z = height * t
        nb = rnd.randint(4, 6)
        az0 = rnd.random() * math.tau
        tier = 0.86 + 0.28 * (noise.noise(V((seed * 0.37, w * 0.73, 1.5))) * 0.5 + 0.5)
        L0 = ((1 - t) ** 0.85 * height * 0.3 + 0.45) * tier
        for k in range(nb):
            a = az0 + k / nb * math.tau + rnd.uniform(-0.35, 0.35)
            L = L0 * rnd.uniform(0.8, 1.12)
            dead = w < 2 and rnd.random() < 0.5
            if dead:
                L *= rnd.uniform(0.35, 0.6)
            droop = rnd.uniform(-0.3, 0.08) - 0.2 * (1 - t)
            droop = max(droop, (1.3 - z) / L + 0.14)          # tips stay above z = 1.3 so the needle cards around them clear the ground
            d = V((math.cos(a), math.sin(a), droop))
            base = V((0, 0, z))
            pts = [base + d * (L * i / 3) + V((0, 0, -0.14 * L * (i / 3) ** 2)) for i in range(4)]
            r0 = max(0.02, trunk_r * (1 - t) * 0.35)
            br = P.Branch(pts, [r0, r0 * 0.7, r0 * 0.4, 0.01], 1)
            (bare if dead else branches).append(br)
    for k in range(2):      # broken stubs on the lower trunk
        z = height * rnd.uniform(0.12, 0.3)
        a = rnd.uniform(0, math.tau)
        d = V((math.cos(a), math.sin(a), rnd.uniform(-0.2, 0.3))).normalized()
        bare.append(P.Branch([V((0, 0, z)), V((0, 0, z)) + d * 0.35, V((0, 0, z)) + d * 0.55], [0.06, 0.045, 0.02], 1))
    cards = []
    for br in branches[1:]:
        d = (br.pts[-1] - br.pts[0])
        L = d.length
        d.normalize()
        n = max(1, int(L / 0.34))
        phase = rnd.random()
        side = d.cross(V((0, 0, 1))).normalized()
        for i in range(n):
            t = (i + 0.7) / n
            p = br.pts[0].lerp(br.pts[-1], t)
            s = min(2.0, 1.0 + L * 0.42) * rnd.uniform(0.85, 1.12)
            for tilt in (-0.5, 0.5):
                nrm = (V((0, 0, 1)) + side * tilt + V((rnd.gauss(0, .2), rnd.gauss(0, .2), 0))).normalized()
                cards.append(dict(c=p + d * s * 0.25, s=s, rect=EM.ATLAS4[rnd.randrange(4)], n=nrm, up=d, roll=0.0, phase=phase))
            # third, near-vertical card containing the branch: the spray reads from the side too (no slivers)
            nrm = (side + V((0, 0, 0.35)) + V((rnd.gauss(0, .1), rnd.gauss(0, .1), 0))).normalized()
            cards.append(dict(c=p + d * s * 0.25 - V((0, 0, s * 0.08)), s=s * 0.85, rect=EM.ATLAS4[rnd.randrange(4)], n=nrm, up=d,
                              roll=0.0, phase=phase))
        # a spray hanging below the branch tip: fuller, softer tiers
        nrm = (V((0, 0, 1)) + V((rnd.gauss(0, .3), rnd.gauss(0, .3), 0))).normalized()
        cards.append(dict(c=br.pts[-1] - V((0, 0, 0.25)), s=min(1.8, 0.9 + L * 0.35), rect=EM.ATLAS4[rnd.randrange(4)], n=nrm, up=d,
                          roll=rnd.uniform(-0.4, 0.4), phase=phase))
    # top tuft
    for k in range(5):
        a = k / 5 * math.tau
        nrm = V((math.cos(a), math.sin(a), 0.3)).normalized()
        cards.append(dict(c=V((0, 0, height - 0.5)), s=1.3, rect=EM.ATLAS4[k % 4], n=nrm, up=V((0, 0, 1)), roll=0, phase=0.5))
    objs = []
    for lod in (0, 1):
        b = C.Builder(f"{asset_id}_LOD{lod}")
        tr = branches[0]
        flare = [r * (1 + 0.6 * math.exp(-(p.z) / 0.5)) for r, p in zip(tr.radii, tr.pts)]
        b.add(C.bm_tube(tr.pts, flare, segs=12 if lod == 0 else 7, uv_metres=EM.metres("M_BarkPine"), rough=0.05,
                        seed=seed, tip_point=True), "M_BarkPine", uv="keep")
        if lod == 0:
            for i, br in enumerate(branches[1:]):
                b.add(C.bm_tube(br.pts, br.radii, segs=4, cap_start=False, uv_metres=1.0, tip_point=True), "M_BarkOak", uv="keep")
        for i, br in enumerate(bare if lod == 0 else bare[::2]):
            b.add(C.bm_tube(br.pts, br.radii, segs=5, cap_start=False, uv_metres=1.0, tip_point=True), "M_BarkPine", uv="keep",
                  tint=(0.8, 0.78, 0.74))
        use = cards if lod == 0 else cards[::2]
        sc = 1.0 if lod == 0 else 1.3
        for cd in use:
            b.add(P.bm_card_oriented(cd["c"], cd["s"] * sc, cd["s"] * sc, cd["rect"], cd["n"], cd["up"], cd["roll"]),
                  "M_PineNeedles", uv="keep", wind=C.wind_tree(0, height, height * 0.3, cd["phase"], 0.4),
                  normal_fn=lambda co, h=height: (co.x, co.y, max(0.3, (co.z - h * 0.4) / h) * 2 + 0.5), normal_blend=0.6)
        objs.append(b.build(ao_dist=1.5, ao_samples=12 if lod == 0 else 6))
    lod2 = I.bake_impostor(objs[0], asset_id)
    col_pts = [V((0, 0, 0)), V((0, 0, height * 0.6))]
    col = C.collider_from_bm(C.bm_tube(col_pts, [trunk_r * 1.2, trunk_r * 0.6], segs=8), "collider")
    C.finish_asset(objs + [lod2, col], CAT, asset_id,
                   notes=f"pine, {len(cards)} needle cards, {len(bare)} bare lower branches/stubs, LOD0 {C.tri_count([objs[0]])} tris, "
                         f"LOD1 {C.tri_count([objs[1]])} tris; LOD2 = 2 crossed impostor cards (M_Impostor_{asset_id})",
                   render_kw=dict(pitch=8))


# ============================================================================ giant ancient tree

def giant(asset_id, seed, height=34.0, trunk_r=2.6, lean=(0.04, 0.02)):
    """Colossal ancient tree that walls the village: fluted gnarled trunk, tall thin buttress
    flanges, a handful of enormous limbs and a broad, high canopy."""
    rnd = random.Random(seed)
    b0 = C.Builder(f"{asset_id}_LOD0")
    b1 = C.Builder(f"{asset_id}_LOD1")
    bark = "M_BarkAncient"
    um = EM.metres(bark)
    n = 18
    trunk_h = height * 0.66
    tpts, trad = [], []
    for i in range(n + 1):
        t = i / n
        z = trunk_h * t
        wob = V((math.sin(t * 3.0 + seed) * 0.7, math.cos(t * 2.3 + seed) * 0.6, 0))
        tpts.append(V((lean[0] * z, lean[1] * z, z)) + wob * t)
        trad.append(trunk_r * (1 - 0.42 * t) * (1 + 0.5 * math.exp(-z / 2.5)))
    tpts[0] = tpts[0] - V((0, 0, 0.6))
    stp, srad = C.smooth_path(tpts, trad, sub=2)
    for b, segs, rough, pp, rr_ in ((b0, 44, 0.12, stp, srad), (b1, 16, 0.1, tpts, trad)):
        b.add(C.bm_tube(pp, rr_, segs=segs, cap_start=True, cap_end=True, uv_metres=um, rough=rough, seed=seed,
                        twist=0.035 / (2 if b is b0 else 1), flutes=(9, 0.22)), bark, uv="keep", moss=(0.62, 0.3, seed))
    # buttress flanges: tall and thin, starting high on the trunk and diving into the ground
    nr = rnd.randint(7, 9)
    for k in range(nr):
        a = k / nr * math.tau + rnd.uniform(-0.25, 0.25)
        d = V((math.cos(a), math.sin(a), 0))
        reach = rnd.uniform(5.0, 8.5)
        z0 = rnd.uniform(5.0, 8.0)
        pts, rads = [], []
        for i in range(10):
            t = i / 9
            r_out = trunk_r * 0.3 + (reach + trunk_r * 0.4) * t
            z = z0 * (1 - t) ** 2.2 - 0.6 * t
            side = d.cross(V((0, 0, 1))) * math.sin(t * 2.2 + k) * 0.5
            pts.append(d * r_out + side + V((0, 0, z)))
            rads.append(trunk_r * 0.62 * (1 - t * 0.78))
        pts, rads = C.smooth_path(pts, rads, sub=3)
        for b, segs, pp, rr_ in ((b0, 20, pts, rads), (b1, 8, pts[::3] + [pts[-1]], rads[::3] + [rads[-1]])):
            b.add(C.bm_tube(pp, rr_, segs=segs, cap_start=False, uv_metres=um, rough=0.1, seed=seed + k * 3, flat=0.4,
                            flat_axis="b", flutes=(3, 0.12) if b is b0 else None), bark, uv="keep", moss=(0.7, 0.4, seed + k))
        # a smaller surface root continuing outward
        if rnd.random() < 0.7:
            p0 = pts[-3]
            sp = [p0, p0 + d * 2.5 + V((0, 0, -0.1)), p0 + d * 5 + d.cross(V((0, 0, 1))) * rnd.uniform(-1, 1) + V((0, 0, -0.5))]
            b0.add(C.bm_tube(sp, [rads[-3] * 0.5, rads[-3] * 0.35, 0.08], segs=8, cap_start=False, uv_metres=um, rough=0.1,
                             seed=seed + k, flat=0.6), bark, uv="keep", moss=(0.6, 0.6, seed + k))
    # limbs: long, rising then levelling out -> broad crown
    Pl = dict(segs=[7, 4, 3], ring=[14, 8, 5], wiggle=[0.18, 0.3, 0.4], up=[0.15, 0.2, 0.15], taper=[0.72, 0.75, 0.8],
              max_depth=2, children=[4, 3], child_t=[(0.3, 0.95), (0.3, 0.95)], angle=[(25, 55), (25, 55)],
              len_ratio=[0.5, 0.55], rad_ratio=[0.5, 0.55], gravity=0.05, min_r=0.06, wiggle_freq=0.1, len_falloff=0.3)
    limbs = []
    nl = rnd.randint(6, 7)
    for k in range(nl):
        t = 0.55 + 0.45 * k / nl
        i = min(int(t * n), n)
        base = tpts[i]
        a = k / nl * math.tau * 1.0 + rnd.uniform(-0.3, 0.3)
        d = V((math.cos(a), math.sin(a), rnd.uniform(0.35, 0.8)))
        P.grow(rnd, base, d, rnd.uniform(13, 17), trad[i] * 0.55, 0, Pl, limbs)
    for br in limbs:
        for b, rings in ((b0, Pl["ring"]), (b1, [8, 5, 3])):
            if b is b1 and br.depth == 2:
                continue
            b.add(C.bm_tube(br.pts, br.radii, segs=rings[br.depth], cap_start=False, uv_metres=um,
                            rough=0.08 if br.depth == 0 else 0, seed=seed + 7, tip_point=True), bark, uv="keep",
                  moss=(0.72, 0.4, seed) if br.depth == 0 else None)
    pts = [p for br in limbs for p in br.pts] + tpts
    zmax = max(p.z for p in pts)
    crown_c = V((tpts[-1].x, tpts[-1].y, trunk_h + 4))
    Pc = dict(blob_r=4.5, card=5.0, cards_per_blob=(5, 7), flatten=0.45, mid_blob=0.8, blob_min_depth=1)
    blobs = P.leaf_blobs(limbs, Pc, rnd)
    # flatten crown into a broad dome
    rx = max(math.hypot(bc.x - crown_c.x, bc.y - crown_c.y) for bc, _ in blobs)
    cards = []
    shaped = []
    for bc, bdir in blobs:
        rr = math.hypot(bc.x - crown_c.x, bc.y - crown_c.y) / max(rx, 1)
        dome_z = crown_c.z + 3.5 * (1 - rr * rr) + (bc.z - crown_c.z) * 0.4
        shaped.append((V((bc.x, bc.y, bc.z * 0.55 + dome_z * 0.45)), bdir))     # stay near the twigs that carry them
    dome_c = crown_c - V((0, 0, 6))
    for bc, bdir in shaped:
        phase = rnd.random()
        for k in range(3):
            c = bc + V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.5))) * Pc["blob_r"] * 0.5
            out = (c - dome_c)
            out = out.normalized() if out.length > 1e-3 else V((0, 0, 1))
            leaf_cluster(cards, c, 3.7 * rnd.uniform(0.85, 1.2), out, (bdir + V((0, 0, 0.5))).normalized(), rnd, phase, lod1=k % 2 == 0)
    # thicken the underside of the dome (the village looks UP into these crowns)
    rz_ = 5.5
    for p, nrm in crown_fill(shaped, crown_c + V((0, 0, 1.5)), rx * 0.95, rz_, Pc["blob_r"] * 1.3, int(len(shaped) * 1.2), rnd, 0.8):
        leaf_cluster(cards, p, 3.9 * rnd.uniform(0.85, 1.15), (nrm + V((0, 0, -0.2))).normalized(), V((0, 0, 1)), rnd, rnd.random(),
                     lod1=rnd.random() < 0.5)
    rad = rx
    for b, use, sc in ((b0, cards, 1.0), (b1, [cd for cd in cards if cd["lod1"]], 1.3)):
        for cd in use:
            b.add(P.bm_card_oriented(cd["c"], cd["s"] * sc, cd["s"] * sc, cd["rect"], cd["n"], cd["up"], cd["roll"]),
                  "M_LeafAncient", uv="keep", wind=C.wind_tree(height * 0.4, height * 0.6, rad, cd["phase"], 0.6),
                  normal_center=crown_c - V((0, 0, 8)))
    # hanging root/vine strands from the limbs
    for k in range(18):
        br = limbs[rnd.randrange(len(limbs))]
        p = br.pts[rnd.randrange(1, len(br.pts))]
        L = rnd.uniform(3, 8)
        strip = P.bm_strip([p, p - V((0, 0, L * 0.5)), p - V((0, 0, L))], [1.2, 1.0, 0.7], EM.ATLAS2[rnd.randrange(2)],
                           side=V((math.cos(k), math.sin(k), 0)))
        for f in strip.faces:   # roots hang from the top edge of the atlas: flip v
            for loop in f.loops:
                uvl = strip.loops.layers.uv.active
                loop[uvl].uv.y = 1.0 - loop[uvl].uv.y
        b0.add(strip, "M_HangingRoots", uv="keep", wind=lambda co, pz=p.z, L=L: (min(1, (pz - co.z) / L), 0.3, 0.2))
    o0 = b0.build(ao_dist=6.0, ao_samples=16)
    o1 = b1.build(ao_dist=6.0, ao_samples=8)
    lod2 = I.bake_impostor(o0, asset_id)
    cols = [C.collider_from_bm(C.bm_tube(tpts[:12], [r * 0.92 for r in trad[:12]], segs=12), "collider")]
    C.finish_asset([o0, o1, lod2] + cols, CAT, asset_id,
                   notes=f"giant ancient tree (trunk {trunk_r * 2:.1f} m diameter at chest height ~{trad[2] * 2:.1f} m, {zmax:.0f} m tall), "
                         f"LOD0 {C.tri_count([o0])} tris, LOD1 {C.tri_count([o1])} tris; buttress roots reach ~9 m; collider = trunk only; "
                         f"LOD2 = 2 crossed impostor cards (M_Impostor_{asset_id})",
                   render_kw=dict(pitch=8, fov=45), figure=(trunk_r + 7, -trunk_r - 4))


# ============================================================================ logs & stumps

def log(asset_id, seed, length=5.0, r=0.45, mossy=True, hollow=False):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    n = 10
    pts = [V((-length / 2 + length * i / n, math.sin(i * 0.7 + seed) * 0.08, r * 0.82)) for i in range(n + 1)]
    rad = [r * (1 - 0.15 * i / n) * (1 + 0.08 * math.sin(i * 1.7)) for i in range(n + 1)]
    tube = C.bm_tube(pts, rad, segs=14, cap_start=True, cap_end=True, uv_metres=EM.metres("M_BarkOak"), rough=0.1, seed=seed)
    body, caps = C.split_faces(tube, lambda f: len(f.verts) > 4)
    b.add(body, "M_BarkOak", uv="keep", moss=(0.55, 0.8, seed) if mossy else None)
    # end grain on each cap (separate disc UVs)
    a, c2 = C.split_faces(caps, lambda f: f.calc_center_median().x > 0)
    C.planar_uv_disc(a, pts[0], rad[0], V((1, 0, 0)))
    C.planar_uv_disc(c2, pts[-1], rad[-1], V((1, 0, 0)))
    b.add(a, "M_EndGrain", uv="keep", smooth=False)
    b.add(c2, "M_EndGrain", uv="keep", smooth=False)
    # broken branch stubs
    for k in range(3):
        t = rnd.uniform(0.2, 0.8)
        p = pts[0].lerp(pts[-1], t)
        a_ = rnd.uniform(0.3, 2.8)
        d = V((rnd.uniform(-0.3, 0.3), math.cos(a_), math.sin(a_))).normalized()
        b.add(C.bm_tube([p, p + d * (r + 0.08), p + d * (r + 0.24)], [r * 0.32, r * 0.24, r * 0.13], segs=8, cap_start=False,
                        uv_metres=EM.metres("M_BarkOak"), rough=0.15, seed=seed + k, tip_point=True), "M_BarkOak", uv="keep")
    ob = b.build(ao_dist=1.0)
    col = C.collider_from_bm(C.bm_tube(pts[::2], [x * 0.95 for x in rad[::2]], segs=8), "collider")
    C.finish_asset([ob, col], CAT, asset_id, notes=f"fallen log {length:.1f} m long, lies along X", render_kw=dict(pitch=25))


def stump(asset_id, seed, r=0.5, h=0.6, roots=5):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    prof = []
    for i in range(7):
        t = i / 6
        prof.append((r * (1 + 0.45 * math.exp(-t * 4)), h * t))
    pts = [V((0, 0, z - 0.1)) for _, z in prof]
    rad = [x for x, _ in prof]
    pts[-1].z = h
    tube = C.bm_tube(pts, rad, segs=16, cap_start=False, cap_end=True, uv_metres=EM.metres("M_BarkOak"), rough=0.12, seed=seed)
    body, top = C.split_faces(tube, lambda f: len(f.verts) > 4)
    # tilt the top a bit (sawn / broken)
    for v in top.verts:
        v.co.z += v.co.x * 0.12
    for v in body.verts:
        if v.co.z > h - 0.01:
            v.co.z += v.co.x * 0.12
    C.planar_uv_disc(top, V((0, 0, h)), rad[-1], V((0, 0, 1)))
    b.add(body, "M_BarkOak", uv="keep", moss=(0.6, 1.2, seed))
    b.add(top, "M_EndGrain", uv="keep", smooth=False)
    for k in range(roots):
        a = k / roots * math.tau + rnd.uniform(-0.3, 0.3)
        d = V((math.cos(a), math.sin(a), 0))
        rp = [d * r * 0.55 + V((0, 0, h * 0.55)), d * r * 1.2 + V((0, 0, h * 0.18)), d * r * 1.8 + V((0, 0, 0.0)),
              d * r * 2.3 + V((0, 0, -0.25))]
        b.add(C.bm_tube(rp, [r * 0.4, r * 0.3, r * 0.2, r * 0.1], segs=8, cap_start=False, uv_metres=1.6, rough=0.1, seed=seed + k,
                        flat=0.75, flat_axis="b"), "M_BarkOak", uv="keep")
    ob = b.build(ao_dist=0.8)
    col = C.collider_from_bm(C.bm_cyl(r * 1.1, h, segs=10), "collider")
    C.finish_asset([ob, col], CAT, asset_id, notes=f"tree stump r {r} m, h {h} m", render_kw=dict(pitch=28))


def stump_island(asset_id="Stump_Island", seed=131, top_r=1.45, base_r=1.8, H=2.5):
    """Training Grove centrepiece: a huge, flat-topped, mossy stump (~3.6 m wide at the foot) whose
    sawn top is EXACTLY H above the base (the hero leaps onto it; a chest sits on it). Buttress roots
    flare into the ground. collider: flat-topped cylinder (top at H, radius just inside the rim)."""
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    bark = "M_BarkAncient"
    um = EM.metres(bark)
    n = 12
    pts, rad = [], []
    for i in range(n + 1):
        t = i / n
        z = -0.4 + (H + 0.4) * t
        pts.append(V((0, 0, z)))
        flare = (base_r - top_r) * math.exp(-max(0.0, z) / 0.55)
        rad.append(top_r + flare + 0.04 * math.sin(t * 5.0))
    tube = C.bm_tube(pts, rad, segs=40, cap_start=True, cap_end=True, uv_metres=um, rough=0.06, seed=seed, flutes=(11, 0.1))
    body, caps = C.split_faces(tube, lambda f: len(f.verts) > 4)
    top, _bottom = C.split_faces(caps, lambda f: f.calc_center_median().z < 0)
    _bottom.free()
    rim_r = {}
    for v in body.verts:              # the bark rim is cut exactly at H
        v.co.z = min(v.co.z, H)
        if abs(v.co.z - H) < 1e-5:
            k_ = int(round((math.atan2(v.co.y, v.co.x) % math.tau) / math.tau * 40)) % 40
            rim_r[k_] = max(rim_r.get(k_, 0.0), math.hypot(v.co.x, v.co.y))
    b.add(body, bark, uv="keep", smooth=45, moss=(0.55, 0.7, seed, "M_Moss", 0.35))
    # sawn top: radial grid (so moss patches can be separate faces on the same plane), end-grain UVs
    cap = bmesh.new()
    rings = 7
    segs = 40
    rim = [V((math.cos(a) * r_, math.sin(a) * r_, H)) for a, r_ in
           ((k / segs * math.tau, None) for k in range(segs))] if False else None
    top_ring_r = []
    for k in range(segs):              # the sawn face reaches 1.5 cm past the bark rim everywhere: no slit into the shell
        top_ring_r.append(rim_r.get(k, rad[-1]) + 0.015)
    grid = [[cap.verts.new((0, 0, H))]]
    for j in range(1, rings + 1):
        f = j / rings
        grid.append([cap.verts.new((math.cos(k / segs * math.tau) * top_ring_r[k] * f, math.sin(k / segs * math.tau) * top_ring_r[k] * f, H))
                     for k in range(segs)])
    for k in range(segs):
        k2 = (k + 1) % segs
        cap.faces.new((grid[0][0], grid[1][k], grid[1][k2]))
        for j in range(1, rings):
            cap.faces.new((grid[j][k], grid[j + 1][k], grid[j + 1][k2], grid[j][k2]))
    cap.normal_update()
    for f in cap.faces:
        if f.normal.z < 0:
            f.normal_flip()
    C.planar_uv_disc(cap, V((0, 0, H)), top_r, V((0, 0, 1)))
    grain, moss_top = C.split_faces(cap, lambda f: (math.hypot(*f.calc_center_median().xy) > top_r * 0.78 and
                                                    noise.noise(f.calc_center_median() * 1.3 + V((seed, 0, 0))) > -0.05)
                                    or noise.noise(f.calc_center_median() * 0.9 + V((0, seed, 3))) > 0.42)
    b.add(grain, "M_EndGrain", uv="keep", smooth=False)
    C.box_uv(moss_top, EM.metres("M_Moss"), (0.2, 0.7))
    b.add(moss_top, "M_Moss", uv="keep", smooth=False)
    top.free()
    # buttress roots flaring into the ground
    nr = 8
    for k in range(nr):
        a = k / nr * math.tau + rnd.uniform(-0.18, 0.18)
        d = V((math.cos(a), math.sin(a), 0))
        side = V((-d.y, d.x, 0))
        big = k % 2 == 0
        reach = rnd.uniform(1.3, 1.9) if big else rnd.uniform(0.8, 1.2)
        z0 = rnd.uniform(1.2, 1.6) if big else rnd.uniform(0.6, 0.9)
        rp, rr = [], []
        for i in range(8):
            t = i / 7
            rp.append(d * (top_r * 0.75 + (reach + 0.5) * t) + side * math.sin(t * 2.4 + k) * 0.15 + V((0, 0, z0 * (1 - t) ** 1.7 - 0.28 * t)))
            rr.append((0.55 if big else 0.34) * (1 - t * 0.7))
        rp, rr = C.smooth_path(rp, rr, sub=3)
        b.add(C.bm_tube(rp, rr, segs=14, cap_start=False, uv_metres=um, rough=0.08, seed=seed + k, flat=0.62, flat_axis="b", tip_point=True),
              bark, uv="keep", moss=(0.5, 0.7, seed + k, "M_Moss", 0.35))
    # bracket fungi on the side and a few grass / fern tufts at the foot
    for k in range(5):
        a = rnd.uniform(0, math.tau)
        z = rnd.uniform(0.7, 2.0)
        r_here = top_r + (base_r - top_r) * math.exp(-z / 0.55)
        d = V((math.cos(a), math.sin(a), 0))
        w = rnd.uniform(0.16, 0.26)
        shelf = C.bm_lathe([(0.0, 0.0), (w, 0.01), (w * 0.95, 0.04), (w * 0.5, 0.06), (0.0, 0.065)], segs=12, uv_metres=0.4)
        for v in shelf.verts:
            v.co.y *= 0.65
            v.co.x += w * 0.3
        rot = math.atan2(d.y, d.x)
        C.transform(shelf, loc=d * (r_here * 0.94) + V((0, 0, z)), rot=(0, 0, rot))
        b.add(shelf, "M_MushroomBrown", uv="keep", smooth=True)
    for k in range(14):
        a = rnd.uniform(0, math.tau)
        rr_ = rnd.uniform(base_r + 0.1, base_r + 1.2)
        c = V((math.cos(a) * rr_, math.sin(a) * rr_, 0))
        cell = rnd.randrange(4)
        for j in range(2):
            ang = rnd.random() * math.pi
            b.add(C.bm_card(c, 0.8, 0.6, EM.ATLAS4[cell], normal=(math.cos(ang), math.sin(ang), 0), bend=0.06, segs_v=2),
                  "M_GrassCards", uv="keep", wind=C.wind_grass(0.6, rnd.random(), 0.25), normal_fn=lambda co: (0, 0, 1), normal_blend=0.6)
    ob = b.build(ao_dist=1.2, ao_samples=16)
    col = C.collider_from_bm(C.bm_cyl(top_r * 0.97, H, segs=20, center=(0, 0, 0)), "collider")
    C.socket("socket_chest", (0, 0.2, H), ob)
    C.finish_asset([ob, col], CAT, asset_id,
                   notes=f"Training Grove stump island: flat sawn top at exactly z={H} (top ~{top_r * 2:.1f} m across), foot ~{base_r * 2:.1f} m "
                         f"wide, buttress roots reach ~{base_r + 2.2:.1f} m from the centre; pivot = base centre. collider = flat-topped "
                         f"cylinder r {top_r * 0.97:.2f} m, top at {H} (land on it / place the chest); socket_chest at (0, 0.2, {H}) "
                         "(chest base, chest front facing -Y)",
                   render_kw=dict(pitch=22), figure=(base_r + 1.2, -base_r - 1.0))


ASSETS = {
    "Tree_Oak_A": lambda: broadleaf("Tree_Oak_A", 11, 9.0, trunk_r=0.36),
    "Tree_Oak_B": lambda: broadleaf("Tree_Oak_B", 23, 11.5, trunk_r=0.45, lean=(0.08, 0.03)),
    "Tree_Oak_C": lambda: broadleaf("Tree_Oak_C", 37, 14.0, trunk_r=0.55, lean=(-0.04, 0.05)),
    "Tree_Birch_A": lambda: broadleaf("Tree_Birch_A", 41, 12.0, preset="birch", bark="M_BarkBirch", leaf="M_LeafBirch",
                                      trunk_r=0.2, roots=0, lean=(0.04, 0)),
    "Tree_Field_A": lambda: broadleaf("Tree_Field_A", 53, 9.5, leaf="M_LeafBroad", trunk_r=0.5, spread=1.35, card_scale=1.15,
                                      notes="lone field tree: wide spreading crown"),
    "Tree_Pine_A": lambda: pine("Tree_Pine_A", 61, 12.0, 0.3),
    "Tree_Pine_B": lambda: pine("Tree_Pine_B", 67, 18.0, 0.42),
    "Tree_Giant_A": lambda: giant("Tree_Giant_A", 71, 34.0, 2.6),
    "Tree_Giant_B": lambda: giant("Tree_Giant_B", 83, 38.0, 3.0, lean=(-0.05, 0.03)),
    "Log_A": lambda: log("Log_A", 91, 5.5, 0.42),
    "Log_B": lambda: log("Log_B", 97, 3.5, 0.55),
    "Stump_A": lambda: stump("Stump_A", 101, 0.45, 0.55),
    "Stump_B": lambda: stump("Stump_B", 103, 0.8, 0.9, 6),
    "Stump_Island": lambda: stump_island(),
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=5)


if __name__ == "__main__":
    main()
