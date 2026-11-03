"""Duskwing: cave bat with ragged leaf-like wings and one glowing eye (DESIGN 1, enemies).

Root = the body centre (it flies; the game sets its height). Bones: root, body, head, ear.L/R,
wing_1.L/R (arm), wing_2.L/R (hand). Clips: idle (hover), move, attack, hurt, die, fly (loop), swoop.
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Duskwing"
TEX = 1024
CAM = (0.0, 1.6)
GLOW = ["eye_glow"]
SIGMA = 0.015
NO_GROUND = True
V3 = lambda *a: np.array(a, float)

MATS = {
    "fur": dict(base="#3e2a36", var="#24161e", var_amt=0.5, noise=60, rough=0.85),
    "wing": dict(base="#4a5a2e", var="#2e3a1c", var_amt=0.6, noise=16, rough=0.7),
    "vein": dict(base="#a8a060", var="#706838", var_amt=0.4, rough=0.6),
    "ear": dict(base="#6a4050", var="#4a2838", var_amt=0.4, rough=0.6),
    "eye_glow": dict(base="#f0ff60", emit="#d8ff40", emit_strength=5.0, rough=0.2),
    "fang": dict(base="#f0e8d0", rough=0.3),
    "claw": dict(base="#2a1e18", rough=0.4),
}
SH = V3(0.035, -0.015, 0.02)
EL = V3(0.19, 0.0, 0.045)
TIP = V3(0.42, 0.04, 0.03)


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sp = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.06), None, fwd, deform=False),
          C.BoneSpec("body", V3(0, 0.07, 0), V3(0, -0.05, 0.01), "root", up, env=(0.05, 0.05)),
          C.BoneSpec("head", V3(0, -0.05, 0.01), V3(0, -0.13, 0.03), "body", up, env=(0.045, 0.04)),
          C.BoneSpec("ear.L", V3(0.025, -0.09, 0.05), V3(0.05, -0.08, 0.11), "head", fwd, env=(0.015, 0.01)),
          C.BoneSpec("wing_1.L", SH, EL, "body", up, env=(0.03, 0.03)),
          C.BoneSpec("wing_2.L", EL, TIP, "wing_1.L", up, env=(0.03, 0.02))]
    return C.mirror_specs(sp)


def build(mats):
    parts = []
    nz = S.noise(8, 6, 120.0)
    body = S.union(S.ellipsoid(V3(0, 0.0, 0.0), (0.05, 0.075, 0.05)),
                   S.ellipsoid(V3(0, -0.085, 0.02), (0.05, 0.045, 0.046)), k=0.03)
    body = S.displace(body, lambda p: 0.002 * nz(p))
    snout = S.ellipsoid(V3(0, -0.125, 0.01), (0.022, 0.02, 0.016))
    eye = S.sphere(V3(0, -0.118, 0.035), 0.021)
    brow = S.intersect(S.sphere(V3(0, -0.115, 0.04), 0.027), S.halfspace(V3(0, 0, 0.05), (0, 0, -1)), k=0.004)
    fangs = [S.capsule(V3(s * 0.009, -0.138, 0.0), V3(s * 0.008, -0.14, -0.022), 0.0045, 0.0008) for s in (-1, 1)]
    feet = [S.chain([V3(s * 0.025, 0.06, -0.03), V3(s * 0.03, 0.08, -0.06), V3(s * 0.03, 0.085, -0.075)], [0.009, 0.006, 0.004]) for s in (-1, 1)]
    arms = S.mirror_x(S.union(S.capsule(SH, EL, 0.012, 0.009), S.capsule(EL, TIP, 0.008, 0.003), k=0.004))
    b = S.union(S.union(body, snout, brow, k=0.012), eye, *fangs, *feet, arms, k=0.0)
    regions = [("eye_glow", S.offset(eye, 0.0015)), ("fang", S.union(*[S.offset(f, 0.001) for f in fangs])),
               ("claw", S.union(*[S.offset(f, 0.001) for f in feet])), ("vein", S.offset(arms, 0.001))]
    o = C.build_part(C.Part("body", b, (-0.46, -0.2, -0.1), (0.46, 0.15, 0.1), "fur", step=0.0018, regions=regions, tris=2600), mats)
    parts.append((o, "env", ["body", "head", "wing_1.L", "wing_1.R", "wing_2.L", "wing_2.R"], 0))
    # ears (leaf shaped)
    for s, nm in ((1, "ear.L"), (-1, "ear.R")):
        ear = S.ellipsoid(V3(s * 0.04, -0.085, 0.085), (0.018, 0.008, 0.04), rot=(0, s * -25, 0))
        o = C.build_part(C.Part("ear" + nm[-1], ear, V3(s * 0.04, -0.085, 0.085) - 0.06, V3(s * 0.04, -0.085, 0.085) + 0.06, "ear", step=0.0012, tris=200), mats)
        parts.append((o, "rigid", [nm], 0))
    # wing membranes: inner (body..elbow) and outer (elbow..tip), ragged trailing edge, leaf veins
    zf = lambda x, y: 0.03 + 0.02 * np.sin(np.clip(x / 0.42, 0, 1) * math.pi) - 0.03 * np.clip(y / 0.2, 0, 1) ** 2
    inner_pts = [(0.03, -0.03), (0.19, -0.005), (0.215, 0.1), (0.17, 0.17), (0.1, 0.15), (0.04, 0.09)]
    outer_pts = [(0.185, -0.005), (0.42, 0.035), (0.4, 0.075), (0.34, 0.12), (0.27, 0.16), (0.2, 0.15), (0.205, 0.08)]
    rag = []
    for (x, y, r) in ((0.09, 0.165, 0.025), (0.15, 0.185, 0.022), (0.24, 0.175, 0.022), (0.31, 0.15, 0.02), (0.37, 0.11, 0.018), (0.41, 0.07, 0.012)):
        rag.append(S.capsule(V3(x, y, -0.2), V3(x, y, 0.3), r))
    holes = [S.capsule(V3(0.28, 0.1, -0.2), V3(0.28, 0.1, 0.3), 0.007), S.capsule(V3(0.12, 0.11, -0.2), V3(0.12, 0.11, 0.3), 0.006)]
    veins = [S.capsule(V3(*EL[:2], zf(EL[0], EL[1]) + 0.0), V3(0.3, 0.15, zf(0.3, 0.15)), 0.003, 0.0015),
             S.capsule(V3(*EL[:2], zf(EL[0], EL[1])), V3(0.37, 0.09, zf(0.37, 0.09)), 0.003, 0.0015),
             S.capsule(V3(0.19, 0.0, zf(0.19, 0)), V3(0.18, 0.16, zf(0.18, 0.16)), 0.003, 0.0015),
             S.capsule(V3(0.04, 0.0, zf(0.04, 0)), V3(0.1, 0.15, zf(0.1, 0.15)), 0.0025, 0.0012)]
    for nm, pts, bones in (("inner", inner_pts, ["body", "wing_1.L"]), ("outer", outer_pts, ["wing_1.L", "wing_2.L"])):
        mem = S.subtract(S.slab2d(pts, zf, 0.003), *rag, *holes, k=0.004)
        mem = S.union(mem, *[S.intersect(v, S.offset(S.slab2d(pts, zf, 0.003), 0.004)) for v in veins])
        for side in (1, -1):
            f = mem if side > 0 else S.mirror_x(mem)
            if side < 0:
                f = (lambda g: (lambda p: g(p * np.array((-1.0, 1.0, 1.0)))))(mem)
            bn = [x if side > 0 else x.replace(".L", ".R") for x in bones]
            reg = [("vein", (lambda vv, sd: (lambda p: S.union(*[S.offset(v, 0.0008) for v in vv])(p * np.array((sd, 1.0, 1.0)))))(veins, side))]
            lo = V3(0.0, -0.05, -0.04) if side > 0 else V3(-0.45, -0.05, -0.04)
            hi = V3(0.45, 0.22, 0.09) if side > 0 else V3(0.0, 0.22, 0.09)
            o = C.build_part(C.Part(f"mem_{nm}{'L' if side > 0 else 'R'}", f, lo, hi, "wing", step=0.0016, regions=reg, tris=700, sym=False), mats)
            parts.append((o, "env", bn, 0))
    return parts, {}


def clips(info):
    sin, cos, T = math.sin, math.cos, math.tau
    rest = {"body": (0, 0, 0), "head": (0, 0, 0), "wing_1.L": (0, 0, 0), "wing_2.L": (0, 0, 0), "ear.L": (0, 0, 0), "root@loc": (0, 0, 0)}

    def flap(period, amp=1.0, pitch=0.0, bob=0.03):
        def fn(f, p):
            p = dict(p)
            u = f / period * T
            w = sin(u)
            p["wing_1.L"] = (55 * amp * w, -10 * cos(u), 0)
            p["wing_2.L"] = (25 * amp * sin(u - 0.9) - 10, 15 * cos(u), 0)
            p["wing_1.R"] = (55 * amp * w, 10 * cos(u), 0)
            p["wing_2.R"] = (25 * amp * sin(u - 0.9) - 10, -15 * cos(u), 0)
            bo = p["body"]
            p["body"] = (bo[0] + pitch + 6 * sin(u + 1.4), bo[1], bo[2])
            h = p["head"]
            p["head"] = (h[0] - 0.6 * pitch - 5 * sin(u + 1.6), h[1], h[2])
            p["ear.L"] = (10 * sin(u + 2), 0, 0)
            p["ear.R"] = (10 * sin(u + 2), 0, 0)
            p["body@loc"] = (0, 0, -bob * sin(u))
            return p
        return fn
    out = [Clip("idle", 16, [(0, rest), (16, rest)], loop=True, base=rest, fn=flap(16, 1.0, -6)),
           Clip("fly", 12, [(0, rest), (12, rest)], loop=True, base=rest, fn=flap(12, 1.15, 14, 0.02)),
           Clip("move", 12, [(0, rest), (12, rest)], loop=True, base=rest, fn=flap(12, 1.1, 10, 0.025))]
    fold = merge(rest, {"wing_1.L": (40, -50, 30), "wing_2.L": (-30, 60, 0), "body": (40, 0, 0), "head": (-20, 0, 0)})
    out.append(Clip("swoop", 24, [(0, rest), (4, merge(rest, {"wing_1.L": (70, 0, 0), "body": (-10, 0, 0)})), (8, fold), (14, fold),
                                  (18, merge(rest, {"wing_1.L": (-50, 0, 0), "wing_2.L": (-20, 0, 0), "body": (-25, 0, 0)})), (24, rest)], base=rest))
    bite_back = merge(rest, {"wing_1.L": (60, 0, 0), "body": (-20, 0, 0), "head": (-25, 0, 0)})
    bite = merge(rest, {"wing_1.L": (-40, 0, 0), "wing_2.L": (-25, 0, 0), "body": (25, 0, 0), "head": (20, 0, 0), "body@loc": (0, -0.08, 0)})
    out.append(Clip("attack", 18, [(0, rest), (5, bite_back), (8, bite), (11, bite), (18, rest)], base=rest))
    hurt = merge(rest, {"wing_1.L": (70, 30, 0), "wing_2.L": (40, 0, 0), "body": (-35, 15, 20), "head": (-20, 0, 0), "body@loc": (0, 0.05, 0.03)})
    out.append(Clip("hurt", 14, [(0, rest), (2, hurt), (8, merge(hurt, {"body": (-10, -8, -10)})), (14, rest)], base=rest))
    limp = merge(rest, {"wing_1.L": (-60, 20, 20), "wing_2.L": (-50, 30, 0), "body": (-160, 0, 40), "head": (-30, 20, 0), "body@loc": (0, 0, -0.1)})
    out.append(Clip("die", 30, [(0, rest), (3, hurt), (10, merge(hurt, {"body": (-80, 30, 40)})), (22, limp), (30, limp)], base=rest))
    return out
