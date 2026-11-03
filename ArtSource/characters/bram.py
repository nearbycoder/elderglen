"""Bram, the woodcutter: big, broad, braided red beard, plaid shirt, axe on the shoulder
(prop BramAxe in socket_weapon)."""
import math
import sys

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
import npc_common as NC
from humanoid import V3, norm

P = dict(Hm.WREN, name="Bram", H=1.9, head_h=0.265, sz=1.22, sx=1.35, girth=1.55, chest=1.3, belly=0.35, hips=1.15, hand=1.25, foot=1.2,
         eye_r=0.0165, nose=1.3, jaw=1.2, chin=1.1, brow_ridge=1.2, ear_point=0.3, ear=1.0, head_w=1.05, age=0.3)
MATS = dict(NC.skin_mats(skin="#e4b08c", lips="#b87060", iris=("#7a9a6a", "#4a6a3a", "#2a3a1e"), brow="#a8401c", hair=("#a8401c", "#d06a30")))
MATS.update({
    "shirt": dict(base="#a82a20", var="#6a1a14", var_amt=0.3, noise=8, pattern="plaid", pscale=22, stripe="#1e1a18", rough=0.85),
    "trousers": NC.cloth("#3e3a2e", "#26241c", pscale=320),
    "shoe": NC.leather("#5a3a22", "#3a2414"), "sole": dict(base="#2a1a10", rough=0.8),
    "beard": dict(base="#a8401c", pattern="hair", dark="#7a2a10", light="#d06a30", pscale=50, rough=0.6),
    "belt": NC.leather("#3a2616", "#22160c"), "iron": dict(base="#6a6a6a", rough=0.5, metal=0.9),
})
SPEC = dict(body_tris=5400, sleeves="rolled", shirt="shirt", legs="trousers", shoe="shoe", shoe_top=0.26, boot=True, lid_up=22, lid_lo=-44, brow_thick=1.5,
            sleeve_bulk=0.006)
UV_DENSITY = {0: 1.0, 1: 2.0, 2: 1.4, 3: 1.4, 4: 2.2}
PREVIEW_PROPS = {"socket_weapon": "BramAxe"}


def hair(b, mats):
    clumps = []
    for i, az in enumerate(np.linspace(-150, 150, 14)):
        clumps.append(((az * 0.2, 70), (az, 10 if abs(az) < 100 else -20), 0.022, 0.004, 0.01, 0.008, 0))
    return NC.clump_hair(b, mats, clumps, cap_t=0.01, tris=3000, seed=6)


def extras(b, mats, parts, ctx):
    hs, HC = b.hs, b.HC
    head = ctx["head"]
    # beard: a mass over the jaw and chin + a braid with a bead
    jaw_zone = S.union(S.ellipsoid(HC + V3(0, -0.06, -0.1) * hs, (0.085 * hs, 0.06 * hs, 0.07 * hs)),
                       S.mirror_x(S.ellipsoid(HC + V3(0.06, -0.01, -0.05) * hs, (0.03 * hs, 0.05 * hs, 0.06 * hs))), k=0.02)
    mouth_clear = S.ellipsoid(HC + V3(0, -0.11, -0.085) * hs, (0.022 * hs, 0.03 * hs, 0.008 * hs))
    beard = S.subtract(S.intersect(S.offset(head, 0.016 * hs), jaw_zone, k=0.01), mouth_clear, k=0.004)
    br = NC.braid(b, HC + V3(0, -0.1, -0.15) * hs, HC + V3(0, -0.11, -0.3) * hs, 0.016 * hs, 0.011 * hs, n=7)
    bead = S.torus(HC + V3(0, -0.11, -0.31) * hs, 0.011 * hs, 0.005 * hs, axis=(0, 0, 1))
    mous = S.union(*[S.chain([HC + V3(s * 0.005, -0.112, -0.074) * hs, HC + V3(s * 0.03, -0.106, -0.082) * hs, HC + V3(s * 0.045, -0.095, -0.1) * hs],
                             [0.01 * hs, 0.009 * hs, 0.005 * hs]) for s in (-1, 1)], k=0.004 * hs)
    bd = S.union(beard, br, mous, k=0.006 * hs)
    bd = S.displace(bd, lambda p: 0.0012 * hs * np.sin(p[:, 0] * 500 + p[:, 2] * 300))
    bd = S.union(bd, bead)
    o = C.build_part(C.Part("beard", bd, HC - V3(0.14, 0.18, 0.36) * hs, HC + V3(0.14, 0.1, 0.0) * hs, "beard", step=0.0013,
                            regions=[("iron", S.offset(bead, 0.001))], tris=2000), mats)
    parts.append((o, "env", ["head", "neck"], 1))
    torso = Hm.torso_field(b)
    belt = Hm.band(torso, b.waist[2] - 0.06, b.waist[2] - 0.02, 0.01, 0.004)
    buckle = S.rbox(V3(0, -0.075 * b.P["sx"] - 0.03 * b.P["belly"] - 0.04, b.waist[2] - 0.04), (0.025, 0.006, 0.02), 0.004)
    o = C.build_part(C.Part("belt", S.union(belt, buckle), (-0.35, -0.3, b.waist[2] - 0.12), (0.35, 0.3, b.waist[2] + 0.02), "belt", step=0.002,
                            regions=[("iron", S.offset(buckle, 0.001))], tris=900), mats)
    parts.append((o, "follow", None, 0))


def build(mats):
    return NC.build_npc(sys.modules[__name__], mats)


def tint(obj, info, _):
    return NC.std_tint(obj, info, blush=0.2, freckles=20)


def clips(body):
    return A.npc_clips(body, A.chop, {"stride": 1.1, "hold_R": dict(A.SHOULDER_HOLD, **{"upper_arm.R": (34, -60, 10), "forearm.R": (122, 0, 0)}), "arm_out": 12})
