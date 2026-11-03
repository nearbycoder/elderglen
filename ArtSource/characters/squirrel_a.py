"""Squirrel_A: a 0.3 m red squirrel with a bushy curled tail. Root at the feet (ground centre
under the body), facing -Y.

Bones: root, hips, spine, chest, neck, head, ear.L/R, tail_1..3, thigh/shin/foot.L/R (hind),
upper_arm/forearm/hand.L/R (front). Clips: idle (loop), sit_eat (loop, sits up on the haunches
nibbling), run (bounding gallop loop, in place), climb (loop; the root plane is the trunk surface,
forward = up the trunk, the body hugs the surface).
"""
import math

import numpy as np
from mathutils import Matrix, Vector

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Squirrel_A"
TEX = 1024
CAM = (0.11, 0.75)
SIGMA = 0.009
NSCALE = 0.25
AO = (0.05, 0.01)
SHADER = "character"
SMOOTHNESS = 0.2
V3 = lambda *a: np.array(a, float)
TAU = math.tau

MATS = {
    "fur": dict(base="#a0522a", pattern="hair", dark="#6a3418", light="#c87a44", pscale=6, pvec=(40, 3, 40), var="#7a3a1c", var_amt=0.35, noise=40, rough=0.85),
    "belly": dict(base="#f0e6d0", pattern="hair", dark="#d8ccb0", light="#fbf4e4", pscale=5, pvec=(40, 3, 40), rough=0.9),
    "tail": dict(base="#9a4e26", pattern="hair", dark="#5a2c14", light="#d08a4a", pscale=7, pvec=(40, 3, 3), var="#b8703a", var_amt=0.4, noise=30, rough=0.9),
    "tail_tip": dict(base="#d8a86a", pattern="hair", dark="#a8703a", light="#f0cc9a", pscale=7, pvec=(40, 3, 3), rough=0.9),
    "ear": dict(base="#7a3a1c", pattern="hair", dark="#4a2210", light="#a05a30", pscale=6, pvec=(40, 40, 3), rough=0.9),
    "eye": dict(base="#0a0806", rough=0.06),
    "nose": dict(base="#2a1a14", rough=0.35),
    "paw": dict(base="#5a3a28", var="#3a2418", var_amt=0.4, noise=80, rough=0.7),
}

# landmarks
HIP = V3(0.022, 0.05, 0.08)
KNEE = V3(0.03, 0.012, 0.05)
ANKLE = V3(0.03, 0.04, 0.018)
TOES = V3(0.03, -0.005, 0.005)
SHO = V3(0.02, -0.055, 0.082)
ELB = V3(0.023, -0.038, 0.046)
WRI = V3(0.023, -0.06, 0.012)
FING = V3(0.023, -0.078, 0.004)
HEAD = V3(0, -0.115, 0.1)
TAIL = [V3(0, 0.075, 0.09), V3(0, 0.118, 0.1), V3(0, 0.14, 0.145), V3(0, 0.122, 0.19), V3(0, 0.085, 0.22), V3(0, 0.05, 0.225)]


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.03), None, fwd, deform=False),
          C.BoneSpec("hips", V3(0, 0.06, 0.086), V3(0, 0.02, 0.095), "root", up, env=(0.03, 0.03)),
          C.BoneSpec("spine", V3(0, 0.02, 0.095), V3(0, -0.03, 0.095), "hips", up, env=(0.028, 0.028)),
          C.BoneSpec("chest", V3(0, -0.03, 0.095), V3(0, -0.072, 0.09), "spine", up, env=(0.027, 0.023)),
          C.BoneSpec("neck", V3(0, -0.072, 0.09), V3(0, -0.095, 0.1), "chest", up, env=(0.017, 0.015)),
          C.BoneSpec("head", V3(0, -0.095, 0.1), V3(0, -0.14, 0.098), "neck", up, env=(0.021, 0.013)),
          C.BoneSpec("ear.L", V3(0.014, -0.1, 0.117), V3(0.018, -0.098, 0.145), "head", fwd, env=(0.006, 0.004)),
          C.BoneSpec("tail_1", TAIL[0], TAIL[1], "hips", up, env=(0.016, 0.02)),
          C.BoneSpec("tail_2", TAIL[1], TAIL[3], "tail_1", up, env=(0.024, 0.024)),
          C.BoneSpec("tail_3", TAIL[3], TAIL[5], "tail_2", up, env=(0.024, 0.014)),
          C.BoneSpec("thigh.L", HIP, KNEE, "hips", fwd, env=(0.016, 0.011)),
          C.BoneSpec("shin.L", KNEE, ANKLE, "thigh.L", fwd, env=(0.01, 0.007)),
          C.BoneSpec("foot.L", ANKLE, TOES, "shin.L", up, env=(0.007, 0.006)),
          C.BoneSpec("upper_arm.L", SHO, ELB, "chest", fwd, env=(0.012, 0.009)),
          C.BoneSpec("forearm.L", ELB, WRI, "upper_arm.L", fwd, env=(0.008, 0.006)),
          C.BoneSpec("hand.L", WRI, FING, "forearm.L", up, env=(0.006, 0.005))]
    return C.mirror_specs(sk)


def build(mats):
    parts = []
    nz = S.noise(11, 5, 70.0)
    chest = S.ellipsoid(V3(0, -0.052, 0.084), (0.026, 0.034, 0.029))
    mid = S.ellipsoid(V3(0, -0.008, 0.088), (0.029, 0.046, 0.031))
    rump = S.ellipsoid(V3(0, 0.048, 0.092), (0.031, 0.036, 0.034))
    body = S.union(chest, mid, rump, k=0.03)
    head = S.union(S.ellipsoid(HEAD, (0.02, 0.028, 0.02)), S.sphere(V3(0, -0.14, 0.094), 0.0115),
                   *[S.sphere(V3(sx * 0.0125, -0.134, 0.091), 0.0085) for sx in (-1, 1)], k=0.008)
    neck = S.capsule(V3(0, -0.075, 0.09), V3(0, -0.1, 0.098), 0.017, 0.016)
    nose = S.sphere(V3(0, -0.1525, 0.0955), 0.0036)
    eyes = [S.sphere(V3(sx * 0.0145, -0.128, 0.106), 0.0056) for sx in (-1, 1)]
    ears = []
    for sx in (-1, 1):
        ears.append(S.union(S.ellipsoid(V3(sx * 0.015, -0.1, 0.128), (0.0052, 0.0065, 0.013), rot=(0, sx * 12, 0)),
                            S.capsule(V3(sx * 0.0165, -0.099, 0.138), V3(sx * 0.019, -0.098, 0.15), 0.0025, 0.0008), k=0.004))
    legs, paws = [], []
    for sx in (-1, 1):
        m = V3(sx, 1, 1)
        legs.append(S.chain([HIP * m + V3(0, 0.01, 0.01), HIP * m, KNEE * m, ANKLE * m, TOES * m], [0.02, 0.016, 0.011, 0.0072, 0.006], k=0.006))
        legs.append(S.chain([SHO * m + V3(0, 0.0, 0.01), SHO * m, ELB * m, WRI * m, FING * m], [0.015, 0.012, 0.0085, 0.0062, 0.005], k=0.005))
        for dx in (-0.006, -0.002, 0.002, 0.006):
            paws.append(S.capsule(TOES * m + V3(0, 0.012, 0.004), TOES * m + V3(dx, -0.008, -0.001), 0.0035, 0.002))
            paws.append(S.capsule(FING * m + V3(0, 0.006, 0.003), FING * m + V3(dx, -0.007, -0.001), 0.0028, 0.0016))
    core = S.displace(S.union(body, neck, head, k=0.012), lambda p: 0.0008 * nz(p))
    f = S.union(S.union(core, *legs, *ears, k=0.006), nose, *eyes, *paws, k=0.0)
    paw_f = S.union(*[S.offset(pw, 0.0008) for pw in paws])
    belly = S.intersect(S.halfspace(V3(0, 0, 0.078), (0, 0.0, 1)), S.halfspace(V3(0, 0.055, 0), (0, 1, 0)), S.halfspace(V3(0, -0.1, 0), (0, -1, 0)))
    belly = S.intersect(belly, lambda p: np.abs(p[:, 0]) - 0.02)
    chin = S.sphere(V3(0, -0.138, 0.082), 0.012)
    regions = [("eye", S.offset(S.union(*eyes), 0.0007)), ("nose", S.offset(nose, 0.0005)), ("paw", paw_f),
               ("ear", S.union(*[S.offset(e, 0.0008) for e in ears])), ("belly", S.union(belly, chin))]
    o = C.build_part(C.Part("body", f, (-0.05, -0.165, -0.003), (0.05, 0.1, 0.16), "fur", step=0.0011, regions=regions, tris=1900, sym=False), mats)
    parts.append((o, "env", ["hips", "spine", "chest", "neck", "head", "ear.L", "ear.R", "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R",
                             "upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"], 0))
    tail = S.chain(TAIL, [0.013, 0.022, 0.027, 0.027, 0.023, 0.012], k=0.01)
    tail = S.warp(tail, lambda p: p * V3(1.25, 1, 1))
    nzt = S.noise(4, 6, 140.0)
    tail = S.displace(tail, lambda p: 0.0012 * nzt(p))
    reg = [("tail_tip", S.sphere(TAIL[5] + V3(0, 0.0, 0.0), 0.028))]
    o = C.build_part(C.Part("tail", tail, (-0.04, 0.03, 0.05), (0.04, 0.19, 0.28), "tail", step=0.0013, regions=reg, tris=450, sym=False), mats)
    parts.append((o, "env", ["tail_1", "tail_2", "tail_3", "hips"], 0))
    return parts, {}


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    # pale eye rings, a darker dorsal stripe, warm cheeks
    for sx in (-1, 1):
        c = V3(sx * 0.0145, -0.128, 0.106)
        w = np.exp(-np.sum(((v - c) / V3(0.009, 0.009, 0.009)) ** 2, 1)) * (np.linalg.norm(v - c, axis=1) > 0.0055)
        t *= 1 - w[:, None] * (1 - np.array((1.25, 1.2, 1.1)))
    stripe = np.exp(-(v[:, 0] / 0.012) ** 2) * np.clip((v[:, 2] - 0.095) / 0.02, 0, 1) * (v[:, 1] > -0.08) * (v[:, 1] < 0.08)
    t *= 1 - stripe[:, None] * (1 - np.array((0.8, 0.72, 0.68)))
    return t


# ----------------------------------------------------------------------------- clips

FEET = {  # name: (rest ankle/wrist target, upper, lower, end, pole)
    "hl": (ANKLE * V3(1, 1, 1), "thigh.L", "shin.L", "foot.L", (0.2, -1, 0.5)),
    "hr": (ANKLE * V3(-1, 1, 1), "thigh.R", "shin.R", "foot.R", (-0.2, -1, 0.5)),
    "fl": (WRI * V3(1, 1, 1), "upper_arm.L", "forearm.L", "hand.L", (0.2, 1, 0.4)),
    "fr": (WRI * V3(-1, 1, 1), "upper_arm.R", "forearm.R", "hand.R", (-0.2, 1, 0.4)),
}


def end_mats():
    import rig_humanoid as RH
    arm = RH.ARM
    return {n: arm.data.bones[FEET[n][3]].matrix_local.to_3x3() for n in FEET}


def gait(period, stride, lift, phases, duty=0.5, splay=0.0, lower=0.0, keep_end=True):
    """IK targets for the four feet: stance slides back, swing arcs forward (in place)."""
    def fn(f, pose):
        em = end_mats() if keep_end else {}
        out = []
        for n, (rest, up, lo, end, pole) in FEET.items():
            ph = phases[n]
            tgt = rest.copy()
            if stride > 0:
                u = (f / period + ph) % 1.0
                if u < duty:
                    s_ = u / duty
                    off = (0.5 - s_) * stride
                    z = 0.0
                else:
                    s_ = (u - duty) / (1 - duty)
                    off = (-0.5 + s_ * s_ * (3 - 2 * s_)) * stride
                    z = lift * math.sin(math.pi * s_)
                tgt = tgt + V3(0, -off, z)
            tgt[0] += splay * (1 if n.endswith("l") else -1)
            tgt[2] += lower
            out.append((up, lo, Vector(tgt), Vector(pole), end if keep_end else None, em.get(n)))
        return out
    return fn


def clips(info):
    sin, cos = math.sin, math.cos
    rest = {"hips": (0, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "neck": (0, 0, 0), "head": (0, 0, 0), "ear.L": (0, 0, 0),
            "tail_1": (0, 0, 0), "tail_2": (0, 0, 0), "tail_3": (0, 0, 0), "hips@loc": (0, 0, 0)}
    stand = merge(rest, {"neck": (-8, 0, 0), "head": (4, 0, 0)})
    planted = gait(1, 0, 0, {"hl": 0, "hr": 0, "fl": 0, "fr": 0})

    def life(period=60, amp=1.0):
        def fn(f, p):
            p = dict(p)
            u = f / period * TAU
            c = p["chest"]
            p["chest"] = (c[0] + 1.2 * amp * sin(u * 2), c[1], c[2])
            for k, ph in (("tail_2", 0.0), ("tail_3", 0.9)):
                t = p[k]
                p[k] = (t[0] + 4 * amp * sin(u + ph), t[1] + 6 * amp * sin(u * 0.5 + ph), t[2])
            h = p["hips@loc"]
            p["hips@loc"] = (h[0], h[1], h[2] + 0.0008 * amp * sin(u * 2))
            return p
        return fn
    look_l = merge(stand, {"head": (2, 6, 28), "neck": (-6, 0, 10), "ear.L": (0, 0, 10)})
    look_r = merge(stand, {"head": (0, -8, -26), "neck": (-6, 0, -8)})
    twitch = merge(stand, {"ear.L": (-25, 0, 0), "ear.R": (-25, 0, 0), "head": (8, 0, 0)})
    flick = merge(stand, {"tail_1": (-18, 0, 0), "tail_2": (12, 0, 0), "tail_3": (16, 0, 0)})
    out = [Clip("idle", 100, [(0, stand), (14, look_l), (30, look_l), (38, stand), (48, look_r), (60, look_r), (66, twitch), (72, stand),
                              (80, flick), (88, stand), (100, stand)], loop=True, base=stand, fn=life(50), ik=planted)]
    # sit_eat: rump down, torso up, hind feet planted, paws to the mouth with a nut
    sit = merge(rest, {"hips@loc": (0, -0.01, -0.042), "hips": (72, 0, 0), "spine": (8, 0, 0), "chest": (12, 0, 0), "neck": (-28, 0, 0), "head": (-24, 0, 0),
                       "tail_1": (118, 0, 0), "tail_2": (12, 0, 0), "tail_3": (-8, 0, 0),
                       "upper_arm.L": (64, 0, 14), "forearm.L": (108, 0, 0), "hand.L": (36, 0, 0)})

    def nibble(f, p):
        p = dict(p)
        u = f * 0.9
        h = p["head"]
        p["head"] = (h[0] + 3 * sin(u), h[1], h[2])
        for side in ("L", "R"):
            a = p[f"hand.{side}"]
            p[f"hand.{side}"] = (a[0] + 6 * sin(u + 1), a[1], a[2])
        c = p["chest"]
        p["chest"] = (c[0] + 1.0 * sin(f / 30 * TAU), c[1], c[2])
        t = p["tail_3"]
        p["tail_3"] = (t[0] + 4 * sin(f / 60 * TAU), t[1] + 5 * sin(f / 45 * TAU), t[2])
        return p
    hind_only = gait(1, 0, 0, {"hl": 0, "hr": 0, "fl": 0, "fr": 0})

    def hind_ik(f, pose):
        return [spec for spec in hind_only(f, pose) if spec[0].startswith("thigh")]
    out.append(Clip("sit_eat", 60, [(0, sit), (30, merge(sit, {"head": (-20, 6, 4)})), (60, sit)], loop=True, base=sit, fn=nibble, ik=hind_ik))
    # run: bounding gallop, hind pair and front pair half a cycle apart, back flexing
    per = 12
    phases = {"hl": 0.0, "hr": 0.06, "fl": 0.5, "fr": 0.56}
    runb = merge(rest, {"neck": (-6, 0, 0), "head": (0, 0, 0)})

    def run_fn(f, p):
        p = dict(p)
        u = f / per * TAU
        p["hips"] = (-14 * sin(u), 0, 0)
        p["spine"] = (10 * sin(u + 0.3), 0, 0)
        p["chest"] = (8 * sin(u + 0.6), 0, 0)
        p["neck"] = (-6 - 5 * sin(u + 1.0), 0, 0)
        p["head"] = (-4 * sin(u + 1.3), 0, 0)
        p["hips@loc"] = (0, 0.004 * sin(u), 0.012 * sin(u + 0.8) + 0.004)
        p["tail_1"] = (-10 + 14 * sin(u - 0.5), 0, 0)
        p["tail_2"] = (10 * sin(u - 1.2), 0, 0)
        p["tail_3"] = (12 * sin(u - 1.9), 0, 0)
        return p
    out.append(Clip("run", per, [(0, runb), (per, runb)], loop=True, base=runb, fn=run_fn, ik=gait(per, 0.11, 0.035, phases, duty=0.45)))
    # climb: slower bound with the body pressed to the trunk, legs splayed, head looking up the trunk
    cper = 18
    climb = merge(rest, {"neck": (-4, 0, 0), "head": (-16, 0, 0), "hips@loc": (0, 0, -0.014)})

    def climb_fn(f, p):
        p = dict(p)
        u = f / cper * TAU
        p["hips"] = (-8 * sin(u), 0, 0)
        p["spine"] = (6 * sin(u + 0.3), 0, 0)
        p["chest"] = (5 * sin(u + 0.6), 0, 0)
        p["hips@loc"] = (0, 0.003 * sin(u), -0.014 + 0.004 * sin(u + 0.8))
        p["tail_1"] = (-20 + 6 * sin(u - 0.5), 0, 0)
        p["tail_2"] = (-10 + 6 * sin(u - 1.2), 0, 0)
        p["tail_3"] = (8 * sin(u - 1.9), 0, 0)
        return p
    out.append(Clip("climb", cper, [(0, climb), (cper, climb)], loop=True, base=climb, fn=climb_fn,
                    ik=gait(cper, 0.07, 0.025, phases, duty=0.55, splay=0.012, lower=-0.006)))
    return out
