"""Fish_Trout: a 0.35 m dappled trout. Root at the body centre (it swims; the game sets depth and
heading). Bones: root, body (centre -> head), head, tail_1 (centre -> peduncle), tail_2 (caudal
fin), fin.L/R (pectorals). Clips: swim (tail loop), dart (C-start burst, one-shot).
"""
import math

import numpy as np

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

KIND = "creature"
ID = "Fish_Trout"
TEX = 512
CAM = (0.0, 0.9)
NO_GROUND = True
SIGMA = 0.012
NSCALE = 0.3
AO = (0.05, 0.01)
SHADER = "character"
SMOOTHNESS = 0.55
PREVIEW_YAWS = (0, 60, 90, 180)
V3 = lambda *a: np.array(a, float)
TAU = math.tau

MATS = {
    "back": dict(base="#4a5e2c", var="#2e4020", var_amt=0.4, noise=20, pattern="spots", pscale=55, spot="#101a12", pamt=0.9, spot_size=0.2, gate=0.3,
                 pscale2=90, spot2="#c83828", pamt2=0.85, spot_size2=0.16, rough=0.4),
    "flank": dict(base="#a8a888", var="#8a8a6a", var_amt=0.35, noise=20, pattern="spots", pscale=50, spot="#2a3028", pamt=0.7, spot_size=0.16, gate=0.4,
                  pscale2=80, spot2="#d04030", pamt2=0.8, spot_size2=0.14, rough=0.35),
    "belly": dict(base="#f0e8d8", var="#d8ccb8", var_amt=0.3, noise=16, rough=0.4),
    "fin": dict(base="#6a5a34", var="#3e3220", var_amt=0.5, noise=30, pattern="stripes", pdir="Y", pscale=120, pcut=0.8, stripe="#2a2214", pamt=0.5, rough=0.5),
    "fin_edge": dict(base="#f0e4c8", rough=0.5),
    "tail": dict(base="#5a4a2a", var="#2e2414", var_amt=0.5, noise=30, pattern="stripes", pdir="Z", pscale=160, pcut=0.78, stripe="#1e1810", pamt=0.5, rough=0.5),
    "iris": dict(base="#c8a040", var="#806020", var_amt=0.4, noise=200, rough=0.15),
    "pupil": dict(base="#06060a", rough=0.08),
    "mouth": dict(base="#3a2a24", rough=0.7),
    "gill": dict(base="#aaa48c", var="#c49484", var_amt=0.45, noise=40, rough=0.35),
}

# profile landmarks (Blender space, head towards -Y)
NOSE = V3(0, -0.17, -0.004)
PED = V3(0, 0.12, 0.0)
TAIL_TIP = 0.185


def vslab(pts_yz, thick, x=0.0):
    """Thin plate in a vertical plane x = const, outline given in (y, z)."""
    f = S.slab2d(pts_yz, lambda a, b: 0 * a, thick)
    return S.warp(f, lambda p: np.stack([p[:, 1], p[:, 2], p[:, 0] - x], 1))


def skeleton():
    up, fwd = (0, 0, 1), (0, -1, 0)
    sk = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.03), None, fwd, deform=False),
          C.BoneSpec("body", (0, 0.03, 0.0), (0, -0.07, 0.0), "root", up, env=(0.04, 0.036)),
          C.BoneSpec("head", (0, -0.07, 0.0), (0, -0.17, -0.004), "body", up, env=(0.034, 0.012)),
          C.BoneSpec("tail_1", (0, 0.03, 0.0), (0, 0.12, 0.0), "body", up, env=(0.03, 0.012)),
          C.BoneSpec("tail_2", (0, 0.12, 0.0), (0, 0.185, 0.0), "tail_1", up, env=(0.012, 0.03)),
          C.BoneSpec("fin.L", (0.018, -0.085, -0.012), (0.05, -0.055, -0.03), "body", up, env=(0.008, 0.006))]
    return C.mirror_specs(sk)


def body_field():
    nz = S.noise(7, 5, 60.0)
    head = S.ellipsoid(V3(0, -0.115, 0.0), (0.021, 0.058, 0.03))
    mid = S.ellipsoid(V3(0, -0.03, 0.002), (0.025, 0.085, 0.039))
    rear = S.ellipsoid(V3(0, 0.055, 0.0), (0.017, 0.065, 0.026))
    ped = S.capsule(V3(0, 0.085, 0), V3(0, 0.125, 0), 0.012, 0.009)
    snout = S.ellipsoid(V3(0, -0.158, -0.003), (0.014, 0.018, 0.016))
    body = S.union(head, mid, rear, ped, snout, k=0.03)
    # flatter belly, slight dorsal ridge
    body = S.displace(body, lambda p: 0.0008 * nz(p) + 0.004 * np.clip(-p[:, 2] / 0.04, 0, 1) ** 2 * np.clip(1 - np.abs(p[:, 1] + 0.03) / 0.1, 0, 1))
    return body


def build(mats):
    parts = []
    body = body_field()
    eyes = [S.sphere(V3(sx * 0.0185, -0.125, 0.009), 0.0085) for sx in (-1, 1)]
    pupils = [S.sphere(V3(sx * 0.0235, -0.126, 0.0095), 0.0042) for sx in (-1, 1)]
    dorsal = vslab([(-0.045, 0.02), (-0.028, 0.072), (0.0, 0.07), (0.03, 0.045), (0.035, 0.02)], 0.0014)
    adipose = S.ellipsoid(V3(0, 0.082, 0.028), (0.0025, 0.011, 0.009))
    anal = vslab([(0.055, -0.01), (0.068, -0.05), (0.095, -0.045), (0.1, -0.012)], 0.0012)
    pelvic = [S.flat_capsule(V3(sx * 0.009, 0.012, -0.028), V3(sx * 0.026, 0.045, -0.046), 0.009, 0.0035, 0.22, up=(sx * 0.8, 0, 1)) for sx in (-1, 1)]
    mouth = S.rbox(V3(0, -0.166, -0.009), (0.016, 0.012, 0.0012), 0.0008, rot=(-15, 0, 0))
    gill = S.intersect(S.offset(body, 0.0012), S.shell(S.ellipsoid(V3(0, -0.075, 0.0), (0.03, 0.045, 0.045)), 0.004),
                       S.halfspace(V3(0, -0.095, 0), (0, -1, 0)), S.halfspace(V3(0, 0, 0.012), (0, 0, 1)), S.halfspace(V3(0, 0, -0.024), (0, 0, -1)), k=0.002)
    f = S.union(S.union(body, gill, k=0.003), *eyes, *pupils, dorsal, adipose, anal, *pelvic, k=0.0)
    fin_edge = lambda g, off: S.intersect(S.offset(g, 0.0008), lambda p: -(body(p) - off))   # the outer rim of a fin
    regions = [("pupil", S.offset(S.union(*pupils), 0.0006)), ("iris", S.offset(S.union(*eyes), 0.0008)), ("mouth", mouth),
               ("fin_edge", S.union(S.intersect(S.offset(dorsal, 0.0008), S.halfspace(V3(0, 0, 0.062), (0, 0, -1))),
                                    S.intersect(S.offset(anal, 0.0008), S.halfspace(V3(0, 0, -0.042), (0, 0, 1))),
                                    *[S.intersect(S.offset(pv, 0.0008), S.halfspace(V3(0, 0.038, 0), (0, -1, 0))) for pv in pelvic])),
               ("fin", S.union(S.offset(dorsal, 0.0008), S.offset(adipose, 0.0008), S.offset(anal, 0.0008), *[S.offset(pv, 0.0008) for pv in pelvic])),
               ("gill", S.offset(gill, 0.0006)),
               ("belly", S.halfspace(V3(0, 0, -0.02), (0, 0.06, 1))),
               ("flank", S.halfspace(V3(0, 0, 0.011), (0, -0.05, 1)))]
    o = C.build_part(C.Part("body", f, (-0.06, -0.19, -0.065), (0.06, 0.135, 0.085), "back", step=0.00095, regions=regions, tris=720, sym=False), mats)
    parts.append((o, "env", ["body", "head", "tail_1", "tail_2"], 0))
    caudal = vslab([(0.105, -0.011), (0.14, -0.03), (0.185, -0.052), (0.172, -0.012), (0.172, 0.012), (0.185, 0.052), (0.14, 0.03), (0.105, 0.011)], 0.0013)
    reg = [("fin_edge", S.intersect(S.offset(caudal, 0.0008), S.halfspace(V3(0, 0.178, 0), (0, -1, 0))))]
    o = C.build_part(C.Part("tail", caudal, (-0.01, 0.095, -0.06), (0.01, 0.195, 0.06), "tail", step=0.0008, regions=reg, tris=130, sym=False), mats)
    parts.append((o, "env", ["tail_1", "tail_2"], 0))
    for sx, nm in ((1, "L"), (-1, "R")):
        pf = S.flat_capsule(V3(sx * 0.016, -0.088, -0.012), V3(sx * 0.052, -0.052, -0.03), 0.013, 0.005, 0.2, up=(sx * 0.35, 0.1, 1))
        lo = V3(min(sx * 0.008, sx * 0.07), -0.11, -0.05)
        hi = V3(max(sx * 0.008, sx * 0.07), -0.03, 0.01)
        reg = [("fin_edge", S.intersect(S.offset(pf, 0.0008), S.halfspace(V3(sx * 0.044, 0, 0), (-sx, 0, 0))))]
        o = C.build_part(C.Part("fin" + nm, pf, lo, hi, "fin", step=0.0008, regions=reg, tris=60, sym=False), mats)
        parts.append((o, "rigid", [f"fin.{nm}"], 0))
    return parts, {}


def tint(obj, info):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    # rosy lateral band, golden gill cover, dusky back ridge
    band = np.exp(-((v[:, 2] - 0.0) / 0.014) ** 2) * np.clip(1 - np.abs(v[:, 1] + 0.01) / 0.15, 0, 1)
    t *= 1 - band[:, None] * (1 - np.array((1.12, 0.84, 0.84)))
    gill = np.exp(-np.sum(((v - V3(0, -0.09, -0.005)) / V3(0.04, 0.025, 0.03)) ** 2, 1))
    t *= 1 - gill[:, None] * (1 - np.array((1.1, 0.95, 0.75)))
    ridge = np.clip((v[:, 2] - 0.03) / 0.02, 0, 1)
    t *= (1 - 0.18 * ridge)[:, None]
    return t


def clips(info):
    sin = math.sin
    rest = {"body": (0, 0, 0), "head": (0, 0, 0), "tail_1": (0, 0, 0), "tail_2": (0, 0, 0), "fin.L": (0, 0, 0), "body@loc": (0, 0, 0)}

    def wave(period, a=(4, 11, 22), fin=10, bob=0.004):
        def fn(f, p):
            p = dict(p)
            u = f / period * TAU
            p["body"] = (0, 0, a[0] * sin(u))
            p["head"] = (0, 0, -0.7 * a[0] * sin(u + 0.3))
            p["tail_1"] = (0, 0, a[1] * sin(u - 1.0))
            p["tail_2"] = (0, 0, a[2] * sin(u - 2.0))
            p["fin.L"] = (fin * sin(u * 0.5 + 0.5), 6 * sin(u * 0.5), 0)
            p["fin.R"] = (fin * sin(u * 0.5 + 2.1), -6 * sin(u * 0.5 + 1.6), 0)
            b = p["body@loc"]
            p["body@loc"] = (b[0], b[1], b[2] + bob * sin(u * 0.5))
            return p
        return fn
    out = [Clip("swim", 36, [(0, rest), (36, rest)], loop=True, base=rest, fn=wave(36))]
    # dart: C-start to the left, snap right, then fast decaying beats, ending straight
    c1 = merge(rest, {"body": (0, 0, 16), "head": (0, 0, -6), "tail_1": (0, 0, 40), "tail_2": (0, 0, 50), "fin.L": (25, 0, 0), "fin.R": (25, 0, 0)})
    c2 = merge(rest, {"body": (0, 0, -10), "head": (0, 0, 4), "tail_1": (0, 0, -30), "tail_2": (0, 0, -45), "fin.L": (-10, 0, 0), "fin.R": (-10, 0, 0)})

    def beats(f, p):
        p = dict(p)
        if f >= 7:
            t = (f - 7) / 13.0
            amp = (1 - t) ** 1.5
            u = (f - 7) * 1.5
            p["tail_1"] = (0, 0, p["tail_1"][2] + 22 * amp * sin(u))
            p["tail_2"] = (0, 0, p["tail_2"][2] + 34 * amp * sin(u - 1.0))
            p["body"] = (0, 0, p["body"][2] + 5 * amp * sin(u + 0.5))
        return p
    out.append(Clip("dart", 20, [(0, rest), (3, c1), (6, c2), (9, merge(rest, {"tail_1": (0, 0, 10), "tail_2": (0, 0, 20)})), (20, rest)], base=rest, fn=beats))
    return out
