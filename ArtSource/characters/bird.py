"""Shared songbird generator (Bird_Sparrow, Bird_Jay): a round body, separate cambered wing slabs,
a flat tail, stick legs. Root at the feet (perching/hopping clips sit on the ground; in `fly` and
`glide` the legs tuck up and the body hangs ~5 cm above the root).

Bones: root, body (pivot at the hips, so pitching the body keeps the feet planted), neck, head,
tail, wing_1.L/R (shoulder -> wrist), wing_2.L/R (wrist -> tip), leg.L/R (hip -> ankle),
foot.L/R (ankle -> toes). Wing local axes: Y along the span, Z up, X forward: +X = wing up (flap),
+Z = sweep the wing back (fold), Y = twist.
Clips: idle (perched, head turns, loop), hop, peck, fly (flap loop, root in place), glide (loop).
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

V3 = lambda *a: np.array(a, float)
TAU = math.tau


class Species:
    """Proportions of a bird, all in metres for a sparrow-sized bird times `s`."""

    def __init__(self, s=1.0, crest=False, tail_len=1.0, beak=1.0, head=1.0, plump=1.0):
        self.s = s
        self.crest = crest
        self.BC = V3(0, 0.0, 0.044) * s                    # body centre
        self.BR = V3(0.021, 0.034, 0.023) * s * V3(plump, 1, plump)
        self.HC = V3(0, -0.038, 0.062) * s                 # head centre
        self.HR = 0.0175 * s * head
        self.beak_len = 0.014 * s * beak
        self.SH = V3(0.016, -0.012, 0.052) * s             # shoulder
        self.WR = V3(0.05, -0.012, 0.054) * s              # wrist
        self.TP = V3(0.088, -0.002, 0.052) * s             # wing tip
        self.TB = V3(0, 0.026, 0.047) * s                  # tail base
        self.TT = V3(0, 0.03 + 0.056 * tail_len, 0.04) * s  # tail tip
        self.HIP = V3(0.009, 0.004, 0.03) * s
        self.ANK = V3(0.01, 0.0, 0.012) * s
        self.TOE = V3(0.01, -0.013, 0.0) * s


def skeleton(sp):
    s = sp.s
    up, fwd = (0, 0, 1), (0, -1, 0)
    hips = V3(0, 0.004, 0.040) * s
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.02 * s), None, fwd, deform=False),
          C.BoneSpec("body", hips, V3(0, -0.028, 0.05) * s, "root", up, env=(0.03 * s, 0.024 * s)),
          C.BoneSpec("neck", V3(0, -0.028, 0.05) * s, V3(0, -0.036, 0.058) * s, "body", up, env=(0.013 * s, 0.013 * s)),
          C.BoneSpec("head", V3(0, -0.036, 0.058) * s, V3(0, -0.062, 0.062) * s, "neck", up, env=(0.02 * s, 0.014 * s)),
          C.BoneSpec("tail", sp.TB, sp.TT, "body", up, env=(0.01 * s, 0.014 * s)),
          C.BoneSpec("wing_1.L", sp.SH, sp.WR, "body", up, env=(0.011 * s, 0.009 * s)),
          C.BoneSpec("wing_2.L", sp.WR, sp.TP, "wing_1.L", up, env=(0.009 * s, 0.007 * s)),
          C.BoneSpec("leg.L", sp.HIP, sp.ANK, "body", fwd, env=(0.004 * s, 0.003 * s)),
          C.BoneSpec("foot.L", sp.ANK, sp.TOE, "leg.L", up, env=(0.004 * s, 0.003 * s))]
    return C.mirror_specs(sk)


def wing_slab(sp, side=1):
    """Cambered wing plate with scalloped primaries, +X side (mirrored for the right wing)."""
    s = sp.s
    x0, x1 = sp.SH[0] - 0.006 * s, sp.TP[0]
    yle = sp.SH[1] - 0.012 * s
    pts = [(x0, yle + 0.002 * s), (0.045 * s, yle - 0.003 * s), (0.078 * s, yle + 0.004 * s), (x1, yle + 0.012 * s),
           (x1 - 0.004 * s, yle + 0.024 * s), (0.07 * s, yle + 0.032 * s), (0.045 * s, yle + 0.04 * s), (0.025 * s, yle + 0.043 * s), (x0, yle + 0.042 * s)]
    z0 = sp.SH[2]

    def zf(x, y):
        u = np.clip((x - x0) / (x1 - x0), 0, 1)
        c = np.clip((y - yle) / (0.042 * s), 0, 1)
        return z0 + 0.0035 * s * np.sin(c * math.pi) * (1 - 0.5 * u) - 0.004 * s * u * u
    slab = S.slab2d(pts, zf, 0.0014 * s)
    # scalloped trailing edge: primary feather tips
    cuts = []
    for (x, y, r) in ((0.058, 0.04, 0.005), (0.07, 0.034, 0.0045), (0.08, 0.027, 0.004), (0.087, 0.018, 0.0035), (0.044, 0.044, 0.005)):
        cuts.append(S.capsule(V3(x * s, yle + y * s, -1), V3(x * s, yle + y * s, 1), r * s))
    f = S.subtract(slab, *cuts, k=0.0015 * s)
    if side < 0:
        g = f
        f = lambda p: g(p * np.array((-1.0, 1.0, 1.0)))
    return f


def body_fields(sp):
    """Returns (body field, dict of named sub-fields for regions)."""
    s = sp.s
    nz = S.noise(5, 5, 90.0 / s)
    body = S.union(S.ellipsoid(sp.BC, sp.BR), S.sphere(sp.BC + V3(0, -0.014, -0.004) * s, 0.02 * s * sp.BR[0] / (0.021 * s)),
                   S.ellipsoid(sp.BC + V3(0, 0.02, 0.004) * s, V3(0.016, 0.022, 0.017) * s), k=0.012 * s)
    head = S.sphere(sp.HC, sp.HR)
    neck = S.capsule(sp.BC + V3(0, -0.02, 0.01) * s, sp.HC + V3(0, 0.004, -0.006) * s, 0.013 * s, 0.013 * s)
    beak_a = sp.HC + V3(0, -sp.HR * 0.75, -0.003 * s)
    beak_b = beak_a + V3(0, -sp.beak_len, -0.0015 * s)
    beak = S.union(S.capsule(beak_a, beak_b, 0.0045 * s, 0.0006 * s),
                   S.capsule(beak_a + V3(0, 0, -0.003 * s), beak_b + V3(0, 0.002 * s, 0), 0.0035 * s, 0.0005 * s), k=0.002 * s)
    eyes = [S.sphere(sp.HC + V3(sx * sp.HR * 0.72, -sp.HR * 0.5, sp.HR * 0.22), 0.0034 * s) for sx in (-1, 1)]
    tail = S.flat_capsule(sp.TB, sp.TT, 0.007 * s, 0.014 * s, 0.22)
    legs, toes = [], []
    for sx in (-1, 1):
        m = V3(sx, 1, 1)
        legs.append(S.capsule(sp.HIP * m, sp.ANK * m, 0.0028 * s, 0.0021 * s))
        for dx, dy in ((-0.0045, -0.011), (0.0, -0.014), (0.0045, -0.011), (0.0, 0.01)):
            toes.append(S.capsule(sp.ANK * m + V3(0, 0, -0.008 * s), sp.ANK * m + V3(dx * sx * s, dy * s, -0.011 * s), 0.0017 * s, 0.001 * s))
    crest = None
    if sp.crest:
        cp = [(-0.008, 0.012), (0.004, 0.022), (0.018, 0.03), (0.03, 0.026), (0.028, 0.016), (0.016, 0.006), (0.0, 0.0)]
        pts = [(y * s, z * s) for y, z in cp]
        cr = S.slab2d(pts, lambda a, b: 0 * a, 0.0012 * s)
        # slab in the (Y, Z) plane: map x->y, y->z, z->x
        crest = S.warp(cr, lambda p: np.stack([p[:, 1] - sp.HC[1], p[:, 2] - sp.HC[2], p[:, 0]], 1))
    core = S.union(body, neck, head, k=0.01 * s)
    core = S.displace(core, lambda p: 0.0006 * s * nz(p))
    parts = [core, beak, *eyes, tail, *legs, *toes] + ([crest] if crest is not None else [])
    f = S.union(S.union(core, tail, k=0.006 * s), beak, *eyes, *legs, *toes, *([crest] if crest is not None else []), k=0.0)
    return f, dict(body=body, head=head, beak=beak, eyes=eyes, tail=tail, legs=S.union(*legs, *toes), crest=crest)


def build_bird(sp, mats, regions_fn, tris=1250):
    s = sp.s
    f, sub = body_fields(sp)
    regions = regions_fn(sp, sub)
    lo = V3(-0.03, -0.075, -0.004) * s
    hi = V3(0.03, 0.1, 0.1) * s
    o = C.build_part(C.Part("body", f, lo, hi, "back", step=0.00075 * s, regions=regions, tris=int(tris * 0.68), sym=False), mats)
    parts = [(o, "env", ["body", "neck", "head", "tail", "leg.L", "leg.R", "foot.L", "foot.R"], 0)]
    for side, nm in ((1, "L"), (-1, "R")):
        wf = wing_slab(sp, side)
        lo = V3(0.0, -0.04, 0.03) * s if side > 0 else V3(-0.1, -0.04, 0.03) * s
        hi = V3(0.1, 0.05, 0.075) * s if side > 0 else V3(0.0, 0.05, 0.075) * s
        reg = [("wing_bar", (lambda sd: (lambda p: S.rbox(V3(0.034 * s, sp.SH[1] - 0.001 * s, sp.SH[2]), V3(0.022, 0.0028, 0.02) * s, rot=(0, 0, -8))(p * np.array((sd, 1.0, 1.0)))))(side)),
               ("wing_tip", (lambda sd: (lambda p: S.halfspace(V3(0.07 * s, 0, 0), (-1, 0, 0))(p * np.array((sd, 1.0, 1.0)))))(side))]
        o = C.build_part(C.Part("wing" + nm, wf, lo, hi, "wing", step=0.0006 * s, regions=reg, tris=int(tris * 0.16), sym=False), mats)
        parts.append((o, "env", [f"wing_1.{nm}", f"wing_2.{nm}", "body"], 0))
    return parts, {}


# ----------------------------------------------------------------------------- clips

def bird_clips(sp, fold=(-20, 28, 78), fold2=(10, 0, 40), flap_hz=3.0):
    """fold: wing_1 Euler for the perched (folded) wing; fold2: wing_2 (the hand tucks along the tail)."""
    sin, cos = math.sin, math.cos
    s = sp.s
    perch = {"body": (12, 0, 0), "leg.L": (-12, 0, 0), "foot.L": (0, 0, 0), "neck": (-6, 0, 0), "head": (-4, 0, 0),
             "tail": (-6, 0, 0), "wing_1.L": fold, "wing_2.L": fold2, "body@loc": (0, 0, 0)}
    P = merge(perch, {})

    def breathe(period=45, amp=1.0):
        def fn(f, p):
            p = dict(p)
            u = f / period * TAU
            b = p["body@loc"]
            p["body@loc"] = (b[0], b[1], b[2] + 0.0006 * s * amp * sin(u))
            h = p["head"]
            p["head"] = (h[0] + 1.5 * amp * sin(u + 0.6), h[1], h[2])
            return p
        return fn
    out = []
    look_l = merge(P, {"head": (-2, 8, 38), "neck": (-4, 0, 10)})
    look_r = merge(P, {"head": (-6, -10, -34), "neck": (-4, 0, -8)})
    tilt = merge(P, {"head": (4, 24, -10), "neck": (-2, 0, -4)})
    flick = merge(P, {"tail": (14, 0, 0), "body": (14, 0, 0), "leg.L": (-14, 0, 0)})
    shuffle = merge(P, {"wing_1.L": (fold[0] - 10, fold[1], fold[2] - 6), "body@loc": (0, 0, 0.002 * s)})
    out.append(Clip("idle", 100, [(0, P), (10, look_l), (28, look_l), (34, P), (44, look_r), (56, look_r), (62, tilt), (70, tilt), (74, flick), (78, P),
                                  (84, shuffle), (88, P), (100, P)], loop=True, base=P, fn=breathe(50)))
    # hop: crouch, spring (root stays; the game carries the bird forward), land
    crouch = merge(P, {"body@loc": (0, 0, -0.006 * s), "leg.L": (-30, 0, 0), "foot.L": (0, 0, 0), "body": (20, 0, 0), "neck": (-10, 0, 0)})
    air = merge(P, {"body@loc": (0, -0.01 * s, 0.03 * s), "leg.L": (-60, 0, 0), "foot.L": (-10, 0, 0), "body": (6, 0, 0), "tail": (-14, 0, 0),
                    "wing_1.L": (fold[0] - 25, fold[1], fold[2] - 20)})
    land = merge(P, {"body@loc": (0, 0, -0.004 * s), "leg.L": (-26, 0, 0), "body": (18, 0, 0), "neck": (-8, 0, 0)})
    out.append(Clip("hop", 16, [(0, P), (3, crouch), (6, merge(air, {"body@loc": (0, -0.006 * s, 0.018 * s)})), (9, air), (12, land), (16, P)], base=P))
    # peck: lean down, two quick pecks at the ground, swallow
    lean = merge(P, {"body": (-12, 0, 0), "leg.L": (12, 0, 0), "neck": (-30, 0, 0), "head": (-20, 0, 0), "body@loc": (0, 0, -0.008 * s), "leg.L@loc": (0, 0, 0.008 * s),
                     "tail": (6, 0, 0)})
    peck = merge(lean, {"neck": (-48, 0, 0), "head": (-42, 0, 0), "body@loc": (0, 0, -0.011 * s), "leg.L@loc": (0, 0, 0.011 * s)})
    swallow = merge(P, {"neck": (6, 0, 0), "head": (12, 0, 0), "body": (16, 0, 0), "leg.L": (-16, 0, 0)})
    out.append(Clip("peck", 26, [(0, P), (5, lean), (8, peck), (10, merge(lean, {"head": (-30, 0, 0)})), (13, peck), (17, lean), (21, swallow), (26, P)], base=P))
    # fly: flapping loop, legs tucked, body slightly nose-up and bobbing
    per = max(6, int(round(30 / flap_hz)))
    flyb = {"body": (8, 0, 0), "leg.L": (-75, 0, 0), "foot.L": (-25, 0, 0), "neck": (-4, 0, 0), "head": (-6, 0, 0), "tail": (-10, 0, 0),
            "wing_1.L": (0, 0, 0), "wing_2.L": (0, 0, 0), "body@loc": (0, 0, 0.02 * s)}

    def flap(period, amp=1.0, bob=0.004):
        def fn(f, p):
            p = dict(p)
            u = f / period * TAU
            # downstroke faster than the upstroke
            w = sin(u) if sin(u) > 0 else sin(u) * 0.8
            p["wing_1.L"] = (52 * amp * w + 6, -10 * cos(u), -6 * cos(u) - 4)
            p["wing_2.L"] = (28 * amp * sin(u - 1.1) - 6, 10 * cos(u - 0.8), 0)
            p["wing_1.R"] = (52 * amp * w + 6, 10 * cos(u), 6 * cos(u) + 4)
            p["wing_2.R"] = (28 * amp * sin(u - 1.1) - 6, -10 * cos(u - 0.8), 0)
            b = p["body@loc"]
            p["body@loc"] = (b[0], b[1], b[2] - bob * s * sin(u + 1.2))
            bo = p["body"]
            p["body"] = (bo[0] + 3 * sin(u + 1.5), bo[1], bo[2])
            h = p["head"]
            p["head"] = (h[0] - 3 * sin(u + 1.5), h[1], h[2])
            return p
        return fn
    out.append(Clip("fly", per, [(0, flyb), (per, flyb)], loop=True, base=flyb, fn=flap(per)))
    glide = merge(flyb, {"wing_1.L": (10, -4, -2), "wing_2.L": (2, 0, 0), "tail": (-14, 0, 0), "body": (6, 0, 0)})

    def rock(f, p, period=40):
        p = dict(p)
        u = f / period * TAU
        bo = p["body"]
        p["body"] = (bo[0] + 1.5 * sin(u), bo[1] + 4 * sin(u * 0.5 + 0.3), bo[2])
        for side, sg in (("L", 1), ("R", -1)):
            w = p[f"wing_1.{side}"]
            p[f"wing_1.{side}"] = (w[0] + 3 * sin(u + 0.4), w[1], w[2])
            w2 = p[f"wing_2.{side}"]
            p[f"wing_2.{side}"] = (w2[0] + 2.5 * sin(u + 1.0), w2[1] + 3 * sg * sin(u * 0.5), w2[2])
        b = p["body@loc"]
        p["body@loc"] = (b[0], b[1], b[2] + 0.002 * s * sin(u))
        return p
    out.append(Clip("glide", 40, [(0, glide), (40, glide)], loop=True, base=glide, fn=rock))
    return out
