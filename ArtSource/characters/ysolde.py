"""Ysolde, village elder: tall thin old woman, long silver braid, deep-green hooded shawl over a
russet robe, bead necklace, gnarled staff (prop YsoldeStaff in socket_weapon)."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Ysolde", H=1.72, head_h=0.245, sz=1.2, sx=0.86, girth=0.78, chest=0.9, hips=0.95, leg=1.06, hand=1.05,
         age=0.85, fem=1.0, eye_r=0.0165, eye_gap=0.039, nose=1.25, chin=1.12, cheek=0.85, jaw=0.95, ear_point=0.45, ear=0.95,
         brow_ridge=0.9, eye_tilt=-2.0)
MATS = dict(NC.skin_mats(skin="#e8c0a4", lips="#c08478", iris=("#8ab0c0", "#4a7088", "#2a4050"), brow="#c8c8c8", hair=("#c8ccd0", "#f0f0f0")))
MATS.update({
    "robe": NC.cloth("#8a3e24", "#5a2414", pscale=280),
    "robe_trim": NC.cloth("#c89a48", "#8a6428", pscale=400, pamt=0.25),
    "shawl": NC.cloth("#2e5a32", "#1a3a1e", pscale=200, pamt=0.2, rough=0.92),
    "shawl_lining": dict(base="#5a7a3a", rough=0.9),
    "trousers": NC.cloth("#8a3e24", "#5a2414"), "shirt": NC.cloth("#8a3e24", "#5a2414", pscale=280),
    "shoe": NC.leather("#4a3020", "#2a1a10"), "sole": dict(base="#2a1a10", rough=0.8),
    "bead": dict(base="#3a7a9a", var="#c8a040", var_amt=0.5, noise=80, rough=0.25),
    "cord": dict(base="#5a3a20", rough=0.7),
})
SPEC = dict(sleeves="long", shirt="robe", legs="trousers", shoe="shoe", shoe_top=0.1, sleeve_bulk=0.01, lid_up=21, lid_lo=-44, brow_thick=1.2)
UV_DENSITY = {0: 1.0, 1: 2.2, 2: 1.4, 3: 1.4, 4: 2.4}
PREVIEW_PROPS = {"socket_weapon": "YsoldeStaff"}


def hair(b, mats):
    hs = b.hs
    clumps = []
    # tidy hair: smooth cap, side/back locks combed back to a low bun + long braid
    for sgn in (-1, 1):
        for j, az in enumerate((40, 70, 100, 130, 160)):
            a0 = (sgn * az, 48 - j * 3)
            a1 = (sgn * min(az + 40, 176), -8 - j * 4)
            clumps.append((a0, a1, 0.019, 0.003, 0.003, 0.0, 0.0))
    nape = b.HC + V3(0, 0.095, -0.08) * hs
    bun = S.ellipsoid(nape, (0.035 * hs, 0.03 * hs, 0.035 * hs))
    br = NC.braid(b, nape + V3(0, 0.01, -0.02), b.chest + V3(0, 0.13, -0.22), 0.022, 0.014, n=12)
    tip = S.capsule(b.chest + V3(0, 0.13, -0.24), b.chest + V3(0, 0.12, -0.3), 0.014, 0.003)
    tie = S.torus(b.chest + V3(0, 0.13, -0.235), 0.013, 0.005, axis=(0, 0, 1))
    return NC.clump_hair(b, mats, clumps, cap_t=0.012, hairline=(0.06, 0.14), extra=[bun, br, tip, tie], tris=3600, name="hair")


def extras(b, mats, parts, ctx):
    NC.skirt_part(b, mats, parts, hem=0.075, region="robe", flare=1.25, folds=11, fold_amp=0.011, trim="robe_trim", tris=3000, name="robe")
    nb = b.neck_base
    shawl = NC.shawl_part(b, mats, parts, "shawl", drop=0.26, back_drop=0.12, thick=0.024, hood=True, lining="shawl_lining", tris=2600)
    # bead necklace over the shawl front
    beads = []
    for t in np.linspace(-0.85, 0.85, 15):
        a = t * 1.3
        p = nb + V3(math.sin(a) * 0.085, -math.cos(a) * 0.075 - 0.01, -0.06 - 0.06 * math.cos(a * 0.9))
        beads.append(S.sphere(p, 0.0085))
    nk = S.union(*beads)
    o = C.build_part(C.Part("beads", nk, nb + V3(-0.14, -0.16, -0.2), nb + V3(0.14, 0.05, 0.02), "bead", step=0.0012, tris=900), mats)
    parts.append((o, "rigid", ["chest"], 0))
    ctx["hide"] += [("body", shawl, -0.004), ("robe", shawl, -0.004)]
    # hair (braid) bones: let the braid follow the chest too
    for i, (o, mode, bones, uvg) in enumerate(parts):
        if o.name == "hair":
            parts[i] = (o, "env", ["head", "neck", "chest"], uvg)


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.1)


def clips(body):
    return A.npc_clips(body, A.staff_idle, {"stoop": 6, "stride": 0.8, "hold_R": A.STAFF_HOLD, "arm_out": 5})
