"""Gorrath the Thornmother: the boss. A huge bramble spider (8 m legspan) with one huge glowing
amber eye-bulb in the front of her body.

Bones: see spider.py. Clips: idle, move, attack, hurt, die, ceiling_idle, drop, stunned, roar, summon.
Ceiling conventions: in `ceiling_idle` the root is ON THE CEILING (feet at z=0, body hanging
upside down below it). `drop` starts in that pose, flips upright and lands (feet on z=0) at
frame ~20: the game should move the root from the ceiling to the floor over frames 0-20.
"""
import math

import numpy as np
from mathutils import Vector

import char_core as C
import char_sdf as S
import spider as SP
import thornling as TH
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Gorrath"
TEX = 2048
CAM = (0.5, 19.0)
NO_GROUND = True
GLOW = ["eye_glow"]
SIGMA = 0.25
NSCALE = 12.0
V3 = lambda *a: np.array(a, float)
SPD = SP.Spider(span=8.0, body_h=2.3, thick=1.5, abdomen=1.25)

MATS = {
    "bramble": dict(base="#3e2228", var="#22121a", var_amt=0.5, pattern="bark", pscale=4, dark="#160a0e", pamt=0.5, rough=0.75),
    "thorn": dict(base="#c8602e", var="#6a2814", var_amt=0.5, noise=4, rough=0.45),
    "eye_glow": dict(base="#ffb02a", emit="#ff9418", emit_strength=6.0, rough=0.15),
    "eye_rim": dict(base="#6a3a1e", var="#3a1e10", var_amt=0.4, rough=0.5),
    "fang": dict(base="#e8dcc0", var="#a89878", var_amt=0.4, noise=4, rough=0.35),
    "moss": dict(base="#4a6a2a", var="#2e4a1a", var_amt=0.6, noise=3, rough=0.9),
}


def skeleton():
    return SPD.skeleton()


def build(mats):
    sp = SPD
    k = sp.k
    parts = []
    body, thorns, _, fangs = TH.body_parts(sp, seed=5, n_thorns=46, eye_n=0)
    eye_c = sp.body_c + V3(0, -0.07, 0.035) * k
    eye = S.sphere(eye_c, 0.03 * k)
    rim = S.subtract(S.torus(eye_c + V3(0, 0.004, 0) * k, 0.029 * k, 0.007 * k, axis=(0, -1, 0.5)), eye)
    socket = S.sphere(eye_c, 0.028 * k)
    # bramble vines wrapping the abdomen + moss patches
    vines = []
    for j in range(6):
        a0 = j * math.tau / 6
        pts = []
        for t in np.linspace(0, 1, 7):
            ang = a0 + t * 2.2
            pts.append(sp.abd_c + V3(math.cos(ang) * sp.abd_r[0] * 1.02, (t - 0.5) * 1.6 * sp.abd_r[1], math.sin(ang) * sp.abd_r[2] * 1.02))
        vines.append(S.chain(pts, [0.006 * k] * 7))
    moss = S.intersect(S.offset(body, 0.003 * k), S.sphere(sp.abd_c + V3(0.03, 0.02, 0.07) * k, 0.06 * k), k=0.005 * k)
    nzm = S.noise(2, 5, 6.0)
    moss = S.displace(moss, lambda p: 0.004 * k * nzm(p))
    b = S.subtract(S.union(S.union(body, *vines, k=0.004 * k), *thorns, rim, moss, k=0.003 * k), socket, k=0.004 * k)
    regions = [("thorn", S.intersect(S.offset(S.union(*thorns), 0.001 * k), lambda p: -body(p) - 0.006 * k)),
               ("eye_rim", S.offset(rim, 0.0015 * k)), ("moss", S.offset(moss, 0.001 * k))]
    o = C.build_part(C.Part("body", b, sp.body_c - V3(0.2, 0.2, 0.16) * k, sp.abd_c + V3(0.2, 0.26, 0.2) * k, "bramble",
                            step=0.0016 * k, regions=regions, tris=13000), mats)
    parts.append((o, "spider_body", ["body", "abdomen"], 0))
    eo = C.build_part(C.Part("eye", eye, eye_c - 0.04 * k, eye_c + 0.04 * k, "eye_glow", step=0.001 * k, tris=1200), mats)
    parts.append((eo, "rigid", ["body"], 0))
    for s, nm in ((1, "fang.L"), (-1, "fang.R")):
        f = fangs[0] if s < 0 else fangs[1]
        o = C.build_part(C.Part("fang" + nm[-1], f, sp.body_c + V3(-0.06, -0.14, -0.08) * k, sp.body_c + V3(0.06, -0.06, 0.02) * k, "fang",
                                step=0.0008 * k, tris=500), mats)
        parts.append((o, "rigid", [nm], 0))
    for i in range(1, 5):
        f, th = sp.leg_field(i, thorns=9, seed=11)
        lf = S.union(f, *th, k=0.002 * k)
        hip, knee, foot, tip = sp.legs[i]
        lo = np.minimum.reduce([hip, knee, foot, tip]) - 0.05 * k
        hi = np.maximum.reduce([hip, knee, foot, tip]) + 0.06 * k
        for side in (1, -1):
            fld = lf if side > 0 else (lambda g: (lambda p: g(p * np.array((-1.0, 1, 1)))))(lf)
            l2, h2 = (lo, hi) if side > 0 else (hi * V3(-1, 1, 1), lo * V3(-1, 1, 1))
            l2, h2 = np.minimum(l2, h2), np.maximum(l2, h2)
            sfx = "L" if side > 0 else "R"
            reg = [("thorn", (lambda tt, sd: (lambda p: S.union(*[S.offset(t, 0.0008 * k) for t in tt])(p * np.array((sd, 1.0, 1.0)))))(th, side))]
            o = C.build_part(C.Part(f"leg{i}{sfx}", fld, l2, h2, "bramble", step=0.0011 * k, regions=reg, tris=1500, sym=False), mats)
            parts.append((o, "env", [f"leg{i}_1.{sfx}", f"leg{i}_2.{sfx}", f"leg{i}_3.{sfx}", "body"], 0))
    return parts, {}


def tint(obj, info):
    """Subtle thorn-red accent on the knees, leg tips and the abdomen's bramble vines, so she reads
    in the dark arena; plus the shared bramble variation."""
    return SP.spider_tint(obj, SPD, young=(0.9, 0.98, 0.8), glaze=(1.08, 0.88, 0.94), amt=0.35, knees=(1.32, 0.72, 0.66), knee_amt=0.62)


def clips(info):
    sp = SPD
    k = sp.k
    sin, T = math.sin, math.tau
    out = SP.spider_clips(sp, big=True)
    rest = {"body": (0, 0, 0), "abdomen": (0, 0, 0), "fang.L": (0, 0, 0), "body@loc": (0, 0, 0)}
    h = sp.body_c[2]
    # ceiling: upside down below the root plane
    ceil = merge(rest, {"body": (0, 180, 0), "body@loc": (0, 0, -2 * h + 0.2)})

    def ceil_fn(f, p):
        p = dict(p)
        u = f / 60 * T
        b = p["body@loc"]
        p["body@loc"] = (b[0], b[1], b[2] + 0.04 * sin(u))
        a = p["abdomen"]
        p["abdomen"] = (a[0] + 3 * sin(u - 0.8), a[1], a[2])
        fg = p["fang.L"]
        p["fang.L"] = (fg[0] + 8 * sin(u * 2), fg[1], fg[2])
        p["fang.R"] = p["fang.L"]
        return p
    ceil_ik = SP.gait_ik(sp, 60, 0, 0, pole_z=-1.0)
    out.append(Clip("ceiling_idle", 60, [(0, ceil), (60, ceil)], loop=True, base=rest, fn=ceil_fn, ik=ceil_ik))
    # drop: release, flip upright while falling, land at ~frame 20, recover
    flail = merge(rest, {"body": (-30, 90, 0), "body@loc": (0, 0, -h * 0.6)})
    land = merge(rest, {"body": (8, 0, 0), "body@loc": (0, 0, -0.45 * h), "abdomen": (10, 0, 0)})
    out.append(Clip("drop", 40, [(0, ceil), (4, merge(ceil, {"body@loc": (0, 0, -2 * h)})), (12, flail), (19, merge(rest, {"body": (-10, 0, 0), "body@loc": (0, 0, 0.1 * h)})),
                                 (21, land), (26, land), (40, rest)], base=rest,
                    ik=lambda f, pose: (SP.gait_ik(sp, 60, 0, 0, pole_z=-1.0)(f, pose) if f <= 3 else (SP.gait_ik(sp, 60, 0, 0)(f, pose) if f >= 20 else []))))
    # stunned: collapsed, eye drooping to the floor, twitching
    stun = merge(rest, {"body": (16, 0, 6), "abdomen": (-10, 0, 0), "body@loc": (0, 0, -0.55 * h), "fang.L": (-20, 0, 0)})

    def stun_fn(f, p):
        p = dict(p)
        u = f / 40 * T
        bo = p["body"]
        p["body"] = (bo[0] + 3 * sin(u), bo[1] + 4 * sin(u * 0.5), bo[2] + 2 * sin(u * 1.5))
        return p

    def splay(i, side, tgt, f):
        return tgt * V3(1.15, 1.1, 1)
    out.append(Clip("stunned", 40, [(0, stun), (40, stun)], loop=True, base=rest, fn=stun_fn, ik=SP.gait_ik(sp, 40, 0, 0, fixed=splay)))
    # roar: rear up, front legs raised, fangs spread
    rear = merge(rest, {"body": (-32, 0, 0), "abdomen": (18, 0, 0), "body@loc": (0, 0.05 * k, 0.07 * k), "fang.L": (-40, -10, 0)})

    def roar_lift(i, side, tgt, f):
        if i in (1, 2):
            t = min(1, max(0, (f - 6) / 8)) * min(1, max(0, (44 - f) / 8))
            return tgt + V3(0, -0.02 * k * t, (0.2 if i == 1 else 0.1) * k * t)
        return tgt
    def roar_fn(f, p):
        p = dict(p)
        if 14 <= f <= 38:
            bo = p["body"]
            p["body"] = (bo[0] + 2 * sin(f * 2.1), bo[1] + 2 * sin(f * 1.7), bo[2])
            fg = p.get("fang.L", (0, 0, 0))
            p["fang.L"] = (fg[0] + 6 * sin(f * 2.5), fg[1], fg[2])
        p["fang.R"] = p["fang.L"]
        return p
    out.append(Clip("roar", 52, [(0, rest), (10, merge(rest, {"body": (10, 0, 0), "body@loc": (0, 0, -0.1 * h)})), (16, rear), (38, rear), (52, rest)],
                    base=rest, fn=roar_fn, ik=SP.gait_ik(sp, 40, 0, 0, fixed=roar_lift)))
    # summon: abdomen lifts and pumps (spawning Thornlings)
    pump = merge(rest, {"abdomen": (-30, 0, 0), "body": (6, 0, 0), "body@loc": (0, 0, -0.08 * h)})

    def summon_fn(f, p):
        p = dict(p)
        if 10 <= f <= 40:
            a = p["abdomen"]
            p["abdomen"] = (a[0] + 8 * sin((f - 10) * 0.6), a[1] + 4 * sin(f * 0.9), a[2])
        p["fang.R"] = p.get("fang.L", (0, 0, 0))
        return p
    out.append(Clip("summon", 50, [(0, rest), (10, pump), (40, pump), (50, rest)], base=rest, fn=summon_fn, ik=SP.gait_ik(sp, 40, 0, 0)))
    return out
