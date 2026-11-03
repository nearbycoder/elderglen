"""Tamsin, Wren's best friend (14): red-brown hair in two short bunches, freckles, teal pinafore dress
over a cream blouse, striped stockings, little satchel. Gives Wren the Reed Pipe."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Tamsin", H=1.4, head_h=0.258, sz=0.92, sx=0.9, girth=1.0, hips=1.0, fem=1.0, eye_r=0.0222, eye_gap=0.042,
         nose=0.85, chin=0.9, cheek=1.12, ear_point=0.35, ear=0.85, mouth_w=0.95)
MATS = dict(NC.skin_mats(skin="#f2c8a8", lips="#d88a80", iris=("#a8c060", "#5a8a3a", "#2e5a28"), brow="#7a3018", hair=("#8a3418", "#b85a2a")))
MATS.update({
    "shirt": NC.cloth("#efe4c8", "#d0c4a4", pscale=380),
    "dress": NC.cloth("#2a8a86", "#1a5a58", pscale=300, pamt=0.18),
    "dress_trim": NC.cloth("#e8d8a8", "#b8a878", pscale=420, pamt=0.2),
    "stockings": dict(base="#efe4d0", pattern="stripes", pscale=28, stripe="#a83a30", rough=0.85),
    "shoe": NC.leather("#6a3a20", "#3a2010"), "sole": dict(base="#2a1a10", rough=0.8),
    "satchel": NC.leather("#9a6a3a", "#6a4424"), "brass": dict(base="#c9a050", var="#6a4a20", pattern="metal", rough=0.3, metal=1.0),
    "ribbon": dict(base="#e8c040", rough=0.5),
})
SPEC = dict(sleeves="long", shirt="shirt", legs="stockings", shoe="shoe", shoe_top=0.085, sleeve_bulk=0.004, lid_up=30, lid_lo=-46)
UV_DENSITY = {0: 1.0, 1: 2.3, 2: 1.4, 3: 1.5, 4: 2.6}
PREVIEW_PROPS = {"socket_weapon": "ReedPipe"}


def hair(b, mats):
    hs = b.hs
    clumps = []
    ends = [8, 0, 10, 2, 12, 6, 14]
    for i, az in enumerate(np.linspace(-40, 40, 7)):
        clumps.append(((az * 0.5, 64), (az * 1.1 + 6, ends[i]), 0.02, 0.004, 0.009, 0.006, 6))
    for sgn in (-1, 1):
        for j, az in enumerate((55, 80, 105, 130, 155)):
            clumps.append(((sgn * (az - 15), 55), (sgn * (az + 5), -10 - j * 3), 0.021, 0.003, 0.008, 0.008, sgn * 4))
    # two short bunches at the sides, tied with ribbons
    extra = []
    for sgn in (-1, 1):
        root = b.HC + V3(sgn * 0.085, 0.045, 0.02) * hs
        tips = [root + V3(sgn * (0.05 + 0.01 * k), 0.03 + 0.012 * k, -0.07 - 0.015 * k) * hs for k in range(3)]
        extra.append(S.sphere(root, 0.024 * hs))
        for k, t in enumerate(tips):
            extra.append(S.capsule(root, t, 0.02 * hs, 0.004 * hs))
    hr = NC.clump_hair(b, mats, clumps, cap_t=0.01, extra=extra, tris=3800)
    return hr


def extras(b, mats, parts, ctx):
    hem = b.knee[2] + 0.02
    sk, sf = NC.skirt_part(b, mats, parts, hem=hem, region="dress", flare=1.2, folds=10, fold_amp=0.008, trim="dress_trim", tris=2400, name="dress")
    torso = Hm.torso_field(b)
    # pinafore bib + straps over the blouse
    bib = S.intersect(S.offset(torso, 0.008), S.rbox(b.chest + V3(0, -0.1, -0.03), (0.07, 0.08, 0.075), 0.02), k=0.004)
    straps = S.mirror_x(S.intersect(S.offset(torso, 0.008), S.capsule(b.chest + V3(0.055, -0.1, 0.03), b.chest + V3(0.06, 0.09, 0.02) + V3(0, 0, 0.09), 0.012), k=0.002))
    bodice = S.intersect(S.offset(torso, 0.008), S.halfspace(V3(0, 0, b.waist[2] + 0.04), (0, 0, 1)), S.halfspace(V3(0, 0, b.waist[2] - 0.05), (0, 0, -1)), k=0.004)
    pin = S.union(bib, straps, bodice)
    o = C.build_part(C.Part("pinafore", pin, (-0.3, -0.25, b.waist[2] - 0.1), (0.3, 0.25, b.neck_base[2] + 0.05), "dress", step=0.002, tris=1600), mats)
    parts.append((o, "env", ["chest", "spine", "hips", "neck"], 0))
    # satchel: strap from the right shoulder to the left hip, small bag at the left hip
    bag_c = V3(0.13, -0.03, b.waist[2] - 0.11)
    bag = S.union(S.rbox(bag_c, (0.018, 0.055, 0.045), 0.015, rot=(0, 0, 10)), S.rbox(bag_c + V3(0.01, 0, 0.03), (0.02, 0.058, 0.02), 0.01, rot=(0, 0, 10)), k=0.004)
    btn = S.sphere(bag_c + V3(0.03, -0.0, 0.025), 0.006)
    st = S.intersect(S.offset(S.union(torso, sk, k=0.02), 0.014), S.capsule(V3(-0.1, -0.02, b.neck_base[2] - 0.02), bag_c + V3(0, 0, 0.04), 0.014), k=0.002)
    sat = S.union(bag, btn, st)
    o = C.build_part(C.Part("satchel", sat, (-0.3, -0.25, b.waist[2] - 0.2), (0.3, 0.25, b.neck_base[2] + 0.03), "satchel", step=0.0018,
                            regions=[("brass", S.offset(btn, 0.001))], tris=1200, sym=False), mats)
    parts.append((o, "env", ["chest", "spine", "hips"], 0))
    ctx["hide"] += [("body", S.intersect(sk, S.halfspace(V3(0, 0, b.hipj[2] - 0.05), (0, 0, -1))), -0.003)]


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.2, freckles=40)


def clips(body):
    return A.npc_clips(body, A.play_pipe_npc)
