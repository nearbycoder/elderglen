"""Pell, the shopkeeper: stout, middle-aged, bushy moustache, rolled sleeves, leather apron over a
mustard shirt, flat cap."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Pell", H=1.68, head_h=0.25, sz=1.06, sx=1.15, girth=1.3, belly=0.9, chest=1.15, hips=1.15, hand=1.15,
         eye_r=0.0175, nose=1.45, chin=1.05, cheek=1.25, jaw=1.15, age=0.45, ear_point=0.3, ear=1.0, brow_ridge=1.0, head_w=1.06)
MATS = dict(NC.skin_mats(skin="#e8b896", lips="#c07a6a", iris=("#9a7040", "#6a4a28", "#3a2614"), brow="#5a3a22", hair=("#5a3a22", "#7a5432")))
MATS.update({
    "shirt": NC.cloth("#d0a030", "#9a7418", pscale=300),
    "trousers": NC.cloth("#5a4632", "#3a2c1e", pscale=360),
    "apron": NC.leather("#7a5232", "#4a3018", rough=0.55),
    "cap": NC.cloth("#5a5a4a", "#3a3a30", pscale=200, pattern="plaid", stripe="#2a2a22"),
    "shoe": NC.leather("#3a2618", "#22160c"), "sole": dict(base="#1a120a", rough=0.8),
    "brass": dict(base="#c9a050", var="#6a4a20", pattern="metal", rough=0.3, metal=1.0),
    "moustache": dict(base="#6a4428", pattern="hair", dark="#4a2c18", light="#8a6040", pscale=60, rough=0.6),
})
SPEC = dict(body_tris=5400, sleeves="rolled", shirt="shirt", legs="trousers", shoe="shoe", shoe_top=0.15, boot=True, lid_up=24, lid_lo=-44, brow_thick=1.4)
UV_DENSITY = {0: 1.0, 1: 2.2, 2: 1.4, 3: 1.4, 4: 2.4}
PREVIEW_PROPS = {}


def hair(b, mats):
    hs = b.hs
    clumps = []
    for sgn in (-1, 1):
        for j, az in enumerate((70, 95, 120, 150, 172)):
            clumps.append(((sgn * az, 30), (sgn * (az + 6), -22 - j * 2), 0.016, 0.002, 0.005, 0.004, 0))
    hr = NC.clump_hair(b, mats, clumps, cap_t=0.007, hairline=(0.06, 0.15), tris=2600)
    return hr


def extras(b, mats, parts, ctx):
    hs = b.hs
    HC = b.HC
    torso = Hm.torso_field(b)
    # leather apron: chest to knee
    ap = NC.apron_part(b, mats, parts, "apron", z_top=b.chest[2] + 0.06, z_bot=b.knee[2] + 0.04, width=0.15,
                       ref=S.union(torso, S.mirror_x(Hm.leg_field(b)), k=0.04))
    neck_strap = S.intersect(S.offset(torso, 0.01), S.torus(b.neck_base + V3(0, -0.01, -0.02), 0.07, 0.008, axis=norm((0, -0.4, 1))), k=0.002)
    o = C.build_part(C.Part("strap", neck_strap, b.neck_base - 0.15, b.neck_base + 0.12, "apron", step=0.0016, tris=400), mats)
    parts.append((o, "follow", None, 0))
    # moustache
    mc = HC + V3(0, -0.11, -0.072) * hs
    m = S.union(S.ellipsoid(mc, (0.03 * hs, 0.014 * hs, 0.012 * hs)),
                *[S.chain([mc + V3(s * 0.02, 0.0, 0.0) * hs, mc + V3(s * 0.045, 0.012, -0.012) * hs, mc + V3(s * 0.058, 0.02, -0.03) * hs],
                          [0.014 * hs, 0.01 * hs, 0.004 * hs]) for s in (-1, 1)], k=0.008 * hs)
    m = S.displace(m, lambda p: 0.0012 * hs * np.sin(p[:, 0] * 700 + p[:, 2] * 200))
    o = C.build_part(C.Part("moustache", m, mc - 0.08, mc + 0.08, "moustache", step=0.0009, tris=900), mats)
    parts.append((o, "rigid", ["head"], 1))
    # flat cap
    cran = S.ellipsoid(HC + V3(0, 0.012, 0.028) * hs, (0.096 * hs, 0.105 * hs, 0.108 * hs))
    capf = S.intersect(S.offset(cran, 0.014 * hs), S.halfspace(HC + V3(0, 0, 0.045) * hs, (0, 0.25, -1)), k=0.01)
    capf = S.union(S.offset(S.intersect(capf, S.halfspace(HC + V3(0, 0, 0.14) * hs, (0, 0, 1))), 0.0), capf)
    brim = S.intersect(S.ellipsoid(HC + V3(0, -0.095, 0.05) * hs, (0.085 * hs, 0.06 * hs, 0.008 * hs), rot=(-12, 0, 0)), S.halfspace(HC + V3(0, -0.06, 0) * hs, (0, 1, 0)), k=0.004)
    cap = S.union(capf, brim, k=0.01)
    o = C.build_part(C.Part("cap", cap, HC - V3(0.16, 0.2, 0.0) * hs, HC + V3(0.16, 0.16, 0.2) * hs, "cap", step=0.0016, tris=1400), mats)
    parts.append((o, "rigid", ["head"], 3))
    ctx["hide"] += [("hair", cap, -0.002)]


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.22)


def clips(body):
    return A.npc_clips(body, A.wipe_counter, {"stride": 0.9, "arm_out": 12})
