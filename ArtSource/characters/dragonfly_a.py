"""Dragonfly_A: a 0.1 m iridescent dragonfly. Root at the body centre. Bones: root, body (thorax
+ head), abdomen, wing_f.L/R, wing_b.L/R (cards hinged at the thorax, +X rotation lifts the wing).
Clip: fly (fast flutter loop, fore and hind pairs out of phase). 256 atlas with alpha (cutout).
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
import insect as IN
from rig_humanoid import Clip

KIND = "creature"
ID = "Dragonfly_A"
TEX = 256
CAM = (0.0, 0.34)
NO_GROUND = True
SIGMA = 0.003
NORMAL = False
AO = (0.01, 0.003)
SHADER = "cutout"
DOUBLE_SIDED = True
ALPHA_CLIP = 0.4
SMOOTHNESS = 0.6
PREVIEW_ACTION = ("fly", 2)
UV_ANGLE = 89.0
UV_MARGIN = 2
PREVIEW_PITCH = 35
FREE_RECT = (0.0, 0.0, 1.0, 0.27)
FORE_RECT = (0.02, 0.30, 0.98, 0.62)
HIND_RECT = (0.02, 0.66, 0.98, 0.98)
V3 = lambda *a: np.array(a, float)
TAU = math.tau
SPAN = 0.046
HZ = 0.0045

MATS = {
    "thorax": dict(base="#1a8a7a", var="#2a50c0", var_amt=0.5, noise=300, rough=0.3),
    "abdomen": dict(base="#2a62c8", var="#18a0a0", var_amt=0.4, noise=200, pattern="stripes", pdir="Y", pscale=330, pcut=0.78, stripe="#08101e", pamt=0.9, rough=0.3),
    "eye": dict(base="#0e4a48", var="#1a8a80", var_amt=0.5, noise=400, rough=0.08),
    "leg": dict(base="#101418", rough=0.6),
    "wing": dict(base="#dde8f0", rough=0.3),
}


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.01), None, fwd, deform=False),
          C.BoneSpec("body", (0, -0.006, 0), (0, -0.03, 0.001), "root", up, env=(0.006, 0.005)),
          C.BoneSpec("abdomen", (0, -0.008, 0), (0, 0.07, 0.0), "body", up, env=(0.003, 0.0022)),
          C.BoneSpec("wing_f.L", (0.004, -0.0205, HZ), (SPAN, -0.0205, HZ), "body", up, env=(0.004, 0.004)),
          C.BoneSpec("wing_b.L", (0.004, -0.0095, HZ - 0.0005), (SPAN, -0.0095, HZ - 0.0005), "body", up, env=(0.004, 0.004))]
    return C.mirror_specs(sk)


def build(mats):
    parts = []
    head = S.sphere(V3(0, -0.028, 0.001), 0.0042)
    eyes = [S.sphere(V3(sx * 0.0032, -0.0295, 0.002), 0.0033) for sx in (-1, 1)]
    thorax = S.ellipsoid(V3(0, -0.017, 0.0), (0.0048, 0.0085, 0.0052))
    abdomen = S.chain([V3(0, -0.009, 0.0), V3(0, 0.012, 0.0015), V3(0, 0.035, 0.0012), V3(0, 0.058, 0.0004), V3(0, 0.069, 0.0)],
                      [0.0031, 0.0027, 0.0023, 0.0018, 0.0011])
    clasp = S.sphere(V3(0, 0.0695, 0.0), 0.0015)
    legs = [S.chain([V3(sx * 0.003, -0.022 + 0.004 * i, -0.003), V3(sx * 0.0065, -0.024 + 0.005 * i, -0.0065), V3(sx * 0.0075, -0.021 + 0.006 * i, -0.0095)],
                    [0.00045, 0.0004, 0.0003]) for sx in (-1, 1) for i in range(3)]
    body = S.union(head, thorax, abdomen, clasp, k=0.0025)
    f = S.union(body, *eyes, *legs, k=0.0)
    regions = [("eye", S.offset(S.union(*eyes), 0.0003)), ("leg", S.union(*[S.offset(l, 0.00012) for l in legs])),
               ("abdomen", S.offset(abdomen, 0.0006))]
    o = C.build_part(C.Part("body", f, (-0.012, -0.036, -0.012), (0.012, 0.074, 0.009), "thorax", step=0.00032, regions=regions, tris=230, sym=False), mats)
    parts.append((o, "env", ["body", "abdomen"], 0))
    for side, nm in ((1, "L"), (-1, "R")):
        fr = FORE_RECT if side > 0 else (FORE_RECT[2], FORE_RECT[1], FORE_RECT[0], FORE_RECT[3])
        hr = HIND_RECT if side > 0 else (HIND_RECT[2], HIND_RECT[1], HIND_RECT[0], HIND_RECT[3])
        w = IN.wing_card("wingF" + nm, side, SPAN, -0.0265, -0.0145, fr, mats, nx=4, ny=2, x0=0.003, z0=HZ, sweep=0.0025)
        parts.append((w, "rigid", [f"wing_f.{nm}"], 0))
        w = IN.wing_card("wingB" + nm, side, SPAN - 0.003, -0.0165, -0.0025, hr, mats, nx=4, ny=2, x0=0.003, z0=HZ - 0.0005, sweep=0.0035)
        parts.append((w, "rigid", [f"wing_b.{nm}"], 0))
    return parts, {}


def paint_wing(size, alb, mask, rect, hind):
    sl, X, Y = IN.rect_coords(size, rect)
    # outline: long blade, straight leading edge (Y=0.08), rounded tip; the hind wing is broad at the base
    if hind:
        pts = [(0.0, 0.12), (0.3, 0.1), (0.7, 0.1), (0.9, 0.16), (0.99, 0.45), (0.93, 0.78), (0.7, 0.9), (0.4, 0.96), (0.1, 0.9), (0.0, 0.75)]
    else:
        pts = [(0.0, 0.2), (0.3, 0.1), (0.7, 0.1), (0.9, 0.16), (0.99, 0.45), (0.93, 0.76), (0.72, 0.88), (0.4, 0.9), (0.12, 0.8), (0.0, 0.65)]
    d = IN.poly_d(X, Y, pts)
    d = np.maximum(d, -(X - 0.0))
    inside = d < 0
    # glassy membrane with a faint iridescent sweep (blue -> violet -> gold towards the tip)
    hue = IN.lerp_col(IN.lerp_col("#d8ecf4", "#e0d8f4", np.clip(X * 1.6, 0, 1)), "#f4e8c8", np.clip((X - 0.6) * 2.5, 0, 1))
    col = hue * (0.92 + 0.08 * np.sin(X * 60 + Y * 25)[..., None])
    # veins: leading-edge spar, a mid spar, and cross-veins forming cells
    spar1 = IN.soft(np.abs(Y - 0.14) - 0.012, 0.015)
    spar2 = IN.soft(np.abs(Y - 0.5 - 0.1 * np.sin(X * 3)) - 0.01, 0.014)
    cross = IN.soft(np.abs(np.sin(X * 48)) - 0.1, 0.1) * 0.8
    cross2 = IN.soft(np.abs(np.sin(Y * 22 + X * 6)) - 0.12, 0.1) * 0.5
    v = np.clip(spar1 + spar2 + cross * 0.8 + cross2 * 0.6, 0, 1)
    col = IN.lerp_col(col, "#3a4452", v * 0.75)
    # pterostigma: a dark spot near the tip on the leading edge
    col = IN.lerp_col(col, "#2a2a30", IN.soft(IN.ellipse_d(X, Y, 0.86, 0.17, 0.06, 0.05), 0.012))
    alpha = inside.astype(float)
    return IN.paint_into(alb, mask, sl, np.clip(col, 0, 1), alpha, smooth=0.7, ao=1.0)


def post_textures(obj, alb, mask):
    size = alb.shape[0]
    alb, mask = paint_wing(size, alb, mask, FORE_RECT, False)
    alb, mask = paint_wing(size, alb, mask, HIND_RECT, True)
    return alb, mask


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    # iridescent sweep along the abdomen: teal at the base, blue in the middle, violet at the tip
    u = np.clip((v[:, 1] + 0.01) / 0.08, 0, 1)
    t = IN.lerp_col(IN.lerp_col((0.8, 1.15, 1.1), (0.9, 0.95, 1.25), u * 2), (1.15, 0.85, 1.2), np.clip(u * 2 - 1, 0, 1))
    return np.asarray(t)


def clips(info):
    sin = math.sin
    rest = {"body": (4, 0, 0), "abdomen": (0, 0, 0), "wing_f.L": (6, 0, 0), "wing_b.L": (4, 0, 0), "body@loc": (0, 0, 0)}
    per = 6

    def flutter(f, p):
        p = dict(p)
        u = f / per * TAU
        p["wing_f.L"] = (8 + 24 * sin(u), 0, 0)
        p["wing_f.R"] = (8 + 24 * sin(u), 0, 0)
        p["wing_b.L"] = (6 + 24 * sin(u + 2.1), 0, 0)
        p["wing_b.R"] = (6 + 24 * sin(u + 2.1), 0, 0)
        p["abdomen"] = (2 * sin(u * 0.5), 1.5 * sin(u * 0.25), 0)
        b = p["body@loc"]
        p["body@loc"] = (b[0], b[1], b[2] + 0.0008 * sin(u))
        return p
    return [Clip("fly", per, [(0, rest), (per, rest)], loop=True, base=rest, fn=flutter)]
