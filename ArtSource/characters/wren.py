"""Wren, the hero (DESIGN 1): geometry, regions, skinning hints, materials.

    blender -b -P ArtSource/characters/build_character.py -- Wren
"""
import math

import numpy as np

import humanoid as Hm
from humanoid import V3, norm
import char_core as C
import char_sdf as S

P = dict(Hm.WREN)
# sword on the back (measured against the mantle, hood and tunic): grip behind the right shoulder,
# tip by the left hip, clear of the hood fold; the Bark Shield hangs flat over it on socket_back.
P.update(sheath_grip=(-0.13, 0.168, 1.272), sheath_tip=(0.15, 0.19, 0.628), back_mode="shield", shield_back=(0.012, 0.228, 1.0))

# --- palette -------------------------------------------------------------------------------------
COL = dict(
    skin="#f0c4a0", hair="#9a4a22", hair_dark="#5e2a14", hair_light="#c87a40",
    tunic="#5a7a34", tunic_dark="#3c5624", trim="#c9a24a",
    mantle="#c8962e", mantle_dark="#8e6418", sleeve="#e8dcc0",
    leather="#6e4426", leather_dark="#4a2c18", belt="#5c3820", brass="#c9a050",
    leggings="#4a4a2c", boot="#7a5234", wrap="#b8a37a", bracer="#5a4a2a", bracer_leaf="#6a7a38",
)

MATS = {
    "skin": dict(base=COL["skin"], var="#e8a888", var_amt=0.35, noise=12, pattern="skin", rough=0.55),
    "lips": dict(base="#d88e7c", rough=0.45),
    "mouth": dict(base="#5a2420", rough=0.5),
    "teeth": dict(base="#f2ece0", rough=0.3),
    "eye": dict(base="#ffffff", pattern="eye", rough=0.05, iris_in="#d8b048", iris_mid="#7a9a40",
                iris_out="#3e6430", iris_r=0.6, pupil_r=0.25),
    "lash": dict(base="#2a1810", rough=0.6),
    "brow": dict(base="#7a3a1a", pattern="hair", dark="#5e2a14", light="#9a4a22", pscale=90, rough=0.7),
    "hair": dict(base=COL["hair"], pattern="hair", dark=COL["hair"], light=COL["hair_light"], pscale=40, rough=0.5),
    "tunic": dict(base=COL["tunic"], var=COL["tunic_dark"], var_amt=0.45, noise=6, pattern="weave", pscale=320, pamt=0.18, rough=0.85),
    "trim": dict(base=COL["trim"], var="#9a7a30", var_amt=0.4, pattern="weave", pscale=400, pamt=0.25, rough=0.7),
    "mantle": dict(base=COL["mantle"], var=COL["mantle_dark"], var_amt=0.4, noise=5, pattern="weave", pscale=220, pamt=0.2, rough=0.9),
    "mantle_lining": dict(base="#7a5a2a", rough=0.9),
    "sleeve": dict(base=COL["sleeve"], var="#cfc0a0", var_amt=0.5, noise=8, pattern="weave", pscale=380, pamt=0.15, rough=0.9),
    "glove": dict(base=COL["leather"], var=COL["leather_dark"], var_amt=0.4, pattern="leather", pscale=260, pamt=0.2, rough=0.6),
    "belt": dict(base=COL["belt"], var=COL["leather_dark"], var_amt=0.35, pattern="leather", pscale=200, pamt=0.25, rough=0.55),
    "pouch": dict(base="#7a5030", var=COL["leather_dark"], var_amt=0.35, pattern="leather", pscale=220, pamt=0.25, rough=0.6),
    "brass": dict(base=COL["brass"], var="#6a4a20", pattern="metal", rough=0.3, metal=1.0),
    "leggings": dict(base=COL["leggings"], var="#36361e", var_amt=0.4, noise=7, pattern="weave", pscale=420, pamt=0.12, rough=0.9),
    "boot": dict(base=COL["boot"], var="#5a3a22", var_amt=0.45, noise=7, pattern="leather", pscale=150, pamt=0.18, rough=0.65, scuff="#b08a60"),
    "sole": dict(base="#3a2818", rough=0.8),
    "wrap": dict(base=COL["wrap"], var="#8a7a58", var_amt=0.5, pattern="weave", pscale=300, pamt=0.25, rough=0.9),
    "bracer": dict(base=COL["bracer"], var="#3a2e18", var_amt=0.35, pattern="leather", pscale=200, pamt=0.25, rough=0.55),
    "bracer_leaf": dict(base=COL["bracer_leaf"], var="#4a5a28", var_amt=0.4, pattern="leather", pscale=240, pamt=0.2, rough=0.5),
    "lace": dict(base="#3a2414", rough=0.7),
}

# turnaround/face previews: sword sheathed and shield on the back (the clip sheets attach per clip)
PREVIEW_PROPS = {"socket_sheath#sheath": "Sheath", "socket_sheath#sword": "Wayblade", "socket_back": "BarkShield"}

# uv group -> texel density weight
UV_DENSITY = {0: 1.0, 1: 2.3, 2: 1.4, 3: 1.6, 4: 2.6}
# part ids: 0 body/cloth, 1 head, 2 hands, 3 hair, 4 eyes+lids+brows


def build(materials):
    """Returns (body, list of (object, weight_mode, bones, uv_group, part_tag)) and face data."""
    b = Hm.Body(P)
    parts = []
    g = b.g

    # --------------------------------------------------------------- head
    head, eyes, er, mouth = Hm.head_field(b)
    hz0 = b.neck_base[2] - 0.035
    head_cut = S.intersect(head, S.halfspace(V3(0, 0, hz0), (0, 0, -1)))
    hb0 = b.HC + V3(-0.14, -0.15, -0.0) * b.hs
    hb0[2] = hz0 - 0.01
    hb1 = b.HC + V3(0.14, 0.13, 0.16) * b.hs
    mc = mouth["center"]
    regions = [
        ("mouth", S.ellipsoid(mc + V3(0, 0.006, 0), (mouth["w"] * 1.05, 0.012, 0.0035))),
    ]
    ho = C.build_part(C.Part("head", head_cut, hb0, hb1, "skin", step=0.0013, regions=regions, tris=6000), materials)
    parts.append((ho, "head", ["head", "neck", "chest"], 1))

    # --------------------------------------------------------------- body (torso, arms, legs, boots)
    torso = Hm.torso_field(b)
    arms = S.mirror_x(Hm.arm_field(b))
    legs_up = Hm.leg_field(b)
    boot_top = 0.335
    shin_dir = norm(b.ankle - b.knee)
    boot_core = S.union(Hm.leg_field(b, extra=0.007, upper=False), Hm.foot_field(b, extra=0.006, boot=True), k=0.02)
    boot = S.intersect(boot_core, S.halfspace(V3(0, 0, boot_top), (0, 0, 1)), k=0.004)
    # turned-down cuff at the top of the boot
    cuff = S.intersect(S.offset(Hm.leg_field(b, extra=0.012, upper=False), 0.0),
                       S.halfspace(V3(0, 0, boot_top + 0.012), (0, 0, 1)), S.halfspace(V3(0, 0, boot_top - 0.035), (0, 0, -1)), k=0.006)
    # wraps: two crossing bands around the shin
    wraps = []
    for i, (z, tilt) in enumerate(((0.255, 0.35), (0.205, -0.35), (0.155, 0.35))):
        c = V3(b.ankle[0], b.ankle[1] - 0.002, z)
        wraps.append(Hm.tilted_band(Hm.leg_field(b, extra=0.007, upper=False), c, (tilt, 0.0, 1.0), 0.011, 0.0045, 0.003))
    wrap = S.union(*wraps)
    boots = S.mirror_x(S.union(boot, cuff, wrap, k=0.002))
    legs = S.mirror_x(legs_up)
    body = S.union(torso, arms, legs, k=0.03)
    body = S.union(body, boots, k=0.004)
    # wrist cut (hands are separate, finer parts)
    hand_zone = S.mirror_x(S.intersect(S.halfspace(b.wrist - b.armdir * 0.005, -b.armdir),
                                       S.sphere(b.wrist + b.armdir * 0.06, 0.1)))
    body = S.subtract(body, hand_zone)
    body = S.intersect(body, S.halfspace(V3(0, 0, b.neck_base[2] + 0.01), (0, 0, 1)))
    cuff_r = S.mirror_x(S.intersect(S.offset(Hm.arm_field(b, upper=False), 0.004),
                                    S.halfspace(b.wrist - b.armdir * 0.005, b.armdir),
                                    S.halfspace(b.wrist - b.armdir * 0.035, -b.armdir), k=0.004))
    body = S.union(body, cuff_r, k=0.002)
    leg_region = S.halfspace(V3(0, 0, 0.84), (0, 0, 1))
    regions = [
        ("leggings", S.intersect(S.mirror_x(S.offset(legs_up, 0.01)), leg_region)),
        ("boot", S.mirror_x(S.offset(S.union(boot, cuff), 0.0015))),
        ("sole", S.halfspace(V3(0, 0, 0.012), (0, 0, 1))),
        ("wrap", S.mirror_x(S.offset(wrap, 0.0015))),
    ]
    bo = C.build_part(C.Part("body", body, (-0.48, -0.25, -0.01), (0.48, 0.22, b.neck_base[2] + 0.02), "sleeve",
                             step=0.0034, regions=regions, tris=7200), materials)
    parts.append((bo, "env", None, 0))

    # --------------------------------------------------------------- hands (fingerless gloves)
    hand, thumb = Hm.hand_field(b, curl=0.32)
    wrist_stub = S.capsule(b.wrist - b.armdir * 0.03, b.wrist + b.armdir * 0.02, 0.025 * g, 0.024 * g)
    hand_all = S.union(hand, thumb, wrist_stub, k=0.008)
    glove_cuff = S.intersect(S.offset(S.capsule(b.wrist - b.armdir * 0.03, b.wrist + b.armdir * 0.04, 0.027 * g, 0.027 * g), 0.0),
                             S.halfspace(b.wrist + b.armdir * 0.012, b.armdir), k=0.004)
    hand_all = S.union(hand_all, glove_cuff, k=0.004)
    kn = b.knuckle
    glove_region = S.union(
        S.halfspace(kn + b.armdir * 0.016, b.armdir),            # palm + first finger segment
    )
    thumb_skin = S.sphere(b.thumb_tip, 0.022)
    regions = [("glove", S.subtract(glove_region, thumb_skin))]
    hand_box0 = np.minimum(b.wrist, b.fingertip) - 0.06
    hand_box1 = np.maximum(b.wrist, b.fingertip) + 0.06
    hl = C.build_part(C.Part("handL", hand_all, hand_box0, hand_box1, "skin", step=0.0011, regions=regions, tris=1400), materials)
    parts.append((hl, "env", ["hand.L", "fingers.L", "thumb.L", "forearm.L"], 2))
    hr = mirror_object(hl, "handR")
    parts.append((hr, "env", ["hand.R", "fingers.R", "thumb.R", "forearm.R"], 2))

    # --------------------------------------------------------------- tunic
    tz_top = b.neck_base[2] - 0.01
    waist_z = b.waist[2] - 0.02
    hem_z = 0.565
    prof = [(hem_z - 0.02, 0.205, 0.17), (0.62, 0.193, 0.158), (0.70, 0.176, 0.142), (0.78, 0.16, 0.122),
            (0.84, 0.14, 0.108), (waist_z, 0.115, 0.09), (waist_z + 0.05, 0.106, 0.084)]
    skirt, hem_fn = Hm.profile_skirt(waist_z + 0.04, hem_z, prof, folds=9, fold_amp=0.009, hem_wave=0.006,
                                     front_dip=-0.012)
    torso_t = S.offset(torso, 0.008)
    sleeves = S.mirror_x(S.intersect(S.offset(Hm.arm_field(b, lower=False), 0.007),
                                     S.halfspace(b.shoulder + (b.elbow - b.shoulder) * 0.42, norm(b.elbow - b.shoulder)), k=0.005))
    tunic_solid = S.union(S.intersect(torso_t, S.halfspace(V3(0, 0, tz_top), (0, 0, 1))), skirt, sleeves, k=0.02)
    # V neckline
    vz = b.neck_base[2] - 0.085
    neck_v = lambda p: np.maximum((vz + 1.6 * np.abs(p[:, 0]) - p[:, 2]) * 0.5, p[:, 1] + 0.03)
    tunic_solid = S.subtract(tunic_solid, neck_v, k=0.006)
    neck_hole = S.capsule(b.neck_base + V3(0, 0, -0.05), b.neck_base + V3(0, 0, 0.1), 0.05 * b.hs)
    tunic_solid = S.subtract(tunic_solid, neck_hole, k=0.008)
    skirt0, _ = Hm.profile_skirt(waist_z + 0.04, hem_z - 0.05, prof, folds=9, fold_amp=0.0, hem_wave=0.0)
    hollow = S.intersect(S.offset(skirt0, -0.0185), S.halfspace(V3(0, 0, 0.8), (0, 0, 1)))
    tunic = S.subtract(tunic_solid, hollow, k=0.003)

    def hem_band(p):
        ang = np.arctan2(p[:, 1], p[:, 0])
        return p[:, 2] - (hem_fn(ang) + 0.022)
    tunic_regions = [("trim", hem_band)]
    to = C.build_part(C.Part("tunic", tunic, (-0.3, -0.22, hem_z - 0.04), (0.3, 0.2, tz_top + 0.02), "tunic",
                             step=0.0024, regions=tunic_regions, tris=4400), materials)
    parts.append((to, "skirt", None, 0))

    # --------------------------------------------------------------- mantle (short hooded capelet, hood down)
    nb = b.neck_base
    # (slimmer over the upper arms so a raised shield arm clears it)
    m_out = S.union(S.offset(torso, 0.022), S.offset(S.mirror_x(Hm.arm_field(b, lower=False)), 0.015), k=0.03)
    # dagged (leaf-pointed) hem: z of the hem varies with angle around the neck
    nd = 11

    def mantle_hem(p):
        q = p - nb
        ang = np.arctan2(q[:, 0], -q[:, 1])           # 0 = front
        base = nb[2] - 0.165 - 0.03 * np.cos(ang)      # lower at the back
        leaf = 0.03 * (1 - np.abs(np.cos(ang * nd / 2))) ** 0.8
        return base - leaf
    mantle = S.intersect(m_out, lambda p: mantle_hem(p) - p[:, 2], S.halfspace(V3(0, 0, nb[2] + 0.06), (0, 0, 1)), k=0.004)
    # front opening
    oz = nb[2] - 0.075
    opening = lambda p: np.maximum((oz + 2.2 * np.abs(p[:, 0]) - p[:, 2]) * 0.4, p[:, 1] + 0.035)
    mantle = S.subtract(mantle, opening, k=0.006)
    mantle = S.subtract(mantle, S.capsule(nb + V3(0, 0, -0.03), nb + V3(0, 0, 0.12), 0.048 * b.hs), k=0.012)
    # hood down: a soft roll around the back of the neck and a bag on the upper back
    hood_roll = S.torus(nb + V3(0, 0.025, 0.02), 0.07 * b.hs, 0.024, axis=norm((0, 0.35, 1)), scale=(1.05, 0.95))
    hood_roll = S.intersect(hood_roll, S.halfspace(nb + V3(0, -0.035, 0), (0, -1, 0)), k=0.02)
    hood_fold = S.union(S.ellipsoid(nb + V3(0, 0.095, -0.06), (0.085, 0.026, 0.05), rot=(-22, 0, 0)),
                        S.capsule(nb + V3(0, 0.1, -0.08), nb + V3(0, 0.112, -0.165), 0.038, 0.006), k=0.035)
    mantle = S.union(mantle, hood_roll, hood_fold, k=0.015)
    mo = C.build_part(C.Part("mantle", mantle, (-0.3, -0.2, nb[2] - 0.26), (0.3, 0.22, nb[2] + 0.12), "mantle",
                             step=0.0022, regions=[("mantle_lining", S.capsule(nb + V3(0, 0.12, -0.035), nb + V3(0, 0.122, -0.1), 0.012, 0.004))],
                             tris=3200), materials)
    parts.append((mo, "follow", None, 0))

    # --------------------------------------------------------------- belt, buckle, pouch, strap
    bz = b.waist[2] - 0.035
    belt_ref = S.union(torso_t, skirt, k=0.02)
    belt = Hm.band(belt_ref, bz - 0.026, bz + 0.026, 0.0065, 0.004)
    # find the belt front surface y
    by = -0.098
    buckle = S.subtract(S.rbox(V3(0, by - 0.006, bz), (0.03, 0.007, 0.03), 0.006), S.rbox(V3(0, by - 0.012, bz), (0.018, 0.01, 0.018), 0.003), k=0.002)
    tongue = S.rbox(V3(0, by - 0.007, bz), (0.004, 0.005, 0.02), 0.002)
    pouch_c = V3(-0.112, -0.045, bz - 0.055)
    pouch = S.union(S.rbox(pouch_c, (0.03, 0.022, 0.035), 0.016, rot=(0, 0, -28)),
                    S.rbox(pouch_c + V3(0.0, -0.004, 0.022), (0.033, 0.026, 0.016), 0.01, rot=(0, 0, -28)), k=0.004)
    pouch_btn = S.sphere(pouch_c + V3(0.012, -0.03, 0.012), 0.0055)
    acc = S.union(belt, buckle, tongue, pouch, pouch_btn)
    regions = [("brass", S.union(S.offset(buckle, 0.001), S.offset(tongue, 0.001), S.offset(pouch_btn, 0.0012))),
               ("pouch", S.offset(pouch, 0.001))]
    be = C.build_part(C.Part("belt", acc, (-0.2, -0.16, bz - 0.11), (0.2, 0.16, bz + 0.05), "belt", step=0.0018,
                             regions=regions, tris=1900), materials)
    parts.append((be, "follow", None, 0))

    # --------------------------------------------------------------- bracer (left forearm, leaf shaped)
    el, wr = b.elbow, b.wrist
    fd = norm(wr - el)
    out = norm(np.cross(fd, V3(0, 1, 0)))
    side = norm(np.cross(out, fd))
    fore = Hm.arm_field(b, upper=False)
    c0 = el + (wr - el) * 0.2
    c1 = el + (wr - el) * 0.93
    sleeve_shell = S.offset(fore, 0.0075)

    def leaf_region(p):
        q = p - c0
        t = (q @ fd) / np.linalg.norm(c1 - c0)
        lat = q - np.outer(q @ fd, fd)
        ang = np.arctan2(lat @ side, lat @ out)
        # the plate wraps ~200 deg around the outside; leaf tip towards the elbow
        halfw = np.pi * 0.62 * np.clip(np.sin(np.clip(t, 0, 1) * np.pi * 0.5 + 0.05) ** 0.6, 0, 1)
        return np.maximum(np.abs(ang) - halfw, np.maximum(-t, t - 1.0)) * 0.03
    bracer = S.intersect(sleeve_shell, leaf_region, k=0.003)
    vein = S.capsule(c0 + out * 0.03 + fd * 0.01, c1 + out * 0.031, 0.004, 0.0035)
    bracer = S.union(bracer, S.intersect(vein, S.offset(fore, 0.012)), k=0.003)
    straps = [Hm.tilted_band(fore, el + (wr - el) * t, fd, 0.006, 0.0095, 0.002) for t in (0.4, 0.75)]
    bracer = S.union(bracer, *straps)
    bb0 = np.minimum(el, wr) - 0.06
    bb1 = np.maximum(el, wr) + 0.06
    br = C.build_part(C.Part("bracer", bracer, bb0, bb1, "bracer_leaf", step=0.0015,
                             regions=[("bracer", S.union(*[S.offset(s, 0.001) for s in straps]))], tris=1000), materials)
    parts.append((br, "follow", None, 0))

    # --------------------------------------------------------------- hair (tousled clumps)
    ho2 = build_hair(b, materials)
    parts.append((ho2, "rigid", ["head"], 3))

    # --------------------------------------------------------------- brows
    brow = Hm.brow_field(b, eyes, head, thick=1.0, arch=1.0)
    bro = C.build_part(C.Part("brows", brow, b.HC + V3(-0.08, -0.13, -0.01), b.HC + V3(0.08, -0.05, 0.08), "brow",
                              step=0.0008, tris=500), materials)
    parts.append((bro, "rigid", ["head"], 4))

    # --------------------------------------------------------------- eyes and lids
    eobjs, blink = Hm.eye_parts(b, eyes, er, materials, upper_deg=27, lower_deg=-44)
    for o in eobjs:
        parts.append((o, "rigid", ["head"], 4))

    # --------------------------------------------------------------- mouth interior (behind the lips)
    mi = C.uv_sphere("mouthbag", mc + V3(0, 0.016, -0.002), 0.016, "mouth", materials, seg=12, rings=8, scale=(1.0, 0.7, 0.55))
    parts.append((mi, "rigid", ["head"], 1))

    info = dict(body=b, eyes=eyes, er=er, mouth=mouth, blink=blink, head_field=head,
                hide=[("body", tunic, -0.003), ("body", S.intersect(skirt, S.halfspace(V3(0, 0, 0.72), (0, 0, -1))), -0.002), ("body", mantle, -0.004), ("tunic", mantle, -0.004),
                      ("tunic", belt, -0.002)])
    return parts, info


def mirror_object(obj, name):
    import bpy
    me = obj.data.copy()
    v = C.verts_np(obj)
    v[:, 0] *= -1
    me.vertices.foreach_set("co", v.ravel())
    me.flip_normals()
    me.update()
    o = bpy.data.objects.new(name, me)
    C.link(o)
    for k, val in obj.items():
        o[k] = val
    return o


def build_hair(b, materials):
    hs = b.hs
    cran = S.ellipsoid(b.HC + V3(0, 0.012, 0.028) * hs, (0.091 * hs, 0.1 * hs, 0.103 * hs))

    def hairline(p):
        q = (p - b.HC) / hs
        ang = np.arctan2(q[:, 0], -q[:, 1])
        hl = 0.075 - 0.155 * np.clip((np.abs(ang) - 0.85) / 1.5, 0, 1)
        return hl - q[:, 2]
    cap = S.intersect(S.offset(cran, 0.009 * hs), lambda p: hairline(p) * hs, k=0.01 * hs)
    rng = np.random.default_rng(11)
    clumps = [cap]
    J = lambda a: a + rng.uniform(-1, 1)
    # fringe: from the top of the head forward and down over the forehead, swept to the right (-X)
    ends = [16, 8, 20, 10, 24, 14, 26, 20, 30]     # fringe stops above the brows
    for i, az in enumerate(np.linspace(-44, 44, 9)):
        a0 = (az * 0.4 - 6, 66 + rng.uniform(-3, 3))
        a1 = (az - 18 - 5 * (i % 2), ends[i])
        clumps.append(Hm.scalp_clump(b, a0, a1, 0.019 + 0.003 * (i % 2), 0.005, 0.011, 0.007 + 0.004 * (i % 3), bend=-8))
    # top layer: from the crown whorl outwards
    for i in range(14):
        az = -180 + i * (360 / 14) + rng.uniform(-8, 8)
        if abs(az) < 40:
            continue
        a0 = (180 + rng.uniform(-20, 20), 72 + rng.uniform(-4, 4))
        a0 = (a0[0] if az > 0 else -a0[0], a0[1])
        a1 = (az, 34 + rng.uniform(-6, 8))
        clumps.append(Hm.scalp_clump(b, a0, a1, 0.023, 0.007, 0.014, 0.014, bend=rng.uniform(-10, 10)))
    # sides over the temples, ending above the ears
    for sgn in (-1, 1):
        for j, az in enumerate((52, 70, 88, 108)):
            a0 = (sgn * (az - 18), 52 + rng.uniform(-4, 4))
            a1 = (sgn * (az + 6), 2 - 6 * (j > 0) + rng.uniform(-3, 3))
            clumps.append(Hm.scalp_clump(b, a0, a1, 0.02, 0.003, 0.008, 0.008, bend=sgn * 4))
    # back down to the nape with flicks
    for j, az in enumerate(np.linspace(125, 235, 8)):
        azs = az if az <= 180 else az - 360
        a0 = (azs * 0.9, 50 + rng.uniform(-4, 4))
        a1 = (azs + rng.uniform(-6, 6), -38 + rng.uniform(-6, 6))
        clumps.append(Hm.scalp_clump(b, a0, a1, 0.022, 0.003, 0.008, 0.012, bend=rng.uniform(-8, 8)))
    # a few tousled tufts on top
    for az, el, d in ((150, 80, (35, 52)), (-140, 76, (-100, 45)), (40, 84, (75, 50)), (-30, 82, (-80, 52))):
        clumps.append(Hm.scalp_clump(b, (az, el), d, 0.016, 0.006, 0.014, 0.012))
    hair = S.union(*clumps, k=0.004 * hs)
    face_clear = S.ellipsoid(b.HC + V3(0, -0.105, -0.045) * hs, (0.07 * hs, 0.06 * hs, 0.07 * hs))
    ear_clear = S.mirror_x(S.ellipsoid(b.HC + V3(0.095, 0.015, -0.01) * hs, (0.03 * hs, 0.03 * hs, 0.034 * hs)))
    hair = S.subtract(hair, face_clear, ear_clear, k=0.008 * hs)
    hair = S.displace(hair, Hm.strand_noise(3, 0.0004 * hs, 300))
    hb0 = b.HC + V3(-0.2, -0.22, -0.2) * hs
    hb1 = b.HC + V3(0.2, 0.22, 0.24) * hs
    return C.build_part(C.Part("hair", hair, hb0, hb1, "hair", step=0.0012, tris=6200, sym=False), materials)


def tint(obj, info, region_of_face):
    """Paint the tint layer: blush, nose/ear warmth, hem shading, darker boot soles."""
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    b = info["body"]
    hs = b.hs
    HC = b.HC
    # blush on the cheeks and nose tip
    for sx in (-1, 1):
        c = HC + V3(sx * 0.05, -0.085, -0.05) * hs
        w = np.exp(-np.sum(((v - c) / (V3(0.026, 0.03, 0.02) * hs)) ** 2, 1))
        t *= 1 - w[:, None] * (1 - np.array((1.0, 0.8, 0.78)))
    nt = HC + V3(0, -0.115, -0.05) * hs
    w = np.exp(-np.sum(((v - nt) / (V3(0.015, 0.02, 0.014) * hs)) ** 2, 1))
    t *= 1 - w[:, None] * (1 - np.array((1.0, 0.86, 0.84)))
    # ear tips
    for sx in (-1, 1):
        c = HC + V3(sx * 0.11, 0.05, 0.045) * hs
        w = np.exp(-np.sum(((v - c) / (V3(0.03, 0.03, 0.03) * hs)) ** 2, 1))
        t *= 1 - w[:, None] * (1 - np.array((1.0, 0.82, 0.8)))
    # under the eyes slightly darker, eyelids warm
    # freckles on the nose bridge / cheeks
    rng = np.random.default_rng(3)
    for _ in range(38):
        sx = rng.choice((-1, 1))
        c = HC + V3(sx * rng.uniform(0.012, 0.06), -0.11, rng.uniform(-0.065, -0.035)) * hs
        w = np.exp(-np.sum(((v - c) / (V3(0.0026, 0.012, 0.0026) * hs)) ** 2, 1))
        t *= 1 - 0.28 * w[:, None] * (1 - np.array((0.75, 0.55, 0.45)))
    # cloth: darken towards the hem and inside folds of the skirt (low z), lighten shoulders
    z = v[:, 2]
    shade = np.clip(1.0 - 0.12 * np.clip((0.72 - z) / 0.16, 0, 1), 0.85, 1.0)
    t *= shade[:, None]
    # boots darker towards the sole
    bootdark = 1.0 - 0.25 * np.clip((0.1 - z) / 0.1, 0, 1)
    t *= bootdark[:, None]
    # top-down light gradient on everything (painterly)
    t *= (0.93 + 0.07 * np.clip(z / 1.5, 0, 1))[:, None]
    import pipeline as PL
    lid = PL.get_attr(obj, "lidup") > 0 if "lidup" in obj.data.attributes else None
    t *= Hm.face_tint(v, b, info["mouth"], COL["skin"], MATS["lips"]["base"], lid)
    return t
