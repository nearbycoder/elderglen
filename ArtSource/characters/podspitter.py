"""Podspitter: small burrowed bulb with a leafy crown and a tube mouth (DESIGN 1, enemies).

Bones: root, body, snout, crown, leaf_1..leaf_5.  Clips: idle, move, attack, hurt, die, hide, popup, spit.
Rest/idle = popped up (bulb bottom below the ground). `hide` ends fully under the ground
(body moved down 0.5 m); `popup` starts there.
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Podspitter"
TEX = 1024
CAM = (0.25, 1.9)
GLOW = ["eye_glow"]
SIGMA = 0.02
V3 = lambda *a: np.array(a, float)

MATS = {
    "bulb": dict(base="#7a4a6a", var="#4a2a44", var_amt=0.5, noise=10, rough=0.5),
    "bulb_stripe": dict(base="#c8a0a8", var="#9a7080", var_amt=0.4, rough=0.45),
    "leaf": dict(base="#4e7e2a", var="#2e5a1a", var_amt=0.6, noise=12, rough=0.6),
    "snout": dict(base="#8a5a70", var="#5a3448", var_amt=0.4, rough=0.45),
    "mouth": dict(base="#2a0e14", rough=0.6),
    "eye_glow": dict(base="#ffb030", emit="#ffa020", emit_strength=4.0, rough=0.2),
    "root": dict(base="#6a4a30", pattern="bark", pscale=30, dark="#3a2414", pamt=0.5, rough=0.85),
}
BC = V3(0, 0, 0.17)        # bulb centre
BR = (0.16, 0.15, 0.19)
TOP = BC + V3(0, 0.0, 0.19)
SN0 = BC + V3(0, -0.12, 0.0)
SN1 = BC + V3(0, -0.27, 0.02)
LEAF_DIRS = [(math.sin(math.radians(a)), -math.cos(math.radians(a))) for a in (0, 72, 144, 216, 288)]


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sp = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.1), None, fwd, deform=False),
          C.BoneSpec("body", V3(0, 0, -0.02), TOP - V3(0, 0, 0.05), "root", fwd, env=(0.17, 0.15)),
          C.BoneSpec("snout", SN0, SN1, "body", up, env=(0.045, 0.04)),
          C.BoneSpec("crown", TOP - V3(0, 0, 0.05), TOP + V3(0, 0, 0.04), "body", fwd, env=(0.04, 0.03))]
    for i, (dx, dy) in enumerate(LEAF_DIRS):
        a = TOP + V3(dx * 0.02, dy * 0.02, 0.02)
        b = TOP + V3(dx * 0.2, dy * 0.2, 0.14)
        sp.append(C.BoneSpec(f"leaf_{i + 1}", a, b, "crown", (0, 0, 1), env=(0.03, 0.03)))
    return sp


def build(mats):
    parts = []
    ribs = lambda p: -0.006 * np.abs(np.sin(np.arctan2(p[:, 0] - BC[0], p[:, 1] - BC[1]) * 7)) ** 0.6
    bulb = S.union(S.ellipsoid(BC, BR), S.capsule(TOP - V3(0, 0, 0.06), TOP + V3(0, 0, 0.02), 0.035, 0.022), k=0.05)
    bulb = S.displace(bulb, ribs)
    roots = [S.chain([BC + V3(0, 0, -0.15), BC + V3(0.12 * math.cos(a), 0.12 * math.sin(a), -0.2), BC + V3(0.2 * math.cos(a), 0.2 * math.sin(a), -0.27)],
                     [0.02, 0.012, 0.004]) for a in np.linspace(0.4, math.tau + 0.4, 6)[:-1]]
    snout = S.union(S.capsule(SN0, SN1, 0.042, 0.034), S.torus(SN1, 0.034, 0.012, axis=(0, -1, 0.1)), k=0.012)
    hole = S.capsule(SN1 + V3(0, 0.07, 0), SN1 + V3(0, -0.03, 0), 0.022)
    eyes = [S.sphere(BC + V3(s * 0.065, -0.128, 0.075), 0.026) for s in (-1, 1)]
    lids = [S.intersect(S.sphere(BC + V3(s * 0.065, -0.126, 0.077), 0.031), S.halfspace(BC + V3(0, 0, 0.087), (0, 0, -1)), k=0.004) for s in (-1, 1)]
    body = S.subtract(S.union(S.union(bulb, snout, k=0.03), *roots, *lids, k=0.015), hole, k=0.004)
    body = S.union(body, *eyes)
    regions = [("eye_glow", S.offset(S.union(*eyes), 0.0015)), ("mouth", S.offset(hole, 0.004)),
               ("snout", S.offset(snout, 0.003)), ("root", S.halfspace(BC + V3(0, 0, -0.12), (0, 0, 1))),
               ("bulb_stripe", lambda p: np.abs(np.sin(np.arctan2(p[:, 0] - BC[0], p[:, 1] - BC[1]) * 7)) ** 0.6 - 0.25)]
    o = C.build_part(C.Part("bulb", body, BC - V3(0.32, 0.36, 0.32), BC + V3(0.32, 0.25, 0.26), "bulb", step=0.002,
                            regions=regions, tris=3200), mats)
    parts.append((o, "env", ["body", "snout", "crown"], 0))
    for i, (dx, dy) in enumerate(LEAF_DIRS):
        a = TOP + V3(dx * 0.015, dy * 0.015, 0.01)
        az = math.degrees(math.atan2(dx, -dy))
        leaf = S.ellipsoid(TOP + V3(dx * 0.12, dy * 0.12, 0.09), (0.045, 0.13, 0.008), rot=(-38, 0, az))
        vein = S.capsule(a, TOP + V3(dx * 0.2, dy * 0.2, 0.15), 0.006, 0.002)
        lf = S.union(leaf, vein, k=0.006)
        o = C.build_part(C.Part(f"leaf{i}", lf, TOP - V3(0.26, 0.26, 0.02), TOP + V3(0.26, 0.26, 0.26), "leaf", step=0.0022, tris=260), mats)
        parts.append((o, "rigid", [f"leaf_{i + 1}"], 0))
    return parts, {}


def clips(info):
    sin, T = math.sin, math.tau
    rest = {"body": (0, 0, 0), "snout": (0, 0, 0), "crown": (0, 0, 0), "body@loc": (0, 0, 0)}
    for i in range(5):
        rest[f"leaf_{i + 1}"] = (0, 0, 0)

    def leaves(p, amt, ph=0.0, droop=0.0):
        for i in range(5):
            p[f"leaf_{i + 1}"] = (droop + amt * sin(ph + i * 1.3), 0, 0)
        return p

    def idle_fn(f, p, k=1.0, period=40):
        p = dict(p)
        u = f / period * T
        b = p["body@loc"]
        p["body@loc"] = (b[0], b[1], b[2] + 0.012 * k * sin(u))
        bo = p["body"]
        p["body"] = (bo[0] + 3 * k * sin(u + 0.5), bo[1] + 6 * k * sin(u * 0.5), bo[2] + 3 * k * sin(u * 0.5 + 1))
        so = p["snout"]
        p["snout"] = (so[0] + 4 * k * sin(u * 2), so[1], so[2])
        return leaves(p, 6 * k, u - 1.0)
    out = [Clip("idle", 40, [(0, rest), (40, rest)], loop=True, base=rest, fn=idle_fn)]
    # move: scuttling hops in place
    def move_fn(f, p):
        p = dict(p)
        u = f / 16 * T
        hop = abs(sin(u / 2))
        p["body@loc"] = (0.01 * sin(u / 2), 0, 0.05 * hop - 0.01)
        p["body"] = (6 * sin(u), 0, 5 * sin(u / 2))
        return leaves(p, 12, u)
    out.append(Clip("move", 32, [(0, rest), (32, rest)], loop=True, base=rest, fn=move_fn))
    inhale = merge(rest, {"body": (-14, 0, 0), "snout": (18, 0, 0), "body@loc": (0, 0.02, 0.03)})
    puff = merge(rest, {"body": (-18, 0, 0), "snout": (22, 0, 0), "body@loc": (0, 0.03, 0.05)})
    shot = merge(rest, {"body": (16, 0, 0), "snout": (-12, 0, 0), "body@loc": (0, -0.02, -0.03)})
    spit = Clip("spit", 24, [(0, rest), (6, inhale), (10, puff), (12, shot), (15, merge(shot, {"body": (8, 0, 0)})), (24, rest)], base=rest,
                fn=lambda f, p: leaves(dict(p), 25 if 10 <= f <= 15 else 4, f * 0.8))
    out.append(spit)
    att = Clip("attack", 24, spit.keys, base=rest, fn=spit.fn)
    out.append(att)
    hurt = merge(rest, {"body": (-22, 10, 8), "snout": (20, 0, 0), "body@loc": (0, 0.03, -0.02)})
    out.append(Clip("hurt", 14, [(0, rest), (2, hurt), (6, merge(hurt, {"body": (-10, -8, -4)})), (14, rest)], base=rest,
                    fn=lambda f, p: leaves(dict(p), 20, f)))
    down = merge(rest, {"body@loc": (0, 0, -0.5), "body": (0, 20, 0)})
    out.append(Clip("hide", 16, [(0, rest), (3, merge(rest, {"body@loc": (0, 0, 0.04), "body": (-6, 0, 0)})), (12, down), (16, down)], base=rest,
                    fn=lambda f, p: leaves(dict(p), 0, 0, droop=-40 * min(1, f / 10))))
    out.append(Clip("popup", 14, [(0, down), (6, merge(rest, {"body@loc": (0, 0, 0.08), "body": (-8, 0, 0)})), (9, merge(rest, {"body@loc": (0, 0, -0.02)})), (14, rest)], base=rest,
                    fn=lambda f, p: leaves(dict(p), 10 * max(0, 1 - f / 14), f, droop=-40 * max(0, 1 - f / 6))))
    dead = merge(rest, {"body": (60, 0, 20), "snout": (30, 0, 0), "body@loc": (0, 0.05, -0.12)})
    out.append(Clip("die", 36, [(0, rest), (3, hurt), (10, merge(hurt, {"body@loc": (0, 0, 0.05)})), (22, dead), (26, merge(dead, {"body": (54, 0, 18)})), (36, dead)], base=rest,
                    fn=lambda f, p: leaves(dict(p), 4, f, droop=-50 * min(1, f / 24))))
    return out
