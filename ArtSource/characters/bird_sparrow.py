"""Bird_Sparrow: a small round songbird (~0.14 m), painterly brown and cream with a rust cap.
See bird.py for the rig and clips. Root at the feet.
"""
import numpy as np

import bird as BD
import char_core as C
import char_sdf as S

KIND = "creature"
ID = "Bird_Sparrow"
TEX = 512
CAM = (0.055, 0.42)
SIGMA = 0.006
NSCALE = 0.12
AO = (0.03, 0.006)
SHADER = "character"
SMOOTHNESS = 0.25
V3 = lambda *a: np.array(a, float)
SP = BD.Species(s=1.0)

MATS = {
    "back": dict(base="#7a5838", pattern="hair", dark="#4a3220", light="#a8865a", pscale=7, pvec=(40, 3, 40), var="#c8a46c", var_amt=0.35, noise=70, rough=0.8),
    "breast": dict(base="#e4d4b4", pattern="hair", dark="#d2bc98", light="#f2e6cc", pscale=5, pvec=(40, 3, 40), rough=0.85),
    "cap": dict(base="#9a4a28", pattern="hair", dark="#6a2e18", light="#b8683c", pscale=6, pvec=(40, 3, 40), rough=0.8),
    "cheek": dict(base="#d8d0c0", var="#b8ac98", var_amt=0.3, noise=60, rough=0.85),
    "bib": dict(base="#2a2420", var="#3e3630", var_amt=0.3, noise=60, rough=0.85),
    "wing": dict(base="#6a4a30", pattern="hair", dark="#3e2a18", light="#b89060", pscale=8, pvec=(3, 40, 40), var="#d4b48a", var_amt=0.3, noise=60, rough=0.8),
    "wing_bar": dict(base="#e8d8b6", var="#c8b48c", var_amt=0.3, noise=80, rough=0.85),
    "wing_tip": dict(base="#4a3626", pattern="hair", dark="#2e2014", light="#7a5a3a", pscale=8, pvec=(3, 40, 40), rough=0.8),
    "tail": dict(base="#4e3828", pattern="hair", dark="#30200f", light="#7a5c3c", pscale=8, pvec=(40, 3, 40), rough=0.8),
    "beak": dict(base="#3a2e24", var="#6a5240", var_amt=0.3, rough=0.45),
    "eye": dict(base="#0a0806", rough=0.08),
    "leg": dict(base="#b08060", var="#8a6040", var_amt=0.3, rough=0.6),
}


def regions(sp, sub):
    s = sp.s
    HC, HR = sp.HC, sp.HR
    bib = S.ellipsoid(HC + V3(0, -0.007, -0.017) * s, V3(0.0075, 0.011, 0.011) * s)
    cap = S.ellipsoid(HC + V3(0, 0.001, 0.007) * s, V3(0.019, 0.023, 0.013) * s)
    cheek = S.union(*[S.ellipsoid(HC + V3(sx * 0.011, 0.002, -0.004) * s, V3(0.012, 0.016, 0.009) * s) for sx in (-1, 1)])
    # cream underside: below a plane tilted up towards the throat, in front of the vent
    breast = S.intersect(S.halfspace(sp.BC + V3(0, 0, -0.003) * s, (0, -0.35, 1)), S.halfspace(sp.BC + V3(0, 0.03, 0) * s, (0, 1, 0)))
    throat = S.intersect(S.sphere(HC + V3(0, -0.004, -0.014) * s, 0.016 * s), S.halfspace(HC + V3(0, 0, -0.008) * s, (0, 0, 1)))
    return [("eye", S.offset(S.union(*sub["eyes"]), 0.0006 * s)), ("beak", S.offset(sub["beak"], 0.0005 * s)),
            ("leg", S.offset(sub["legs"], 0.0006 * s)), ("tail", S.offset(sub["tail"], 0.0006 * s)),
            ("bib", bib), ("cap", cap), ("cheek", cheek), ("breast", S.union(breast, throat))]


def skeleton():
    return BD.skeleton(SP)


def build(mats):
    return BD.build_bird(SP, mats, regions, tris=1250)


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    s = SP.s
    # dark ear patch behind the eye, warm rump, pale eye ring
    for sx in (-1, 1):
        c = SP.HC + V3(sx * 0.015, 0.004, 0.0) * s
        w = np.exp(-np.sum(((v - c) / (V3(0.006, 0.007, 0.006) * s)) ** 2, 1))
        t *= 1 - w[:, None] * (1 - np.array((0.45, 0.4, 0.38)))
    rump = SP.BC + V3(0, 0.03, 0.008) * s
    w = np.exp(-np.sum(((v - rump) / (V3(0.02, 0.016, 0.014) * s)) ** 2, 1))
    t *= 1 - w[:, None] * (1 - np.array((1.1, 0.95, 0.75)))
    # belly brighter towards the vent, breast a touch warm
    z = v[:, 2]
    t *= (1.0 + 0.08 * np.clip((SP.BC[2] - z) / (0.03 * s), 0, 1))[:, None]
    return t


def clips(info):
    return BD.bird_clips(SP)
