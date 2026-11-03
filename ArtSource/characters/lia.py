"""Lia, villager: a young mother with a headscarf, apron and a basket on her hip."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Lia", H=1.62, head_h=0.245, sz=1.1, sx=0.95, girth=0.95, fem=1.0, bust=0.6, hips=1.08, eye_r=0.019, eye_gap=0.04,
         nose=0.95, chin=0.95, cheek=1.05, ear_point=0.35, ear=0.9)
MATS = dict(NC.skin_mats(skin="#c89070", lips="#b06a5e", iris=("#6a4a2a", "#4a2e18", "#2a1a0e"), brow="#2a1a12", hair=("#2a1a12", "#4a3020")))
MATS.update({
    "shirt": NC.cloth("#e8dcc4", "#c8bca0", pscale=380),
    "dress": NC.cloth("#6a4a7a", "#46304e", pscale=300),
    "dress_trim": NC.cloth("#c8a048", "#8a6a28", pscale=400, pamt=0.25),
    "apron": NC.cloth("#efe8d8", "#d0c8b4", pscale=420, pamt=0.12),
    "scarf": dict(base="#c86a3a", var="#8a4220", var_amt=0.3, noise=6, pattern="plaid", pscale=18, stripe="#f0d090", rough=0.85),
    "trousers": NC.cloth("#6a4a7a", "#46304e"),
    "shoe": NC.leather("#4a3020", "#2a1a10"), "sole": dict(base="#2a1a10", rough=0.8),
    "wicker": dict(base="#c8a060", pattern="weave", pscale=90, pamt=0.45, var="#8a6a38", var_amt=0.4, rough=0.75),
    "bread": dict(base="#c88a40", var="#8a5420", var_amt=0.5, noise=20, rough=0.7),
    "cloth_blue": NC.cloth("#4a6a9a", "#2e4a6a", pscale=200, pattern="plaid", stripe="#e8e0d0"),
})
SPEC = dict(sleeves="rolled", shirt="shirt", legs="trousers", shoe="shoe", shoe_top=0.09, lid_up=24, lid_lo=-46)
UV_DENSITY = {0: 1.0, 1: 2.3, 2: 1.4, 3: 1.5, 4: 2.6}
PREVIEW_PROPS = {}


def hair(b, mats):
    # mostly hidden by the scarf: a few locks at the forehead
    clumps = [((az * 0.4, 50), (az * 1.2, 22 + 4 * (i % 2)), 0.016, 0.003, 0.006, 0.004, 0) for i, az in enumerate(np.linspace(-30, 30, 5))]
    return NC.clump_hair(b, mats, clumps, cap_t=0.008, tris=1500)


def extras(b, mats, parts, ctx):
    hs, HC = b.hs, b.HC
    hem = b.knee[2] - 0.15
    sk, sf = NC.skirt_part(b, mats, parts, hem=hem, region="dress", flare=1.15, folds=11, fold_amp=0.009, trim="dress_trim", tris=2500, name="dress")
    NC.apron_part(b, mats, parts, "apron", z_top=b.waist[2] + 0.02, z_bot=hem + 0.08, width=0.13, ref=sk, tris=1200)
    # headscarf with a knot at the nape and two tails
    cran = S.ellipsoid(HC + V3(0, 0.012, 0.028) * hs, (0.094 * hs, 0.103 * hs, 0.106 * hs))
    sc = S.intersect(S.offset(cran, 0.017 * hs), S.halfspace(HC + V3(0, 0, 0.0) * hs, norm((0, -0.6, -1))), k=0.008)
    sc = S.subtract(sc, S.halfspace(HC + V3(0, -0.07, 0.06) * hs, norm((0, 1, 0.35))), k=0.01)
    knot = S.ellipsoid(HC + V3(0, 0.1, -0.06) * hs, (0.028 * hs, 0.02 * hs, 0.022 * hs))
    tails = [S.ellipsoid(HC + V3(s * 0.025, 0.11, -0.12) * hs, (0.016 * hs, 0.007 * hs, 0.05 * hs), rot=(-15, s * 15, 0)) for s in (-1, 1)]
    scarf = S.union(sc, knot, *tails, k=0.008)
    o = C.build_part(C.Part("scarf", scarf, HC - 0.2 * hs, HC + 0.2 * hs, "scarf", step=0.0014, tris=1800), mats)
    parts.append((o, "rigid", ["head"], 3))
    # basket on the left hip (rides with the hips)
    bc = V3(0.21 * b.P["sx"], -0.02, b.waist[2] - 0.1)
    outer = S.rbox(bc, (0.07, 0.11, 0.065), 0.03)
    basket = S.subtract(outer, S.rbox(bc + V3(0, 0, 0.03), (0.058, 0.098, 0.07), 0.025), k=0.004)
    handle = S.torus(bc + V3(0, 0, 0.065), 0.085, 0.008, axis=(1, 0, 0), scale=(1.25, 0.9))
    handle = S.intersect(handle, S.halfspace(bc + V3(0, 0, 0.06), (0, 0, -1)))
    loaf = S.ellipsoid(bc + V3(0, -0.03, 0.05), (0.045, 0.06, 0.035))
    cloth_ = S.ellipsoid(bc + V3(0, 0.045, 0.055), (0.055, 0.05, 0.02), rot=(15, 0, 0))
    bk = S.union(basket, handle, loaf, cloth_)
    o = C.build_part(C.Part("basket", bk, bc - 0.2, bc + 0.2, "wicker", step=0.0018,
                            regions=[("bread", S.offset(loaf, 0.001)), ("cloth_blue", S.offset(cloth_, 0.001))], tris=1800, sym=False), mats)
    parts.append((o, "rigid", ["hips"], 0))
    ctx["hide"] += [("hair", scarf, -0.002), ("body", S.intersect(sk, S.halfspace(V3(0, 0, b.hipj[2] - 0.05), (0, 0, -1))), -0.003)]


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.15)


def clips(body):
    return A.npc_clips(body, A.sweep, {"stride": 0.95, "arm_out": 7, "arm_out_L": 9})
