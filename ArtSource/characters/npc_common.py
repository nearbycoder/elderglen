"""Composable NPC builder on the shared humanoid (same skeleton/clips as Wren).

An NPC module defines P (humanoid params), COL/MATS, a SPEC dict and optionally extras()
(garments/props as mesh parts). build_npc() returns (parts, info) for humanoid_build.
"""
import math

import numpy as np

import char_core as C
import pipeline as PL
import char_sdf as S
import humanoid as Hm
from humanoid import V3, norm


def _lighten(hexstr, k=1.25):
    h = hexstr.lstrip("#")
    return "#" + "".join(f"{min(255, int(int(h[i:i + 2], 16) * k)):02x}" for i in (0, 2, 4))


def skin_mats(skin="#f0c4a0", lips="#d08878", iris=("#c89040", "#7a5a30", "#4a3018"), brow="#5a3a20", hair=None):
    m = {
        "skin": dict(base=skin, var="#e0a088", var_amt=0.3, noise=12, pattern="skin", rough=0.55),
        "lips": dict(base=lips, rough=0.45),
        "mouth": dict(base="#5a2420", rough=0.5),
        "eye": dict(base="#ffffff", pattern="eye", rough=0.05, iris_in=iris[0], iris_mid=iris[1], iris_out=iris[2], iris_r=0.58, pupil_r=0.24),
        "lash": dict(base="#2a1810", rough=0.6),
        "brow": dict(base=brow, pattern="hair", dark=brow, light=_lighten(brow), pscale=90, rough=0.7),
    }
    if hair:
        m["hair"] = dict(base=hair[0], pattern="hair", dark=hair[0], light=hair[1], pscale=40, rough=0.5)
    return m


def cloth(base, dark, pscale=320, pamt=0.15, rough=0.88, pattern="weave", **kw):
    d = dict(base=base, var=dark, var_amt=0.45, noise=6, pattern=pattern, pscale=pscale, pamt=pamt, rough=rough)
    d.update(kw)
    return d


def leather(base, dark, rough=0.6):
    return dict(base=base, var=dark, var_amt=0.4, pattern="leather", pscale=220, pamt=0.22, rough=rough)


def head_parts(b, materials, spec, parts):
    head, eyes, er, mouth = Hm.head_field(b, extra=spec.get("head_extra"))
    hz0 = b.neck_base[2] - 0.035
    head_cut = S.intersect(head, S.halfspace(V3(0, 0, hz0), (0, 0, -1)))
    hb0 = b.HC + V3(-0.16, -0.17, -0.0) * b.hs
    hb0[2] = hz0 - 0.01
    hb1 = b.HC + V3(0.16, 0.15, 0.17) * b.hs
    mc = mouth["center"]
    regions = [("mouth", S.ellipsoid(mc + V3(0, 0.006, 0), (mouth["w"] * 1.05, 0.012, 0.0035)))]
    ho = C.build_part(C.Part("head", head_cut, hb0, hb1, "skin", step=0.0014, regions=regions, tris=spec.get("head_tris", 3300)), materials)
    parts.append((ho, "head", ["head", "neck", "chest"], 1))
    # brows
    brow = Hm.brow_field(b, eyes, head, thick=spec.get("brow_thick", 1.0), arch=spec.get("brow_arch", 1.0))
    bro = C.build_part(C.Part("brows", brow, b.HC + V3(-0.09, -0.14, -0.01), b.HC + V3(0.09, -0.04, 0.09), "brow", step=0.0009, tris=400), materials)
    parts.append((bro, "rigid", ["head"], 4))
    eobjs, blink = Hm.eye_parts(b, eyes, er, materials, upper_deg=spec.get("lid_up", 26), lower_deg=spec.get("lid_lo", -46))
    for o in eobjs:
        parts.append((o, "rigid", ["head"], 4))
    mi = C.uv_sphere("mouthbag", mc + V3(0, 0.016, -0.002) * b.hs, 0.016 * b.hs, "mouth", materials, seg=12, rings=8, scale=(1.0, 0.7, 0.55))
    parts.append((mi, "rigid", ["head"], 1))
    return head, eyes, er, mouth, blink


def hands(b, materials, parts, region="skin", glove=None, curl=0.3, tris=900):
    import wren
    hand, thumb = Hm.hand_field(b, curl=curl)
    stub = S.capsule(b.wrist - b.armdir * 0.03, b.wrist + b.armdir * 0.02, 0.025 * b.g, 0.024 * b.g)
    f = S.union(hand, thumb, stub, k=0.008)
    regs = []
    if glove:
        regs.append((glove, S.halfspace(b.knuckle + b.armdir * 0.016, b.armdir)))
    lo = np.minimum(b.wrist, b.fingertip) - 0.06
    hi = np.maximum(b.wrist, b.fingertip) + 0.06
    hl = C.build_part(C.Part("handL", f, lo, hi, region, step=0.0012, regions=regs, tris=tris), materials)
    parts.append((hl, "env", ["hand.L", "fingers.L", "thumb.L", "forearm.L"], 2))
    hr = wren.mirror_object(hl, "handR")
    parts.append((hr, "env", ["hand.R", "fingers.R", "thumb.R", "forearm.R"], 2))


def body_part(b, materials, spec, parts):
    """Torso + arms + legs + feet as one surface; garments as regions (+ optional bulk)."""
    torso = Hm.torso_field(b)
    arm_up = Hm.arm_field(b)
    legs_f = Hm.leg_field(b)
    shoe_top = spec.get("shoe_top", 0.12)
    boot = spec.get("boot", False)
    ex = 0.008 if boot else 0.004
    shoe = S.intersect(S.union(Hm.leg_field(b, extra=ex, upper=False), Hm.foot_field(b, extra=ex, boot=True), k=0.02),
                       S.halfspace(V3(0, 0, shoe_top), (0, 0, 1)), k=0.004)
    sleeve_bulk = spec.get("sleeve_bulk", 0.0)
    arms = S.mirror_x(Hm.arm_field(b, extra=sleeve_bulk) if sleeve_bulk else arm_up)
    body = S.union(torso, arms, S.mirror_x(legs_f), k=0.03)
    body = S.union(body, S.mirror_x(shoe), k=0.004)
    hand_zone = S.mirror_x(S.intersect(S.halfspace(b.wrist - b.armdir * 0.005, -b.armdir), S.sphere(b.wrist + b.armdir * 0.06, 0.1)))
    body = S.subtract(body, hand_zone)
    body = S.intersect(body, S.halfspace(V3(0, 0, b.neck_base[2] + 0.01), (0, 0, 1)))
    regions = []
    sl = spec.get("sleeves", "long")
    shirt = spec.get("shirt", "shirt")
    neck_cut = S.halfspace(V3(0, 0, b.neck_base[2] - spec.get("collar", 0.03)), (0, 0, 1))
    if sl != "bare":
        collar_r = 0.052 * b.hs * (1 + 0.35 * (b.P["sx"] - 1)) + spec.get("collar", 0.03) * 0.3
        top = S.subtract(S.offset(torso, 0.035), S.capsule(b.neck_base + V3(0, -0.005, -0.04), b.neck_base + V3(0, 0, 0.25), collar_r), k=0.01)
        if sl == "long":
            arm_reg = S.mirror_x(S.offset(arm_up, 0.012))
        elif sl == "rolled":
            arm_reg = S.mirror_x(S.intersect(S.offset(arm_up, 0.012), S.halfspace(b.elbow + (b.wrist - b.elbow) * 0.2, norm(b.wrist - b.elbow))))
        elif sl == "short":
            arm_reg = S.mirror_x(S.intersect(S.offset(arm_up, 0.012), S.halfspace(b.shoulder + (b.elbow - b.shoulder) * 0.45, norm(b.elbow - b.shoulder))))
        else:
            arm_reg = None
        regions.append((shirt, S.union(top, arm_reg) if arm_reg is not None else top))
        if sl == "rolled":
            cuffz = b.elbow + (b.wrist - b.elbow) * 0.2
            roll = S.mirror_x(S.intersect(S.offset(Hm.arm_field(b, upper=False), 0.007), S.halfspace(cuffz, norm(b.wrist - b.elbow)),
                                          S.halfspace(cuffz - norm(b.wrist - b.elbow) * 0.035, -norm(b.wrist - b.elbow)), k=0.004))
            body = S.union(body, roll, k=0.003)
    legs_reg = spec.get("legs", "trousers")
    lr = S.union(S.intersect(S.mirror_x(S.offset(legs_f, 0.03)), S.halfspace(V3(0, 0, b.pelvis[2] + 0.03), (0, 0, 1))),
                 S.intersect(S.offset(torso, 0.04), S.halfspace(V3(0, 0, b.waist[2] - 0.03), (0, 0, 1))))
    if spec.get("pants_knee"):
        regions.insert(0, ("skin_leg", S.intersect(S.mirror_x(S.offset(legs_f, 0.012)), S.halfspace(V3(0, 0, b.knee[2] - 0.03), (0, 0, 1)))))
        lr = S.intersect(lr, S.halfspace(V3(0, 0, b.knee[2] - 0.03), (0, 0, -1)))
    regions.insert(0, (legs_reg, lr))
    regions.append((spec.get("shoe", "shoe"), S.mirror_x(S.offset(shoe, 0.0015))))
    regions.append(("sole", S.halfspace(V3(0, 0, 0.012), (0, 0, 1))))
    o = C.build_part(C.Part("body", body, (-0.6, -0.32, -0.01), (0.6, 0.3, b.neck_base[2] + 0.02), "skin",
                            step=spec.get("body_step", 0.0044), regions=regions, tris=spec.get("body_tris", 4800)), materials)
    parts.append((o, "env", None, 0))
    return torso


def skirt_part(b, materials, parts, hem, region, top_z=None, flare=1.0, folds=9, fold_amp=0.009, trim=None, tris=3600, name="skirt",
               bones=None, front_dip=0.0, extra_top=None, back=0.0):
    """A skirt / robe / tunic skirt: solid over the hips, hollow below (legs move inside)."""
    torso = Hm.torso_field(b)
    sx = b.P["sx"] * b.P["hips"]
    wz = b.waist[2] - 0.02 if top_z is None else top_z
    hz = b.hipj[2]
    zr = hz - hem
    prof = [(hem - 0.02, 0.21 * sx * flare + 0.02 * zr, 0.17 * sx * flare + 0.02 * zr),
            (hem + zr * 0.25, 0.195 * sx * flare, 0.158 * sx * flare),
            (hz - 0.08, 0.17 * sx * (0.5 + 0.5 * flare), 0.135 * sx * (0.5 + 0.5 * flare)),
            (hz + 0.02, 0.152 * sx + 0.04 * b.P["belly"], 0.118 * sx + 0.06 * b.P["belly"]),
            (wz, 0.118 * sx + 0.06 * b.P["belly"], 0.092 * sx + 0.08 * b.P["belly"]),
            (wz + 0.05, 0.11 * sx + 0.06 * b.P["belly"], 0.086 * sx + 0.08 * b.P["belly"])]
    prof = sorted(prof)
    sk, hem_fn = Hm.profile_skirt(wz + 0.04, hem, prof, folds=folds, fold_amp=fold_amp, hem_wave=0.006, front_dip=front_dip, back_extra=back)
    solid = S.union(sk, extra_top) if extra_top is not None else sk
    sk0, _ = Hm.profile_skirt(wz + 0.04, hem - 0.05, prof, folds=folds, fold_amp=0.0, hem_wave=0.0)
    hollow = S.intersect(S.offset(sk0, -(0.006 + fold_amp * 1.4)), S.halfspace(V3(0, 0, hz + 0.02), (0, 0, 1)))
    f = S.subtract(solid, hollow, k=0.003)
    regs = []
    if trim:
        regs.append((trim, lambda p: p[:, 2] - (hem_fn(np.arctan2(p[:, 1], p[:, 0])) + 0.022)))
    o = C.build_part(C.Part(name, f, (-0.42, -0.4, hem - 0.05), (0.42, 0.4, wz + 0.25 if extra_top is not None else wz + 0.08), region,
                            step=0.0026, regions=regs, tris=tris), materials)
    parts.append((o, "skirt", bones, 0))
    return sk, f


def clump_hair(b, materials, clumps, cap_t=0.009, hairline=(0.075, 0.155), tris=5000, seed=1, extra=None, name="hair",
               face_clear=True, ear_clear=True, region="hair"):
    """Base cap + a list of scalp clumps [(a0, a1, r0, lift0, lift1, flick, bend)]."""
    hs = b.hs
    cran = S.ellipsoid(b.HC + V3(0, 0.012, 0.028) * hs, (0.091 * hs * b.P["head_w"], 0.1 * hs, 0.103 * hs))

    def hl(p):
        q = (p - b.HC) / hs
        ang = np.arctan2(q[:, 0], -q[:, 1])
        h = hairline[0] - hairline[1] * np.clip((np.abs(ang) - 0.85) / 1.5, 0, 1)
        return h - q[:, 2]
    parts = [S.intersect(S.offset(cran, cap_t * hs), lambda p: hl(p) * hs, k=0.01 * hs)]
    for c in clumps:
        parts.append(Hm.scalp_clump(b, *c[:6], bend=(c[6] if len(c) > 6 else 0.0)))
    if extra:
        parts += extra
    hair = S.union(*parts, k=0.004 * hs)
    sub = []
    if face_clear:
        sub.append(S.ellipsoid(b.HC + V3(0, -0.105, -0.045) * hs, (0.07 * hs, 0.06 * hs, 0.07 * hs)))
    if ear_clear:
        sub.append(S.mirror_x(S.ellipsoid(b.HC + V3(0.095, 0.015, -0.01) * hs, (0.03 * hs, 0.03 * hs, 0.034 * hs))))
    if sub:
        hair = S.subtract(hair, *sub, k=0.008 * hs)
    hair = S.displace(hair, Hm.strand_noise(seed, 0.0004 * hs, 300))
    return C.build_part(C.Part(name, hair, b.HC + V3(-0.25, -0.25, -0.5), b.HC + V3(0.25, 0.25, 0.26), region, step=0.0013, tris=tris, sym=False), materials)


def std_tint(obj, info, blush=0.18, freckles=0, seed=3):
    v = C.verts_np(obj)
    t = np.ones((len(v), 3))
    b = info["body"]
    hs, HC = b.hs, b.HC
    for sx in (-1, 1):
        c = HC + V3(sx * 0.05, -0.085, -0.05) * hs
        w = np.exp(-np.sum(((v - c) / (V3(0.026, 0.03, 0.02) * hs)) ** 2, 1))
        t *= 1 - blush * w[:, None] * np.array((0.0, 1.0, 1.1))
    nt = HC + V3(0, -0.115, -0.05) * hs
    w = np.exp(-np.sum(((v - nt) / (V3(0.015, 0.02, 0.014) * hs)) ** 2, 1))
    t *= 1 - 0.12 * w[:, None] * np.array((0.0, 1.0, 1.0))
    rng = np.random.default_rng(seed)
    for _ in range(freckles):
        sx = rng.choice((-1, 1))
        c = HC + V3(sx * rng.uniform(0.012, 0.06), -0.11, rng.uniform(-0.065, -0.035)) * hs
        w = np.exp(-np.sum(((v - c) / (V3(0.0026, 0.012, 0.0026) * hs)) ** 2, 1))
        t *= 1 - 0.3 * w[:, None] * (1 - np.array((0.75, 0.55, 0.45)))
    z = v[:, 2]
    t *= (0.92 + 0.08 * np.clip(z / max(b.P["H"], 1), 0, 1))[:, None]
    mats = info.get("mats", {})
    lid = PL.get_attr(obj, "lidup") > 0 if "lidup" in obj.data.attributes else None
    t *= Hm.face_tint(v, b, info["mouth"], mats.get("skin", {}).get("base", "#f0c4a0"), mats.get("lips", {}).get("base", "#d08878"), lid)
    return t


def build_npc(mod, materials):
    P = mod.P
    b = Hm.Body(P)
    spec = mod.SPEC
    parts = []
    head, eyes, er, mouth, blink = head_parts(b, materials, spec, parts)
    torso = body_part(b, materials, spec, parts)
    hands(b, materials, parts, region="skin", glove=spec.get("glove"))
    ctx = dict(body=b, torso=torso, head=head, hide=[])
    if hasattr(mod, "hair"):
        h = mod.hair(b, materials)
        if h is not None:
            parts.append((h, "rigid", ["head"], 3))
    if hasattr(mod, "extras"):
        mod.extras(b, materials, parts, ctx)
    info = dict(body=b, eyes=eyes, er=er, mouth=mouth, blink=blink, head_field=head, hide=ctx["hide"], mats=mod.MATS)
    return parts, info


# ----------------------------------------------------------------------------- garment helpers

def shawl_part(b, materials, parts, region, drop=0.2, back_drop=0.08, thick=0.02, hood=True, dag=0, lining=None, tris=3200,
               front_open=0.075, name="shawl"):
    torso = Hm.torso_field(b)
    nb = b.neck_base
    m_out = S.offset(S.union(torso, S.mirror_x(Hm.arm_field(b, lower=False)), k=0.03), thick)

    def hem(p):
        q = p - nb
        ang = np.arctan2(q[:, 0], -q[:, 1])
        base = nb[2] - drop - back_drop * (0.5 - 0.5 * np.cos(ang))
        if dag:
            base = base - 0.03 * (1 - np.abs(np.cos(ang * dag / 2))) ** 0.8
        return base
    f = S.intersect(m_out, lambda p: hem(p) - p[:, 2], S.halfspace(V3(0, 0, nb[2] + 0.06), (0, 0, 1)), k=0.004)
    oz = nb[2] - front_open
    opening = lambda p: np.maximum((oz + 2.2 * np.abs(p[:, 0]) - p[:, 2]) * 0.4, p[:, 1] + 0.035)
    f = S.subtract(f, opening, k=0.006)
    f = S.subtract(f, S.capsule(nb + V3(0, 0, -0.03), nb + V3(0, 0, 0.12), 0.048 * b.hs), k=0.012)
    if hood:
        roll = S.torus(nb + V3(0, 0.025, 0.02), 0.072 * b.hs, 0.024, axis=norm((0, 0.35, 1)), scale=(1.05, 0.95))
        roll = S.intersect(roll, S.halfspace(nb + V3(0, -0.035, 0), (0, -1, 0)), k=0.02)
        bag = S.union(S.ellipsoid(nb + V3(0, 0.095, -0.06), (0.09, 0.026, 0.05), rot=(-22, 0, 0)),
                      S.capsule(nb + V3(0, 0.1, -0.08), nb + V3(0, 0.112, -0.17), 0.038, 0.006), k=0.035)
        f = S.union(f, roll, bag, k=0.015)
    regs = []
    if lining:
        regs.append((lining, S.capsule(nb + V3(0, 0.12, -0.035), nb + V3(0, 0.122, -0.1), 0.012, 0.004)))
    o = C.build_part(C.Part(name, f, (-0.42, -0.3, nb[2] - drop - back_drop - 0.1), (0.42, 0.3, nb[2] + 0.13), region, step=0.0026,
                            regions=regs, tris=tris), materials)
    parts.append((o, "follow", None, 0))
    return f


def apron_part(b, materials, parts, region, z_top, z_bot, width=0.15, bib=True, ref=None, tris=1400, strap_region=None):
    """Front apron panel hugging `ref` (a body/skirt field) from z_bot up to the waist (+ bib)."""
    ref = ref or Hm.torso_field(b)
    def panel(p):
        x, z = p[:, 0], p[:, 2]
        w = width + 0.03 * np.clip((b.waist[2] - z) / 0.4, 0, 1)
        top = np.where(np.abs(x) < width * 0.7, z_top, b.waist[2])
        return np.maximum.reduce([np.abs(x) - w, z - top, z_bot - z, p[:, 1] + 0.0])
    shell = S.intersect(S.offset(ref, 0.012), lambda p: -S.offset(ref, 0.004)(p))
    f = S.intersect(shell, panel, k=0.004)
    tie = Hm.band(Hm.torso_field(b), b.waist[2] - 0.012, b.waist[2] + 0.012, 0.012, 0.004)
    f = S.union(f, tie)
    o = C.build_part(C.Part("apron", f, (-0.4, -0.4, z_bot - 0.03), (0.4, 0.35, z_top + 0.03), region, step=0.0024, tris=tris, sym=False), materials)
    parts.append((o, "skirt", None, 0))
    return f


def strap(points, r=0.008, flat=0.4):
    pts = [np.asarray(p, float) for p in points]
    return S.chain(pts, [r] * len(pts))


def braid(b, top, bottom, r0, r1, n=10, lobes=2):
    """A braid: alternating overlapping ellipsoid lobes along a line."""
    top, bottom = np.asarray(top, float), np.asarray(bottom, float)
    parts = []
    for i in range(n):
        t = i / (n - 1)
        c = top + (bottom - top) * t
        r = r0 + (r1 - r0) * t
        off = V3(r * 0.35 * (1 if i % 2 else -1), 0, 0)
        parts.append(S.ellipsoid(c + off, (r, r * 0.85, r * 1.4), rot=(0, 25 if i % 2 else -25, 0)))
    return S.union(*parts, k=r1 * 0.5)
