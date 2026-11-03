"""Deer_Doe: a doe, 1.2 m at the shoulder, <= 6k tris. Root at the feet (ground centre under the
body), facing -Y.

Bones: root, hips, spine, chest, neck_1, neck_2, head, ear.L/R, tail, thigh/shin/foot.L/R (hind:
hip -> stifle -> hock -> fetlock; the hoof hangs below the fetlock), upper_arm/forearm/hand.L/R
(front: shoulder -> elbow -> carpus -> fetlock). The IK keeps the cannons vertical and the hooves
planted. Clips: idle (loop), graze (loop), walk (loop, 4-beat), run (loop, bounding gallop),
alert (loop: frozen, head high, ears forward).
"""
import math

import numpy as np
from mathutils import Vector

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Deer_Doe"
TEX = 1024
CAM = (0.85, 4.6)
SIGMA = 0.05
NSCALE = 1.4
AO = (0.3, 0.05)
SHADER = "character"
SMOOTHNESS = 0.25
V3 = lambda *a: np.array(a, float)
TAU = math.tau

MATS = {
    "hide": dict(base="#9a7048", pattern="hair", dark="#6a4a2c", light="#c09868", pscale=8, pvec=(40, 3, 40), var="#7a5634", var_amt=0.35, noise=3, rough=0.85),
    "belly": dict(base="#eadcc4", pattern="hair", dark="#d0bea0", light="#f8f0e0", pscale=7, pvec=(40, 3, 40), rough=0.9),
    "muzzle": dict(base="#5a4232", var="#3a2a1e", var_amt=0.4, noise=20, rough=0.7),
    "chin": dict(base="#f0e8dc", rough=0.85),
    "nose": dict(base="#14100e", rough=0.3),
    "eye": dict(base="#0a0806", rough=0.06),
    "ear_in": dict(base="#e8d8c8", pattern="hair", dark="#c8b4a0", light="#f8ece0", pscale=10, pvec=(3, 40, 40), rough=0.9),
    "hoof": dict(base="#2e241e", var="#4a3a30", var_amt=0.3, noise=20, rough=0.45),
    "tail_under": dict(base="#f4efe6", rough=0.9),
}

# landmarks (left side)
SHO = V3(0.14, -0.5, 1.03)
ELB = V3(0.14, -0.49, 0.76)
CARP = V3(0.14, -0.52, 0.5)
FFET = V3(0.14, -0.54, 0.1)
FHOOF = V3(0.14, -0.56, 0.0)
HIP = V3(0.15, 0.52, 0.98)
STIF = V3(0.15, 0.4, 0.66)
HOCK = V3(0.15, 0.62, 0.42)
HFET = V3(0.15, 0.57, 0.1)
HHOOF = V3(0.15, 0.55, 0.0)
NB1 = V3(0, -0.62, 1.1)
NB2 = V3(0, -0.84, 1.32)
HD = V3(0, -0.98, 1.47)
MUZ = V3(0, -1.27, 1.37)


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.3), None, fwd, deform=False),
          C.BoneSpec("hips", V3(0, 0.62, 1.1), V3(0, 0.2, 1.12), "root", up, env=(0.24, 0.24)),
          C.BoneSpec("spine", V3(0, 0.2, 1.12), V3(0, -0.2, 1.13), "hips", up, env=(0.24, 0.24)),
          C.BoneSpec("chest", V3(0, -0.2, 1.13), NB1, "spine", up, env=(0.24, 0.2)),
          C.BoneSpec("neck_1", NB1, NB2, "chest", up, env=(0.13, 0.1)),
          C.BoneSpec("neck_2", NB2, HD, "neck_1", up, env=(0.1, 0.1)),
          C.BoneSpec("head", HD, MUZ, "neck_2", up, env=(0.12, 0.07)),
          C.BoneSpec("ear.L", V3(0.09, -0.93, 1.53), V3(0.16, -0.9, 1.68), "head", fwd, env=(0.03, 0.025)),
          C.BoneSpec("tail", V3(0, 0.78, 1.06), V3(0, 0.92, 0.92), "hips", up, env=(0.04, 0.03)),
          C.BoneSpec("thigh.L", HIP, STIF, "hips", fwd, env=(0.11, 0.07)),
          C.BoneSpec("shin.L", STIF, HOCK, "thigh.L", fwd, env=(0.06, 0.04)),
          C.BoneSpec("foot.L", HOCK, HFET, "shin.L", fwd, env=(0.035, 0.028)),
          C.BoneSpec("toe.L", HFET, HHOOF, "foot.L", fwd, env=(0.03, 0.03)),
          C.BoneSpec("upper_arm.L", SHO, ELB, "chest", fwd, env=(0.09, 0.06)),
          C.BoneSpec("forearm.L", ELB, CARP, "upper_arm.L", fwd, env=(0.05, 0.035)),
          C.BoneSpec("hand.L", CARP, FFET, "forearm.L", fwd, env=(0.03, 0.026)),
          C.BoneSpec("fingers.L", FFET, FHOOF, "hand.L", fwd, env=(0.028, 0.028))]
    return C.mirror_specs(sk)


def build(mats):
    parts = []
    nz = S.noise(9, 5, 9.0)
    chest = S.ellipsoid(V3(0, -0.4, 1.0), (0.2, 0.3, 0.26))
    barrel = S.ellipsoid(V3(0, 0.05, 0.98), (0.23, 0.42, 0.26))
    rump = S.ellipsoid(V3(0, 0.5, 1.0), (0.2, 0.3, 0.24))
    withers = S.ellipsoid(V3(0, -0.45, 1.12), (0.12, 0.2, 0.14))
    body = S.union(chest, barrel, rump, withers, k=0.18)
    neck = S.chain([V3(0, -0.6, 1.02), NB2 + V3(0, 0, -0.04), HD + V3(0, 0.02, -0.06)], [0.15, 0.1, 0.085], k=0.05)
    head = S.union(S.ellipsoid(HD + V3(0, -0.02, -0.03), (0.085, 0.13, 0.1)), S.chain([HD + V3(0, -0.08, -0.04), MUZ + V3(0, 0.04, 0.01), MUZ], [0.07, 0.05, 0.035], k=0.03),
                   *[S.sphere(HD + V3(sx * 0.06, -0.12, -0.05), 0.045) for sx in (-1, 1)], k=0.03)
    nose = S.ellipsoid(MUZ + V3(0, -0.005, 0.0), (0.028, 0.022, 0.02))
    eyes = [S.sphere(HD + V3(sx * 0.075, -0.1, 0.0), 0.024) for sx in (-1, 1)]
    ears = []
    for sx in (-1, 1):
        ears.append(S.union(S.ellipsoid(V3(sx * 0.1, -0.9, 1.57), (0.03, 0.07, 0.1), rot=(0, sx * -40, sx * 15)),
                            S.capsule(HD + V3(sx * 0.05, 0.05, 0.05), V3(sx * 0.1, -0.9, 1.56), 0.035, 0.03), k=0.02))
    legs = []
    for sx in (-1, 1):
        m = V3(sx, 1, 1)
        legs.append(S.chain([SHO * m + V3(0, 0.02, 0.1), SHO * m, ELB * m, CARP * m, FFET * m, FHOOF * m + V3(0, 0, 0.05)], [0.13, 0.09, 0.058, 0.045, 0.036, 0.034], k=0.02))
        legs.append(S.chain([HIP * m + V3(0, -0.02, 0.1), HIP * m, STIF * m, HOCK * m, HFET * m, HHOOF * m + V3(0, 0, 0.05)], [0.15, 0.11, 0.065, 0.045, 0.036, 0.034], k=0.02))
    hooves = [S.capsule(h * V3(sx, 1, 1) + V3(0, 0, 0.08), h * V3(sx, 1, 1) + V3(0, -0.015, 0.04), 0.036, 0.04) for sx in (-1, 1) for h in (FHOOF, HHOOF)]
    tail = S.chain([V3(0, 0.76, 1.07), V3(0, 0.88, 0.98), V3(0, 0.93, 0.88)], [0.045, 0.04, 0.025], k=0.02)
    core = S.displace(S.union(body, neck, head, k=0.06), lambda p: 0.004 * nz(p))
    f = S.union(S.union(core, *legs, tail, *ears, k=0.03), nose, *eyes, *hooves, k=0.0)
    belly = S.intersect(S.halfspace(V3(0, 0, 0.86), (0, 0.05, 1)), S.halfspace(V3(0, 0, 0.62), (0, 0, -1)), S.halfspace(V3(0, 0.62, 0), (0, 1, 0)),
                        S.halfspace(V3(0, -0.72, 0), (0, -1, 0)), lambda p: np.abs(p[:, 0]) - 0.17)
    throat = S.intersect(S.offset(neck, 0.01), S.halfspace(V3(0, 0, 0), (0, 0.55, 1)), lambda p: (p[:, 2] - 0.95) - (-(p[:, 1] + 0.6) * 0.75))
    inner_ears = [S.intersect(S.offset(e, 0.004), S.halfspace(V3(sx * 0.1, -0.9, 1.57), (sx * 0.3, 1, -0.1))) for e, sx in zip(ears, (-1, 1))]
    muzzle = S.intersect(S.offset(head, 0.004), S.halfspace(MUZ + V3(0, 0.1, 0.03), (0, 1, 0.1)))
    chin = S.intersect(S.offset(head, 0.004), S.halfspace(MUZ + V3(0, 0.14, -0.03), (0, 1, 0.0)), S.halfspace(MUZ + V3(0, 0, -0.03), (0, 0, 1)))
    regions = [("eye", S.offset(S.union(*eyes), 0.002)), ("nose", S.offset(nose, 0.002)), ("hoof", S.union(*[S.offset(h, 0.003) for h in hooves])),
               ("chin", chin), ("muzzle", muzzle), ("ear_in", S.union(*inner_ears)),
               ("tail_under", S.intersect(S.offset(tail, 0.004), S.halfspace(V3(0, 0.85, 0.97), (0, 0.75, 0.66)))),
               ("belly", S.union(belly, throat))]
    o = C.build_part(C.Part("body", f, (-0.45, -1.45, -0.02), (0.45, 1.05, 1.8), "hide", step=0.0055, regions=regions, tris=5800, sym=False), mats)
    parts.append((o, "env", None, 0))
    return parts, {}


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    # darker dorsal stripe, pale eye rings and muzzle sides, warm flanks
    stripe = np.exp(-(v[:, 0] / 0.07) ** 2) * np.clip((v[:, 2] - 1.05) / 0.12, 0, 1) * (v[:, 1] > -0.6) * (v[:, 1] < 0.75)
    t *= 1 - stripe[:, None] * (1 - np.array((0.78, 0.72, 0.68)))
    for sx in (-1, 1):
        c = HD + V3(sx * 0.075, -0.1, 0.0)
        w = np.exp(-np.sum(((v - c) / 0.045) ** 2, 1)) * (np.linalg.norm(v - c, axis=1) > 0.024)
        t *= 1 - w[:, None] * (1 - np.array((1.25, 1.2, 1.12)))
    flank = np.exp(-np.sum(((v - V3(0, 0.0, 0.95)) / V3(0.4, 0.5, 0.18)) ** 2, 1))
    t *= 1 - 0.5 * flank[:, None] * (1 - np.array((1.06, 0.98, 0.9)))
    low = S.noise(41, 4, 2.5)(v)
    t *= (1 + 0.06 * low)[:, None]
    return t


# ----------------------------------------------------------------------------- clips

# IK: two-bone chains driven to the hock / carpus, the cannon kept vertical by the end bone's rest matrix
LEGS = {
    "hl": (HOCK * V3(1, 1, 1), "thigh.L", "shin.L", "foot.L", (0.1, -1, 0.4)),
    "hr": (HOCK * V3(-1, 1, 1), "thigh.R", "shin.R", "foot.R", (-0.1, -1, 0.4)),
    "fl": (CARP * V3(1, 1, 1), "upper_arm.L", "forearm.L", "hand.L", (0.1, 1, 0.4)),
    "fr": (CARP * V3(-1, 1, 1), "upper_arm.R", "forearm.R", "hand.R", (-0.1, 1, 0.4)),
}


def end_mats():
    import rig_humanoid as RH
    arm = RH.ARM
    return {n: arm.data.bones[LEGS[n][3]].matrix_local.to_3x3() for n in LEGS}


def gait(period, stride, lift, phases, duty=0.6, offsets=None):
    def fn(f, pose):
        em = end_mats()
        out = []
        for n, (rest, up, lo, end, pole) in LEGS.items():
            tgt = rest.copy()
            if stride > 0:
                u = (f / period + phases[n]) % 1.0
                if u < duty:
                    s_ = u / duty
                    off = (0.5 - s_) * stride
                    z = 0.0
                else:
                    s_ = (u - duty) / (1 - duty)
                    off = (-0.5 + s_ * s_ * (3 - 2 * s_)) * stride
                    z = lift * math.sin(math.pi * s_)
                tgt = tgt + V3(0, -off, z)
            if offsets and n in offsets:
                tgt = tgt + V3(*offsets[n])
            out.append((up, lo, Vector(tgt), Vector(pole), end, em[n]))
        return out
    return fn


def clips(info):
    sin = math.sin
    rest = {"hips": (0, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck_1": (0, 0, 0), "neck_2": (0, 0, 0), "head": (0, 0, 0),
            "ear.L": (0, 0, 0), "tail": (0, 0, 0), "hips@loc": (0, 0, 0)}
    stand = merge(rest, {"neck_1": (2, 0, 0), "neck_2": (2, 0, 0), "head": (-8, 0, 0)})
    planted = gait(1, 0, 0, {"hl": 0, "hr": 0, "fl": 0, "fr": 0})

    def life(period=90, amp=1.0):
        def fn(f, p):
            p = dict(p)
            u = f / period * TAU
            c = p["chest"]
            p["chest"] = (c[0] + 0.8 * amp * sin(u * 2), c[1], c[2])
            h = p["hips@loc"]
            p["hips@loc"] = (h[0] + 0.004 * amp * sin(u), h[1], h[2] - 0.004 * amp * (1 + sin(u * 2)))
            t = p["tail"]
            p["tail"] = (t[0] + 4 * sin(u * 1.5), t[1] + 8 * amp * sin(u * 0.75), t[2])
            e = p["ear.L"]
            p["ear.L"] = (e[0] + 3 * sin(u * 2.3), e[1], e[2] + 2 * sin(u * 1.7))
            e = p["ear.R"]
            p["ear.R"] = (e[0] + 3 * sin(u * 2.3 + 1), e[1], e[2] - 2 * sin(u * 1.7 + 1))
            return p
        return fn
    look_l = merge(stand, {"neck_1": (-4, 0, 12), "neck_2": (-2, 0, 14), "head": (6, 4, 14), "ear.L": (-10, 0, 10)})
    look_r = merge(stand, {"neck_1": (-4, 0, -10), "neck_2": (-2, 0, -14), "head": (6, -4, -12)})
    flick = merge(stand, {"tail": (25, 0, 0), "ear.L": (-20, 0, 0), "ear.R": (-20, 0, 0)})
    out = [Clip("idle", 150, [(0, stand), (25, look_l), (55, look_l), (70, stand), (85, look_r), (110, look_r), (122, flick), (132, stand), (150, stand)],
                loop=True, base=stand, fn=life(75), ik=planted)]
    # graze: head down to the ground, nibbling, a small step forward with the left fore
    down = merge(rest, {"neck_1": (-44, 0, 0), "neck_2": (-48, 0, 0), "head": (-22, 0, 0), "chest": (-4, 0, 0), "ear.L": (-15, 0, 15), "ear.R": (-15, 0, -15)})
    down_l = merge(down, {"neck_2": (-46, 0, 10), "head": (-24, 6, 8)})
    down_r = merge(down, {"neck_2": (-46, 0, -10), "head": (-24, -6, -8)})

    def nibble(f, p):
        p = dict(p)
        if 20 <= f <= 130:
            h = p["head"]
            p["head"] = (h[0] + 2.5 * sin(f * 0.8), h[1], h[2])
        t = p["tail"]
        p["tail"] = (t[0], t[1] + 8 * sin(f / 70 * TAU), t[2])
        return p

    def graze_ik(f, pose):
        # the left fore steps 0.12 m forward over frames 60-80 and back over 120-140 (in place loop)
        k = 0.0
        if 60 <= f < 80:
            k = (f - 60) / 20
        elif 80 <= f < 120:
            k = 1.0
        elif 120 <= f < 140:
            k = 1 - (f - 120) / 20
        lift = 0.06 * math.sin(math.pi * ((f - 60) / 20 if 60 <= f < 80 else ((f - 120) / 20 if 120 <= f < 140 else 0)))
        return gait(1, 0, 0, {"hl": 0, "hr": 0, "fl": 0, "fr": 0}, offsets={"fl": (0, -0.12 * k, lift)})(f, pose)
    out.append(Clip("graze", 150, [(0, stand), (18, down), (40, down_l), (70, down), (100, down_r), (128, down), (150, stand)], loop=True, base=stand,
                    fn=nibble, ik=graze_ik))
    # walk: four-beat lateral sequence, in place
    per = 48
    phases = {"hl": 0.0, "fl": 0.25, "hr": 0.5, "fr": 0.75}
    walkb = merge(rest, {"neck_1": (-4, 0, 0), "neck_2": (-4, 0, 0), "head": (-2, 0, 0)})

    def walk_fn(f, p):
        p = dict(p)
        u = f / per * TAU
        p["hips"] = (2 * sin(u * 2), 3 * sin(u), 2 * sin(u))
        p["spine"] = (1.5 * sin(u * 2 + 0.5), -2 * sin(u), 0)
        p["chest"] = (1.5 * sin(u * 2 + 1.0), 0, -1.5 * sin(u))
        n1 = p["neck_1"]
        p["neck_1"] = (n1[0] + 3 * sin(u * 2 + 1.2), n1[1], n1[2])
        h = p["head"]
        p["head"] = (h[0] - 3 * sin(u * 2 + 1.2), h[1], h[2])
        p["hips@loc"] = (0.01 * sin(u), 0, 0.012 * sin(u * 2 + 0.6))
        p["tail"] = (0, 6 * sin(u), 0)
        return p
    out.append(Clip("walk", per, [(0, walkb), (per, walkb)], loop=True, base=walkb, fn=walk_fn, ik=gait(per, 0.55, 0.1, phases, duty=0.64)))
    # run: bounding gallop, hind pair then front pair, the back flexing, the neck stretched
    rper = 18
    rphases = {"hl": 0.0, "hr": 0.08, "fl": 0.5, "fr": 0.58}
    runb = merge(rest, {"neck_1": (-12, 0, 0), "neck_2": (-8, 0, 0), "head": (6, 0, 0)})

    def run_fn(f, p):
        p = dict(p)
        u = f / rper * TAU
        p["hips"] = (-10 * sin(u), 0, 0)
        p["spine"] = (7 * sin(u + 0.4), 0, 0)
        p["chest"] = (6 * sin(u + 0.8), 0, 0)
        n1 = p["neck_1"]
        p["neck_1"] = (n1[0] - 5 * sin(u + 1.2), n1[1], n1[2])
        h = p["head"]
        p["head"] = (h[0] + 4 * sin(u + 1.5), h[1], h[2])
        p["hips@loc"] = (0, 0.02 * sin(u), 0.07 * sin(u + 0.9) + 0.02)
        p["tail"] = (-15 + 10 * sin(u - 0.5), 0, 0)
        p["ear.L"] = (12, 0, 0)
        p["ear.R"] = (12, 0, 0)
        return p
    out.append(Clip("run", rper, [(0, runb), (rper, runb)], loop=True, base=runb, fn=run_fn, ik=gait(rper, 1.25, 0.28, rphases, duty=0.42)))
    # alert: frozen, head high, ears forward, a hoof lifted and set down (loop)
    alert = merge(rest, {"neck_1": (16, 0, 0), "neck_2": (14, 0, 0), "head": (-12, 0, 0), "ear.L": (-14, 0, 6), "ear.R": (-14, 0, -6), "tail": (12, 0, 0),
                         "chest": (-2, 0, 0)})
    alert_l = merge(alert, {"neck_2": (12, 0, 8), "head": (-12, 3, 10)})

    def alert_ik(f, pose):
        lift = 0.0
        if 30 <= f < 50:
            lift = 0.1 * math.sin(math.pi * (f - 30) / 20)
        return gait(1, 0, 0, {"hl": 0, "hr": 0, "fl": 0, "fr": 0}, offsets={"fr": (0, -0.03 * (lift > 0), lift)})(f, pose)

    def tense(f, p):
        p = dict(p)
        e = p["ear.L"]
        p["ear.L"] = (e[0] + 2 * sin(f * 0.9), e[1], e[2])
        e = p["ear.R"]
        p["ear.R"] = (e[0] + 2 * sin(f * 0.9 + 1), e[1], e[2])
        t = p["tail"]
        p["tail"] = (t[0] + 3 * sin(f * 0.5), t[1], t[2])
        return p
    out.append(Clip("alert", 80, [(0, alert), (14, alert_l), (36, alert_l), (50, alert), (80, alert)], loop=True, base=alert, fn=tense, ik=alert_ik))
    return out
