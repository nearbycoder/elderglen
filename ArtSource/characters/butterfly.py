"""Shared butterfly generator (Butterfly_A orange/black, Butterfly_B pale blue): a tiny baked body
and two flat wing cards on a hinge along the body line, painted (with alpha) into the atlas.

Root = body centre. Bones: root, body, abdomen, wing.L, wing.R (hinge = the bone's local X,
which runs along the body: +X rotation lifts the wing). Clips: fly (flap loop), rest (wings
slowly opening and closing, loop). Wing span 0.08 m, <= 200 tris, 256 atlas with alpha.
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
import insect as IN
from rig_humanoid import Clip, merge

V3 = lambda *a: np.array(a, float)
TAU = math.tau
WING_RECT = (0.02, 0.27, 0.98, 0.98)      # atlas rectangle of the painted wing (one wing, mirrored for the right)
FREE_RECT = (0.0, 0.0, 1.0, 0.24)         # the baked body goes here
SPAN = 0.040
Y0, Y1 = -0.022, 0.026                    # chord extent (leading edge .. trailing edge) at the hinge


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.01), None, fwd, deform=False),
          C.BoneSpec("body", (0, 0.006, 0), (0, -0.01, 0), "root", up, env=(0.005, 0.004)),
          C.BoneSpec("abdomen", (0, 0.004, 0), (0, 0.024, -0.002), "body", up, env=(0.003, 0.002)),
          C.BoneSpec("wing.L", (0.002, 0.0, 0.0), (SPAN, 0.0, 0.0), "body", up, env=(0.004, 0.004))]
    return C.mirror_specs(sk)


def build(mats):
    parts = []
    thorax = S.ellipsoid(V3(0, -0.001, 0), (0.0036, 0.0055, 0.0034))
    abdomen = S.chain([V3(0, 0.004, 0), V3(0, 0.014, -0.0005), V3(0, 0.024, -0.002)], [0.0028, 0.0026, 0.0011])
    head = S.sphere(V3(0, -0.0075, 0.0006), 0.0026)
    eyes = [S.sphere(V3(sx * 0.0019, -0.0088, 0.0012), 0.0012) for sx in (-1, 1)]
    ant = [S.chain([V3(sx * 0.0008, -0.009, 0.002), V3(sx * 0.004, -0.016, 0.0055), V3(sx * 0.0065, -0.021, 0.0075)], [0.00045, 0.00038, 0.00035]) for sx in (-1, 1)]
    clubs = [S.sphere(V3(sx * 0.0068, -0.0215, 0.0078), 0.0007) for sx in (-1, 1)]
    legs = [S.capsule(V3(sx * 0.002, -0.003 + 0.004 * i, -0.002), V3(sx * 0.006, -0.006 + 0.006 * i, -0.006), 0.0004, 0.00028) for sx in (-1, 1) for i in range(2)]
    nz = S.noise(2, 4, 400.0)
    body = S.displace(S.union(thorax, abdomen, head, k=0.002), lambda p: 0.00015 * nz(p))
    f = S.union(body, *eyes, *ant, *clubs, *legs, k=0.0)
    regions = [("eye", S.offset(S.union(*eyes), 0.0002)), ("antenna", S.union(*[S.offset(a, 0.00015) for a in ant], *clubs)),
               ("leg", S.union(*[S.offset(l, 0.0001) for l in legs]))]
    o = C.build_part(C.Part("body", f, (-0.012, -0.026, -0.009), (0.012, 0.03, 0.012), "fur", step=0.00032, regions=regions, tris=120, sym=False), mats)
    parts.append((o, "env", ["body", "abdomen"], 0))
    for side, nm in ((1, "L"), (-1, "R")):
        rect = WING_RECT if side > 0 else (WING_RECT[2], WING_RECT[1], WING_RECT[0], WING_RECT[3])
        w = IN.wing_card("wing" + nm, side, SPAN, Y0, Y1, rect, mats, region="wing", nx=4, ny=3, x0=0.0015, droop=0.0015)
        parts.append((w, "rigid", [f"wing.{nm}"], 0))
    return parts, {}


# ----------------------------------------------------------------------------- wing painting

FORE = [(0.0, 0.1), (0.25, 0.04), (0.55, 0.0), (0.85, 0.03), (0.97, 0.12), (0.9, 0.3), (0.74, 0.47), (0.56, 0.6), (0.3, 0.56), (0.0, 0.5)]
HIND = [(0.0, 0.42), (0.25, 0.45), (0.5, 0.56), (0.63, 0.72), (0.58, 0.88), (0.42, 0.98), (0.22, 1.0), (0.05, 0.92)]


def outline(X, Y):
    """Signed distance (negative inside) of the wing silhouette in wing coords: forewing (upper,
    pointed apex) + hindwing (lower, rounded, scalloped). X 0..1 hinge->tip, Y 0..1
    leading->trailing."""
    fore = IN.poly_d(X, Y, FORE)
    hind = IN.poly_d(X, Y, HIND)
    d = np.minimum(fore, hind)
    ang = np.arctan2(Y - 0.7, X - 0.25)
    scallop = 0.008 * np.clip(np.sin(ang * 12), 0, 1) * (Y > 0.74) * (X > 0.15)
    d = d + scallop
    d = np.maximum(d, -(X - 0.0))
    return d


def paint_wing(size, alb, mask, spec):
    """spec: dict with colours. Paints the left wing into WING_RECT (rows bottom-up)."""
    sl, X, Y = IN.rect_coords(size, WING_RECT)
    d = outline(X, Y)
    inside = IN.soft(d, 0.02)
    # radial coordinate from the hinge
    hx, hy = 0.0, 0.45
    rad = np.sqrt((X - hx) ** 2 + ((Y - hy) * 0.8) ** 2)
    edge = IN.soft(d + spec.get("border", 0.085), 0.03)           # 1 inside the inner wing, 0 in the border band
    base = IN.lerp_col(spec["base_in"], spec["base_out"], np.clip(rad / 0.95, 0, 1))
    col = IN.lerp_col(spec["border_col"], base, edge)
    # veins
    vf = IN.veins(X, Y, (hx, 0.36), 7, (-0.45, 0.35), 0.006, curve=0.15, seed=1) * (Y < 0.55)
    vh = IN.veins(X, Y, (hx, 0.62), 6, (-0.1, 0.75), 0.006, curve=-0.1, seed=2) * (Y > 0.45)
    v = np.clip(vf + vh, 0, 1) * inside * edge
    col = IN.lerp_col(col, spec["vein"], v * spec.get("vein_amt", 0.9))
    # spots in the border band
    rng = np.random.default_rng(3)
    for (cx, cy, r, c) in spec.get("spots", []):
        sd = IN.ellipse_d(X, Y, cx, cy, r, r * 1.1)
        col = IN.lerp_col(col, c, IN.soft(sd, 0.015))
    # eye spots (ring + dark centre + highlight)
    for (cx, cy, r, ring, core) in spec.get("eyes", []):
        sd = IN.ellipse_d(X, Y, cx, cy, r, r)
        col = IN.lerp_col(col, ring, IN.soft(sd, 0.012))
        col = IN.lerp_col(col, core, IN.soft(sd + r * 0.4, 0.01))
        col = IN.lerp_col(col, (0.95, 0.95, 0.9), IN.soft(IN.ellipse_d(X, Y, cx - r * 0.25, cy - r * 0.25, r * 0.16, r * 0.16), 0.008) * 0.8)
    # soft darkening towards the hinge (body shadow) and a fine scale grain
    col = col * (1 - 0.35 * np.clip(1 - rad / 0.25, 0, 1))[..., None]
    grain = (np.sin(X * 400) * np.sin(Y * 330) * 0.5 + 0.5) * 0.06
    col = col * (1 - grain)[..., None] + grain[..., None] * col * 1.4
    alpha = (d < 0).astype(float)
    return IN.paint_into(alb, mask, sl, np.clip(col, 0, 1), alpha, smooth=spec.get("smooth", 0.25))


def post_textures_for(spec):
    def post(obj, alb, mask):
        size = alb.shape[0]
        return paint_wing(size, alb, mask, spec)
    return post


# ----------------------------------------------------------------------------- clips

def clips(info, flap_period=8, rest_open=18, rest_closed=84):
    sin = math.sin
    rest = {"body": (6, 0, 0), "abdomen": (0, 0, 0), "wing.L": (20, 0, 0), "body@loc": (0, 0, 0)}

    def flap(f, p):
        p = dict(p)
        u = f / flap_period * TAU
        w = sin(u)
        a = 28 + 50 * w                          # -22 (down) .. 78 (up)
        p["wing.L"] = (a, 0, 0)
        p["wing.R"] = (a, 0, 0)
        b = p["body@loc"]
        p["body@loc"] = (b[0], b[1], b[2] - 0.003 * sin(u + 0.6))
        bo = p["body"]
        p["body"] = (bo[0] + 6 * sin(u + 1.2), bo[1], bo[2])
        ab = p["abdomen"]
        p["abdomen"] = (ab[0] - 8 * sin(u + 0.4), ab[1], ab[2])
        return p
    out = [Clip("fly", flap_period, [(0, rest), (flap_period, rest)], loop=True, base=rest, fn=flap)]
    closed = merge(rest, {"wing.L": (rest_closed, 0, 0), "body": (2, 0, 0)})
    opened = merge(rest, {"wing.L": (rest_open, 0, 0), "body": (4, 0, 0)})
    half = merge(rest, {"wing.L": ((rest_open + rest_closed) * 0.5, 0, 0)})

    def twitch(f, p):
        p = dict(p)
        ab = p["abdomen"]
        p["abdomen"] = (ab[0] + 2 * sin(f * 0.5), ab[1] + 1.5 * sin(f * 0.31), ab[2])
        return p
    out.append(Clip("rest", 90, [(0, closed), (14, closed), (30, opened), (44, opened), (50, half), (56, opened), (74, closed), (90, closed)],
                    loop=True, base=rest, fn=twitch))
    return out
