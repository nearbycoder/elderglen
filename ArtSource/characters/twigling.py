"""Twigling: night skeleton of twisted roots and twigs with a carved gourd skull (DESIGN 1).

Humanoid bone names (shared skeleton). Clips: idle, move, attack, hurt, die, rise.
`rise` starts fully under the ground (hips 1.3 m down) and ends standing.
"""
import math

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
from anim_humanoid import keyed, locomotion, merge, static_feet, Feet
from humanoid import V3, norm
from rig_humanoid import Clip

KIND = "creature"
ID = "Twigling"
TEX = 1024
CAM = (0.8, 3.6)
GLOW = ["eye_glow"]
SIGMA = 0.02
UV_MARGIN = 2

P = dict(Hm.WREN, name="Twigling", H=1.62, head_h=0.27, sz=1.1, sx=0.82, girth=0.55, hand=1.15, foot=1.0, arm=1.12,
         eye_r=0.02, head_w=1.05)
BODY = Hm.Body(P)

MATS = {
    "twig": dict(base="#5a4632", pattern="bark", pscale=60, dark="#2a1e14", pamt=0.55, rough=0.85),
    "twig_light": dict(base="#8a7050", pattern="bark", pscale=60, dark="#4a3a26", pamt=0.5, rough=0.85),
    "gourd": dict(base="#c8a050", var="#8a6420", var_amt=0.55, noise=6, rough=0.5),
    "gourd_dark": dict(base="#3a2410", rough=0.8),
    "eye_glow": dict(base="#c8ff70", emit="#a0ff40", emit_strength=5.0, rough=0.3),
    "leaf": dict(base="#6a7a2a", var="#3a4a18", var_amt=0.5, rough=0.6),
    "moss": dict(base="#4a5a24", var="#2e3a16", var_amt=0.5, noise=40, rough=0.9),
}


def skeleton():
    return Hm.skeleton(BODY)


CENTRELINES = []     # polylines recorded while building, for the seam-based unwrap (char_bake.seam_unwrap)


def rec(pts, mirror=False):
    """Record a polyline (and its X mirror for limbs) for the UV seams."""
    pts = np.asarray(pts, float)
    CENTRELINES.append(pts)
    if mirror:
        CENTRELINES.append(pts * np.array((-1.0, 1.0, 1.0)))


def strands(a, b, r, n=3, twist=1.6, spread=None, seed=0, taper=0.7, mirror=False):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = np.linalg.norm(d)
    ax = d / L
    u = norm(np.cross(ax, V3(0.3, 0.2, 1.0)))
    v = np.cross(ax, u)
    spread = r * 1.2 if spread is None else spread
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(n):
        th0 = i * math.tau / n + rng.uniform(-0.3, 0.3)
        pts, rr = [], []
        for t in np.linspace(-0.05, 1.05, 7):
            th = th0 + twist * t * math.tau * 0.5
            sp = spread * (0.6 + 0.4 * math.sin(t * math.pi))
            pts.append(a + d * t + (u * math.cos(th) + v * math.sin(th)) * sp)
            rr.append(r * (1 - (1 - taper) * t))
        pts = np.array(pts)
        if i == 0:
            rec([a, b], mirror)      # one axis per bundle: the twisted strands unwrap as a single grooved tube
        lo, hi = pts.min(0) - r * 1.5, pts.max(0) + r * 1.5
        parts.append(S.bounded(S.chain(list(pts), rr, k=0.0), lo, hi))
    return S.union(*parts, k=r * 0.4)


def build(mats):
    b = BODY
    parts = []
    hs = b.hs
    lim = []
    seed = 0
    CENTRELINES.clear()
    # left side limbs (mirrored below)
    lim.append(strands(b.shoulder, b.elbow, 0.011, 3, seed=1, mirror=True))
    lim.append(strands(b.elbow, b.wrist, 0.009, 3, seed=2, mirror=True))
    lim.append(strands(b.hipj, b.knee, 0.013, 3, seed=3, mirror=True))
    lim.append(strands(b.knee, b.ankle, 0.011, 3, seed=4, mirror=True))
    lim.append(S.sphere(b.knee + V3(0, -0.01, 0), 0.028))
    lim.append(S.sphere(b.elbow, 0.022))
    # hand: three long claw twigs + a thumb twig
    hd, n, ts = b.armdir, b.palm_n, b.thumb_side
    palm = S.ellipsoid(b.wrist + hd * 0.035, (0.022, 0.022, 0.03))
    claws = []
    rec([b.wrist, b.wrist + hd * 0.035], mirror=True)
    for i, off in enumerate((-0.016, 0.0, 0.016)):
        p0 = b.knuckle + ts * off
        p1 = p0 + hd * 0.05 + n * 0.012
        p2 = p1 + hd * 0.04 + n * 0.03
        cp = [b.wrist + hd * 0.03 + ts * off * 0.5, p0, p1, p2]
        rec(cp, mirror=True)
        claws.append(S.chain(cp, [0.008, 0.007, 0.005, 0.0012]))
    tp = [b.thumb_base, b.thumb_tip + n * 0.01, b.thumb_tip + n * 0.025 + hd * 0.02]
    rec(tp, mirror=True)
    thumb = S.chain(tp, [0.007, 0.005, 0.0012])
    # feet: splayed roots
    toes = [[b.ankle, b.ankle + V3(dx, -0.06, -0.05), b.ankle + V3(dx * 1.6, -0.15, -0.08)] for dx in (-0.025, 0.0, 0.025)]
    toes.append([b.ankle, b.ankle + V3(0, 0.05, -0.06), b.ankle + V3(0, 0.08, -0.085)])
    for tpts in toes:
        rec(tpts, mirror=True)
    foot = S.union(*[S.chain(tpts, [0.014, 0.01, 0.003]) for tpts in toes[:3]],
                   S.chain(toes[3], [0.013, 0.008, 0.003]), k=0.01)
    side = S.union(*lim, palm, *claws, thumb, foot, k=0.006)
    limbs = S.mirror_x(side)
    # spine, ribs, pelvis knot
    spine = strands(b.pelvis, b.neck_base, 0.014, 4, twist=2.0, spread=0.016, seed=7)
    ribs = []
    for j, z in enumerate(np.linspace(b.chest[2] - 0.06, b.chest[2] + 0.07, 4)):
        w = 0.085 - 0.01 * abs(j - 1.5)
        for s in (-1, 1):
            pts = [V3(0, 0.045, z + 0.01), V3(s * w, 0.02, z), V3(s * w * 1.05, -0.04, z - 0.015), V3(s * w * 0.4, -0.075, z - 0.03)]
            rec(pts)
            ribs.append(S.chain(pts, [0.008, 0.007, 0.006, 0.004]))
    cpts = [b.shoulder * V3(-1, 1, 1), b.neck_base + V3(0, -0.01, -0.03), b.shoulder]
    rec(cpts)
    collar = S.chain(cpts, [0.011, 0.012, 0.011])
    rec([b.pelvis + V3(-0.12, 0, 0.01), b.pelvis + V3(0.12, 0, 0.01)])
    pelvis = S.union(S.ellipsoid(b.pelvis + V3(0, 0, 0.01), (0.09, 0.055, 0.05)),
                     S.capsule(b.hipj * V3(-1, 1, 1), b.hipj, 0.025), k=0.03)
    nzp = S.noise(3, 5, 60.0)
    pelvis = S.displace(pelvis, lambda p: 0.006 * nzp(p))
    neck = strands(b.neck_base, b.neck_base + V3(0, 0, 0.07), 0.009, 3, seed=9)
    torso = S.union(spine, *ribs, collar, pelvis, neck, k=0.008)
    body_f = S.union(torso, limbs, k=0.012)
    moss = S.intersect(S.offset(body_f, 0.003), S.union(S.sphere(b.shoulder + V3(0, 0, 0.03), 0.05), S.sphere(b.pelvis + V3(-0.05, -0.03, 0.03), 0.05)), k=0.004)
    nzm = S.noise(4, 5, 80.0)
    moss = S.displace(moss, lambda p: 0.004 * nzm(p))
    body_f = S.union(body_f, moss)
    reg = [("moss", S.offset(moss, 0.001)), ("twig_light", S.union(*[S.offset(r, 0.001) for r in ribs]))]
    o = C.build_part(C.Part("body", body_f, (-0.5, -0.32, -0.02), (0.5, 0.25, b.neck_base[2] + 0.1), "twig", step=0.0025, regions=reg, tris=7500, sym=False), mats)
    parts.append((o, "env", None, 0))
    # gourd skull: carved eyes (glowing), jagged mouth, stem
    HC = b.HC + V3(0, 0, -0.02)
    ribs_g = lambda p: -0.006 * np.abs(np.sin(np.arctan2(p[:, 0] - HC[0], p[:, 1] - HC[1]) * 6)) ** 0.7
    gourd = S.displace(S.union(S.ellipsoid(HC, (0.11, 0.105, 0.12)), S.ellipsoid(HC + V3(0, 0.0, 0.1), (0.06, 0.06, 0.06)), k=0.05), ribs_g)
    eyes_c = [HC + V3(s * 0.045, -0.095, 0.015) for s in (-1, 1)]
    holes = [S.ellipsoid(e, (0.024, 0.04, 0.03), rot=(0, s * 20, 0)) for e, s in zip(eyes_c, (-1, 1))]
    mouth = S.slab2d([(-0.05, 0), (-0.03, 0.012), (-0.015, -0.004), (0.0, 0.014), (0.015, -0.004), (0.03, 0.012), (0.05, 0), (0.03, -0.022), (-0.03, -0.022)],
                     lambda x, y: 0 * x, 0.08)
    mouth_w = S.warp(mouth, lambda p: np.stack([p[:, 0] - HC[0], p[:, 2] - (HC[2] - 0.05), p[:, 1] - (HC[1] - 0.1)], 1))
    inner = S.ellipsoid(HC, (0.088, 0.083, 0.098))
    shell = S.subtract(gourd, inner, *holes, mouth_w, k=0.003)
    glow = S.union(*[S.sphere(e + V3(0, 0.03, 0), 0.016) for e in eyes_c])
    spts = [HC + V3(0, 0, 0.15), HC + V3(0.01, 0.005, 0.19), HC + V3(0.03, 0.01, 0.21)]
    rec(spts)
    rec([HC + V3(0, 0, -0.14), HC + V3(0, 0, 0.14)])
    CENTRELINES[-1] = (CENTRELINES[-1], (0, -1, 0))      # gourd: seam at the back of the head
    stem = S.chain(spts, [0.012, 0.009, 0.006])
    leaf = S.ellipsoid(HC + V3(0.05, 0.01, 0.2), (0.03, 0.012, 0.004), rot=(0, -20, 10))
    dark_in = S.ellipsoid(HC, (0.085, 0.08, 0.095))
    head = S.union(shell, glow, stem, leaf, S.offset(dark_in, -0.002))
    reg = [("eye_glow", S.offset(glow, 0.002)), ("twig", S.offset(stem, 0.001)), ("leaf", S.offset(leaf, 0.001)),
           ("gourd_dark", S.offset(inner, 0.002))]
    o = C.build_part(C.Part("gourd", head, HC - 0.16, HC + 0.25, "gourd", step=0.0018, regions=reg, tris=3000), mats)
    parts.append((o, "rigid", ["head"], 1))
    return parts, {}


def centrelines():
    return list(CENTRELINES)


def tint(obj, info):
    """Painterly variation: lighter/darker twigs, warm/cool patches, mossy green at the joints, a
    warm gradient on the gourd with a green blush by the stem."""
    v = C.verts_np(obj)
    b = BODY
    t = np.ones((len(v), 3)) * (0.82 + 0.18 * np.clip(v[:, 2] / 1.5, 0, 1))[:, None]
    low = S.noise(21, 4, 7.0)(v)
    low2 = S.noise(22, 4, 4.0)(v)
    t *= (1 + 0.14 * low)[:, None]
    t[:, 0] *= 1 + 0.07 * low2
    t[:, 2] *= 1 - 0.09 * low2
    for J in (b.knee, b.elbow, b.shoulder, b.hipj, b.ankle):
        for sx in (-1, 1):
            c = J * V3(sx, 1, 1)
            w = np.exp(-np.sum(((v - c) / 0.05) ** 2, 1))
            t *= 1 - 0.55 * w[:, None] * (1 - np.array((0.72, 0.9, 0.5)))
    HC = b.HC + V3(0, 0, -0.02)
    d = np.linalg.norm(v - HC, axis=1)
    head = d < 0.2
    t[head] *= (1.0 + 0.14 * np.clip((v[head, 2] - HC[2]) / 0.12, -1, 1))[:, None]
    stem = np.exp(-np.sum(((v - (HC + V3(0, 0, 0.14))) / 0.06) ** 2, 1))
    t *= 1 - 0.5 * stem[:, None] * (1 - np.array((0.8, 1.0, 0.6)))
    return t


def clips(info):
    b = BODY
    F = Feet(b)
    hunch = merge(A.STAND, {"spine": (14, 0, 0), "chest": (10, 0, 0), "neck": (-6, 0, 0), "head": (-10, 0, 8),
                            "upper_arm.L": (14, 0, -26), "forearm.L": (24, 0, 0), "hand.L": (20, 0, 0), "fingers.L": (30, 0, 0),
                            "upper_arm.R": (24, 0, 22), "forearm.R": (34, 0, 0), "hips_loc": (0, 0, -0.03)})
    feet = static_feet(F, (0.02, -0.03, 0), (-0.02, 0.04, 0))

    def creak(f, p, period=50):
        p = dict(p)
        u = f / period * math.tau
        for k_, v in (("spine", (2 * math.sin(u), 3 * math.sin(u * 0.5), 2 * math.sin(u))), ("head", (3 * math.sin(u * 2 + 1), 6 * math.sin(u * 0.5 + 2), 4 * math.sin(u))),
                      ("upper_arm.L", (4 * math.sin(u + 1), 0, 0)), ("upper_arm.R", (4 * math.sin(u + 2.5), 0, 0))):
            o = p.get(k_, (0, 0, 0))
            p[k_] = (o[0] + v[0], o[1] + v[1], o[2] + v[2])
        return p
    out = [keyed("idle", 50, [(0, hunch), (50, hunch)], base=hunch, loop=True, feet=feet, fn=creak)]
    out.append(locomotion("move", F, 40, 0.34, 0.05, 0.025, 16, 12, stance=0.66, base=hunch, drop=0.04, twist=10, elbow=10,
                          upper=lambda f, p: creak(f, p, 20)))
    wind = merge(hunch, {"spine": (-8, 10, 0), "chest": (-6, 0, 0), "upper_arm.L": (150, 0, -10), "forearm.L": (60, 0, 0), "upper_arm.R": (140, 0, 20), "forearm.R": (50, 0, 0),
                         "head": (-14, 0, 0), "hips_loc": (0, 0.03, -0.02)})
    swipe = merge(hunch, {"spine": (34, 0, 0), "chest": (14, 0, 0), "upper_arm.L": (40, 0, -20), "forearm.L": (10, 0, 0), "upper_arm.R": (30, 0, 10), "forearm.R": (5, 0, 0),
                          "head": (-20, 0, 0), "hips_loc": (0, -0.06, -0.08), "fingers.L": (10, 0, 0), "fingers.R": (10, 0, 0)})
    out.append(keyed("attack", 26, [(0, hunch), (9, wind), (12, wind), (15, swipe), (19, swipe), (26, hunch)], base=hunch,
                     feet=static_feet(F, (0.03, -0.12, 0), (-0.03, 0.1, 0))))
    hurt = merge(hunch, {"spine": (-12, 10, 8), "chest": (-10, 0, 0), "head": (-20, 20, 10), "upper_arm.L": (40, 0, 10), "upper_arm.R": (50, 0, 30), "hips_loc": (0, 0.05, -0.04)})
    out.append(keyed("hurt", 14, [(0, hunch), (2, hurt), (6, merge(hurt, {"spine": (0, -8, -6)})), (14, hunch)], base=hunch, feet=feet))
    pile = merge(A.STAND, {"hips_loc": (0, 0.05, -0.62), "hips": (10, 0, 0), "spine": (60, 0, 20), "chest": (30, 0, 0), "neck": (30, 0, 0), "head": (20, 30, 30),
                           "thigh.L": (100, 0, -30), "shin.L": (-140, 0, 0), "thigh.R": (90, 0, 30), "shin.R": (-140, 0, 0),
                           "upper_arm.L": (10, 0, 10), "forearm.L": (90, 0, 0), "upper_arm.R": (0, 0, -20), "forearm.R": (70, 0, 0)})
    out.append(keyed("die", 36, [(0, hunch), (3, hurt), (10, merge(hurt, {"hips_loc": (0, 0.03, -0.2), "spine": (20, 0, 0)})), (20, pile), (24, merge(pile, {"hips_loc": (0, 0.05, -0.6)})), (36, pile)], base=hunch))
    under = merge(hunch, {"hips_loc": (0, 0.0, -1.3), "spine": (30, 0, 0), "head": (20, 0, 0), "upper_arm.L": (170, 0, -10), "upper_arm.R": (165, 0, 10)})
    reach = merge(hunch, {"hips_loc": (0, 0.0, -0.75), "spine": (40, 0, 0), "head": (-10, 0, 0), "upper_arm.L": (120, 0, -30), "forearm.L": (40, 0, 0),
                          "upper_arm.R": (110, 0, 30), "forearm.R": (60, 0, 0)})
    pullout = merge(hunch, {"hips_loc": (0, 0.05, -0.35), "spine": (45, 0, 0), "chest": (20, 0, 0), "head": (-20, 0, 0), "upper_arm.L": (60, 0, -40), "forearm.L": (20, 0, 0),
                            "upper_arm.R": (50, 0, 40), "thigh.L": (100, 0, 0), "shin.L": (-120, 0, 0), "thigh.R": (60, 0, 0), "shin.R": (-110, 0, 0)})
    out.append(keyed("rise", 48, [(0, under), (10, reach), (16, merge(reach, {"hips_loc": (0, 0.0, -0.7), "spine": (34, 10, 0)})), (26, pullout), (36, merge(hunch, {"hips_loc": (0, 0, -0.12), "spine": (30, 0, 0)})),
                                  (48, hunch)], base=hunch, feet=lambda f, p: (F.planted((0.02, -0.03, 0), (-0.02, 0.04, 0)) if f >= 34 else {})))
    return out
