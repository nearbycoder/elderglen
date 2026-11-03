"""Shared bramble-spider generator (Thornling and Gorrath): skeleton, bramble body/legs, IK gait.

Bones: root, body (cephalothorax, forward), abdomen, fang.L/R, leg{1..4}_{1,2,3}.{L,R}
(1 = femur up/out, 2 = tibia down, 3 = foot tip). Legs 1 are the front pair.
"""
import math

import numpy as np
from mathutils import Matrix, Vector

import char_core as C
import char_sdf as S
from rig_humanoid import Clip, merge

V3 = lambda *a: np.array(a, float)


class Spider:
    def __init__(self, s=1.0, body_h=0.15, span=0.45, abdomen=1.0, thick=1.0):
        self.s = s
        self.h = body_h * s / s          # body centre height
        self.body_c = V3(0, -0.02, body_h) * 1.0
        self.body_r = V3(0.075, 0.09, 0.06) * span / 0.45
        k = span / 0.45
        self.k = k
        # abdomen sits behind the rear legs (narrow waist), so the rear femurs never pass through it
        self.abd_c = self.body_c + V3(0, 0.18 + 0.06 * (abdomen - 1.0), 0.03) * k
        self.abd_r = V3(0.09, 0.12, 0.085) * k * abdomen
        self.thick = thick
        self.legs = {}
        for i, ang in enumerate((-55, -18, 19, 50)):     # degrees from +X, front legs towards -Y
            a = math.radians(ang)
            d = V3(math.cos(a), math.sin(a), 0)
            hip = self.body_c + V3(self.body_r[0] * 0.75 * d[0], self.body_r[1] * 0.8 * d[1], -0.005 * k)
            knee = hip + d * 0.1 * k + V3(0, 0, 0.09 * k)
            foot = hip + d * 0.21 * k
            foot[2] = 0.0
            tip = foot + d * 0.02 * k
            tip[2] = 0.0
            foot[2] = 0.015 * k
            self.legs[i + 1] = (hip, knee, foot, tip)

    def skeleton(self, env_scale=1.0):
        k = self.k
        up, fwd = (0, 0, 1), (0, -1, 0)
        sp = [C.BoneSpec("root", (0, 0, 0), (0, 0, 0.1 * k), None, fwd, deform=False),
              C.BoneSpec("body", self.body_c + V3(0, 0.06, 0) * k, self.body_c - V3(0, 0.08, 0) * k, "root", up,
                         env=(self.body_r[0] * 0.9, self.body_r[0] * 0.8)),
              C.BoneSpec("abdomen", self.body_c + V3(0, 0.07, 0.0) * k, self.abd_c + V3(0, self.abd_r[1], 0), "body", up,
                         env=(self.abd_r[0] * 0.8, self.abd_r[0] * 0.6)),
              C.BoneSpec("fang.L", self.body_c + V3(0.025, -0.08, -0.01) * k, self.body_c + V3(0.022, -0.11, -0.05) * k, "body", fwd,
                         env=(0.012 * k, 0.008 * k))]
        for i, (hip, knee, foot, tip) in self.legs.items():
            r = 0.016 * k * self.thick
            sp.append(C.BoneSpec(f"leg{i}_1.L", hip, knee, "body", up, env=(r, r * 0.9)))
            sp.append(C.BoneSpec(f"leg{i}_2.L", knee, foot, f"leg{i}_1.L", up, env=(r * 0.9, r * 0.6)))
            sp.append(C.BoneSpec(f"leg{i}_3.L", foot, tip + V3(0, 0, 0.001), f"leg{i}_2.L", up, env=(r * 0.6, r * 0.4)))
        return C.mirror_specs(sp)

    def leg_field(self, i, thorns=6, seed=0, r=None):
        hip, knee, foot, tip = self.legs[i]
        k = self.k
        r = r or 0.016 * k * self.thick
        mid = (hip + knee) * 0.5 + V3(0, 0, 0.01 * k)
        f = S.chain([hip, mid, knee, (knee + foot) * 0.5, foot, tip], [r, r * 1.05, r * 0.85, r * 0.7, r * 0.45, r * 0.2], k=0.004 * k)
        rng = np.random.default_rng(seed + i)
        th = []
        segs = [(hip, knee), (knee, foot)]
        for j in range(thorns):
            a, b = segs[j % 2]
            t = rng.uniform(0.2, 0.85)
            p = a + (b - a) * t
            n = np.cross(b - a, V3(0, 0, 1))
            n = n / max(np.linalg.norm(n), 1e-9)
            d = n * rng.choice((-1, 1)) * 0.6 + V3(0, 0, 1) * 0.8
            d /= np.linalg.norm(d)
            rr = r * (0.9 if j % 2 == 0 else 0.7)
            th.append(S.capsule(p + d * rr * 0.5, p + d * (rr + 0.03 * k), rr * 0.45, 0.0006 * k))
        return f, th


def spider_centrelines(sp):
    """Polylines for char_bake.seam_unwrap: the body axis (seam on the belly), the legs, the fangs."""
    k = sp.k
    out = [(np.array([sp.body_c + V3(0, -0.12, 0) * k, sp.body_c, sp.abd_c, sp.abd_c + V3(0, sp.abd_r[1] * 1.1, 0)]), (0, 0, 1))]
    for i, (hip, knee, foot, tip) in sp.legs.items():
        mid = (hip + knee) * 0.5 + V3(0, 0, 0.01 * k)
        pts = np.array([hip, mid, knee, (knee + foot) * 0.5, foot, tip])
        out.append(pts)
        out.append(pts * V3(-1, 1, 1))
    for sx in (-1, 1):
        out.append(np.array([sp.body_c + V3(sx * 0.025, -0.08, -0.01) * k, sp.body_c + V3(sx * 0.024, -0.105, -0.03) * k, sp.body_c + V3(sx * 0.016, -0.11, -0.055) * k]))
    return out


def spider_tint(obj, sp, young=(0.85, 1.0, 0.7), glaze=(1.12, 0.86, 0.96), amt=0.5, knees=(1.2, 0.72, 0.66), knee_amt=0.0):
    """Painterly colour variation for bramble spiders: greener young shoots towards the leg tips, a
    purple-red glaze over the top of the abdomen, low-frequency warm/cool patches, and optionally
    a thorn-red accent on the knees and the abdomen's vines (Gorrath)."""
    k = sp.k
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    low = S.noise(31, 4, 5.0 / k)(v)
    t *= (1 + 0.1 * low)[:, None]
    tipness = np.zeros(len(v))
    kneeness = np.zeros(len(v))
    for i, (hip, knee, foot, tip) in sp.legs.items():
        for sx in (-1, 1):
            m = V3(sx, 1, 1)
            a, b_ = knee * m, tip * m
            ab = b_ - a
            u = np.clip(((v - a) @ ab) / max(float(ab @ ab), 1e-9), 0, 1)
            d = np.linalg.norm(v - a - u[:, None] * ab, axis=1)
            near = np.exp(-(d / (0.05 * k)) ** 2)
            tipness = np.maximum(tipness, near * u)
            kneeness = np.maximum(kneeness, np.exp(-(np.linalg.norm(v - a, axis=1) / (0.045 * k)) ** 2))
    t *= 1 - amt * tipness[:, None] * (1 - np.array(young))
    top = np.clip((v[:, 2] - sp.abd_c[2]) / sp.abd_r[2], 0, 1) * np.exp(-np.sum(((v - sp.abd_c) / (sp.abd_r * 1.3)) ** 2, 1))
    t *= 1 - amt * top[:, None] * (1 - np.array(glaze))
    if knee_amt > 0:
        t *= 1 - knee_amt * kneeness[:, None] * (1 - np.array(knees))
        vine = np.clip(S.noise(33, 5, 3.0 / k)(v) - 0.25, 0, 1) * np.exp(-np.sum(((v - sp.abd_c) / (sp.abd_r * 1.25)) ** 2, 1))
        t *= 1 - knee_amt * 1.2 * np.clip(vine, 0, 1)[:, None] * (1 - np.array(knees))
    return t


def gait_ik(sp, period, stride, lift, side_sway=0.0, speed=1.0, ground=0.0, mirror_r=True, fixed=None, pole_z=1.0, active=None):
    """IK targets for a tetrapod gait in place (feet slide back, then lift and swing forward)."""
    groups = {(1, "L"): 0.0, (2, "R"): 0.0, (3, "L"): 0.0, (4, "R"): 0.0,
              (1, "R"): 0.5, (2, "L"): 0.5, (3, "R"): 0.5, (4, "L"): 0.5}

    def fn(f, pose):
        out = []
        for (i, side), ph in groups.items():
            hip, knee, foot, tip = sp.legs[i]
            sx = 1 if side == "L" else -1
            fpos = foot * V3(sx, 1, 1)
            if stride > 0:
                u = (f / period + ph) % 1.0
                if u < 0.5:
                    s = u / 0.5
                    off = (0.5 - s) * stride
                    z = 0
                else:
                    s = (u - 0.5) / 0.5
                    off = (-0.5 + s * s * (3 - 2 * s)) * stride
                    z = lift * math.sin(math.pi * s)
                tgt = fpos + V3(0, -off, z)
            else:
                tgt = fpos.copy()
            if fixed:
                tgt = fixed(i, side, tgt, f)
            if active is not None and not active(f):
                continue
            pole = Vector((sx * 0.3, 0.0, pole_z))
            out.append((f"leg{i}_1.{side}", f"leg{i}_2.{side}", Vector(tgt), pole))
        return out
    return fn


def spider_clips(sp, pre="", big=False):
    """Base set: idle, move, attack, hurt, die."""
    sin, T = math.sin, math.tau
    k = sp.k
    rest = {"body": (0, 0, 0), "abdomen": (0, 0, 0), "fang.L": (0, 0, 0), "body@loc": (0, 0, 0)}
    out = []

    def breathe(period, amp=1.0, fang=True):
        def fn(f, p):
            p = dict(p)
            u = f / period * T
            b = p["body@loc"]
            p["body@loc"] = (b[0], b[1], b[2] + 0.006 * k * amp * sin(u))
            a = p["abdomen"]
            p["abdomen"] = (a[0] + 3 * amp * sin(u - 0.8), a[1], a[2] + 2 * amp * sin(u * 0.5))
            if fang:
                fg = p["fang.L"]
                p["fang.L"] = (fg[0] + 8 * sin(u * 2), fg[1], fg[2])
                p["fang.R"] = (fg[0] + 8 * sin(u * 2), fg[1], fg[2])
            return p
        return fn
    out.append(Clip("idle", 40 if not big else 60, [(0, rest), (40 if not big else 60, rest)], loop=True, base=rest,
                    fn=breathe(40 if not big else 60), ik=gait_ik(sp, 40, 0, 0)))
    per = 16 if not big else 40

    def move_fn(f, p):
        p = dict(p)
        u = f / per * T
        p["body@loc"] = (0.004 * k * sin(u), 0, 0.006 * k * abs(sin(u)))
        p["body"] = (2 * sin(u * 2), 3 * sin(u), 0)
        p["abdomen"] = (3 * sin(u * 2 - 1), -4 * sin(u - 0.6), 0)
        return p
    out.append(Clip("move", per, [(0, rest), (per, rest)], loop=True, base=rest, fn=move_fn,
                    ik=gait_ik(sp, per, 0.09 * k, 0.05 * k)))
    # attack: rear up, strike down with fangs; front legs lift and stab
    rear = merge(rest, {"body": (-24, 0, 0), "body@loc": (0, 0.03 * k, 0.05 * k), "fang.L": (-30, 0, 0)})
    strike = merge(rest, {"body": (18, 0, 0), "body@loc": (0, -0.05 * k, -0.02 * k), "fang.L": (40, 0, 0)})

    def front_lift(f, i, side, tgt, lift_frames):
        a, b, c = lift_frames
        if i == 1:
            if a <= f <= c:
                t = min(1, (f - a) / max(1, b - a)) if f < b else max(0, 1 - (f - b) / max(1, c - b))
                return tgt + V3(0, -0.04 * k * t, 0.13 * k * t * (1 if f < b + 2 else 0.6))
        return tgt
    L = 24 if not big else 40
    lf = (2, 9, 14) if not big else (4, 16, 24)
    out.append(Clip("attack", L, [(0, rest), (lf[1] - 2, rear), (lf[1], rear), (lf[1] + 2, strike), (lf[2], strike), (L, rest)], base=rest,
                    ik=gait_ik(sp, 40, 0, 0, fixed=lambda i, s, t, f: front_lift(f, i, s, t, lf))))
    hurt = merge(rest, {"body": (-16, 8, 12), "abdomen": (14, -10, 0), "body@loc": (0, 0.03 * k, 0.02 * k), "fang.L": (-25, 0, 0)})
    out.append(Clip("hurt", 14 if not big else 20, [(0, rest), (3, hurt), (8, merge(hurt, {"body": (-6, -6, -6)})), (14 if not big else 20, rest)], base=rest,
                    ik=gait_ik(sp, 40, 0, 0)))
    # die: legs curl inward, body drops and rolls onto its back slightly
    def die_ik(f, pose, L=36 if not big else 60):
        import rig_humanoid as RH
        t = min(1, max(0, (f - 6) / (L * 0.5)))
        # curled targets ride with the (rolling, dropping) body so legs stay in their own sectors
        arm = RH.ARM
        rel = arm.pose.bones["body"].matrix @ arm.data.bones["body"].matrix_local.inverted()
        out = []
        for i in range(1, 5):
            for side in ("L", "R"):
                hip, knee, foot, tip = sp.legs[i]
                sx = 1 if side == "L" else -1
                fpos = foot * V3(sx, 1, 1)
                hp = hip * V3(sx, 1, 1)
                d = (fpos - hp) * V3(1, 1, 0)
                d = d / max(np.linalg.norm(d), 1e-9)
                curl = hp + d * 0.14 * k + V3(0, 0, -0.025 * k)     # splayed flat on the ground, radially
                cw = np.array(rel @ Vector(curl))
                tgt = fpos * (1 - t) + cw * t
                up = rel.to_3x3() @ Vector((sx * 0.3, 0, 1))
                out.append((f"leg{i}_1.{side}", f"leg{i}_2.{side}", Vector(tgt), up))
        return out
    Ld = 36 if not big else 60
    dead = merge(rest, {"body": (20, 0, 8), "abdomen": (14, 0, 0), "body@loc": (0, 0, -sp.body_c[2] * 0.6), "fang.L": (-10, 0, 0)})
    out.append(Clip("die", Ld, [(0, rest), (3, hurt), (int(Ld * 0.6), dead), (Ld, dead)], base=rest, ik=die_ik))
    return out
