"""Thornling: small thorny spiderling, Gorrath's add (DESIGN 1, enemies).

Bones: see spider.py.  Clips: idle, move, attack, hurt, die.
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
import spider as SP

KIND = "creature"
ID = "Thornling"
TEX = 512
CAM = (0.1, 1.0)
GLOW = ["eye_glow"]
SIGMA = 0.012
UV_MARGIN = 2
V3 = lambda *a: np.array(a, float)
SPD = SP.Spider(span=0.45, body_h=0.13, thick=1.0)

MATS = {
    "bramble": dict(base="#4a2a2e", var="#2a161a", var_amt=0.5, pattern="bark", pscale=60, dark="#1e1012", pamt=0.4, rough=0.7),
    "thorn": dict(base="#d8703a", var="#7a3018", var_amt=0.5, noise=40, rough=0.4),
    "eye_glow": dict(base="#ffb030", emit="#ff9a20", emit_strength=5.0, rough=0.2),
    "fang": dict(base="#e8dcc0", rough=0.3),
}


def skeleton():
    return SPD.skeleton()


def body_parts(sp, seed=1, n_thorns=22, eye_r=0.012, eye_n=2):
    k = sp.k
    nz = S.noise(seed, 6, 50.0 / k)
    ceph = S.ellipsoid(sp.body_c, sp.body_r)
    abd = S.ellipsoid(sp.abd_c, sp.abd_r)
    body = S.displace(S.union(ceph, abd, k=0.03 * k), lambda p: 0.004 * k * nz(p))
    rng = np.random.default_rng(seed)
    thorns = []
    for j in range(n_thorns):
        c, r = (sp.abd_c, sp.abd_r) if j % 3 else (sp.body_c, sp.body_r)
        th = rng.uniform(0.2, 1.3)
        ph = rng.uniform(0, math.tau)
        d = V3(math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))
        p = c + d * r * 0.92
        thorns.append(S.capsule(p, p + d * 0.045 * k, 0.011 * k, 0.0006 * k))
    eyes = [S.sphere(sp.body_c + V3(s * 0.028, -0.075, 0.03) * k, eye_r * k) for s in ((-1, 1) if eye_n == 2 else (0,))]
    fangs = [S.chain([sp.body_c + V3(s * 0.025, -0.08, -0.01) * k, sp.body_c + V3(s * 0.024, -0.105, -0.03) * k, sp.body_c + V3(s * 0.016, -0.11, -0.055) * k],
                     [0.011 * k, 0.008 * k, 0.002 * k]) for s in (-1, 1)]
    return body, thorns, eyes, fangs


def build(mats):
    sp = SPD
    k = sp.k
    parts = []
    body, thorns, eyes, fangs = body_parts(sp)
    b = S.union(S.union(body, *thorns, k=0.003), *eyes)
    regions = [("eye_glow", S.offset(S.union(*eyes), 0.001)), ("thorn", S.intersect(S.offset(S.union(*thorns), 0.001), lambda p: -body(p) - 0.006 * k))]
    o = C.build_part(C.Part("body", b, sp.body_c - V3(0.2, 0.2, 0.15) * k, sp.abd_c + V3(0.2, 0.25, 0.18) * k, "bramble",
                            step=0.0015 * k, regions=regions, tris=1700), mats)
    parts.append((o, "spider_body", ["body", "abdomen"], 0))
    for s, nm in ((1, "fang.L"), (-1, "fang.R")):
        f = fangs[0] if s < 0 else fangs[1]
        o = C.build_part(C.Part("fang" + nm[-1], f, sp.body_c + V3(-0.06, -0.14, -0.08) * k, sp.body_c + V3(0.06, -0.06, 0.02) * k, "fang",
                                step=0.0008 * k, tris=150), mats)
        parts.append((o, "rigid", [nm], 0))
    for i in range(1, 5):
        f, th = sp.leg_field(i, thorns=4, seed=3)
        lf = S.union(f, *th, k=0.002 * k)
        hip, knee, foot, tip = sp.legs[i]
        lo = np.minimum.reduce([hip, knee, foot, tip]) - 0.05 * k
        hi = np.maximum.reduce([hip, knee, foot, tip]) + 0.06 * k
        for side in (1, -1):
            fld = lf if side > 0 else (lambda g: (lambda p: g(p * np.array((-1.0, 1, 1)))))(lf)
            l2, h2 = (lo, hi) if side > 0 else (hi * V3(-1, 1, 1), lo * V3(-1, 1, 1))
            l2, h2 = np.minimum(l2, h2), np.maximum(l2, h2)
            sfx = "L" if side > 0 else "R"
            reg = [("thorn", (lambda tt, sd: (lambda p: S.union(*[S.offset(t, 0.0008) for t in tt])(p * np.array((sd, 1.0, 1.0)))))(th, side))]
            o = C.build_part(C.Part(f"leg{i}{sfx}", fld, l2, h2, "bramble", step=0.0012 * k, regions=reg, tris=330, sym=False), mats)
            parts.append((o, "env", [f"leg{i}_1.{sfx}", f"leg{i}_2.{sfx}", f"leg{i}_3.{sfx}", "body"], 0))
    return parts, {}


def centrelines():
    return SP.spider_centrelines(SPD)


def tint(obj, info):
    return SP.spider_tint(obj, SPD, young=(0.85, 1.0, 0.7), glaze=(1.12, 0.86, 0.96), amt=0.5)


def clips(info):
    return SP.spider_clips(SPD)
