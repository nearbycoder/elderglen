"""Snapvine: rooted carnivorous plant with a big toothed seed-pod head (DESIGN 1, enemies).

Bones: root, base, stalk_1..stalk_4, head, jaw.  Clips: idle, move, attack, hurt, die, lunge, recoil.
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Snapvine"
TEX = 1024
CAM = (0.75, 3.4)
GLOW = []
SIGMA = 0.03
V3 = lambda *a: np.array(a, float)

MATS = {
    "stalk": dict(base="#4a6a2a", var="#2e4a1a", var_amt=0.5, noise=8, pattern="bark", pscale=40, dark="#26381a", pamt=0.35, rough=0.7),
    "husk": dict(base="#6a2a3a", var="#3a1420", var_amt=0.5, noise=6, rough=0.55),
    "husk_ridge": dict(base="#a8b048", var="#6a7a30", var_amt=0.4, rough=0.5),
    "mouth": dict(base="#c83a40", var="#7a1a24", var_amt=0.5, noise=20, rough=0.35),
    "teeth": dict(base="#efe6c8", var="#b8a878", var_amt=0.4, noise=40, rough=0.35),
    "leaf": dict(base="#5a8a2e", var="#3a6a1e", var_amt=0.6, noise=14, rough=0.6),
    "root": dict(base="#5a3e26", pattern="bark", pscale=30, dark="#2e1e12", pamt=0.5, rough=0.85),
}

PTS = [V3(0, 0, 0.12), V3(0, 0.035, 0.42), V3(0, 0.0, 0.72), V3(0, -0.06, 0.96), V3(0, -0.11, 1.1)]
HC = V3(0, -0.27, 1.17)          # pod centre
HINGE = V3(0, -0.1, 1.135)       # jaw hinge (back of the mouth)
POD_R = (0.17, 0.23, 0.15)
JAW_OPEN = 14.0


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sp = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.1), None, fwd, deform=False),
          C.BoneSpec("base", (0, 0, 0.0), (0, 0, 0.12), "root", fwd, env=(0.16, 0.12))]
    par = "base"
    for i in range(4):
        n = f"stalk_{i + 1}"
        r0 = 0.075 - i * 0.008
        sp.append(C.BoneSpec(n, PTS[i], PTS[i + 1], par, fwd, env=(r0, r0 - 0.008)))
        par = n
    sp.append(C.BoneSpec("head", PTS[4], V3(0, -0.46, 1.2), par, up, env=(0.15, 0.12)))
    sp.append(C.BoneSpec("jaw", HINGE, V3(0, -0.44, 1.08), "head", up, env=(0.1, 0.08)))
    return sp


def _rot_x(p, c, deg):
    a = math.radians(deg)
    q = p - c
    y = q[:, 1] * math.cos(a) - q[:, 2] * math.sin(a)
    z = q[:, 1] * math.sin(a) + q[:, 2] * math.cos(a)
    out = p.copy()
    out[:, 1] = y + c[1]
    out[:, 2] = z + c[2]
    return out


def build(mats):
    parts = []
    # ---- base: root knot + splayed ground leaves
    nz = S.noise(5, 6, 30.0)
    knot = S.displace(S.union(S.ellipsoid(V3(0, 0, 0.06), (0.16, 0.15, 0.1)),
                              *[S.chain([V3(0, 0, 0.05), V3(0.16 * math.cos(a), 0.16 * math.sin(a), 0.02), V3(0.26 * math.cos(a + 0.2), 0.26 * math.sin(a + 0.2), -0.01)],
                                        [0.05, 0.03, 0.012]) for a in np.linspace(0.3, math.tau + 0.3, 6)[:-1]], k=0.04),
                      lambda p: 0.006 * nz(p))
    knot = S.intersect(knot, S.halfspace(V3(0, 0, 0.0), (0, 0, -1)))
    leaves = []
    for i, a in enumerate(np.linspace(0, 360, 6)[:-1] + 18):
        ar = math.radians(a)
        c = V3(0.2 * math.sin(ar), -0.2 * math.cos(ar), 0.05)
        leaves.append(S.ellipsoid(c, (0.075, 0.2, 0.012), rot=(-12, 0, a)))
    leaf_f = S.union(*leaves, k=0.01)
    base = S.union(knot, leaf_f, k=0.02)
    o = C.build_part(C.Part("base", base, (-0.45, -0.45, -0.02), (0.45, 0.45, 0.2), "root", step=0.004,
                            regions=[("leaf", S.offset(leaf_f, 0.002))], tris=1300), mats)
    parts.append((o, "rigid", ["base"], 0))
    # ---- stalk with bulging nodes and thorns
    radii = [0.078, 0.066, 0.06, 0.054, 0.05]
    stalk = S.chain(PTS, radii, k=0.02)
    nodes = [S.ellipsoid(PTS[i], (radii[i] * 1.18, radii[i] * 1.18, 0.035)) for i in (1, 2, 3)]
    thorns = []
    rng = np.random.default_rng(3)
    for i in range(10):
        t = rng.uniform(0.1, 0.9)
        seg = int(t * 4)
        u = t * 4 - seg
        p = PTS[seg] * (1 - u) + PTS[seg + 1] * u
        ang = rng.uniform(0, math.tau)
        d = V3(math.cos(ang), math.sin(ang), 0.35)
        r = radii[seg] * (1 - u) + radii[seg + 1] * u
        thorns.append(S.capsule(p + d * r * 0.7, p + d * (r + 0.05), 0.012, 0.0015))
    stalk_leaves = [S.ellipsoid(PTS[2] + V3(0.09, 0.03, 0.04), (0.04, 0.12, 0.008), rot=(20, 0, 70)),
                    S.ellipsoid(PTS[3] + V3(-0.08, 0.0, 0.03), (0.035, 0.1, 0.008), rot=(25, 0, -80))]
    st = S.union(S.union(stalk, *nodes, k=0.02), *thorns, *stalk_leaves, k=0.008)
    o = C.build_part(C.Part("stalk", st, (-0.3, -0.25, 0.05), (0.3, 0.2, 1.2), "stalk", step=0.003,
                            regions=[("teeth", S.union(*[S.offset(t, 0.001) for t in thorns])),
                                     ("leaf", S.offset(S.union(*stalk_leaves), 0.002))], tris=1600), mats)
    parts.append((o, "env", ["stalk_1", "stalk_2", "stalk_3", "stalk_4", "head", "base"], 0))
    # ---- pod: upper half (head) and lower half (jaw), teeth on the rims, frill of leaves
    pod = S.ellipsoid(HC, POD_R)
    ridges = lambda p: -0.007 * np.abs(np.sin(np.arctan2(p[:, 0] - HC[0], p[:, 2] - HC[2]) * 4)) ** 0.5
    pod = S.displace(pod, ridges)
    inner = S.ellipsoid(HC + V3(0, -0.01, 0), (POD_R[0] - 0.028, POD_R[1] - 0.03, POD_R[2] - 0.028))
    hz = HC[2] - 0.005
    upper = S.subtract(S.intersect(pod, S.halfspace(V3(0, 0, hz + 0.006), (0, 0, -1)), k=0.008), inner, k=0.006)
    lower0 = S.subtract(S.intersect(pod, S.halfspace(V3(0, 0, hz - 0.006), (0, 0, 1)), k=0.008), inner, k=0.006)
    # teeth: along the front 2/3 of the rim
    up_t, lo_t = [], []
    for i, a in enumerate(np.linspace(-150, -30, 11)):
        ar = math.radians(a)
        rim = HC + V3(math.cos(ar) * (POD_R[0] - 0.014), math.sin(ar) * (POD_R[1] - 0.016), 0)
        rim[2] = hz
        ln = 0.035 + 0.012 * math.sin((i / 10) * math.pi)
        up_t.append(S.capsule(rim + V3(0, 0, 0.012), rim + V3(0, 0, -ln), 0.009, 0.001))
        a2 = ar + math.radians(6)
        rim2 = HC + V3(math.cos(a2) * (POD_R[0] - 0.016), math.sin(a2) * (POD_R[1] - 0.018), 0)
        rim2[2] = hz
        lo_t.append(S.capsule(rim2 + V3(0, 0, -0.012), rim2 + V3(0, 0, ln * 0.85), 0.008, 0.001))
    up_teeth = S.union(*up_t)
    lo_teeth = S.union(*lo_t)
    frill = [S.ellipsoid(HC + V3(0.13 * math.sin(math.radians(a)), 0.14 + 0.03 * math.cos(math.radians(a)), 0.02 + 0.03 * math.cos(math.radians(a))),
                         (0.05, 0.12, 0.01), rot=(-40 + 20 * math.cos(math.radians(a)), 0, a)) for a in (-110, -60, 0, 60, 110, 180)]
    frill_f = S.union(*frill, k=0.01)
    head_f = S.union(upper, up_teeth, frill_f, k=0.0)
    jaw_f = S.union(lower0, lo_teeth)
    jaw_open = S.warp(jaw_f, lambda p: _rot_x(p, HINGE, JAW_OPEN))   # opened a bit at rest
    reg_h = [("teeth", S.offset(up_teeth, 0.001)), ("leaf", S.offset(frill_f, 0.002)),
             ("mouth", S.offset(inner, 0.004)),
             ("husk_ridge", lambda p: np.abs(np.sin(np.arctan2(p[:, 0] - HC[0], p[:, 2] - HC[2]) * 4)) ** 0.3 - 0.42)]
    o = C.build_part(C.Part("pod_upper", head_f, HC - V3(0.32, 0.32, 0.05), HC + V3(0.32, 0.32, 0.2), "husk", step=0.0026,
                            regions=reg_h, tris=2600), mats)
    parts.append((o, "rigid", ["head"], 1))
    reg_j = [("teeth", S.warp(S.offset(lo_teeth, 0.001), lambda p: _rot_x(p, HINGE, JAW_OPEN))),
             ("mouth", S.warp(S.offset(inner, 0.004), lambda p: _rot_x(p, HINGE, JAW_OPEN))),
             ("husk_ridge", lambda p: np.abs(np.sin(np.arctan2(p[:, 0] - HC[0], p[:, 2] - HC[2]) * 4)) ** 0.3 - 0.42)]
    o = C.build_part(C.Part("pod_lower", jaw_open, HC - V3(0.25, 0.32, 0.25), HC + V3(0.25, 0.3, 0.05), "husk", step=0.0026,
                            regions=reg_j, tris=1800), mats)
    parts.append((o, "rigid", ["jaw"], 1))
    return parts, {}


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    t *= (0.8 + 0.2 * np.clip(v[:, 2] / 1.1, 0, 1))[:, None]
    return t


# ----------------------------------------------------------------------------- clips

def _st(x=0.0, z=0.0, y=0.0, w=(1, 1, 1, 1)):
    return {f"stalk_{i + 1}": (x * w[i], y * w[i], z * w[i]) for i in range(4)}


def clips(info):
    sin = math.sin
    T = math.tau
    out = []
    rest = merge(_st(), {"head": (0, 0, 0), "jaw": (0, 0, 0)})

    def idle_fn(f, p, amp=1.0, period=60, jaw=True):
        p = dict(p)
        u = f / period
        for i in range(4):
            ph = u * T - i * 0.5
            o = p.get(f"stalk_{i + 1}", (0, 0, 0))
            p[f"stalk_{i + 1}"] = (o[0] + 2.5 * amp * sin(ph), o[1] + 2 * amp * sin(ph * 0.5 + 1), o[2] + 4 * amp * sin(ph + 1.2))
        h = p.get("head", (0, 0, 0))
        p["head"] = (h[0] + 4 * amp * sin(u * T * 2 - 2.0), h[1] + 8 * amp * sin(u * T - 2.4), h[2])
        if jaw:
            j = p.get("jaw", (0, 0, 0))
            p["jaw"] = (j[0] - 5 * (0.5 + 0.5 * sin(u * T * 2)), j[1], j[2])
        return p
    out.append(Clip("idle", 60, [(0, rest), (60, rest)], loop=True, fn=idle_fn, base=rest))
    out.append(Clip("move", 40, [(0, rest), (40, rest)], loop=True, base=rest,
                    fn=lambda f, p: idle_fn(f, p, amp=2.4, period=20)))
    back = merge(_st(x=-12, w=(0.4, 0.8, 1.0, 1.2)), {"head": (14, 0, 0), "jaw": (-10, 0, 0)})
    open_ = merge(_st(x=10, w=(0.3, 0.8, 1.2, 1.4)), {"head": (-10, 0, 0), "jaw": (-45, 0, 0)})
    chomp = merge(_st(x=18, w=(0.3, 0.9, 1.3, 1.6)), {"head": (-12, 0, 0), "jaw": (14, 0, 0)})
    out.append(Clip("attack", 24, [(0, rest), (6, back), (9, open_), (11, chomp), (15, chomp), (24, rest)], base=rest))
    # lunge: a long reach (head ~1 m forward), mouth wide, snap, hold extended
    reach_back = merge(_st(x=-20, w=(0.5, 1.0, 1.2, 1.2)), {"head": (24, 0, 0), "jaw": (-15, 0, 0)})
    reach = merge(_st(x=15, w=(0.5, 1.0, 1.1, 0.7)), {"head": (-22, 0, 0), "jaw": (-55, 0, 0)})
    snap = merge(_st(x=17, w=(0.5, 1.0, 1.1, 0.7)), {"head": (-26, 0, 0), "jaw": (14, 0, 0)})
    out.append(Clip("lunge", 30, [(0, rest), (8, reach_back), (11, reach_back), (14, reach), (16, snap), (24, snap), (30, merge(snap, {"jaw": (8, 0, 0)}))], base=rest))
    # recoil: pulled back, drooping, dazed (vulnerable), then recover
    droop = merge(_st(x=12, z=6, w=(0.2, 0.6, 1.2, 1.6)), {"head": (40, 10, 6), "jaw": (-20, 0, 0)})
    def daze(f, p):
        p = dict(p)
        if 6 < f < 40:
            h = p["head"]
            p["head"] = (h[0], h[1] + 6 * sin(f * 0.5), h[2] + 4 * sin(f * 0.37))
        return p
    out.append(Clip("recoil", 48, [(0, snap), (4, merge(_st(x=-10), {"head": (20, 0, 0), "jaw": (-30, 0, 0)})), (10, droop), (38, droop), (48, rest)],
                    base=rest, fn=daze))
    hurt = merge(_st(x=-14, z=6, w=(0.3, 0.7, 1.0, 1.3)), {"head": (24, -10, 0), "jaw": (-40, 0, 0)})
    out.append(Clip("hurt", 16, [(0, rest), (3, hurt), (7, merge(hurt, {"head": (14, 10, 0)})), (16, rest)], base=rest))
    wilt = merge(_st(x=34, z=10, w=(0.4, 0.9, 1.3, 1.5)), {"head": (60, 20, 20), "jaw": (-35, 0, 0)})
    out.append(Clip("die", 45, [(0, rest), (4, hurt), (16, merge(_st(x=-20, z=-6), {"head": (30, 0, 0), "jaw": (-50, 0, 0)})), (34, wilt), (38, merge(wilt, {"stalk_4": (54, 0, 18)})), (45, wilt)], base=rest))
    return out
