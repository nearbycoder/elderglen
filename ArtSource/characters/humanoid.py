"""Parametric humanoid for Elderglen: skeleton (DESIGN 3.3 bone names), body fields, faces, hands,
cloth helpers, eyes + lids, face shape keys and the skinning pipeline. Wren and every NPC share it,
so bone names, rest orientations and rolls match and poses/clips transfer between them.

Rest pose: A-pose (arms ~50 deg below horizontal, palms facing the thighs, elbows slightly bent).

Bone roll conventions (local axes, used by the pose library):
  spine/neck/head/hips/chest:  Y up the spine, X = character's left (+X world), Z = forward (-Y).
                               +X rot = bend forward, +Y = twist to the character's left, +Z = lean left.
  thigh/shin/foot/toe:         Y along the bone, X = -X world (character's right), Z = forward.
                               thigh +X = swing leg forward, shin -X = bend knee, foot +X = toes up.
  shoulder/upper_arm/forearm:  Y along the bone, Z = forward (-Y world).
                               upper_arm +X = swing arm forward, +Z = raise arm sideways (L),
                               forearm +X = bend elbow.
  hand/fingers/thumb:          Y along the bone, Z = palm normal (towards the thigh at rest).
                               +X = curl towards the palm (fist), hand +Z = tilt towards thumb side.
Right-side bones are X-mirrored with mirrored rolls: a mirrored pose is (x, -y, -z).
"""
import math
import os
import sys

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import char_core as C  # noqa: E402
import char_sdf as S  # noqa: E402

V3 = lambda *a: np.array(a, dtype=np.float64)


def norm(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


# ----------------------------------------------------------------------------- parameters

WREN = dict(
    name="Wren",
    H=1.475,            # top of the skull (hair adds a few cm)
    head_h=0.272,       # chin -> crown  (1/5.5 of 1.50 m)
    head_w=1.0,         # head width multiplier
    sz=1.0,             # vertical scale of the body below the head (reference = Wren)
    sx=1.0,             # lateral scale (shoulders, hips)
    girth=1.1,          # limb thickness
    chest=1.0, belly=0.0, hips=1.0, bust=0.0,
    leg=1.0,            # leg length multiplier (applied below the hips)
    arm=1.0,
    hand=1.0, foot=1.0,
    neck=1.0,
    # face
    eye_r=0.0215, eye_gap=0.041, eye_z=-0.012, eye_tilt=4.0,
    nose=1.0, chin=1.0, cheek=1.0, jaw=1.0, ear_point=0.55, ear=0.85,
    brow_ridge=0.6, mouth_w=1.0, lips=0.6,
    age=0.0, fem=0.0,
)


class Body:
    """Joint positions (Blender space) derived from the parameters."""

    def __init__(self, P):
        self.P = P
        H, hh = P["H"], P["head_h"]
        sz, sx = P["sz"], P["sx"]
        self.chin_z = H - hh
        self.hs = hh / 0.272                # head scale relative to Wren
        self.HC = V3(0, 0.0, H - hh * 0.48)  # head centre (cranium)
        # torso landmarks below the chin: reference (Wren) heights, scaled about the hips
        leg = P["leg"]
        hipz = 0.78 * sz * leg
        def tz(ref):  # torso heights: keep hip height, scale torso length to reach the neck
            return hipz + (ref - 0.78) * sz
        self.neck_base = V3(0, 0.012 * self.hs, self.chin_z - 0.03 * self.hs * P["neck"])
        top = self.neck_base[2]
        # fit torso between hips and neck base
        ref_span = 1.175 - 0.78
        span = top - hipz
        k = span / ref_span
        tz = lambda ref: hipz + (ref - 0.78) * k
        self.tz = tz
        self.k = k
        self.shoulder = V3(0.152 * sx, 0.012, tz(1.132))
        self.chest = V3(0, 0.012, tz(1.05))
        self.waist = V3(0, 0.006, tz(0.93))
        self.pelvis = V3(0, 0.0, tz(0.83))
        self.hipj = V3(0.077 * sx * P["hips"], 0.0, hipz)
        self.knee = V3(0.082 * sx * P["hips"], -0.008, 0.432 * sz * leg)
        self.ankle = V3(0.084 * sx * P["hips"], 0.022, 0.088 * min(1.2, sz))
        fl = P["foot"]
        self.ball = V3(self.ankle[0] + 0.004, self.ankle[1] - 0.122 * fl, 0.026)
        self.toe = V3(self.ankle[0] + 0.006, self.ankle[1] - 0.19 * fl, 0.024)
        self.heel = V3(self.ankle[0], self.ankle[1] + 0.035 * fl, 0.03)
        a = P["arm"] * k
        # arm: ~50 deg below horizontal, elbow slightly back, wrist slightly forward
        self.elbow = self.shoulder + V3(0.118, 0.026, -0.198) * a
        self.wrist = self.elbow + V3(0.098, -0.03, -0.186) * a
        self.armdir = norm(self.wrist - self.elbow)
        hd = self.armdir
        n_in = -norm(np.cross(hd, V3(0, 1, 0)))       # palm normal (towards the body)
        self.palm_n = n_in
        self.thumb_side = -norm(np.cross(hd, n_in))   # forward
        hl = P["hand"] * self.hs ** 0.3
        self.hand_s = hl
        self.knuckle = self.wrist + hd * 0.078 * hl
        self.fingertip = self.knuckle + hd * 0.072 * hl
        self.thumb_base = self.wrist + hd * 0.022 * hl + self.thumb_side * 0.022 * hl + n_in * 0.012 * hl
        self.thumb_tip = self.thumb_base + norm(hd * 0.9 + self.thumb_side * 0.75 + n_in * 0.35) * 0.058 * hl
        g = P["girth"]
        self.g = g


def skeleton(b):
    """BoneSpecs (left side + centre; right mirrored). Envelope radii drive skin weights."""
    P = b.P
    g = b.g
    up, fwd = (0, 0, 1), (0, -1, 0)
    head_top = V3(0, 0.0, P["H"])
    neck_top = V3(0, 0.004, b.chin_z + 0.035 * b.hs)
    sp = [
        C.BoneSpec("root", (0, 0, 0), (0, 0, 0.18), None, fwd, deform=False),
        C.BoneSpec("hips", b.pelvis + V3(0, 0, -0.05 * b.k), b.waist + V3(0, 0, -0.035 * b.k), "root", fwd,
                   env=(0.10 * P["sx"] * P["hips"], 0.09 * P["sx"])),
        C.BoneSpec("spine", b.waist + V3(0, 0, -0.035 * b.k), b.chest + V3(0, 0, -0.03 * b.k), "hips", fwd,
                   env=(0.085 * P["sx"] + 0.04 * P["belly"], 0.085 * P["sx"] + 0.03 * P["belly"])),
        C.BoneSpec("chest", b.chest + V3(0, 0, -0.03 * b.k), b.neck_base, "spine", fwd, env=(0.095 * P["sx"], 0.07)),
        C.BoneSpec("neck", b.neck_base, neck_top, "chest", fwd, env=(0.035 * b.hs, 0.035 * b.hs)),
        C.BoneSpec("head", neck_top, head_top, "neck", fwd, env=(0.075 * b.hs, 0.07 * b.hs)),
        C.BoneSpec("shoulder.L", V3(0.022, 0.012, b.shoulder[2] - 0.005), b.shoulder, "chest", fwd, env=(0.035, 0.045 * g)),
        C.BoneSpec("upper_arm.L", b.shoulder, b.elbow, "shoulder.L", fwd, env=(0.038 * g, 0.03 * g)),
        C.BoneSpec("forearm.L", b.elbow, b.wrist, "upper_arm.L", fwd, env=(0.031 * g, 0.024 * g)),
        C.BoneSpec("hand.L", b.wrist, b.knuckle, "forearm.L", b.palm_n, env=(0.02 * b.hand_s, 0.02 * b.hand_s)),
        C.BoneSpec("fingers.L", b.knuckle, b.fingertip, "hand.L", b.palm_n, env=(0.017 * b.hand_s, 0.012 * b.hand_s)),
        C.BoneSpec("thumb.L", b.thumb_base, b.thumb_tip, "hand.L", b.palm_n, env=(0.012 * b.hand_s, 0.009 * b.hand_s)),
        C.BoneSpec("thigh.L", b.hipj, b.knee, "hips", fwd, env=(0.062 * g * P["hips"], 0.045 * g)),
        C.BoneSpec("shin.L", b.knee, b.ankle, "thigh.L", fwd, env=(0.044 * g, 0.032 * g)),
        C.BoneSpec("foot.L", b.ankle, b.ball, "shin.L", up, env=(0.036, 0.033)),
        C.BoneSpec("toe.L", b.ball, b.toe, "foot.L", up, env=(0.032, 0.03)),
    ]
    # fix rolls: legs use X = -X world (Z forward), spine X = +X world (Z forward)
    sp = C.mirror_specs(sp)
    # attachment sockets (not deforming)
    # weapon: grip centre in the right fist, +Y along the blade (out of the thumb side = forward)
    wr = [s for s in sp if s.name == "hand.R"][0]
    hd = np.array(wr.tail - wr.head)
    hd = norm(hd)
    pn = norm(np.array(wr.z))
    grip = np.array(wr.head) + hd * 0.05 * b.hand_s + pn * 0.012 * b.hand_s
    thumb_dir = -norm(np.cross(hd, pn))
    thumb_dir = norm(thumb_dir * np.array((1, 1, 1)))
    # mirrored: the forward direction of the right hand is still -Y-ish
    if thumb_dir[1] > 0:
        thumb_dir = -thumb_dir
    sp.append(C.BoneSpec("socket_weapon", grip, grip + thumb_dir * 0.12, "hand.R", -hd, deform=False))
    fl = [s for s in sp if s.name == "forearm.L"][0]
    fa, fb = np.array(fl.head), np.array(fl.tail)
    fd = norm(fb - fa)
    outward = norm(np.cross(fd, V3(0, 1, 0)))   # back of the forearm (away from the body)
    # stand-off from the forearm: the shield's dish curves back towards the arm, so its handle sits
    # clear of the sleeve/mantle and the rim never cuts into the upper arm when the elbow bends
    mid = fa + (fb - fa) * 0.8 + outward * 0.055 * g
    sp.append(C.BoneSpec("socket_shield", mid, mid + fd * 0.12, "forearm.L", outward, deform=False))
    # socket_sheath: the sheathed sword's grip, hilt up behind the right shoulder, +Y (the scabbard,
    # towards its tip) diagonally down across the back to the left hip, +Z backwards (the sheath's face).
    grip, tip = sheath_line(b)
    sp.append(C.BoneSpec("socket_sheath", grip, grip + norm(tip - grip) * 0.12, "chest", (0, 1, 0), deform=False))
    # socket_back: what hangs on the back with an identity transform. "shield" (Wren): the Bark Shield's
    # handle, face outwards (+Z backwards), +Y up, lying flat over the sheath. "sword" (default, Kit):
    # a bare sword on the back like socket_sheath (grip up behind the right shoulder, +Y down-left).
    if P.get("back_mode", "sword") == "shield":
        sh = V3(*P["shield_back"])
        sp.append(C.BoneSpec("socket_back", sh, sh + V3(0, 0, 0.12), "chest", (0, 1, 0), deform=False))
    else:
        sp.append(C.BoneSpec("socket_back", grip, grip + norm(tip - grip) * 0.12, "chest", (0, 1, 0), deform=False))
    sp.append(C.BoneSpec("socket_head_top", head_top, head_top + V3(0, 0, 0.1), "head", fwd, deform=False))
    # leg rolls: Z forward with X = -X world means z hint forward works with Y down (X = Y x Z = -X)
    return sp


def sheath_line(b):
    """(grip, tip) of a sword/scabbard worn diagonally on the back: grip behind the right shoulder,
    tip towards the left hip. Characters can pin it with P["sheath_grip"] / P["sheath_tip"]."""
    P = b.P
    if "sheath_grip" in P:
        return V3(*P["sheath_grip"]), V3(*P["sheath_tip"])
    back_y = b.chest[1] + 0.074 * P["chest"] * b.k ** 0 + 0.03 * P["bust"] + P.get("back_clear", 0.045)
    grip = V3(-0.125 * P["sx"], back_y + 0.01, b.shoulder[2] + 0.13 * b.k)
    d = norm(V3(0.4, -0.012, -1.0))
    return grip, grip + d * 0.7


# ----------------------------------------------------------------------------- body fields

def head_field(b, extra=None):
    """Stylised head + neck stub. Returns (field, eye centres, mouth info)."""
    P = b.P
    hs = b.hs
    HC = b.HC
    w = P["head_w"]
    def p(x, y, z):
        return HC + V3(x * w, y, z) * hs
    def r(v):
        return v * hs
    jaw, chin, cheek = P["jaw"], P["chin"], P["cheek"]
    age = P["age"]
    masses = [
        S.ellipsoid(p(0, 0.012, 0.028), (r(0.091) * w, r(0.1), r(0.103))),                    # cranium
        S.ellipsoid(p(0, -0.028, -0.034), (r(0.08) * w * jaw, r(0.074), r(0.077))),            # face mass
        S.ellipsoid(p(0, -0.062 - 0.003 * (chin - 1), -0.097 - 0.008 * (chin - 1)), (r(0.03) * chin, r(0.028), r(0.028) * chin)),  # chin
        S.ellipsoid(p(0, -0.08, -0.078), (r(0.04), r(0.028), r(0.03))),                       # muzzle
        S.capsule(p(-0.04, -0.086, 0.022), p(0.04, -0.086, 0.022), r(0.012 * P["brow_ridge"] + 0.004)),  # brow
    ]
    for sx in (-1, 1):
        masses.append(S.capsule(p(sx * 0.07 * jaw, -0.0, -0.05), p(sx * 0.024 * jaw, -0.068, -0.103), r(0.02)))   # jaw line
        masses.append(S.ellipsoid(p(sx * 0.046 * cheek, -0.06, -0.06), (r(0.036) * cheek, r(0.032), r(0.032) * cheek)))  # cheeks
    if age > 0.3:
        for sx in (-1, 1):
            masses.append(S.ellipsoid(p(sx * 0.046, -0.06, -0.09), (r(0.024), r(0.022), r(0.024))))
    head = S.union(*masses, k=r(0.028))
    # nose
    nz = P["nose"]
    nose = S.union(S.capsule(p(0, -0.095, -0.012), p(0, -0.113, -0.048), r(0.0075 * nz), r(0.0095 * nz)),
                   S.sphere(p(0, -0.114, -0.052), r(0.011 * nz)),
                   *[S.sphere(p(sx * 0.0105, -0.107, -0.057), r(0.0075 * nz)) for sx in (-1, 1)], k=r(0.009))
    head = S.union(head, nose, k=r(0.01))
    # lips / mouth
    mw = P["mouth_w"]
    mz = -0.085
    lips = S.union(S.ellipsoid(p(0, -0.103, mz + 0.006), (r(0.019 * mw), r(0.008), r(0.0055))),
                   S.ellipsoid(p(0, -0.1, mz - 0.007), (r(0.016 * mw), r(0.009), r(0.0065))), k=r(0.004))
    head = S.union(head, S.offset(lips, -r(0.002) * (1 - P["lips"])), k=r(0.006))
    # ears (Sylvan: pointed, swept back)
    ears = []
    ep, es = P["ear_point"], P["ear"]
    for sx in (-1, 1):
        base = S.ellipsoid(p(sx * 0.088, 0.008, -0.012), (r(0.012), r(0.024) * es, r(0.03) * es), rot=(-18, 0, sx * -20))
        tip = S.capsule(p(sx * 0.09, 0.012, 0.0), p(sx * (0.098 + 0.016 * ep), 0.03 + 0.04 * ep, 0.012 + 0.03 * ep), r(0.011 * es), r(0.0025))
        lobe = S.sphere(p(sx * 0.087, 0.0, -0.036 * es), r(0.008))
        ear = S.union(base, tip, lobe, k=r(0.01))
        bowl = S.ellipsoid(p(sx * 0.098, 0.008, -0.005), (r(0.006), r(0.014) * es, r(0.022) * es), rot=(-18, 0, sx * -20))
        ears.append(S.subtract(ear, bowl, k=r(0.004)))
    head = S.union(head, *ears, k=r(0.008))
    # neck
    nb = b.neck_base
    neck = S.capsule(p(0, 0.012, -0.075), nb + V3(0, 0, -0.01), r(0.041), 0.046 * b.hs * (1 + 0.1 * P["girth"] - 0.1))
    head = S.union(head, neck, k=r(0.03))
    # eye sockets
    er = P["eye_r"] * hs
    eyes = [p(sx * P["eye_gap"] / hs * hs / hs, -0.083, P["eye_z"]) for sx in (-1, 1)]
    eyes = [HC + V3(sx * P["eye_gap"] * w, -0.0725, P["eye_z"]) * hs for sx in (-1, 1)]   # set a little into the socket
    carve = []
    for E in eyes:
        carve.append(S.sphere(E, er * 1.0))
        carve.append(S.ellipsoid(E + V3(0, -er * 0.7, 0), (er * 1.15, er * 0.6, er * 0.95)))
    head = S.subtract(head, *carve, k=r(0.004))
    # mouth parting: a thin pocket
    slit = S.ellipsoid(p(0, -0.106, mz - 0.0005), (r(0.0185 * mw), r(0.011), r(0.0016)))
    corners = [S.sphere(p(sx * 0.0185 * mw, -0.1, mz + 0.001), r(0.0022)) for sx in (-1, 1)]
    head = S.subtract(head, S.union(slit, *corners, k=r(0.003)), k=r(0.0015))
    if extra:
        head = extra(head)
    mouth = dict(center=p(0, -0.105, mz), w=r(0.0185 * mw), upper=(p(0, -0.103, mz + 0.006), (r(0.019 * mw), r(0.008), r(0.0055))),
                 lower=(p(0, -0.1, mz - 0.007), (r(0.016 * mw), r(0.009), r(0.0065))))
    return head, eyes, er, mouth


def torso_field(b, extra=0.0):
    P = b.P
    sx, g = P["sx"], b.g
    ch, be, hp = P["chest"], P["belly"], P["hips"]
    parts = [
        S.ellipsoid(b.chest + V3(0, 0.002, 0), (0.108 * sx * ch + extra, 0.074 * ch + extra + 0.02 * be, 0.112 * b.k + extra)),
        S.capsule(b.shoulder * V3(-1, 1, 1) + V3(0.03, 0.002, -0.012), b.shoulder + V3(-0.03, 0.002, -0.012), 0.055 * g + extra),
        S.ellipsoid(b.waist, (0.092 * sx + 0.05 * be + extra, 0.068 + 0.07 * be + extra, 0.09 * b.k + extra)),
        S.ellipsoid(b.pelvis + V3(0, 0.004, 0), (0.112 * sx * hp + 0.02 * be + extra, 0.078 + 0.02 * be + extra, 0.085 * b.k + extra)),
        S.ellipsoid(b.pelvis + V3(0, 0.035, -0.02), (0.1 * sx * hp + extra, 0.06 + extra, 0.07 + extra)),   # seat
        S.capsule(b.neck_base + V3(0, 0, -0.06), b.neck_base + V3(0, 0, 0.01), 0.05 * b.hs + extra),
    ]
    if be > 0:
        parts.append(S.ellipsoid(b.waist + V3(0, -0.04 * be, 0.0), (0.11 * be + 0.05 + extra, 0.09 * be + 0.03 + extra, 0.1 * be + 0.05 + extra)))
    if P["bust"] > 0:
        for s in (-1, 1):
            parts.append(S.ellipsoid(b.chest + V3(s * 0.045, -0.055, 0.0), (0.045 * P["bust"] + extra, 0.04 * P["bust"] + extra, 0.042 * P["bust"] + extra)))
    return S.union(*parts, k=0.045)


def arm_field(b, side=1, extra=0.0, upper=True, lower=True):
    """Arm on the +X side (mirror for -X). Upper arm + forearm with a little muscle shape."""
    g = b.g
    sh, el, wr = b.shoulder, b.elbow, b.wrist
    parts = []
    if upper:
        parts += [S.capsule(sh + V3(-0.01, 0, 0.005), el, 0.042 * g + extra, 0.031 * g + extra),
                  S.ellipsoid(sh + (el - sh) * 0.25 + V3(0.012, 0, 0.0), (0.047 * g + extra, 0.045 * g + extra, 0.05 * g + extra))]   # deltoid
    if lower:
        parts += [S.capsule(el, wr, 0.031 * g + extra, 0.023 * g + extra),
                  S.ellipsoid(el + (wr - el) * 0.28, (0.035 * g + extra, 0.035 * g + extra, 0.045 * g + extra), rot=None)]
    return S.union(*parts, k=0.02)


def hand_field(b, curl=0.25, spread=1.0, mitten=False):
    """Left hand (+X) in the rest pose: palm, four slightly curled fingers, thumb."""
    hd, n, ts = b.armdir, b.palm_n, b.thumb_side
    hs = b.hand_s
    wr, kn = b.wrist, b.knuckle
    palm = S.union(
        S.ellipsoid(wr + hd * 0.042 * hs + n * -0.002, (0.03 * hs, 0.03 * hs, 0.03 * hs)),
        S.capsule(wr + hd * 0.012 * hs, kn - hd * 0.006 * hs, 0.02 * hs, 0.018 * hs), k=0.01)
    # flatten the palm: intersect with a slab of thickness along n
    slab = S.intersect(S.halfspace(wr + n * 0.016 * hs, n), S.halfspace(wr - n * 0.014 * hs, -n), k=0.008)
    palm = S.intersect(S.union(palm, S.capsule(kn - ts * 0.024 * hs, kn + ts * 0.024 * hs, 0.02 * hs), k=0.012), slab, k=0.006)
    fingers = []
    lens = [0.064, 0.072, 0.068, 0.054]
    for i, off in enumerate((0.021, 0.007, -0.007, -0.02)):
        base = kn + ts * off * hs * spread - hd * 0.004
        l = lens[i] * hs
        # curl towards the palm (n): three segments
        a1 = curl * (0.8 + 0.1 * i)
        d1 = norm(hd * math.cos(a1 * 0.6) + n * math.sin(a1 * 0.6) + ts * off * 3)
        p1 = base + d1 * l * 0.42
        d2 = norm(hd * math.cos(a1 * 1.4) + n * math.sin(a1 * 1.4))
        p2 = p1 + d2 * l * 0.32
        d3 = norm(hd * math.cos(a1 * 2.1) + n * math.sin(a1 * 2.1))
        p3 = p2 + d3 * l * 0.26
        rr = 0.0093 * hs * (0.92 if i == 3 else 1.0)
        fingers.append(S.chain([base, p1, p2, p3], [rr, rr * 0.95, rr * 0.88, rr * 0.82]))
    fk = 0.004 if not mitten else 0.012
    fing = S.union(*fingers, k=fk)
    tb, tt = b.thumb_base, b.thumb_tip
    tmid = tb + (tt - tb) * 0.5 + n * 0.004
    thumb = S.chain([tb - hd * 0.01, tmid, tt], [0.014 * hs, 0.0105 * hs, 0.0085 * hs])
    return S.union(palm, fing, k=0.007), thumb


def leg_field(b, extra=0.0, upper=True, lower=True):
    g = b.g
    hp, kn, an = b.hipj, b.knee, b.ankle
    parts = []
    if upper:
        parts += [S.capsule(hp + V3(0.0, 0.0, 0.03), kn, 0.068 * g * b.P["hips"] + extra, 0.047 * g + extra),
                  S.ellipsoid(hp + (kn - hp) * 0.3 + V3(0.004, -0.004, 0), (0.066 * g + extra, 0.064 * g + extra, 0.11 + extra))]
    if lower:
        parts += [S.capsule(kn, an, 0.045 * g + extra, 0.03 * g + extra),
                  S.ellipsoid(kn + (an - kn) * 0.3 + V3(0, 0.012, 0), (0.044 * g + extra, 0.044 * g + extra, 0.085 + extra)),
                  S.sphere(kn + V3(0, -0.012, 0), 0.042 * g + extra)]
    return S.union(*parts, k=0.025)


def foot_field(b, extra=0.0, boot=False):
    an, ball, toe, heel = b.ankle, b.ball, b.toe, b.heel
    fs = b.P["foot"]
    w = 0.042 * fs * (1.12 if boot else 1.0)
    f = S.union(
        S.capsule(an + V3(0, 0, 0.01), heel + V3(0, 0.0, 0.0), 0.04 * fs + extra),
        S.capsule(heel, ball + V3(0, 0, 0.0), 0.034 * fs + extra, 0.036 * fs + extra),
        S.ellipsoid((ball + toe) * 0.5 + V3(0, 0.005, 0.008), (w + extra, 0.06 * fs + extra, 0.03 * fs + extra)),
        S.capsule(an + V3(0, 0, 0.06), an, 0.034 + extra, 0.038 + extra), k=0.03)
    # flat sole on the ground
    return S.intersect(f, S.halfspace(V3(0, 0, 0.0), (0, 0, -1)), k=0.006)


# ----------------------------------------------------------------------------- cloth helpers

def profile_skirt(z_top, z_hem, prof, folds=7, fold_amp=0.008, phase=0.0, front_dip=0.0, hem_wave=0.0,
                  center=(0, 0), back_extra=0.0):
    """Solid skirt volume: `prof` = list of (z, rx, ry) (bottom to top). Folds increase towards the
    hem. Returns (solid field, hem z function of angle)."""
    zs = np.array([q[0] for q in prof])
    rxs = np.array([q[1] for q in prof])
    rys = np.array([q[2] for q in prof])
    cx, cy = center

    def hem_z(ang):
        return z_hem + hem_wave * np.sin(ang * folds + phase) + front_dip * np.maximum(0, -np.sin(ang)) ** 2

    def f(p):
        x, y, z = p[:, 0] - cx, p[:, 1] - cy, p[:, 2]
        rx = np.interp(z, zs, rxs)
        ry = np.interp(z, zs, rys)
        ry = ry + back_extra * (y > 0)
        ang = np.arctan2(y, x)
        t = np.clip((z_top - z) / max(z_top - z_hem, 1e-6), 0, 1)
        fold = fold_amp * t ** 1.3 * (np.sin(ang * folds + phase) + 0.35 * np.sin(ang * folds * 2.1 + 1.7 + phase))
        rr = np.sqrt((x / rx) ** 2 + (y / ry) ** 2)
        d = (rr - 1.0) * np.minimum(rx, ry) - fold
        bottom = hem_z(ang) - z
        top = z - z_top
        return np.maximum(d, np.maximum(bottom, top))
    return f, hem_z


def band(f_surface, z0, z1, thick, round_k=0.004):
    """A band hugging a surface field between heights z0 and z1 (belts, cuffs, wraps)."""
    return S.intersect(S.offset(f_surface, thick), S.halfspace(V3(0, 0, z1), (0, 0, 1)),
                       S.halfspace(V3(0, 0, z0), (0, 0, -1)), k=round_k)


def tilted_band(f_surface, center, normal, half_w, thick, round_k=0.004):
    c = np.asarray(center, float)
    n = norm(normal)
    return S.intersect(S.offset(f_surface, thick), S.halfspace(c + n * half_w, n), S.halfspace(c - n * half_w, -n), k=round_k)


def strand_noise(seed, amp, freq=220.0):
    nz = S.noise(seed, 5, freq)
    return lambda p: amp * nz(p)


# ----------------------------------------------------------------------------- hair

def hair_clump(root, ctrl, tip, r0, r1=0.0015, n=7, twist=0.0):
    pts = S.bezier_pts(root, ctrl, tip, n=n)
    radii = np.linspace(r0, r1, n) * (1 - 0.15 * np.sin(np.linspace(0, math.pi, n)))
    radii = r0 * (1 - np.linspace(0, 1, n) ** 1.6) + r1
    lo = pts.min(0) - r0
    hi = pts.max(0) + r0
    return S.bounded(S.chain([q for q in pts], [float(x) for x in radii]), lo, hi)


def scalp_clump(b, a0, a1, r0, lift0=0.003, lift1=0.008, flick=0.006, n=9, r1=0.0012, bend=0.0):
    """A clump that follows the cranium from angles a0=(az, el) to a1, lifting off towards the tip."""
    pts = []
    for i in range(n):
        t = i / (n - 1)
        az = a0[0] + (a1[0] - a0[0]) * t + bend * math.sin(t * math.pi)
        el = a0[1] + (a1[1] - a0[1]) * t
        lift = (lift0 + (lift1 - lift0) * t + flick * t ** 2.5) * b.hs
        p, nrm = scalp_point(b, az, el, lift)
        pts.append(p)
    pts = np.array(pts)
    radii = r0 * b.hs * (1 - np.linspace(0, 1, n) ** 1.7) * (0.85 + 0.15 * np.sin(np.linspace(0.3, 2.6, n))) + r1
    lo = pts.min(0) - r0 * b.hs
    hi = pts.max(0) + r0 * b.hs
    return S.bounded(S.chain([q for q in pts], [float(x) for x in radii]), lo, hi)


def scalp_point(b, az, el, lift=0.0):
    """Point on an ellipsoid approximating the cranium (az: 0 = front (-Y), +90 = left (+X); el: up)."""
    hs = b.hs
    w = b.P["head_w"]
    c = b.HC + V3(0, 0.012, 0.028) * hs
    rx, ry, rz = 0.091 * hs * w, 0.1 * hs, 0.103 * hs
    a, e = math.radians(az), math.radians(el)
    d = V3(math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
    p = c + d * V3(rx + lift, ry + lift, rz + lift)
    return p, norm(d / V3(rx, ry, rz) ** 2)


# ----------------------------------------------------------------------------- eyes and lids

def eye_parts(b, eyes, er, materials, lid_region="skin", lash_region="lash", upper_deg=30.0, lower_deg=-40.0,
              tilt=None):
    """Eyeballs (region eye, with an `eye_uv` attribute for the iris), upper and lower lids
    (spherical shells). Returns objects and the data needed for the blink key."""
    import bmesh
    import bpy
    tilt = b.P["eye_tilt"] if tilt is None else tilt
    objs = []
    blink = []
    for i, E in enumerate(eyes):
        side = -1 if i == 0 else 1
        eo = C.uv_sphere(f"eye{i}", E, er, "eye", materials, seg=24, rings=16, rot=(90, 0, 0))
        # eye_uv: planar projection on the front (x across, z up), in units of the radius
        me = eo.data
        att = me.attributes.new("eye_uv", "FLOAT_VECTOR", "POINT")
        co = np.array([v.co[:] for v in me.vertices])
        q = co - E
        uvs = np.stack([q[:, 0] / er * side, q[:, 2] / er, np.zeros(len(q))], 1)
        att.data.foreach_set("vector", uvs.ravel())
        objs.append(eo)
        # lids: partial sphere shells around E, slightly bigger than the eyeball
        for kind in ("upper", "lower"):
            bm = bmesh.new()
            R1, R2 = er * 1.06, er * 1.01
            nu, nv = 18, 7
            # angles: around X axis (pitch) from the lid edge to the back; around Z for width
            if kind == "upper":
                p0, p1 = math.radians(upper_deg), math.radians(178)
            else:
                p0, p1 = math.radians(lower_deg), math.radians(-172)
            yaw = math.radians(84)
            vs = []
            rows = []
            for layer, R in enumerate((R1, R2)):
                grid = []
                for iv in range(nv + 1):
                    pt = p0 + (p1 - p0) * iv / nv
                    row = []
                    for iu in range(nu + 1):
                        # parametrised around the hinge (X) axis: poles at the eye corners, so the lid
                        # is a clean band that rotates about X for the blink
                        yw = -yaw + 2 * yaw * iu / nu
                        d = Vector((math.sin(yw), -math.cos(yw) * math.cos(pt), math.cos(yw) * math.sin(pt)))
                        row.append(bm.verts.new(Vector(E) + d * R))
                    grid.append(row)
                rows.append(grid)
            outer, inner = rows
            for iv in range(nv):
                for iu in range(nu):
                    a, b2, c2, d2 = outer[iv][iu], outer[iv][iu + 1], outer[iv + 1][iu + 1], outer[iv + 1][iu]
                    f = bm.faces.new((a, b2, c2, d2) if kind == "upper" else (a, d2, c2, b2))
            # lid rim: join outer and inner at the edge row so the edge has thickness
            for iu in range(nu):
                a, b2 = outer[0][iu], outer[0][iu + 1]
                c2, d2 = inner[0][iu + 1], inner[0][iu]
                bm.faces.new((a, d2, c2, b2) if kind == "upper" else (a, b2, c2, d2))
            # remove unused inner verts except the rim row
            for iv in range(1, nv + 1):
                for v in inner[iv]:
                    bm.verts.remove(v)
            bm.normal_update()
            for fc in bm.faces:   # outward-facing (Unity culls back faces)
                if fc.normal.dot(fc.calc_center_median() - Vector(E)) < 0:
                    fc.normal_flip()
            bm.normal_update()
            # tilt the lid with the eye (outer corners up)
            from mathutils import Matrix
            rot = Matrix.Rotation(math.radians(-tilt * side), 4, Vector((0, -1, 0)))
            bm.transform(Matrix.Translation(Vector(E)) @ rot @ Matrix.Translation(-Vector(E)))
            # region tags: lash at the rim of the upper lid
            lo = C.bm_to_object(f"lid_{kind}{i}", bm, lid_region, materials)
            if kind == "upper":
                me = lo.data
                lash_idx = materials.index(lash_region) if lash_region in materials else None
                if lash_idx is None:
                    materials.append(lash_region)
                    me.materials.append(bpy.data.materials.get("R_" + lash_region) or bpy.data.materials.new("R_" + lash_region))
                    lash_idx = len(me.materials) - 1
                for pi, poly in enumerate(me.polygons):
                    if pi >= nv * nu:   # the rim faces (lash line)
                        poly.material_index = lash_idx
                blink.append((lo.name, E, side, math.radians(upper_deg - lower_deg + 16)))
            objs.append(lo)
    return objs, blink


def blink_delta(verts, lid_mask, E_list, angles, tilt_list):
    """Rotate upper-lid vertices about each eye's (tilted) X axis to close them."""
    out = np.zeros_like(verts)
    for (E, ang, ax), m in zip(zip(E_list, angles, tilt_list), lid_mask):
        q = verts[m] - E
        axv = norm(ax)
        c, s = math.cos(ang), math.sin(ang)
        rq = q * c + np.cross(axv, q) * s + np.outer(q @ axv, axv) * (1 - c)
        out[m] = rq + E - verts[m]
    return out


def brow_field(b, eyes, head, thick=1.0, arch=1.0):
    """Arched brows lying on the skin: thick at the inner end, tapering outwards."""
    hs = b.hs
    out = []
    for sx in (-1, 1):
        E = eyes[0] if sx < 0 else eyes[1]
        rel = [(-0.018, -0.0165, 0.024), (-0.006, -0.0178, 0.0295 + 0.002 * arch), (0.008, -0.0165, 0.033 + 0.003 * arch),
               (0.02, -0.0125, 0.0305 + 0.002 * arch), (0.029, -0.006, 0.023)]
        rad = [r * thick * hs for r in (0.0056, 0.0052, 0.0045, 0.0034, 0.0019)]
        pts = []
        for (x, y, z), rr in zip(rel, rad):
            # sit the stroke on the skin: find the head surface in front of the eye at (x, z)
            px, pz = E[0] + sx * x * hs, E[2] + z * hs
            ys = np.linspace(b.HC[1] - 0.16 * hs, b.HC[1], 640)
            dv = head(np.stack([np.full_like(ys, px), ys, np.full_like(ys, pz)], 1))
            k = int(np.argmax(dv < 0))
            pts.append(V3(px, ys[k] + rr * 0.35, pz))
        out.append(S.chain(pts, rad))
    return S.intersect(S.union(*out), S.offset(head, 0.0032 * hs * thick ** 0.5), k=0.001)


def face_tint(v, b, mouth, skin, lips, lid_up_mask=None, strength=1.0):
    """Per-vertex colour multipliers for the face: lip colour (soft-edged), a hint of warmth on the
    upper lids, slightly darker nostrils. `skin`/`lips` are hex colours."""
    import char_core as Cc
    t = np.ones((len(v), 3))
    sk, lp = np.array(Cc.srgb(skin)), np.array(Cc.srgb(lips))
    ratio = np.clip(lp / np.maximum(sk, 1e-3), 0.3, 1.2)
    w = np.zeros(len(v))
    for c, r in (mouth["upper"], mouth["lower"]):
        q = (v - np.asarray(c)) / (np.asarray(r) * np.array((1.15, 1.5, 1.35)))
        w = np.maximum(w, np.exp(-np.sum(q ** 4, 1) * 0.7))
    front = v[:, 1] < np.asarray(mouth["center"])[1] + 0.012 * b.hs
    w = w * front * strength
    t *= 1 - w[:, None] * (1 - ratio)
    if lid_up_mask is not None:
        t[lid_up_mask] *= np.array((0.96, 0.89, 0.87))
    for sx in (-1, 1):
        c = b.HC + V3(sx * 0.0105, -0.104, -0.06) * b.hs
        wn = np.exp(-np.sum(((v - c) / (V3(0.006, 0.008, 0.004) * b.hs)) ** 2, 1))
        t *= 1 - 0.35 * wn[:, None] * np.array((0.5, 0.75, 0.8))
    return t


# ----------------------------------------------------------------------------- face shape keys

def mouth_keys(verts, head_mask, mouth, hs):
    """mouth_open: jaw drops (verts below the mouth line, near the front); smile: corners up/back."""
    mc = np.asarray(mouth["center"])
    mw = mouth["w"]
    q = verts - mc
    # mouth_open: the jaw rotates about a hinge in front of the ears (keeps the face shape coherent,
    # no dents in the cheeks); the neck and everything behind the jaw stay put; upper lip lifts a hair
    hc = mc - V3(0, -0.105, -0.085) * hs                      # head centre
    hinge = hc + V3(0, 0.0, -0.03) * hs
    # jaw boundary: the lip line in the middle, curving down towards the jaw angle at the sides
    ax = np.abs(q[:, 0]) / hs
    zline = -8.0 * ax ** 2 * hs
    width = (0.012 + 0.25 * ax) * hs
    below = np.clip((zline - q[:, 2]) / width + 0.5, 0, 1)
    below = below * below * (3 - 2 * below)
    zr = (verts[:, 2] - hc[2]) / hs
    yr = (verts[:, 1] - hc[1]) / hs
    neck = np.clip((zr + 0.15) / 0.035, 0, 1) * np.clip((0.035 - yr) / 0.04, 0, 1)
    side = np.clip((0.095 - np.abs(q[:, 0]) / hs) / 0.04, 0, 1)
    jaw = below * neck * side
    ang = math.radians(10.5)
    r = verts - hinge
    ry = r[:, 1] * math.cos(ang) - r[:, 2] * math.sin(ang)
    rz = r[:, 1] * math.sin(ang) + r[:, 2] * math.cos(ang)
    d_open = np.zeros_like(verts)
    d_open[:, 1] = (ry - r[:, 1]) * jaw
    d_open[:, 2] = (rz - r[:, 2]) * jaw
    front = np.clip((0.07 * hs - (verts[:, 1] - mc[1])) / (0.06 * hs), 0, 1)
    lip_region = np.exp(-((q[:, 0] / (mw * 1.4)) ** 2 + (q[:, 2] / (0.012 * hs)) ** 2))
    upper = (1 - below) * lip_region * front
    d_open[:, 2] += 0.002 * hs * upper
    d_open[:, 0] -= np.sign(q[:, 0]) * 0.0025 * hs * lip_region * front
    d_open[~head_mask] = 0
    # smile
    corner = np.zeros(len(verts))
    for s in (-1, 1):
        cq = verts - (mc + V3(s * mw, 0.004 * hs, 0.0))
        corner += np.exp(-((cq[:, 0] / (0.016 * hs)) ** 2 + (cq[:, 2] / (0.014 * hs)) ** 2 + (cq[:, 1] / (0.03 * hs)) ** 2))
    cheek = np.zeros(len(verts))
    for s in (-1, 1):
        cq = verts - (mc + V3(s * 0.045 * hs, -0.0 * hs, 0.035 * hs))
        cheek += np.exp(-((cq[:, 0] / (0.02 * hs)) ** 2 + (cq[:, 2] / (0.018 * hs)) ** 2 + (cq[:, 1] / (0.04 * hs)) ** 2))
    d_smile = np.zeros_like(verts)
    d_smile[:, 2] = 0.0055 * hs * corner + 0.003 * hs * cheek
    d_smile[:, 0] = np.sign(q[:, 0]) * 0.003 * hs * corner
    d_smile[:, 1] = 0.003 * hs * corner - 0.0015 * hs * cheek
    d_smile *= front[:, None]
    d_smile[~head_mask] = 0
    return d_open, d_smile
