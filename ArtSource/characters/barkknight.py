"""Barkknight: mini-boss, a living armoured tree-stump warrior with a stone axe and bark shield.

Humanoid bone names (shared skeleton). Axe and shield are part of the mesh (rigid on hand.R /
forearm.L). Clips: idle, move, attack, hurt, die, block (loop), heavy_attack, stagger.
"""
import math

import numpy as np

import anim_humanoid as A
import char_core as C
import char_sdf as S
import humanoid as Hm
from anim_humanoid import keyed, locomotion, merge, static_feet, Feet
from humanoid import V3, norm

KIND = "creature"
ID = "Barkknight"
TEX = 2048
CAM = (1.0, 4.6)
GLOW = ["eye_glow"]
SIGMA = 0.03

P = dict(Hm.WREN, name="Barkknight", H=2.0, head_h=0.3, sz=1.18, sx=1.5, girth=2.3, chest=1.3, belly=0.5, hips=1.3,
         leg=0.8, hand=1.45, foot=1.4, arm=0.86, neck=0.4)
BODY = Hm.Body(P)

MATS = {
    "bark": dict(base="#5e4630", pattern="bark", pscale=14, dark="#24180e", pamt=0.6, rough=0.85),
    "bark_plate": dict(base="#7a5a3a", pattern="bark", pscale=20, dark="#3a2818", pamt=0.5, rough=0.8),
    "heartwood": dict(base="#b08a58", pattern="wood", pscale=8, dark="#6a4a28", pamt=0.4, rough=0.7),
    "moss": dict(base="#4e6e28", var="#2e4a18", var_amt=0.6, noise=30, rough=0.95),
    "stone": dict(base="#7a7a72", var="#4a4a46", var_amt=0.6, noise=14, rough=0.8),
    "vine": dict(base="#3e5a22", var="#26381a", var_amt=0.4, rough=0.7),
    "eye_glow": dict(base="#ffe070", emit="#ffc840", emit_strength=5.0, rough=0.2),
    "visor": dict(base="#140c08", rough=0.9),
}


def skeleton():
    return Hm.skeleton(BODY)


def _bone(sp, name):
    return [s for s in sp if s.name == name][0]


def build(mats):
    b = BODY
    parts = []
    nz = S.noise(6, 6, 18.0)
    bark_disp = lambda p: 0.008 * np.abs(np.sin(np.arctan2(p[:, 0], p[:, 1]) * 14 + nz(p) * 1.5)) - 0.004
    torso = Hm.torso_field(b)
    barrel = S.union(torso, S.capsule(b.pelvis + V3(0, 0, -0.05), b.neck_base + V3(0, 0, -0.04), 0.2), k=0.08)
    barrel = S.displace(barrel, bark_disp)
    arms = S.mirror_x(S.displace(Hm.arm_field(b), lambda p: 0.004 * nz(p * 2)))
    legs = S.mirror_x(S.union(Hm.leg_field(b), Hm.foot_field(b, extra=0.01, boot=True), k=0.04))
    legs = S.displace(legs, lambda p: 0.005 * nz(p * 2))
    # roots spreading over the feet
    roots = S.mirror_x(S.union(*[S.chain([b.ankle + V3(0, 0, 0.05), b.ankle + V3(dx, -0.08, -0.04), b.ankle + V3(dx * 1.8, -0.16, -0.075)], [0.03, 0.02, 0.006])
                                 for dx in (-0.04, 0.0, 0.05)], k=0.01))
    # pauldrons and plates (bark shells)
    paul = S.mirror_x(S.intersect(S.shell(S.ellipsoid(b.shoulder + V3(0.02, 0, 0.03), (0.13, 0.13, 0.1)), 0.015),
                                  S.halfspace(b.shoulder + V3(0, 0, -0.03), (0, 0, -1)), k=0.01))
    belt = Hm.band(barrel, b.waist[2] - 0.06, b.waist[2] - 0.0, 0.012, 0.006)
    moss = S.intersect(S.offset(barrel, 0.006), S.union(S.sphere(b.shoulder * V3(-1, 1, 1) + V3(0, 0, 0.1), 0.12),
                                                        S.sphere(b.chest + V3(0.08, -0.12, 0.1), 0.08)), k=0.01)
    moss = S.displace(moss, lambda p: 0.006 * nz(p * 4))
    body = S.union(S.union(barrel, arms, legs, k=0.05), roots, paul, belt, moss, k=0.01)
    hand_zone = S.mirror_x(S.intersect(S.halfspace(b.wrist - b.armdir * 0.005, -b.armdir), S.sphere(b.wrist + b.armdir * 0.06, 0.14)))
    body = S.subtract(body, hand_zone)
    reg = [("moss", S.offset(moss, 0.002)), ("bark_plate", S.union(S.offset(paul, 0.002), S.offset(belt, 0.002)))]
    o = C.build_part(C.Part("body", body, (-0.75, -0.45, -0.02), (0.75, 0.42, b.neck_base[2] + 0.1), "bark", step=0.005, regions=reg, tris=8000), mats)
    parts.append((o, "env", None, 0))
    # hands: big blocky three-finger mitts
    hand, thumb = Hm.hand_field(b, curl=0.9, mitten=True)
    hf = S.displace(S.union(hand, thumb, S.capsule(b.wrist - b.armdir * 0.04, b.wrist + b.armdir * 0.02, 0.05, 0.048), k=0.02), lambda p: 0.003 * nz(p * 3))
    lo, hi = np.minimum(b.wrist, b.fingertip) - 0.1, np.maximum(b.wrist, b.fingertip) + 0.1
    hl = C.build_part(C.Part("handL", hf, lo, hi, "bark", step=0.0025, tris=900), mats)
    parts.append((hl, "env", ["hand.L", "fingers.L", "thumb.L", "forearm.L"], 0))
    import wren
    hr = wren.mirror_object(hl, "handR")
    parts.append((hr, "env", ["hand.R", "fingers.R", "thumb.R", "forearm.R"], 0))
    # head: a stump helm with a visor slit, two glowing eyes, moss and a sprouting twig
    HC = b.HC
    helm = S.displace(S.union(S.capsule(HC + V3(0, 0, -0.1), HC + V3(0, 0, 0.06), 0.13, 0.12), S.ellipsoid(HC + V3(0, 0, 0.08), (0.125, 0.12, 0.05)), k=0.03), bark_disp)
    rings = S.intersect(S.offset(helm, 0.002), S.halfspace(HC + V3(0, 0, 0.11), (0, 0, -1)), k=0.004)   # cut top shows rings
    visor = S.rbox(HC + V3(0, -0.13, 0.0), (0.09, 0.05, 0.018), 0.01)
    eyes = [S.sphere(HC + V3(s * 0.045, -0.1, 0.0), 0.017) for s in (-1, 1)]
    twig = S.chain([HC + V3(0.05, 0.02, 0.12), HC + V3(0.08, 0.03, 0.2), HC + V3(0.12, 0.02, 0.25)], [0.012, 0.008, 0.004])
    leaves = [S.ellipsoid(HC + V3(0.12, 0.02, 0.26), (0.03, 0.012, 0.005), rot=(0, -30, 20)), S.ellipsoid(HC + V3(0.09, 0.05, 0.22), (0.025, 0.01, 0.005), rot=(30, 0, 60))]
    moss_h = S.displace(S.intersect(S.offset(helm, 0.005), S.halfspace(HC + V3(0, 0, 0.08), (0, 0, -1)), S.sphere(HC + V3(-0.06, 0.03, 0.12), 0.09), k=0.006), lambda p: 0.005 * nz(p * 4))
    head = S.union(S.subtract(helm, visor, k=0.006), *eyes, twig, *leaves, moss_h)
    reg = [("eye_glow", S.offset(S.union(*eyes), 0.0015)), ("visor", S.offset(visor, 0.004)), ("heartwood", lambda p: (HC[2] + 0.108) - p[:, 2] + 0 * p[:, 0]),
           ("moss", S.offset(S.union(moss_h, *leaves), 0.002)), ("bark_plate", S.offset(twig, 0.001))]
    o = C.build_part(C.Part("head", head, HC - 0.2, HC + 0.3, "bark", step=0.0026, regions=reg, tris=2400), mats)
    parts.append((o, "follow", None, 1))      # moves exactly like the trunk under it (no neck poke-through)
    # stone axe in the right fist (along socket_weapon +Y)
    sp = Hm.skeleton(b)
    sw = _bone(sp, "socket_weapon")
    g = np.array(sw.head)
    ydir = norm(np.array(sw.tail) - g)
    zdir = norm(np.array(sw.z) - ydir * (np.array(sw.z) @ ydir))
    xdir = np.cross(ydir, zdir)
    haft = S.chain([g - ydir * 0.25, g + ydir * 0.3, g + ydir * 0.75], [0.026, 0.024, 0.027])
    hc = g + ydir * 0.68
    head_f = S.rbox(hc + zdir * 0.06, (0.05, 0.07, 0.12), 0.03, rot=None)
    # orient the stone head: build in local frame
    R = np.stack([xdir, ydir, zdir], 1)
    def stone(p):
        q = (p - hc) @ R
        d1 = S.rbox(V3(0, 0, 0.08), (0.04, 0.075, 0.13), 0.03)(q)
        edge = S.rbox(V3(0, 0, 0.2), (0.012, 0.09, 0.04), 0.01)(q)
        return S.smin(d1, edge, 0.04)
    stone_n = S.displace(stone, lambda p: 0.006 * nz(p * 3))
    lash = S.intersect(S.offset(haft, 0.008), S.sphere(hc, 0.09), k=0.004)
    axe = S.union(haft, stone_n, lash)
    reg = [("stone", S.offset(stone_n, 0.002)), ("vine", S.offset(lash, 0.002))]
    lo = np.minimum(g - ydir * 0.3, hc) - 0.3
    hi = np.maximum(g - ydir * 0.3, hc) + 0.3
    o = C.build_part(C.Part("axe", axe, lo, hi, "heartwood", step=0.003, regions=reg, tris=1500, sym=False), mats)
    parts.append((o, "rigid", ["hand.R"], 0))
    # bark shield on the left forearm (face along socket_shield +Z, up along +Y)
    ss = _bone(sp, "socket_shield")
    sc = np.array(ss.head)
    sy = norm(np.array(ss.tail) - sc)
    sz_ = norm(np.array(ss.z) - sy * (np.array(ss.z) @ sy))
    sx_ = np.cross(sy, sz_)
    R2 = np.stack([sx_, sy, sz_], 1)
    def shield(p):
        q = (p - (sc + sz_ * 0.04)) @ R2
        dome = S.ellipsoid(V3(0, 0.0, -0.25), (0.34, 0.46, 0.32))(q)
        shell_ = np.abs(dome) - 0.022
        cut = -q[:, 2] - 0.0
        return np.maximum(shell_, cut)
    shield_n = S.displace(shield, lambda p: 0.007 * np.abs(np.sin(((p - sc) @ sx_) * 30 + nz(p) * 1.2)) - 0.003)
    boss = S.sphere(sc + sz_ * 0.115, 0.06)
    sh = S.union(shield_n, boss)
    reg = [("stone", S.offset(boss, 0.002))]
    o = C.build_part(C.Part("shield", sh, sc - 0.55, sc + 0.55, "bark_plate", step=0.004, regions=reg, tris=1600, sym=False), mats)
    parts.append((o, "rigid", ["forearm.L"], 0))
    return parts, {}


def tint(obj, info):
    v = C.verts_np(obj)
    return np.ones((len(v), 3)) * (0.82 + 0.18 * np.clip(v[:, 2] / 1.9, 0, 1))[:, None]


def clips(info):
    b = BODY
    F = Feet(b)
    stance = merge(A.STAND, {"hips_loc": (0, 0, -0.06), "spine": (8, 10, 0), "chest": (4, 6, 0), "neck": (-4, -8, 0), "head": (-6, -8, 0),
                             "upper_arm.R": (20, 0, 10), "forearm.R": (50, 0, 0), "hand.R": (-10, 0, 10), "fingers.R": (95, 0, 0), "thumb.R": (50, 0, 0),
                             "upper_arm.L": (30, -15, -15), "forearm.L": (70, 0, 0), "fingers.L": (80, 0, 0)})
    wide = static_feet(F, (0.05, -0.08, 0), (-0.05, 0.1, 0))

    def heave(f, p, period=60):
        p = dict(p)
        u = f / period * math.tau
        for k_, v in (("chest", (-2.5 * math.sin(u), 0, 0)), ("spine", (1 * math.sin(u), 0, 0)), ("head", (2 * math.sin(u + 1), 3 * math.sin(u * 0.5), 0))):
            o = p.get(k_, (0, 0, 0))
            p[k_] = (o[0] + v[0], o[1] + v[1], o[2] + v[2])
        hl = p.get("hips_loc", (0, 0, 0))
        p["hips_loc"] = (hl[0], hl[1], hl[2] - 0.006 * (1 + math.sin(u)))
        return p
    out = [keyed("idle", 60, [(0, stance), (60, stance)], base=stance, loop=True, feet=wide, fn=heave)]
    out.append(locomotion("move", F, 44, 0.44, 0.07, 0.05, 6, 8, stance=0.64, base=stance, drop=0.08, twist=8, arms_fixed=True,
                          upper=lambda f, p: heave(f, p, 22)))
    block = merge(stance, {"upper_arm.L": (70, -30, 0), "forearm.L": (95, 0, 0), "upper_arm.R": (20, 0, 10), "forearm.R": (50, 0, 0), "spine": (12, 4, 0), "head": (-10, -4, 0), "hips_loc": (0, 0, -0.1)})
    out.append(keyed("block", 30, [(0, block), (15, merge(block, {"hips_loc": (0, 0, -0.11)})), (30, block)], base=stance, loop=True, feet=wide))
    wind = merge(stance, {"hips": (0, 30, 0), "spine": (2, 30, 0), "chest": (0, 14, 0), "upper_arm.R": (45, 25, -50), "forearm.R": (70, 0, 0), "hand.R": (0, 0, 20), "head": (-6, -30, 0)})
    hit = merge(stance, {"hips": (0, -20, 0), "spine": (14, -30, 0), "chest": (6, -16, 0), "upper_arm.R": (75, 30, 20), "forearm.R": (10, 0, 0), "hand.R": (0, 0, -10), "head": (-8, 16, 0),
                         "hips_loc": (0, -0.04, -0.1)})
    out.append(keyed("attack", 34, [(0, stance), (10, wind), (13, wind), (17, hit), (23, merge(hit, {"spine": (16, -36, 0)})), (34, stance)], base=stance,
                     feet=static_feet(F, (0.06, -0.16, 0), (-0.05, 0.12, 0))))
    over = merge(stance, {"spine": (-14, 6, 0), "chest": (-10, 0, 0), "head": (-14, 0, 0), "upper_arm.R": (140, -15, 26), "forearm.R": (45, 0, 0), "hand.R": (-30, 0, 0),
                          "upper_arm.L": (128, 15, -26), "forearm.L": (50, 0, 0), "hips_loc": (0, 0.03, -0.02)})
    smash = merge(stance, {"spine": (38, 0, 0), "chest": (18, 0, 0), "neck": (-14, 0, 0), "head": (-14, 0, 0), "upper_arm.R": (70, 0, 10), "forearm.R": (0, 0, 0), "hand.R": (-30, 0, 0),
                           "upper_arm.L": (40, 0, 0), "forearm.L": (40, 0, 0), "hips_loc": (0, -0.06, -0.24)})
    lift = merge(stance, {"upper_arm.R": (100, -10, 12), "forearm.R": (60, 0, 0), "upper_arm.L": (90, 10, -12), "forearm.L": (60, 0, 0), "spine": (-4, 6, 0)})
    out.append(keyed("heavy_attack", 60, [(0, stance), (8, lift), (16, over), (26, merge(over, {"spine": (-16, 6, 0)})), (29, smash), (42, smash), (60, stance)], base=stance,
                     feet=static_feet(F, (0.07, -0.2, 0), (-0.06, 0.14, 0), 0, -10)))
    stag = merge(stance, {"spine": (-18, -14, 10), "chest": (-10, 0, 0), "head": (-20, 20, 10), "upper_arm.R": (50, 0, -35), "upper_arm.L": (45, 0, 35), "forearm.L": (40, 0, 0),
                          "hips_loc": (0, 0.1, -0.05)})
    out.append(keyed("stagger", 40, [(0, stance), (4, stag), (12, merge(stag, {"spine": (-10, 10, -8), "hips_loc": (0, 0.12, -0.12)})), (24, merge(stance, {"spine": (20, 0, 0), "hips_loc": (0, 0.06, -0.15)})),
                                     (40, stance)], base=stance, feet=static_feet(F, (0.06, 0.02, 0), (-0.06, 0.18, 0))))
    hurt = merge(stance, {"spine": (-10, 8, 6), "chest": (-6, 0, 0), "head": (-12, 12, 0), "hips_loc": (0, 0.04, -0.07)})
    out.append(keyed("hurt", 16, [(0, stance), (3, hurt), (8, merge(hurt, {"spine": (0, -4, -2)})), (16, stance)], base=stance, feet=wide))
    timber = merge(A.STAND, {"hips_loc": (0, 0.55, -0.7), "hips": (-80, 0, 0), "spine": (-6, 0, 0), "head": (-10, 0, 0), "upper_arm.L": (40, 0, 30), "upper_arm.R": (30, 0, -40),
                             "forearm.R": (40, 0, 0), "thigh.L": (8, 0, -6), "shin.L": (-8, 0, 0), "thigh.R": (14, 0, 6), "shin.R": (-12, 0, 0), "foot.L": (-20, 0, 0), "foot.R": (-20, 0, 0),
                             "fingers.R": (95, 0, 0)})
    out.append(keyed("die", 50, [(0, stance), (4, stag), (16, merge(stag, {"hips_loc": (0, 0.15, -0.15), "spine": (-24, 0, 0)})), (30, timber), (34, merge(timber, {"hips_loc": (0, 0.55, -0.67)})), (50, timber)],
                     base=stance))
    return out
