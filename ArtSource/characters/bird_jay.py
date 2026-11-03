"""Bird_Jay: a crested songbird (~0.2 m), teal-blue and white with a black collar and eye stripe,
barred wing tips. Same rig and clips as the sparrow (bird.py), bigger proportions. Root at the feet.
"""
import numpy as np

import bird as BD
import char_core as C
import char_sdf as S

KIND = "creature"
ID = "Bird_Jay"
TEX = 512
CAM = (0.08, 0.58)
SIGMA = 0.008
NSCALE = 0.16
AO = (0.04, 0.008)
SHADER = "character"
SMOOTHNESS = 0.25
V3 = lambda *a: np.array(a, float)
SP = BD.Species(s=1.4, crest=True, tail_len=1.2, beak=1.15, head=1.0)

MATS = {
    "back": dict(base="#2a7a98", pattern="hair", dark="#1c5670", light="#4aa0b8", pscale=6, pvec=(40, 3, 40), var="#3a90a8", var_amt=0.3, noise=50, rough=0.75),
    "breast": dict(base="#e2e6e4", pattern="hair", dark="#c8ccd0", light="#f4f6f4", pscale=5, pvec=(40, 3, 40), rough=0.85),
    "face": dict(base="#eef0ee", var="#d0d4d8", var_amt=0.25, noise=60, rough=0.85),
    "crest": dict(base="#2a7a98", pattern="hair", dark="#1a4a62", light="#58aac4", pscale=6, pvec=(40, 40, 3), rough=0.75),
    "crest_tip": dict(base="#141a22", rough=0.8),
    "collar": dict(base="#141a22", var="#2a3038", var_amt=0.3, noise=60, rough=0.85),
    "wing": dict(base="#2466a0", pattern="hair", dark="#163e6a", light="#4a8cc8", pscale=7, pvec=(3, 40, 40), var="#2a80b0", var_amt=0.3, noise=50, rough=0.75),
    "wing_bar": dict(base="#f2f4f4", rough=0.85),
    "wing_tip": dict(base="#1c4e86", pattern="stripes", pdir="X", pscale=160, pcut=0.72, stripe="#0e1420", pamt=0.9, rough=0.75),
    "tail": dict(base="#2a6aa0", pattern="stripes", pdir="Y", pscale=120, pcut=0.75, stripe="#10203a", pamt=0.8, rough=0.75),
    "tail_tip": dict(base="#f0f2f2", rough=0.85),
    "beak": dict(base="#16181c", var="#3a3c40", var_amt=0.3, rough=0.4),
    "eye": dict(base="#0a0806", rough=0.08),
    "leg": dict(base="#5a5050", var="#3a3232", var_amt=0.3, rough=0.6),
}


def regions(sp, sub):
    s = sp.s
    HC, HR = sp.HC, sp.HR
    crest = sub["crest"]
    crest_tip = S.intersect(S.offset(crest, 0.0008 * s), S.halfspace(HC + V3(0, 0.022, 0) * s, (0, -1, 0)))
    collar = S.rbox(HC + V3(0, 0.017, -0.012) * s, V3(0.03, 0.0032, 0.03) * s, rot=(-12, 0, 0))
    eye_stripe = S.rbox(HC + V3(0, -0.002, 0.004) * s, V3(0.03, 0.017, 0.0026) * s, rot=(6, 0, 0))
    face = S.intersect(S.sphere(HC + V3(0, -0.003, -0.004) * s, HR * 1.05), S.halfspace(HC + V3(0, 0, 0.0045) * s, (0, 0, 1)))
    throat = S.intersect(S.sphere(HC + V3(0, -0.002, -0.016) * s, 0.018 * s), S.halfspace(HC + V3(0, 0, -0.01) * s, (0, 0, 1)))
    breast = S.intersect(S.halfspace(sp.BC + V3(0, 0, -0.004) * s, (0, -0.3, 1)), S.halfspace(sp.BC + V3(0, 0.032, 0) * s, (0, 1, 0)))
    tail_tip = S.intersect(S.offset(sub["tail"], 0.0008 * s), S.halfspace(sp.TT + V3(0, -0.014, 0) * s, (0, -1, 0)))
    return [("eye", S.offset(S.union(*sub["eyes"]), 0.0006 * s)), ("beak", S.offset(sub["beak"], 0.0005 * s)),
            ("leg", S.offset(sub["legs"], 0.0006 * s)), ("crest_tip", crest_tip), ("crest", S.offset(crest, 0.0006 * s)),
            ("tail_tip", tail_tip), ("tail", S.offset(sub["tail"], 0.0006 * s)),
            ("collar", collar), ("eye_stripe", eye_stripe), ("face", S.union(face, throat)), ("breast", breast)]


MATS["eye_stripe"] = MATS["collar"]


def skeleton():
    return BD.skeleton(SP)


def build(mats):
    return BD.build_bird(SP, mats, regions, tris=1450)


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    s = SP.s
    # a warm buff wash on the flanks, cooler blue on the rump
    for sx in (-1, 1):
        c = SP.BC + V3(sx * 0.02, -0.004, -0.006) * s
        w = np.exp(-np.sum(((v - c) / (V3(0.012, 0.022, 0.012) * s)) ** 2, 1))
        t *= 1 - w[:, None] * (1 - np.array((1.05, 1.0, 0.92)))
    rump = SP.BC + V3(0, 0.03, 0.01) * s
    w = np.exp(-np.sum(((v - rump) / (V3(0.02, 0.016, 0.014) * s)) ** 2, 1))
    t *= 1 - w[:, None] * (1 - np.array((0.9, 1.0, 1.1)))
    return t


def clips(info):
    return BD.bird_clips(SP, fold=(-20, 26, 76), fold2=(10, 0, 38), flap_hz=2.5)
