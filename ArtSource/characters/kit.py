"""Kit, cocky village boy (13): spiky dark hair, red bandana tied on his head, sleeveless vest,
wooden practice sword on his back (prop PracticeSword on socket_back)."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Kit", H=1.37, head_h=0.25, sz=0.9, sx=0.94, girth=1.0, eye_r=0.0205, nose=0.9, chin=1.0, cheek=1.0,
         ear_point=0.4, ear=0.9, brow_ridge=0.8, eye_tilt=6.0)
MATS = dict(NC.skin_mats(skin="#d8a47e", lips="#b87060", iris=("#8a6a3a", "#5a3a1e", "#2e1e10"), brow="#1e1814", hair=("#221a16", "#3e3028")))
MATS.update({
    "shirt": NC.leather("#6a4a2e", "#3e2a18"),
    "trousers": NC.cloth("#7a6a48", "#4e4430", pscale=340),
    "skin_leg": dict(base="#d8a47e", var="#c08868", var_amt=0.3, noise=12, pattern="skin", rough=0.55),
    "bandana": NC.cloth("#c03024", "#801a14", pscale=300, pamt=0.15),
    "shoe": NC.leather("#5a3a22", "#3a2414"), "sole": dict(base="#2a1a10", rough=0.8),
    "belt": NC.leather("#3a2616", "#22160c"),
})
SPEC = dict(sleeves="none", shirt="shirt", legs="trousers", pants_knee=True, shoe="shoe", shoe_top=0.11, lid_up=26, lid_lo=-44)
UV_DENSITY = {0: 1.0, 1: 2.3, 2: 1.4, 3: 1.5, 4: 2.6}
PREVIEW_PROPS = {"socket_back": "PracticeSword"}


def hair(b, mats):
    rng = np.random.default_rng(5)
    clumps = []
    for i in range(30):
        az = rng.uniform(-180, 180)
        el = rng.uniform(30, 85)
        a1 = (az + rng.uniform(-10, 10), min(el + rng.uniform(-30, -10), el))
        clumps.append(((az, el), (az + rng.uniform(-15, 15), el - rng.uniform(5, 18)), 0.02, 0.008, 0.03, 0.03, 0))
    for i, az in enumerate(np.linspace(-40, 40, 6)):
        clumps.append(((az * 0.6, 60), (az + 10, 20 + 6 * (i % 2)), 0.018, 0.006, 0.016, 0.012, 0))
    return NC.clump_hair(b, mats, clumps, cap_t=0.012, tris=3800, seed=4)


def extras(b, mats, parts, ctx):
    hs, HC = b.hs, b.HC
    cran = S.ellipsoid(HC + V3(0, 0.012, 0.028) * hs, (0.093 * hs, 0.102 * hs, 0.105 * hs))
    band = S.intersect(S.offset(cran, 0.016 * hs), S.halfspace(HC + V3(0, 0, 0.075) * hs, (0, -0.25, 1)), S.halfspace(HC + V3(0, 0, 0.035) * hs, (0, 0.25, -1)), k=0.004)
    knot = S.ellipsoid(HC + V3(0, 0.115, 0.05) * hs, (0.02 * hs, 0.016 * hs, 0.018 * hs))
    tails = [S.ellipsoid(HC + V3(s * 0.02, 0.13, 0.0) * hs, (0.012 * hs, 0.006 * hs, 0.05 * hs), rot=(-20, s * 25, 0)) for s in (-1, 1)]
    bd = S.union(band, knot, *tails, k=0.006)
    o = C.build_part(C.Part("bandana", bd, HC - 0.2 * hs, HC + 0.2 * hs, "bandana", step=0.0013, tris=1300), mats)
    parts.append((o, "rigid", ["head"], 3))
    torso = Hm.torso_field(b)
    belt = Hm.band(torso, b.waist[2] - 0.05, b.waist[2] - 0.02, 0.008, 0.004)
    o = C.build_part(C.Part("belt", belt, (-0.25, -0.2, b.waist[2] - 0.1), (0.25, 0.2, b.waist[2] + 0.02), "belt", step=0.0018, tris=700), mats)
    parts.append((o, "rigid", ["hips", "spine"], 0))
    # vest flaps: open front edges + bulk at the shoulders
    vest = S.intersect(S.offset(torso, 0.008), S.halfspace(V3(0, 0, b.waist[2] - 0.03), (0, 0, -1)), S.halfspace(V3(0, 0, b.neck_base[2] - 0.02), (0, 0, 1)), k=0.004)
    opening = lambda p: np.maximum(np.abs(p[:, 0]) - 0.025 - 0.08 * np.clip((p[:, 2] - b.chest[2]) / 0.12, 0, 1), p[:, 1] + 0.02)
    vest = S.subtract(vest, opening, S.mirror_x(S.capsule(b.shoulder + V3(0.02, 0, -0.02), b.elbow, 0.05)), k=0.004)
    o = C.build_part(C.Part("vest", vest, (-0.3, -0.25, b.waist[2] - 0.06), (0.3, 0.25, b.neck_base[2] + 0.02), "shirt", step=0.0022, tris=1800), mats)
    parts.append((o, "env", ["chest", "spine", "hips", "shoulder.L", "shoulder.R"], 0))
    ctx["hide"] += [("hair", band, -0.002)]


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.12)


def clips(body):
    return A.npc_clips(body, A.swing_practice)
