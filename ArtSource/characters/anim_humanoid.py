"""Shared humanoid clip library (Wren + NPCs). All clips are in place (root never moves), 30 fps.

Conventions (see humanoid.py): spine/neck/head +X bends forward, +Y twists to the character's left,
+Z leans to the character's right. thigh +X swings the leg forward, shin -X bends the knee, foot +X
lifts the toes. upper_arm +X swings the arm forward, +Z raises it sideways (abduct); forearm +X
bends the elbow; hand/fingers/thumb +X curl towards the palm, hand +Z tilts towards the thumb.
Write left-side values: `.R` mirrors automatically as (x, -y, -z).

Root-relative conventions for climbing clips: `hang` and `climb_up` have the root on the ledge
top where Wren ends up standing, 0.25 m behind the ledge edge; while hanging the body is below
and in front of (+Y of) it. `ladder_climb` keeps the body still while hands/feet cycle over rungs
0.3 m apart in front (-Y).
"""
import math

import numpy as np
from mathutils import Vector

from rig_humanoid import Clip, flip, merge, add, sym, lerp_pose

TAU = math.tau


def ss(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------- base poses

STAND = {
    "spine": (2, 0, 0), "chest": (-1, 0, 0), "neck": (3, 0, 0), "head": (-3, 0, 0),
    "shoulder.L": (0, 0, -2),
    "upper_arm.L": (-3, 4, -22), "forearm.L": (14, 0, 0), "hand.L": (6, 0, 4),
    "fingers.L": (24, 0, 0), "thumb.L": (12, 0, 0),
}
FIST = {"fingers.R": (95, 0, 0), "thumb.R": (45, 0, 0)}
FISTS = {"fingers.L": (95, 0, 0), "thumb.L": (45, 0, 0)}
SWORD_GRIP = {"fingers.R": (98, 0, 0), "thumb.R": (55, 0, 0)}
# shield raised in front of the body (shield_hold / shield_walk)
SHIELD_POSE = merge(STAND, {
    "upper_arm.L": (78, 70, -5), "forearm.L": (65, -5, 0), "hand.L": (0, 0, 0), "fingers.L": (90, 0, 0), "thumb.L": (40, 0, 0),
    "spine": (10, 6, 0), "chest": (4, 4, 0), "neck": (-4, -6, 0), "head": (-6, -4, 0),
    "upper_arm.R": (10, 0, 26), "forearm.R": (30, 0, 0), "hand.R": (-10, 30, -15)}, SWORD_GRIP)
# sword drawn, lock-on stance (sword forward/up, shield arm forward)
ALERT = merge(STAND, {
    "hips_loc": (0, 0.0, -0.05), "spine": (6, 14, 0), "chest": (4, 8, 0), "neck": (-2, -10, 0), "head": (-4, -10, 0),
    "upper_arm.R": (32, 0, 14), "forearm.R": (62, 0, 0), "hand.R": (-12, 0, 18),
    "upper_arm.L": (80, 40, 5), "forearm.L": (50, -10, 0), "hand.L": (6, 0, 0),
    "fingers.L": (90, 0, 0), "thumb.L": (40, 0, 0),
}, SWORD_GRIP)


class Feet:
    """IK foot placement helper: rest ankle positions (from the Body) and stance offsets."""

    def __init__(self, body):
        self.b = body
        self.ankle_L = Vector(body.ankle)
        self.ankle_R = Vector((-body.ankle[0], body.ankle[1], body.ankle[2]))
        self.leglen = float(np.linalg.norm(body.hipj - body.knee) + np.linalg.norm(body.knee - body.ankle))

    def planted(self, dl=(0, 0, 0), dr=(0, 0, 0), pl=0.0, pr=0.0):
        return {"L": (self.ankle_L + Vector(dl), pl), "R": (self.ankle_R + Vector(dr), pr)}


def static_feet(feet, dl=(0, 0, 0), dr=(0, 0, 0), pl=0.0, pr=0.0):
    return lambda f, pose: feet.planted(dl, dr, pl, pr)


# ----------------------------------------------------------------------------- locomotion

def locomotion(name, feet, L, stride, lift, bob, lean, arm_swing, direction=(0, -1), stance=0.6,
               run=False, base=None, drop=0.02, twist=6.0, elbow=16.0, upper=None, arms_fixed=False, side_step=False, hips_lean=0.0):
    base = base or STAND
    d = Vector((direction[0], direction[1], 0))

    def foot(u, side):
        sx = 1 if side == "L" else -1
        rest = feet.ankle_L if side == "L" else feet.ankle_R
        if u < stance:
            s = u / stance
            off = (0.5 - s) * stride           # front -> back during stance
            z = 0.0
            pitch = 0.0
            if s < 0.15:
                pitch = 14 * (1 - s / 0.15) * (1 if not side_step else 0.3)
            if s > 0.7:
                k = (s - 0.7) / 0.3
                pitch = -28 * k * (1.3 if run else 1.0)
                z = 0.07 * math.sin(math.radians(-pitch))
        else:
            s = (u - stance) / (1 - stance)
            off = (-0.5 + ss(s)) * stride
            z = lift * math.sin(math.pi * min(1, s * 1.1)) ** 1.2
            pitch = -28 * (1 - ss(s * 2.5)) * (1.3 if run else 1.0) + 16 * ss((s - 0.6) / 0.4)
            if side_step:
                pitch *= 0.4
        pos = rest + d * off + Vector((0, 0, z))
        if side_step:
            pos.x += 0.015 * sx
        return (pos, pitch, (sx * 0.05, -1, 0.1))

    def fn(f, pose):
        u = f / L
        uL, uR = u % 1.0, (u + 0.5) % 1.0
        p = dict(pose)
        # hips bob: lowest just after each contact
        c = math.cos(TAU * (2 * u - 2 * stance * 0.25)) if not run else math.cos(TAU * (2 * u - 0.15))
        hz = -drop - bob * (0.5 - 0.5 * c)
        sway = 0.012 * math.sin(TAU * (u - 0.1)) * (0.4 if run else 1.0)
        fwd = 0.0
        p["hips_loc"] = (sway, fwd, hz)
        tw = twist * math.cos(TAU * u)           # pelvis turns with the forward leg
        p["hips"] = (lean * 0.3 + hips_lean, tw * (1 if not side_step else 0.2), 3 * math.sin(TAU * u) * (0.5 if run else 1))
        p["spine"] = (pose["spine"][0] + lean * 0.4, -tw * 0.6, pose["spine"][2])
        p["chest"] = (pose["chest"][0] + lean * 0.3 + 1.5 * math.cos(TAU * 2 * u), -tw * 0.7, -1.5 * math.sin(TAU * u))
        p["neck"] = (pose["neck"][0] - lean * 0.4, tw * 0.3, 0)
        p["head"] = (pose["head"][0] - lean * 0.3 - 1.5 * math.cos(TAU * 2 * u + 0.6), tw * 0.2, 1.0 * math.sin(TAU * u))
        if not arms_fixed:
            # counter swing, the forearm lags slightly (overlap)
            for side, ph in (("L", 0.5), ("R", 0.0)):
                sgn = 1 if side == "L" else -1
                sw = math.cos(TAU * (u + ph))
                sw2 = math.cos(TAU * (u + ph) - 0.5)
                ua = pose.get(f"upper_arm.{side}", (0, 0, 0))
                fa = pose.get(f"forearm.{side}", (0, 0, 0))
                p[f"upper_arm.{side}"] = (ua[0] + arm_swing * sw, ua[1], ua[2])
                p[f"forearm.{side}"] = (fa[0] + elbow * (0.5 + 0.5 * sw2), fa[1], fa[2])
        if upper:
            p = upper(f, p)
        return p

    def feet_fn(f, pose):
        u = f / L
        return {"L": foot(u % 1.0, "L"), "R": foot((u + 0.5) % 1.0, "R")}

    return Clip(name, L, [(0, base)], loop=True, fn=fn, feet=feet_fn, base=base)


# ----------------------------------------------------------------------------- helper for keyed clips

def keyed(name, L, keys, base=STAND, loop=False, feet=None, fn=None, hands=None):
    return Clip(name, L, [(f, p) for f, p in keys], loop=loop, base=base, feet=feet, fn=fn, hands=hands)


def breathe(amount=1.0, period=60, sway=0.0):
    def fn(f, p):
        p = dict(p)
        s = math.sin(TAU * f / period)
        c = math.cos(TAU * f / period)
        def addc(k, v):
            o = p.get(k, (0, 0, 0))
            p[k] = (o[0] + v[0], o[1] + v[1], o[2] + v[2])
        addc("chest", (-1.6 * s * amount, 0, 0))
        addc("spine", (0.6 * s * amount, 0, 0))
        addc("neck", (1.0 * s * amount, 0, 0))
        addc("head", (0.6 * c * amount, 0.8 * sway * c, 0))
        for sd, sg in (("L", 1), ("R", -1)):
            addc(f"shoulder.{sd}", (0, 0, 1.5 * s * amount * sg))
            addc(f"upper_arm.{sd}", (0.8 * c * amount, 0, -0.8 * s * amount * sg))
        hl = p.get("hips_loc", (0, 0, 0))
        p["hips_loc"] = (hl[0] + 0.006 * sway * math.sin(TAU * f / (period * 2) * 2), hl[1], hl[2] - 0.003 * (1 + s) * amount)
        return p
    return fn


def chain_fns(*fns):
    def fn(f, p):
        for g in fns:
            if g:
                p = g(f, p)
        return p
    return fn


# ----------------------------------------------------------------------------- the library

def hero_clips(body):
    F = Feet(body)
    feet_idle = static_feet(F, (0.0, -0.01, 0), (0.0, 0.02, 0), 0, 0)
    feet_wide = static_feet(F, (0.05, -0.08, 0), (-0.04, 0.1, 0), 0, 0)
    clips = []
    A = clips.append

    # --- idle: weight on the right leg, gentle breathing, a look around
    idle_base = merge(STAND, {"hips_loc": (-0.012, 0, -0.012), "hips": (0, -3, 2.5), "spine": (2, 2, -2), "chest": (-1, 2, -1),
                               "head": (-3, -3, 1.5)})
    A(keyed("idle", 60, [(0, idle_base), (30, merge(idle_base, {"head": (-1, 3, 0), "neck": (4, 2, 0)})), (60, idle_base)],
            loop=True, feet=feet_idle, fn=breathe(1.0, 60, 1.0)))
    # --- idle_alert: lock-on stance, bouncing slightly
    A(keyed("idle_alert", 40, [(0, ALERT), (20, merge(ALERT, {"hips_loc": (0, 0, -0.065), "spine": (8, 14, 0)})), (40, ALERT)],
            loop=True, feet=feet_wide, base=ALERT, fn=breathe(0.8, 40)))

    # --- locomotion
    # the right hand turns the blade (when drawn) outwards and up, clear of the legs
    blade_out = {"hand.R": (0, 55, -28), "upper_arm.R": (-3, -4, 15)}
    A(locomotion("walk", F, 32, 0.46, 0.07, 0.022, 4, 22, stance=0.6, base=merge(STAND, blade_out)))
    run_base = merge(STAND, {"upper_arm.L": (0, 6, -26), "forearm.L": (78, 0, 0), "hand.L": (0, 0, 0)}, FIST, FISTS, blade_out)
    A(locomotion("run", F, 20, 0.95, 0.17, 0.045, 14, 46, stance=0.38, run=True, base=run_base, drop=0.05, twist=10, elbow=14))
    A(locomotion("walk_back", F, 32, 0.34, 0.06, 0.018, -3, 14, direction=(0, 1), stance=0.62, base=merge(STAND, blade_out)))
    strafe_base = merge(ALERT, {"spine": (6, 8, 0), "neck": (-2, -4, 0), "head": (-4, -4, 0)})
    A(locomotion("strafe_left", F, 24, 0.32, 0.07, 0.02, 2, 0, direction=(1, 0), stance=0.55, base=strafe_base,
                 drop=0.05, twist=0, arms_fixed=True, side_step=True))
    A(locomotion("strafe_right", F, 24, 0.32, 0.07, 0.02, 2, 0, direction=(-1, 0), stance=0.55, base=strafe_base,
                 drop=0.05, twist=0, arms_fixed=True, side_step=True))
    shield_pose = SHIELD_POSE
    shield_walk_pose = merge(SHIELD_POSE, {"upper_arm.L": (86, 70, -5)})      # a touch higher: clears the belt while walking
    A(locomotion("shield_walk", F, 32, 0.3, 0.05, 0.015, 6, 0, stance=0.62, base=shield_walk_pose, drop=0.06,
                 twist=2, arms_fixed=True))

    # --- shield
    A(keyed("shield_hold", 30, [(0, merge(shield_pose, {"hips_loc": (0, 0, -0.07)})), (15, merge(shield_pose, {"hips_loc": (0, 0, -0.078), "spine": (11, 6, 0)})),
                                (30, merge(shield_pose, {"hips_loc": (0, 0, -0.07)}))], loop=True, base=shield_pose, feet=feet_wide))
    sh = merge(shield_pose, {"hips_loc": (0, 0, -0.07)})
    A(keyed("shield_hit", 12, [(0, sh), (2, merge(sh, {"hips_loc": (0, 0.05, -0.08), "spine": (-4, 6, 0), "chest": (-6, 4, 0),
                                                        "head": (4, -4, 0)})),
                               (6, merge(sh, {"hips_loc": (0, 0.02, -0.075), "spine": (6, 6, 0)})), (12, sh)],
            base=shield_pose, feet=feet_wide))

    # --- roll (forward somersault, in place)
    tuck = merge(STAND, {"spine": (40, 0, 0), "chest": (30, 0, 0), "neck": (30, 0, 0), "head": (10, 0, 0),
                         "upper_arm.L": (70, 0, -20), "forearm.L": (110, 0, 0), "hand.L": (20, 0, 0)}, FIST, FISTS)
    def roll_fn(f, p):
        p = dict(p)
        t = f / 20
        k = ss((t - 0.12) / 0.7)
        ang = 360 * k
        hips = p.get("hips", (0, 0, 0))
        p["hips"] = (hips[0] + ang, hips[1], hips[2])
        # hips centre path: drop to a ball, rotate about the ball centre
        rc = 0.5
        hz = 0.78
        tuck_amt = math.sin(math.pi * min(1, max(0, (t - 0.05) / 0.9)))
        a = math.radians(ang)
        # offset of the hips joint from the ball centre rotates with the body
        off = 0.14
        ball_z = hz - (hz - rc) * tuck_amt
        p["hips_loc"] = (0, -off * math.sin(a) * tuck_amt, (ball_z - hz) - off * (1 - math.cos(a)) * tuck_amt * 0.3)
        return p
    leg_tuck = {"thigh.L": (95, 0, -6), "shin.L": (-130, 0, 0), "foot.L": (20, 0, 0)}
    A(keyed("roll", 20, [(0, merge(STAND, {"hips_loc": (0, 0, -0.06), "spine": (20, 0, 0)})), (3, merge(tuck, {"thigh.L": (60, 0, -4), "shin.L": (-80, 0, 0)})),
                         (6, merge(tuck, leg_tuck)), (14, merge(tuck, leg_tuck)), (17, merge(STAND, {"spine": (25, 0, 0), "thigh.L": (60, 0, 0), "shin.L": (-90, 0, 0), "foot.L": (20, 0, 0)})),
                         (20, merge(STAND, {"spine": (6, 0, 0)}))], fn=roll_fn))

    # --- jump / fall / land
    crouch = merge(STAND, {"hips_loc": (0, 0.0, -0.14), "spine": (18, 0, 0), "chest": (6, 0, 0), "neck": (-8, 0, 0), "head": (-8, 0, 0),
                           "upper_arm.L": (-30, 0, -26), "forearm.L": (20, 0, 0)})
    air = merge(STAND, {"spine": (-4, 0, 0), "upper_arm.L": (40, 0, 10), "forearm.L": (40, 0, 0),
                        "upper_arm.R": (60, 0, 20), "forearm.R": (30, 0, 0),
                        "thigh.L": (50, 0, -4), "shin.L": (-80, 0, 0), "foot.L": (-20, 0, 0),
                        "thigh.R": (5, 0, 4), "shin.R": (-35, 0, 0), "foot.R": (-25, 0, 0)})
    feet_crouch = lambda f, p: F.planted(pl=0, pr=0)
    def jump_feet(f, p):
        return F.planted() if f <= 4 else None
    A(keyed("jump", 12, [(0, STAND), (3, crouch), (6, merge(STAND, {"spine": (-6, 0, 0), "upper_arm.L": (70, 0, 10), "forearm.L": (30, 0, 0),
                                                                     "foot.L": (-30, 0, 0)})), (12, air)],
            feet=lambda f, p: (F.planted() if f <= 4 else {}), fn=None))
    A(keyed("fall", 16, [(0, air), (8, merge(air, {"upper_arm.L": (30, 0, 30), "upper_arm.R": (50, 0, 35), "thigh.L": (40, 0, -6), "thigh.R": (10, 0, 6)})), (16, air)],
            loop=True))
    land_low = merge(crouch, {"hips_loc": (0, 0, -0.2), "spine": (24, 0, 0), "upper_arm.L": (10, 0, -10)})
    A(keyed("land", 12, [(0, air), (2, land_low), (5, merge(crouch, {"hips_loc": (0, 0, -0.12)})), (12, STAND)],
            feet=lambda f, p: (F.planted() if f >= 2 else {})))

    # --- backflip (in place rotation, the game moves Wren back)
    def flip_fn(f, p):
        p = dict(p)
        t = f / 24
        k = ss((t - 0.15) / 0.65)
        hips = p.get("hips", (0, 0, 0))
        p["hips"] = (hips[0] - 360 * k, hips[1], hips[2])
        lift = math.sin(math.pi * min(1, max(0, (t - 0.12) / 0.75)))
        hl = p.get("hips_loc", (0, 0, 0))
        p["hips_loc"] = (hl[0], hl[1], hl[2] + 0.35 * lift)
        return p
    tuck_b = merge(STAND, {"spine": (30, 0, 0), "chest": (20, 0, 0), "neck": (10, 0, 0), "thigh.L": (100, 0, -8), "shin.L": (-120, 0, 0),
                           "upper_arm.L": (60, 0, -10), "forearm.L": (80, 0, 0)}, FIST, FISTS)
    A(keyed("backflip", 24, [(0, ALERT), (3, merge(crouch, {"upper_arm.L": (-40, 0, -20)})), (6, merge(STAND, {"spine": (-25, 0, 0), "upper_arm.L": (150, 0, 10), "forearm.L": (10, 0, 0)})),
                             (10, tuck_b), (16, tuck_b), (20, merge(crouch, {"hips_loc": (0, 0, -0.16)})), (24, ALERT)],
            fn=flip_fn, feet=lambda f, p: (F.planted((0.04, 0, 0), (-0.04, 0, 0)) if f <= 4 or f >= 21 else {})))

    # --- side hops
    def hop(name, sgn):
        lean = merge(ALERT, {"hips": (0, 0, -10 * sgn), "spine": (4, 10, -6 * sgn)})
        def fn(f, p):
            p = dict(p)
            t = f / 14
            lift = math.sin(math.pi * min(1, max(0, (t - 0.2) / 0.6)))
            hl = p.get("hips_loc", (0, 0, 0))
            p["hips_loc"] = (hl[0], hl[1], hl[2] + 0.14 * lift)
            return p
        def ft(f, pose):
            t = f / 14
            lift = math.sin(math.pi * min(1, max(0, (t - 0.2) / 0.6)))
            return F.planted((0.06 * sgn * lift + 0.04, -0.05, 0.1 * lift), (0.06 * sgn * lift - 0.04, 0.06, 0.1 * lift), -10 * lift, -10 * lift)
        return keyed(name, 14, [(0, ALERT), (3, merge(lean, {"hips_loc": (0, 0, -0.1)})), (7, lean), (11, merge(ALERT, {"hips_loc": (0, 0, -0.1)})), (14, ALERT)],
                     base=ALERT, fn=fn, feet=ft)
    A(hop("sidehop_left", 1))
    A(hop("sidehop_right", -1))

    # --- sword: slashes (anticipation -> fast swing -> follow-through -> recover)
    fw = static_feet(F, (0.04, -0.12, 0), (-0.03, 0.1, 0), 0, 0)
    s1_wind = merge(ALERT, {"hips_loc": (0, 0, -0.07), "hips": (0, 22, 0), "spine": (6, 30, -4), "chest": (2, 18, 0),
                            "upper_arm.R": (20, -30, 70), "forearm.R": (70, 0, 0), "hand.R": (10, 0, 30), "head": (-4, -30, 0), "neck": (0, -14, 0)})
    s1_hit = merge(ALERT, {"hips_loc": (0, 0, -0.09), "hips": (0, -16, 0), "spine": (12, -28, 2), "chest": (6, -20, 0),
                           "upper_arm.R": (70, 30, 20), "forearm.R": (10, 0, 0), "hand.R": (0, 0, -10), "head": (-6, 18, 0), "neck": (0, 12, 0)})
    s1_follow = merge(s1_hit, {"hips": (0, -24, 0), "spine": (14, -36, 4), "upper_arm.R": (40, 50, -10), "forearm.R": (30, 0, 0), "hand.R": (10, 0, -30)})
    A(keyed("slash_1", 16, [(0, ALERT), (3, s1_wind), (5, s1_wind), (7, s1_hit), (10, s1_follow), (16, ALERT)], base=ALERT, feet=fw))
    s2_wind = merge(s1_follow, {"hips_loc": (0, 0, -0.08)})
    s2_hit = merge(ALERT, {"hips_loc": (0, 0, -0.09), "hips": (0, 24, 0), "spine": (10, 34, -4), "chest": (6, 18, 0),
                           "upper_arm.R": (60, -10, 70), "forearm.R": (5, 0, 0), "hand.R": (-10, 0, 20), "head": (-4, -20, 0),
                           "upper_arm.L": (40, 30, 60), "forearm.L": (50, -20, 0)})
    s2_follow = merge(s2_hit, {"hips": (0, 30, 0), "spine": (12, 42, -6), "upper_arm.R": (40, -20, 62), "forearm.R": (25, 0, 0), "upper_arm.L": (30, 20, 70)})
    A(keyed("slash_2", 16, [(0, ALERT), (2, s2_wind), (4, s2_wind), (6, s2_hit), (9, s2_follow), (16, ALERT)], base=ALERT, feet=fw))
    s3_wind = merge(ALERT, {"hips_loc": (0, 0.0, -0.06), "spine": (-14, 10, 0), "chest": (-10, 6, 0), "neck": (-6, 0, 0), "head": (-10, 0, 0),
                            "upper_arm.R": (160, -20, 20), "forearm.R": (50, 0, 0), "hand.R": (-30, 0, 0)})
    s3_hit = merge(ALERT, {"hips_loc": (0, -0.03, -0.2), "spine": (30, 4, 0), "chest": (16, 0, 0), "neck": (-14, 0, 0), "head": (-14, 0, 0),
                           "upper_arm.L": (40, 30, 60), "forearm.L": (50, -20, 0),
                           "upper_arm.R": (70, 0, 10), "forearm.R": (0, 0, 0), "hand.R": (-25, 0, 0)})
    A(keyed("slash_3", 24, [(0, ALERT), (5, s3_wind), (8, merge(s3_wind, {"hips_loc": (0, 0, -0.03), "spine": (-18, 10, 0)})), (10, s3_hit), (16, s3_hit),
                            (24, ALERT)], base=ALERT, feet=static_feet(F, (0.05, -0.2, 0), (-0.04, 0.14, 0), 0, -10)))
    th_wind = merge(ALERT, {"hips_loc": (0, 0.03, -0.07), "hips": (0, 16, 0), "spine": (2, 22, 0), "upper_arm.R": (-20, 0, 42), "forearm.R": (100, 0, 0), "hand.R": (0, 20, -30)})
    th_hit = merge(ALERT, {"hips_loc": (0, -0.08, -0.12), "hips": (0, -12, 0), "spine": (18, -14, 0), "chest": (8, -8, 0),
                           "upper_arm.R": (85, 0, 10), "forearm.R": (5, 0, 0), "hand.R": (0, 0, -75)})
    A(keyed("thrust", 16, [(0, ALERT), (4, th_wind), (6, th_wind), (8, th_hit), (11, th_hit), (16, ALERT)], base=ALERT,
            feet=static_feet(F, (0.05, -0.2, 0), (-0.04, 0.16, 0), 0, -12)))
    def ja_fn(f, p):
        p = dict(p)
        lift = math.sin(math.pi * min(1, max(0, (f - 3) / 12)))
        hl = p.get("hips_loc", (0, 0, 0))
        p["hips_loc"] = (hl[0], hl[1], hl[2] + 0.3 * lift)
        return p
    crouch_guard = merge(crouch, {k: ALERT[k] for k in ALERT if k.endswith(".L") or k.endswith(".R")})
    A(keyed("jump_attack", 24, [(0, ALERT), (3, crouch_guard), (8, merge(s3_wind, {"thigh.L": (60, 0, 0), "shin.L": (-90, 0, 0), "thigh.R": (20, 0, 0), "shin.R": (-60, 0, 0)})),
                                (13, merge(s3_hit, {"thigh.L": (70, 0, 0), "shin.L": (-80, 0, 0)})), (15, merge(s3_hit, {"hips_loc": (0, -0.03, -0.25)})), (20, s3_hit), (24, ALERT)],
            base=ALERT, fn=ja_fn, feet=lambda f, p: (F.planted((0.05, -0.15, 0), (-0.04, 0.12, 0)) if f <= 3 or f >= 15 else {})))
    spin_ch = merge(ALERT, {"hips_loc": (0, 0, -0.13), "hips": (0, 30, 0), "spine": (16, 34, 0), "chest": (6, 14, 0), "head": (-10, -40, 0), "neck": (-4, -20, 0),
                            "upper_arm.R": (-30, 20, 60), "forearm.R": (10, 0, 0), "hand.R": (0, 60, 0)})
    def tremble(f, p):
        p = dict(p)
        j = 0.8 * math.sin(f * 2.7) + 0.5 * math.sin(f * 4.3)
        o = p["hand.R"]
        p["hand.R"] = (o[0] + j, o[1], o[2] + j)
        sp = p["spine"]
        p["spine"] = (sp[0] + 0.4 * math.sin(f * 3.1), sp[1], sp[2])
        return p
    A(keyed("spin_charge", 20, [(0, spin_ch), (10, merge(spin_ch, {"hips_loc": (0, 0, -0.14)})), (20, spin_ch)], base=ALERT, loop=True, fn=tremble,
            feet=static_feet(F, (0.07, -0.12, 0), (-0.07, 0.12, 0), 0, 0)))
    spin_out = merge(ALERT, {"hips_loc": (0, 0, -0.14), "spine": (10, 0, 0), "upper_arm.R": (75, 0, 80), "forearm.R": (5, 0, 0), "hand.R": (0, 0, 10),
                             "upper_arm.L": (45, 20, 50), "forearm.L": (40, -10, 0)})
    def spin_fn(f, p):
        p = dict(p)
        k = ss((f - 3) / 12)
        hips = p.get("hips", (0, 0, 0))
        p["hips"] = (hips[0], hips[1] - 360 * k, hips[2])
        return p
    A(keyed("spin_attack", 24, [(0, spin_ch), (3, spin_ch), (5, merge(spin_out, {"hips": (0, 30, 0)})), (15, merge(spin_out, {"hips": (0, 30, 0)})), (19, merge(spin_out, {"hips": (0, 20, 0), "upper_arm.R": (60, 20, 50)})), (24, ALERT)],
            base=ALERT, fn=spin_fn, feet=lambda f, p: (F.planted((0.07, -0.12, 0), (-0.07, 0.12, 0)) if f <= 3 or f >= 19 else {})))

    # --- damage
    # recoil leans from the hips (the whole torso + the sword on the back move together, so the
    # scabbard tip never swings into the tunic); the neck/head take the snap
    hurt_p = merge(STAND, {"hips_loc": (0, 0.03, -0.05), "hips": (-12, -4, 0), "spine": (-3, -6, 4), "chest": (-3, 0, 0), "neck": (-14, 0, 0), "head": (-14, 10, 0),
                           "upper_arm.L": (30, 0, -10), "forearm.L": (60, 0, 0), "upper_arm.R": (40, 0, 20), "forearm.R": (40, 0, 0)})
    A(keyed("hurt", 14, [(0, STAND), (2, hurt_p), (5, merge(hurt_p, {"spine": (-8, -6, 2)})), (14, STAND)], feet=feet_idle))
    kb_air = merge(hurt_p, {"hips": (-30, 0, 0), "spine": (-20, 0, 0), "thigh.L": (40, 0, 0), "shin.L": (-40, 0, 0), "thigh.R": (60, 0, 0), "shin.R": (-50, 0, 0),
                            "upper_arm.L": (60, 0, 20), "upper_arm.R": (70, 0, 30)})
    kb_down = merge(STAND, {"hips_loc": (0, 0.18, -0.6), "hips": (-28, 0, 0), "spine": (10, 0, 0), "chest": (6, 0, 0), "neck": (16, 0, 0),
                            "thigh.L": (110, 0, -10), "shin.L": (-110, 0, 0), "thigh.R": (80, 0, 10), "shin.R": (-60, 0, 0),
                            "upper_arm.L": (-30, 0, -20), "forearm.L": (20, 0, 0)})
    kb_kneel = merge(STAND, {"hips_loc": (0, 0.05, -0.4), "spine": (25, 0, 0), "thigh.L": (90, 0, 0), "shin.L": (-90, 0, 0), "thigh.R": (10, 0, 0), "shin.R": (-120, 0, 0),
                             "foot.R": (-40, 0, 0), "upper_arm.L": (30, 0, -20), "forearm.L": (40, 0, 0)})
    A(keyed("knockback", 30, [(0, STAND), (2, hurt_p), (6, merge(kb_air, {"hips_loc": (0, 0.15, 0.05)})), (11, kb_down), (16, kb_down), (22, kb_kneel), (30, STAND)]))
    die_down = merge(STAND, {"hips_loc": (0, 0.3, -0.6), "hips": (84, 0, -5), "spine": (-6, 0, 0), "chest": (-4, 0, 0), "neck": (-26, 30, 0), "head": (-14, 36, 0),
                             "upper_arm.L": (120, 10, 30), "forearm.L": (70, 0, 0), "hand.L": (10, 0, 0), "upper_arm.R": (20, 0, 18), "forearm.R": (20, 0, 0),
                             "thigh.L": (-4, 0, -6), "shin.L": (-14, 0, 0), "thigh.R": (6, 0, 8), "shin.R": (-34, 0, 0), "foot.L": (-75, 0, 0), "foot.R": (-70, 0, 0)})
    die_knees = merge(STAND, {"hips_loc": (0, 0.0, -0.42), "spine": (20, 0, 0), "chest": (10, 0, 0), "head": (20, 0, 0), "neck": (10, 0, 0),
                              "thigh.L": (70, 0, 0), "shin.L": (-130, 0, 0), "thigh.R": (60, 0, 0), "shin.R": (-125, 0, 0), "foot.L": (-50, 0, 0), "foot.R": (-50, 0, 0),
                              "upper_arm.L": (10, 0, -30), "forearm.L": (10, 0, 0)})
    die_tip = merge(die_knees, {"hips_loc": (0, 0.05, -0.45), "hips": (35, 0, -3), "spine": (20, 0, 0), "thigh.L": (40, 0, 0), "shin.L": (-100, 0, 0),
                                "thigh.R": (30, 0, 0), "shin.R": (-95, 0, 0), "upper_arm.L": (70, 0, 20), "forearm.L": (30, 0, 0), "upper_arm.R": (60, 0, -10)})
    A(keyed("die", 45, [(0, STAND), (3, hurt_p), (12, die_knees), (18, die_knees), (24, die_tip), (30, die_down), (33, merge(die_down, {"hips_loc": (0, 0.3, -0.58)})), (37, die_down), (45, die_down)]))

    # --- push / pull (loop, small steps)
    push_up = merge(STAND, {"spine": (18, 0, 0), "chest": (10, 0, 0), "neck": (-14, 0, 0), "head": (-12, 0, 0),
                            "upper_arm.L": (70, -10, -8), "forearm.L": (40, 0, 0), "hand.L": (-60, 0, 0), "fingers.L": (5, 0, 0)})
    A(locomotion("push", F, 40, 0.24, 0.05, 0.015, 16, 0, stance=0.7, base=push_up, drop=0.08, twist=3, arms_fixed=True))
    pull_up = merge(STAND, {"spine": (-1, 0, 0), "chest": (-1, 0, 0), "neck": (8, 0, 0), "head": (6, 0, 0),
                            "upper_arm.L": (55, -20, -12), "forearm.L": (30, 0, 0), "hand.L": (0, 0, 0)}, FIST, FISTS)
    A(locomotion("pull", F, 40, 0.22, 0.05, 0.015, -2, 0, direction=(0, 1), stance=0.7, base=pull_up, drop=0.1, twist=3, arms_fixed=True,
                 hips_lean=-14))

    # --- hang / climb_up (root = standing spot on the ledge, see module doc)
    hipz = float(body.hipj[2])
    hang_hips = (0, 0.36, -1.42)
    hang = merge(STAND, {"hips_loc": hang_hips, "spine": (-4, 0, 0), "neck": (-10, 0, 0), "head": (-14, 0, 0),
                         "upper_arm.L": (165, 0, -12), "forearm.L": (8, 0, 0), "hand.L": (-10, 0, 0), "fingers.L": (95, 0, 0), "thumb.L": (30, 0, 0),
                         "thigh.L": (8, 0, -2), "shin.L": (-14, 0, 0), "foot.L": (-30, 0, 0), "thigh.R": (14, 0, 2), "shin.R": (-22, 0, 0), "foot.R": (-30, 0, 0)})
    edge = [Vector((0.14, 0.2, 0.02)), Vector((-0.14, 0.2, 0.02))]
    def hang_hands(f, p):
        return {"L": (edge[0], (0.3, 1, -0.5)), "R": (edge[1], (-0.3, 1, -0.5))}
    A(keyed("hang", 40, [(0, hang), (20, merge(hang, {"thigh.L": (12, 0, -2), "thigh.R": (8, 0, 2), "hips_loc": (0, 0.37, -1.43)})), (40, hang)],
            loop=True, hands=hang_hands))
    pullup = merge(hang, {"hips_loc": (0, 0.3, -0.9), "spine": (8, 0, 0), "neck": (-20, 0, 0), "thigh.L": (40, 0, 0), "shin.L": (-60, 0, 0)})
    knee_up = merge(STAND, {"hips_loc": (0, 0.16, -0.42), "spine": (40, 0, 0), "chest": (10, 0, 0), "neck": (-20, 0, 0), "head": (-10, 0, 0),
                            "thigh.L": (110, 0, 0), "shin.L": (-130, 0, 0), "thigh.R": (20, 0, 0), "shin.R": (-40, 0, 0)})
    def climb_hands(f, p):
        if f <= 18:
            return {"L": (edge[0], (0.3, 1, -0.5)), "R": (edge[1], (-0.3, 1, -0.5))}
        return {}
    def climb_feet(f, p):
        if f >= 18:
            k = ss((f - 18) / 10)
            return F.planted((0, 0.0, 0), (0, 0.18 * (1 - k), 0.0))
        return {}
    A(keyed("climb_up", 34, [(0, hang), (8, pullup), (14, merge(pullup, {"hips_loc": (0, 0.24, -0.62), "spine": (30, 0, 0), "upper_arm.L": (60, 0, -20), "forearm.L": (90, 0, 0)})),
                             (20, knee_up), (27, merge(crouch, {"hips_loc": (0, 0.03, -0.12)})), (34, STAND)],
            hands=climb_hands, feet=climb_feet))

    # --- ladder (in place; hands/feet travel down while gripping)
    def ladder_hands(f, p):
        out = {}
        for side, ph in (("L", 0.0), ("R", 0.5)):
            u = (f / 30 + ph) % 1.0
            sx = 0.14 if side == "L" else -0.14
            if u < 0.5:
                z = 1.56 - 0.6 * (u / 0.5)
                y = -0.24
            else:
                s = (u - 0.5) / 0.5
                z = 0.96 + 0.6 * ss(s)
                y = -0.24 + 0.1 * math.sin(math.pi * s)
            out[side] = (Vector((sx, y, z)), (sx * 2, 1, -0.6))
        return out
    def ladder_feet(f, p):
        out = {}
        for side, ph in (("L", 0.5), ("R", 0.0)):
            u = (f / 30 + ph) % 1.0
            rest = F.ankle_L if side == "L" else F.ankle_R
            if u < 0.5:
                z = 0.45 - 0.6 * (u / 0.5)
                y = -0.12
            else:
                s = (u - 0.5) / 0.5
                z = -0.15 + 0.6 * ss(s)
                y = -0.12 + 0.06 * math.sin(math.pi * s)
            out[side] = (Vector((rest.x, y, z + 0.08)), -10.0, (0, -1, 0.3))
        return out
    lad = merge(STAND, {"hips_loc": (0, 0.06, 0.12), "spine": (6, 0, 0), "neck": (-6, 0, 0), "head": (-10, 0, 0), "fingers.L": (90, 0, 0), "thumb.L": (40, 0, 0)})
    def lad_fn(f, p):
        p = dict(p)
        s = math.sin(TAU * f / 15)
        hl = p["hips_loc"]
        p["hips_loc"] = (0.01 * math.sin(TAU * f / 30), hl[1], hl[2] + 0.015 * s)
        return p
    A(keyed("ladder_climb", 30, [(0, lad), (30, lad)], loop=True, hands=ladder_hands, feet=ladder_feet, fn=lad_fn))

    # --- chest, item get, talk, pipe
    kneel = merge(STAND, {"hips_loc": (0, 0.06, -0.36), "spine": (22, 0, 0), "chest": (8, 0, 0), "neck": (-10, 0, 0), "head": (-6, 0, 0),
                          "thigh.L": (85, 0, -6), "shin.L": (-90, 0, 0), "thigh.R": (5, 0, 0), "shin.R": (-115, 0, 0), "foot.R": (-50, 0, 0)})
    lift_lid = merge(kneel, {"hips_loc": (0, 0.02, -0.25), "spine": (6, 0, 0), "chest": (-4, 0, 0), "neck": (-6, 0, 0), "head": (-10, 0, 0),
                             "upper_arm.L": (110, -20, -10), "forearm.L": (40, 0, 0), "hand.L": (-30, 0, 0)})
    reach = merge(kneel, {"upper_arm.L": (60, -20, -10), "forearm.L": (50, 0, 0), "hand.L": (-20, 0, 0)})
    A(keyed("open_chest", 50, [(0, STAND), (10, kneel), (16, reach), (24, merge(reach, {"spine": (26, 0, 0)})), (34, lift_lid), (42, lift_lid), (50, merge(STAND, {"spine": (4, 0, 0), "head": (6, 0, 0)}))]))
    hold_up = merge(STAND, {"hips_loc": (0, 0, -0.01), "spine": (-6, 0, 0), "chest": (-6, 0, 0), "neck": (-6, 0, 0), "head": (-12, 0, 0),
                            "upper_arm.L": (150, -30, 10), "forearm.L": (40, 0, 0), "hand.L": (-30, 0, -10), "fingers.L": (30, 0, 0)})
    A(keyed("item_get", 50, [(0, STAND), (6, merge(STAND, {"hips_loc": (0, 0, -0.06), "spine": (10, 0, 0), "upper_arm.L": (40, 0, -20), "forearm.L": (90, 0, 0)})),
                             (14, merge(hold_up, {"hips_loc": (0, 0, 0.02)})), (18, hold_up), (30, hold_up), (40, merge(hold_up, {"chest": (-7, 0, 0)})), (50, hold_up)],
            feet=static_feet(F, (0.02, 0, 0), (-0.02, 0, 0))))
    talk_a = merge(idle_base, {"upper_arm.R": (25, 0, 8), "forearm.R": (70, 0, 0), "hand.R": (-20, 0, 0), "fingers.R": (10, 0, 0)})
    talk_b = merge(idle_base, {"upper_arm.R": (35, 0, 14), "forearm.R": (50, 0, 0), "hand.R": (-35, 0, 10), "fingers.R": (5, 0, 0), "head": (2, 6, -3),
                               "upper_arm.L": (20, 0, -26), "forearm.L": (50, 0, 0)})
    A(keyed("talk", 60, [(0, talk_a), (14, talk_b), (28, merge(talk_a, {"head": (-4, -6, 2)})), (44, talk_b), (60, talk_a)], loop=True,
            feet=feet_idle, fn=breathe(0.8, 60)))
    pipe = merge(STAND, {"neck": (6, 0, 0), "head": (6, 0, 0),
                         "upper_arm.L": (40, -30, -10), "forearm.L": (125, 0, 0), "hand.L": (-10, 0, 20), "fingers.L": (30, 0, 0),
                         "upper_arm.R": (25, 20, 10), "forearm.R": (135, 0, 0), "hand.R": (-10, 0, 20), "fingers.R": (30, 0, 0)})
    A(keyed("play_pipe", 40, [(0, pipe), (10, merge(pipe, {"spine": (4, 0, 3), "head": (8, 4, 2)})), (20, merge(pipe, {"spine": (0, 0, 0), "hips_loc": (0, 0, -0.012)})),
                              (30, merge(pipe, {"spine": (4, 0, -3), "head": (8, -4, -2)})), (40, pipe)], loop=True, feet=feet_idle, fn=breathe(0.6, 40)))
    aim = merge(STAND, {"hips_loc": (0, 0, -0.04), "hips": (0, 25, 0), "spine": (4, 20, 0), "chest": (2, 14, 0), "neck": (-4, -30, 0), "head": (-4, -25, 0),
                        "upper_arm.L": (85, -10, 10), "forearm.L": (5, 0, 0), "hand.L": (-10, 0, 20), "fingers.L": (90, 0, 0), "thumb.L": (40, 0, 0),
                        "upper_arm.R": (75, 30, 60), "forearm.R": (140, 0, 0), "hand.R": (0, 0, 0)}, FIST)
    A(keyed("aim", 30, [(0, aim), (15, merge(aim, {"spine": (4, 21, 0), "hips_loc": (0, 0, -0.045)})), (30, aim)], loop=True, feet=feet_wide))
    throw_w = merge(STAND, {"hips_loc": (0, 0.03, -0.05), "hips": (0, 25, 0), "spine": (-10, 30, 0), "upper_arm.R": (150, 20, 40), "forearm.R": (90, 0, 0), "hand.R": (-30, 0, 0),
                            "upper_arm.L": (70, 0, -10), "forearm.L": (20, 0, 0)}, FIST)
    throw_r = merge(STAND, {"hips_loc": (0, -0.05, -0.08), "hips": (0, -15, 0), "spine": (25, -20, 0), "upper_arm.R": (70, 0, 10), "forearm.R": (10, 0, 0), "hand.R": (20, 0, 0),
                            "upper_arm.L": (-10, 0, -30), "forearm.L": (30, 0, 0)})
    A(keyed("throw", 18, [(0, STAND), (5, throw_w), (7, throw_w), (9, throw_r), (12, throw_r), (18, STAND)], feet=feet_wide))

    # --- swim (breaststroke-ish, body pitched forward; hips at the origin)
    sw_a = merge(STAND, {"hips": (75, 0, 0), "spine": (-6, 0, 0), "chest": (-6, 0, 0), "neck": (-30, 0, 0), "head": (-30, 0, 0),
                         "upper_arm.L": (150, 0, -10), "forearm.L": (10, 0, 0), "hand.L": (0, 0, 0), "fingers.L": (5, 0, 0),
                         "thigh.L": (-5, 0, -4), "shin.L": (-10, 0, 0), "foot.L": (-50, 0, 0)})
    sw_b = merge(sw_a, {"upper_arm.L": (90, 0, 50), "forearm.L": (20, 0, 0), "hand.L": (20, 0, -20)})
    sw_c = merge(sw_a, {"upper_arm.L": (40, 0, 10), "forearm.L": (120, 0, 0), "thigh.L": (60, 0, -30), "shin.L": (-110, 0, 0), "foot.L": (10, 0, 0)})
    A(keyed("swim", 40, [(0, sw_a), (12, sw_b), (22, sw_c), (30, merge(sw_a, {"thigh.L": (10, 0, -20), "shin.L": (-20, 0, 0)})), (40, sw_a)], loop=True,
            fn=lambda f, p: {**p, "hips_loc": (0, 0, -0.05 + 0.02 * math.sin(TAU * f / 40))}))

    # --- sheathe / draw (the right hand meets the hilt in socket_sheath, over the right shoulder).
    # draw: the hand is on the hilt at frames 4-6 (move the Wayblade from the Sheath to socket_weapon
    # there), pulls it up and out and swings into the lock-on stance. sheathe: the reverse, the blade
    # is home at frames 11-14 (move it back to the Sheath there).
    reach = merge(STAND, {"upper_arm.R": (150, 40, 30), "forearm.R": (120, 0, 0), "hand.R": (-20, 0, 0), "head": (-4, -10, 0), "spine": (-4, -8, 0),
                          "chest": (-2, -4, 0)}, SWORD_GRIP)
    pull = merge(STAND, {"upper_arm.R": (170, 10, 20), "forearm.R": (40, 0, 0), "hand.R": (-40, 0, 0), "head": (-6, -8, 0), "spine": (-6, -6, 0)}, SWORD_GRIP)
    swing = merge(ALERT, {"upper_arm.R": (95, -10, 40), "forearm.R": (30, 0, 0), "hand.R": (0, 0, -20)})

    def ramp(f, a, b, c, d):
        return ss((f - a) / max(b - a, 1e-6)) * (1 - ss((f - c) / max(d - c, 1e-6)))
    A(Clip("draw", 16, [(0, STAND), (4, merge(reach, {"fingers.R": (30, 0, 0)})), (6, reach), (9, pull), (12, swing), (16, ALERT)],
           feet=feet_idle, base=STAND, grab=lambda f: ("R", "socket_sheath", ramp(f, 1, 4, 6, 9))))
    A(Clip("sheathe", 20, [(0, ALERT), (5, swing), (8, pull), (11, reach), (14, reach), (16, merge(reach, {"fingers.R": (30, 0, 0)})), (20, STAND)],
           feet=feet_idle, base=STAND, grab=lambda f: ("R", "socket_sheath", ramp(f, 8, 11, 14, 17))))

    # --- crouch, sit, wave
    cr = merge(STAND, {"hips_loc": (0, 0.04, -0.34), "spine": (24, 0, 0), "chest": (8, 0, 0), "neck": (-14, 0, 0), "head": (-12, 0, 0),
                       "upper_arm.L": (40, 0, -20), "forearm.L": (60, 0, 0)})
    A(keyed("crouch", 30, [(0, cr), (15, merge(cr, {"hips_loc": (0, 0.04, -0.345), "spine": (25, 0, 0)})), (30, cr)], loop=True,
            feet=static_feet(F, (0.03, -0.04, 0), (-0.03, 0.05, 0), 0, -12)))
    sit = merge(STAND, {"hips_loc": (0, 0.1, -0.68), "hips": (-12, 0, 0), "spine": (16, 0, 0), "chest": (8, 0, 0), "neck": (-4, 0, 0), "head": (-6, 0, 0),
                        "thigh.L": (95, 0, -14), "shin.L": (-115, 0, 0), "foot.L": (10, 0, 0),
                        "upper_arm.L": (30, 0, -14), "forearm.L": (40, 0, 0), "hand.L": (20, 0, 0)})
    A(keyed("sit", 60, [(0, sit), (30, merge(sit, {"head": (-2, 6, 0)})), (60, sit)], loop=True, fn=breathe(0.8, 60)))
    # wave: the arm goes out to the side, the elbow comes up to shoulder height and the hand waves
    # above it (solved against elbow/wrist targets; the right arm never crosses the face)
    hand_open = {"hand.R": (0, 0, 0), "fingers.R": (6, 0, 0), "thumb.R": (6, 0, 0)}
    wave_side = merge(idle_base, {"upper_arm.R": (10, 60, -40), "forearm.R": (90, 0, 0), "head": (-4, -6, 2)}, hand_open)
    wave_a = merge(idle_base, {"upper_arm.R": (90, 75, 0), "forearm.R": (50, 0, 0), "head": (-6, -6, 3)}, hand_open)
    wave_b = merge(idle_base, {"upper_arm.R": (80, 75, -20), "forearm.R": (50, 0, 0), "head": (-6, -6, 3)}, hand_open)
    A(keyed("wave", 40, [(0, idle_base), (5, wave_side), (9, wave_a), (13, wave_b), (17, wave_a), (21, wave_b), (25, wave_a), (29, wave_b),
                         (34, wave_side), (40, idle_base)],
            feet=feet_idle, fn=breathe(0.6, 40)))
    # --- idle life: idle_look and idle_stretch (~3 s each). Both start and end on the exact frame-0
    # pose of `idle` (same base, same feet, a breathing layer whose period divides the length), so the
    # game can blend them in and out of the idle loop at any time.
    import rig_humanoid as RH
    L_IDLE = 90
    shift = merge(STAND, {"hips_loc": (0.012, 0, -0.014), "hips": (0, 3, -2.5), "spine": (2, -2, 2), "chest": (-1, -2, 1),
                          "head": (-3, 3, -1.5), "upper_arm.L": (-3, 4, -24), "upper_arm.R": (-3, -4, 20)})
    A(keyed("idle_look", L_IDLE, [
        (0, idle_base),
        (12, merge(idle_base, {"head": (-2, 26, 2), "neck": (2, 10, 0), "chest": (-1, 5, -1), "spine": (2, 4, -2)})),
        (28, merge(idle_base, {"head": (0, 30, 5), "neck": (3, 12, 0), "chest": (-1, 6, -1), "spine": (2, 4, -2)})),
        (40, merge(idle_base, {"head": (-3, 4, 0), "neck": (3, 2, 0)})),
        (52, merge(shift, {"head": (-4, -18, -2), "neck": (2, -8, 0)})),
        (66, merge(shift, {"head": (-2, -24, -5), "neck": (3, -10, 0)})),
        (78, merge(shift, {"head": (-3, -4, 0)})),
        (L_IDLE, idle_base)], loop=False, feet=feet_idle, fn=breathe(1.0, 45, 1.0)))
    hands_up = merge(idle_base, {"shoulder.L": (0, 0, 6), "upper_arm.L": (20, 0, 10), "forearm.L": (110, 0, 0), "hand.L": (0, 0, 0)}, FISTS, FIST)
    over = merge(idle_base, {"hips_loc": (-0.006, 0.0, -0.004), "spine": (-3, 0, 0), "chest": (-4, 0, 0), "neck": (-8, 0, 0), "head": (-14, 0, 0),
                             "shoulder.L": (0, 0, 8), "upper_arm.L": (30, -20, 125), "forearm.L": (20, 0, 0), "hand.L": (-15, 0, 0)}, FISTS, FIST)
    over_max = merge(over, {"upper_arm.L": (34, -24, 132), "forearm.L": (6, 0, 0), "hand.L": (-25, 0, 0), "fingers.L": (10, 0, 0), "thumb.L": (10, 0, 0),
                            "head": (-17, 0, 3), "spine": (-4, 0, -2)})
    rub = merge(idle_base, {"upper_arm.R": (40, -30, -108), "forearm.R": (100, 0, 0), "hand.R": (-20, 0, 0), "fingers.R": (40, 0, 0),
                            "head": (6, 8, -6), "neck": (4, 4, 0)})
    rub2 = merge(rub, {"upper_arm.R": (44, -26, -112), "forearm.R": (96, 0, 0), "hand.R": (-28, 0, 6), "fingers.R": (55, 0, 0), "head": (8, -6, 8), "neck": (5, -3, 0)})
    roll_sh = merge(idle_base, {"upper_arm.R": (10, -6, 30), "forearm.R": (30, 0, 0), "shoulder.L": (0, 0, 5), "shoulder.R": (0, 0, -5), "head": (-2, 0, 0)})
    head_tgt = Vector((-0.134 * body.hs, 0.012 * body.hs, body.HC[2] + 0.035 * body.hs))

    def rub_hands(f, pose):
        # the right hand ruffles the hair behind the right ear (IK), blended in and out of the keyed arm
        w = ss((f - 40) / 8) * (1 - ss((f - 60) / 10))
        if w <= 1e-3:
            return {}
        fk = RH.ARM.pose.bones["hand.R"].head.copy()
        return {"R": (fk.lerp(head_tgt, w), (-1.0, 0.0, 0.3))}
    A(keyed("idle_stretch", L_IDLE, [
        (0, idle_base), (8, hands_up), (20, over), (32, over_max), (44, rub), (58, rub2), (70, roll_sh),
        (80, merge(idle_base, {"shoulder.L": (0, 0, -4)})), (L_IDLE, idle_base)],
        loop=False, feet=feet_idle, fn=breathe(1.0, 90, 1.0), hands=rub_hands))

    # clips where the sword may be in hand with the arm hanging/crouched: keep the blade turned out
    def blade_clear(c, twist=55.0, tilt=-28.0, out=8.0):
        c0 = c.fn

        def fn(f, p):
            p = c0(f, p) if c0 else p
            p = dict(p)
            h = p.get("hand.R", (0, 0, 0))
            p["hand.R"] = (h[0], h[1] + twist, h[2] + tilt)
            u = p.get("upper_arm.R", (0, 0, 0))
            if u[0] < 80:        # arm below horizontal: -Z swings the right arm out
                p["upper_arm.R"] = (u[0], u[1], u[2] - out)
            return p
        c.fn = fn
    for c in clips:
        if c.name in ("jump", "fall", "land", "roll", "backflip", "knockback", "hurt"):
            blade_clear(c)
    return clips


STAFF_HOLD = {"upper_arm.R": (38, 10, 10), "forearm.R": (62, 0, 0), "hand.R": (-20, 0, 10), "fingers.R": (95, 0, 0), "thumb.R": (45, 0, 0)}
SHOULDER_HOLD = {"upper_arm.R": (30, -60, 30), "forearm.R": (115, 0, 0), "hand.R": (-80, 0, 20), "fingers.R": (95, 0, 0), "thumb.R": (45, 0, 0)}


def npc_clips(body, personality, style=None):
    """Shared NPC set: idle, idle_2, talk, walk, wave + one personality loop."""
    style = style or {}
    F = Feet(body)
    hero = {c.name: c for c in hero_clips(body)}
    out = [hero["idle"], hero["talk"], hero["wave"]]
    sl = style.get("stoop", 0.0)
    idle2_base = merge(STAND, {"hips_loc": (0.01, 0, -0.01), "hips": (0, 4, -2), "spine": (3 + sl, -4, 2), "chest": (0, -2, 0),
                                "upper_arm.L": (-8, 10, -38), "forearm.L": (30, 0, 0), "upper_arm.R": (-8, -10, 38), "forearm.R": (30, 0, 0),
                                "hand.L": (20, 0, 0), "hand.R": (20, 0, 0)})
    P = body.P
    back_y = float(body.waist[1]) + 0.068 * P["sx"] + 0.07 * P["belly"] + 0.075 + 0.02 * P["girth"] + style.get("back_extra", 0.0)
    hz = float(body.waist[2]) - 0.07

    def behind_back(f, pose):
        # hands meet behind the lower back, elbows out and back
        out = {"L": (Vector((0.045, back_y, hz)), (1.0, 0.6, -0.3)), "R": (Vector((-0.045, back_y, hz)), (-1.0, 0.6, -0.3))}
        if style.get("hold_R"):          # the right hand keeps its prop; only the left goes behind
            out.pop("R")
        return out
    idle2_base = merge(idle2_base, {"hand.L": (10, 0, 30), "fingers.L": (50, 0, 0)})
    out.append(keyed("idle_2", 80, [(0, idle2_base), (20, merge(idle2_base, {"head": (-6, 18, 0), "neck": (0, 10, 0)})), (40, merge(idle2_base, {"head": (4, 0, 0)})),
                                    (60, merge(idle2_base, {"head": (-4, -16, 0), "neck": (0, -8, 0)})), (80, idle2_base)], loop=True,
                     feet=static_feet(F, (0.0, 0.02, 0), (0.0, -0.01, 0)), fn=breathe(1.0, 40), hands=behind_back))
    out.append(locomotion("walk", F, 36, 0.4 * style.get("stride", 1.0), 0.06, 0.018, 3 + sl, 18, stance=0.62))
    out.append(personality(body, F))
    hold = style.get("hold_R")
    if hold:
        # the right hand keeps holding its prop in every clip except the personality loop; wave with the left
        wv = [c for c in out if c.name == "wave"][0]
        wv.keys = [(f, flip(p)) for f, p in wv.keys]
        wv.base = flip(wv.base)
        for c in out:
            if c.name == out[-1].name:
                continue
            c0 = c.fn
            def held(f, p, c0=c0):
                p = c0(f, p) if c0 else p
                p = dict(p)
                p.update(hold)
                return p
            c.fn = held
    ao = style.get("arm_out", 0.0)
    aol = style.get("arm_out_L", 0.0)
    for c in out:
        if ao or aol:
            c0 = c.fn

            def arms_out(f, p, c0=c0):
                # bulkier bodies: arms hang a little further out so they clear hips, belly and thighs
                p = c0(f, p) if c0 else p
                p = dict(p)
                for k, sg, extra in (("upper_arm.L", 1, aol), ("upper_arm.R", -1, 0.0)):
                    o = p.get(k, (0, 0, 0))
                    p[k] = (o[0], o[1], o[2] + sg * (ao + extra))
                return p
            c.fn = arms_out
        if sl:
            c0 = c.fn
            def stoop(f, p, c0=c0):
                p = c0(f, p) if c0 else p
                p = dict(p)
                for k, v in (("spine", (sl * 0.5, 0, 0)), ("chest", (sl * 0.5, 0, 0)), ("neck", (-sl * 0.4, 0, 0)), ("head", (-sl * 0.4, 0, 0))):
                    o = p.get(k, (0, 0, 0))
                    p[k] = (o[0] + v[0], o[1], o[2])
                return p
            c.fn = stoop
    return out


def clips_for(mod, body):
    if hasattr(mod, "clips"):
        return mod.clips(body)
    return hero_clips(body)


# ----------------------------------------------------------------------------- NPC personality loops

def staff_idle(body, F):
    """Ysolde: both hands resting on the staff (held in the right hand), slow sway and nods."""
    lean = merge(STAND, {"spine": (8, -6, 0), "chest": (4, -4, 0), "neck": (4, 0, 0), "head": (-2, 6, 0),
                         "upper_arm.R": (38, 10, 10), "forearm.R": (62, 0, 0), "hand.R": (-20, 0, 10), "fingers.R": (95, 0, 0), "thumb.R": (45, 0, 0),
                         "upper_arm.L!": (40, -20, 2), "forearm.L!": (70, 0, 0), "hand.L!": (-30, 0, -10), "fingers.L!": (60, 0, 0),
                         "hips_loc": (-0.01, 0, -0.01)})
    return keyed("staff_idle", 90, [(0, lean), (30, merge(lean, {"head": (4, 2, 0), "neck": (8, 0, 0)})), (60, merge(lean, {"head": (-4, 10, 2)})), (90, lean)],
                 base=lean, loop=True, feet=static_feet(F, (0.0, -0.02, 0), (0.0, 0.02, 0)), fn=breathe(1.0, 45))


def wipe_counter(body, F):
    """Pell: leaning forward, right hand wiping circles on a counter in front (counter ~0.95 m)."""
    lean = merge(STAND, {"spine": (14, 0, 0), "chest": (6, 0, 0), "neck": (-6, 0, 0), "head": (-6, 0, 0),
                         "upper_arm.L!": (35, 0, -20), "forearm.L!": (70, 0, 0), "hand.L!": (-40, 0, 0), "fingers.L!": (10, 0, 0)})
    def fn(f, p):
        p = dict(p)
        u = f / 40 * TAU
        p["upper_arm.R"] = (45 + 10 * math.sin(u), -10 + 14 * math.cos(u), 20 + 8 * math.cos(u))
        p["forearm.R"] = (50 - 12 * math.sin(u), 0, 0)
        p["hand.R"] = (-35, 0, 0)
        p["fingers.R"] = (20, 0, 0)
        sp = p["spine"]
        p["spine"] = (sp[0], sp[1] - 3 * math.cos(u), sp[2])
        return p
    return keyed("wipe_counter", 40, [(0, lean), (40, lean)], base=lean, loop=True, feet=static_feet(F, (0.02, -0.04, 0), (-0.02, 0.04, 0)), fn=fn)


def chop(body, F):
    """Bram: two-handed axe chop on a log in front (axe in socket_weapon); the left hand holds the
    haft below the right one (IK onto the posed socket every frame)."""
    import rig_humanoid as RH
    ready = merge(STAND, {"hips_loc": (0, 0, -0.05), "spine": (14, 0, 0), "upper_arm.R": (40, 0, 10), "forearm.R": (40, 0, 0), "hand.R": (-20, 0, 0),
                          "upper_arm.L!": (50, -30, 0), "forearm.L!": (50, 0, 0), "hand.L!": (-20, 0, 0), "fingers.L!": (95, 0, 0), "thumb.L!": (45, 0, 0)}, SWORD_GRIP)
    up = merge(ready, {"hips_loc": (0, 0.02, -0.02), "spine": (-12, 0, 0), "chest": (-6, 0, 0), "head": (-2, 0, 0),
                       "upper_arm.R": (148, -10, 6), "forearm.R": (70, 0, 0), "hand.R": (-40, 0, 0),
                       "upper_arm.L!": (160, 10, -10), "forearm.L!": (70, 0, 0)})
    hit = merge(ready, {"hips_loc": (0, -0.03, -0.14), "spine": (38, 0, 0), "chest": (14, 0, 0), "head": (-16, 0, 0),
                        "upper_arm.R": (70, 0, 10), "forearm.R": (5, 0, 0), "hand.R": (-30, 0, 0),
                        "upper_arm.L!": (75, -20, 5), "forearm.L!": (15, 0, 0)})

    def left_on_haft(f, pose):
        sock = RH.ARM.pose.bones["socket_weapon"].matrix
        tgt = sock.translation + sock.col[1].xyz * -0.17 - sock.col[2].xyz * 0.0
        return {"L": (tgt, (0.5, 0.2, -0.8))}
    return keyed("chop", 50, [(0, ready), (14, up), (20, up), (24, hit), (32, hit), (42, merge(ready, {"spine": (20, 0, 0)})), (50, ready)], base=ready, loop=True,
                 feet=static_feet(F, (0.05, -0.08, 0), (-0.05, 0.1, 0)), hands=left_on_haft)


def sweep(body, F):
    """Lia: sweeping the floor (both hands as if on a broom, side to side)."""
    base = merge(STAND, {"spine": (16, 0, 0), "chest": (4, 0, 0), "head": (-10, 0, 0), "hips_loc": (0, 0, -0.03),
                         "upper_arm.R": (40, 0, 10), "forearm.R": (60, 0, 0), "hand.R": (-10, 0, 0), "fingers.R": (90, 0, 0), "thumb.R": (40, 0, 0),
                         "upper_arm.L!": (30, -20, -5), "forearm.L!": (40, 0, 0), "fingers.L!": (90, 0, 0)})
    def fn(f, p):
        p = dict(p)
        u = f / 40 * TAU
        s = math.sin(u)
        sp = p["spine"]
        p["spine"] = (sp[0] + 3 * abs(s), -14 * s, sp[2])
        p["hips"] = (0, 6 * s, 0)
        ua = p["upper_arm.R"]
        p["upper_arm.R"] = (ua[0] + 10 * s, ua[1], ua[2])
        ul = p["upper_arm.L"]
        p["upper_arm.L"] = (ul[0] - 8 * s, ul[1], ul[2])
        return p
    return keyed("sweep", 40, [(0, base), (40, base)], base=base, loop=True, feet=static_feet(F, (0.04, -0.06, 0), (-0.04, 0.08, 0)), fn=fn)


def swing_practice(body, F):
    """Kit: cocky practice swings with the wooden sword (socket_weapon)."""
    hero = {c.name: c for c in hero_clips(body)}
    s1, s2 = hero["slash_1"], hero["slash_2"]
    keys = [(f, p) for f, p in s1.keys] + [(16 + f, p) for f, p in s2.keys[1:]]
    keys.append((44, ALERT))
    return Clip("swing_practice", 44, keys, loop=True, base=ALERT, feet=s1.feet)


def play_pipe_npc(body, F):
    return {c.name: c for c in hero_clips(body)}["play_pipe"]
