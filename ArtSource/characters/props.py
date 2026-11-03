"""Character props (DESIGN 3.3): grip at the origin, blade/handle along Blender +Z (= Unity +Y),
front faces towards -Y. One baked atlas per prop.

    blender -b -P ArtSource/characters/props.py -- [Wayblade Sheath ...]   (no args = all)
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import char_bake as B  # noqa: E402
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
import char_sdf as S  # noqa: E402
import pipeline as PL  # noqa: E402

V3 = lambda *a: np.array(a, float)

MATS = {
    "steel": dict(base="#c8ccd0", var="#8a9098", var_amt=0.5, noise=30, pattern="metal", rough=0.28, metal=1.0),
    "steel_edge": dict(base="#e8ecef", rough=0.2, metal=1.0),
    "bronze": dict(base="#b8863a", var="#5a3a18", pattern="metal", rough=0.35, metal=1.0),
    "brass": dict(base="#c9a050", var="#6a4a20", pattern="metal", rough=0.3, metal=1.0),
    "iron": dict(base="#5a5c60", var="#3a3230", pattern="metal", rough=0.55, metal=0.9),
    "leather": dict(base="#6e4426", var="#4a2c18", var_amt=0.4, pattern="leather", pscale=300, pamt=0.25, rough=0.6),
    "leather_dark": dict(base="#4a2c18", var="#2e1a0e", var_amt=0.4, pattern="leather", pscale=300, pamt=0.25, rough=0.6),
    "gem": dict(base="#3aa060", var="#a8f0b0", var_amt=0.6, noise=40, rough=0.1),
    "wood": dict(base="#8a6038", pattern="wood", pscale=5, dark="#4a3018", pamt=0.45, rough=0.6),
    "wood_light": dict(base="#c09868", pattern="wood", pscale=5, dark="#8a6a40", pamt=0.4, rough=0.65),
    "bark": dict(base="#6a4a30", pattern="bark", pscale=26, dark="#2e1e12", pamt=0.6, rough=0.85),
    "bark_inner": dict(base="#b08a5a", pattern="wood", pscale=4, dark="#7a5a38", pamt=0.35, rough=0.7),
    "moss": dict(base="#5a7a2e", var="#3a5a1e", var_amt=0.6, noise=50, rough=0.95),
    "reed": dict(base="#c8b070", var="#9a8040", var_amt=0.5, noise=10, pattern="stripes", pscale=6, stripe="#a89050", rough=0.5),
    "cord": dict(base="#a8402a", var="#702418", var_amt=0.4, pattern="weave", pscale=600, pamt=0.3, rough=0.8),
    "twine": dict(base="#c8b080", var="#8a7448", var_amt=0.5, pattern="weave", pscale=500, pamt=0.3, rough=0.85),
    "char": dict(base="#2a1a12", var="#c84a10", var_amt=0.35, noise=60, rough=0.9),
    "pod": dict(base="#c8f088", emit="#b8ff70", emit_strength=3.0, rough=0.4),
    "bead": dict(base="#3a6a8a", rough=0.3),
    "mouth_dark": dict(base="#1a100a", rough=0.9),
}


def blade_field(z0, z1, wfn, tfn, edge_round=0.0006):
    """Lens-section blade between z0 and z1; wfn/tfn give half-width / half-thickness for t in [0,1]."""
    def f(p):
        t = np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)
        w = np.maximum(wfn(t), 6e-4)
        th = np.maximum(tfn(t), 6e-4)
        dl = np.abs(p[:, 0]) / w + np.abs(p[:, 1]) / th - 1.0
        # keep the distance scale sane where the blade narrows to its point (no fin at the tip)
        d = dl * np.maximum(np.minimum(w, th), 0.0012) * 0.9
        caps = np.maximum(z0 - p[:, 2], p[:, 2] - z1)
        return np.maximum(d, caps) - edge_round
    return f


def wayblade(mats):
    # leaf-shaped blade (widest two thirds up), fuller groove, root-curl guard, moss-gem pommel
    z0, z1 = 0.078, 0.64
    wfn = lambda t: 0.022 + 0.012 * np.sin(np.clip(t, 0, 1) * math.pi * 0.85) ** 1.5 - 0.022 * np.clip((t - 0.72) / 0.28, 0, 1) ** 1.6 * 1.45
    tfn = lambda t: 0.0055 * (1 - 0.6 * t) + 0.0008
    blade = blade_field(z0, z1, wfn, tfn)
    fuller = S.capsule(V3(0, 0, z0 + 0.03), V3(0, 0, z0 + 0.32), 0.0042)
    blade = S.subtract(blade, S.union(*[S.capsule(V3(0, s * 0.0062, z0 + 0.03), V3(0, s * 0.0062, z0 + 0.32), 0.0036) for s in (-1, 1)]), k=0.001)
    # guard: two curling leaves/roots
    guard = S.union(S.rbox(V3(0, 0, 0.068), (0.03, 0.011, 0.008), 0.006),
                    *[S.chain([V3(s * 0.025, 0, 0.068), V3(s * 0.05, 0, 0.074), V3(s * 0.062, 0, 0.09), V3(s * 0.056, 0, 0.1)],
                              [0.0085, 0.0075, 0.0055, 0.003]) for s in (-1, 1)], k=0.006)
    grip = S.capsule(V3(0, 0, -0.058), V3(0, 0, 0.06), 0.0135, 0.0125)
    wraps = S.displace(grip, lambda p: -0.0012 * (0.5 + 0.5 * np.sin(p[:, 2] * 260 + np.arctan2(p[:, 1], p[:, 0]))))
    collar = S.torus(V3(0, 0, -0.062), 0.0125, 0.0045)
    pommel = S.union(S.ellipsoid(V3(0, 0, -0.078), (0.016, 0.014, 0.017)), collar, k=0.003)
    gem = S.ellipsoid(V3(0, -0.009, -0.079), (0.0095, 0.0075, 0.0105))
    gem2 = S.ellipsoid(V3(0, 0.009, -0.079), (0.0095, 0.0075, 0.0105))
    sword = S.union(blade, guard, wraps, pommel, gem, gem2)
    edge = lambda p: (np.abs(p[:, 0]) - (wfn(np.clip((p[:, 2] - z0) / (z1 - z0), 0, 1)) - 0.006)) * -1
    regions = [("leather", S.offset(wraps, 0.001)), ("bronze", S.union(S.offset(guard, 0.001), S.offset(pommel, 0.001))),
               ("gem", S.union(S.offset(gem, 0.0012), S.offset(gem2, 0.0012))),
               ("steel_edge", S.intersect(S.offset(blade, 0.001), lambda p: -edge(p)))]
    o = C.build_part(C.Part("Wayblade", sword, (-0.08, -0.03, -0.1), (0.08, 0.03, 0.66), "steel", step=0.0009, regions=regions, tris=2600), mats)
    return [o], {}


WB_Z0, WB_Z1 = 0.078, 0.64      # Wayblade blade span (grip at the origin)


def wayblade_halfwidth(z):
    t = np.clip((z - WB_Z0) / (WB_Z1 - WB_Z0), 0, 1)
    return np.maximum(0.022 + 0.012 * np.sin(t * math.pi * 0.85) ** 1.5 - 0.022 * np.clip((t - 0.72) / 0.28, 0, 1) ** 1.6 * 1.45, 0.0)


def sheath(mats):
    """Scabbard for the Wayblade. The pivot is the *sheathed sword's grip*: parent a Wayblade under the
    Sheath with an identity transform and the blade sits inside it, only the guard/grip/pommel out of
    the mouth. The mouth (throat top) is at +Z 0.082, just under the guard, and the scabbard runs
    along +Z to the chape at +Z 0.70. Front face (leaf emblem) towards -Y."""
    Z0, ZT = 0.082, 0.70
    wall, th0 = 0.0085, 0.0145

    def body(p):
        z = p[:, 2]
        # follows the leaf blade + wall, rounding into the chape below the blade tip
        w = wayblade_halfwidth(z) + wall
        tt = np.clip((z - 0.6) / (ZT - 0.6), 0, 1)
        rnd = np.sqrt(np.clip(1 - tt ** 2, 0, 1))          # rounded end (ellipse in z)
        w = np.maximum(w * (1 - tt ** 2), 0.023 * rnd)
        w = np.maximum(w, 0.0025)
        th = np.maximum(np.maximum(th0 - 0.0015 * np.clip((z - 0.2) / 0.5, 0, 1), 0.0128) * np.maximum(rnd, 0.3), 0.003)
        # lens section with a raised centre ridge
        q = np.sqrt((p[:, 0] / np.maximum(w, 1e-4)) ** 2 + (p[:, 1] / th) ** 2)
        d = (q - 1) * np.minimum(w, th)
        return np.maximum(d, np.maximum(Z0 - z, z - ZT))
    body_f = body
    ridge = S.intersect(S.capsule(V3(0, -0.011, Z0 + 0.06), V3(0, -0.009, ZT - 0.13), 0.004), S.offset(body_f, 0.0016), k=0.002)
    throat = S.intersect(S.offset(body_f, 0.0028), S.halfspace(V3(0, 0, Z0 + 0.04), (0, 0, 1)), k=0.002)
    lip = S.torus(V3(0, 0, Z0 + 0.002), 0.03, 0.0035, axis=(0, 0, 1), scale=(0.5, 1.0))
    mouth = S.rbox(V3(0, 0, Z0 + 0.004), (0.0275, 0.0082, 0.01), 0.002)
    chape = S.intersect(S.offset(body_f, 0.0026), S.halfspace(V3(0, 0, ZT - 0.075), (0, 0, -1)), k=0.003)
    chape_ball = S.sphere(V3(0, 0, ZT + 0.004), 0.011)
    lockets = [S.intersect(S.offset(body_f, 0.0024), S.halfspace(V3(0, 0, z + 0.009), (0, 0, 1)), S.halfspace(V3(0, 0, z - 0.009), (0, 0, -1)), k=0.0015)
               for z in (0.24, 0.43)]
    # little strap loops on the lockets' sides (where a baldric would tie on)
    loops = [S.torus(V3(s * 0.05, 0, z), 0.007, 0.0028, axis=(0, 1, 0)) for s in (-1, 1) for z in (0.24,)]
    # leaf emblem on the face, below the throat
    leaf = S.intersect(S.ellipsoid(V3(0, -0.012, 0.16), (0.011, 0.006, 0.03)), S.offset(body_f, 0.0022), k=0.001)
    parts = [body_f, ridge, throat, chape, *lockets, *loops, leaf]
    if lip is not None:
        parts.append(lip)
    sh = S.subtract(S.union(*parts, k=0.0), mouth, k=0.0015)
    brass = S.union(S.offset(throat, 0.001), S.offset(chape, 0.001), *[S.offset(r, 0.001) for r in lockets],
                    *[S.offset(r, 0.001) for r in loops], S.offset(leaf, 0.001), *([S.offset(lip, 0.001)] if lip is not None else []))
    regions = [("brass", brass), ("mouth_dark", S.offset(mouth, 0.0025)), ("leather", S.offset(ridge, 0.001))]
    o = C.build_part(C.Part("Sheath", sh, (-0.07, -0.03, Z0 - 0.02), (0.07, 0.03, ZT + 0.025), "leather_dark", step=0.0014, regions=regions, tris=2400), mats)
    return [o], {}


def bark_shield(mats):
    # face points -Y; pivot at the grip behind the centre; up = +Z
    c = V3(0, 0.013, 0.0)
    R_ = 0.22
    dome = S.intersect(S.shell(S.sphere(c + V3(0, 0.42, 0), 0.47), 0.012), S.capsule(c + V3(0, -0.2, 0), c + V3(0, 0.2, 0), R_), k=0.004)
    # bark plates: vertical grooves + noise
    nz = S.noise(4, 6, 40.0)
    plates = S.displace(dome, lambda p: 0.0025 * np.abs(np.sin(p[:, 0] * 38 + nz(p) * 0.8)) - 0.002 + 0.0015 * nz(p * 2.0))
    rim = S.torus(c + V3(0, 0.0, 0), R_ - 0.006, 0.012, axis=(0, 1, 0))
    boss = S.ellipsoid(c + V3(0, -0.062, 0), (0.05, 0.026, 0.05))
    bands = [S.intersect(S.offset(dome, 0.004), S.halfspace(c + V3(0, 0, z + 0.012), (0, 0, 1)), S.halfspace(c + V3(0, 0, z - 0.012), (0, 0, -1)), k=0.002) for z in (0.11, -0.11)]
    moss = S.intersect(S.offset(dome, 0.002), S.sphere(c + V3(-0.12, -0.09, 0.13), 0.07), k=0.004)
    moss = S.displace(moss, lambda p: 0.003 * nz(p * 6))
    handle = S.chain([V3(0, 0.0, -0.06), V3(0, 0.012, 0.0), V3(0, 0.0, 0.06)], [0.011, 0.012, 0.011])
    straps = S.chain([V3(0, -0.03, -0.07), V3(0, 0.0, -0.065)], [0.008, 0.008])
    straps2 = S.chain([V3(0, -0.03, 0.07), V3(0, 0.0, 0.065)], [0.008, 0.008])
    sh = S.union(plates, rim, boss, *bands, moss, S.union(handle, straps, straps2, k=0.006), k=0.0)
    regions = [("iron", S.union(S.offset(rim, 0.001), *[S.offset(b, 0.001) for b in bands], S.offset(boss, 0.001))),
               ("moss", S.offset(moss, 0.0015)), ("leather", S.offset(S.union(handle, straps, straps2), 0.001)),
               ("bark_inner", S.sphere(c + V3(0, 0.42, 0), 0.4685))]
    o = C.build_part(C.Part("BarkShield", sh, (-0.26, -0.1, -0.26), (0.26, 0.06, 0.26), "bark", step=0.0018, regions=regions, tris=3000), mats)
    return [o], {}


def seed_sling(mats):
    # Y fork: grip at origin, fork arms up +Z, band across the fork
    grip = S.capsule(V3(0, 0, -0.05), V3(0, 0, 0.05), 0.0135, 0.012)
    arms = [S.chain([V3(0, 0, 0.05), V3(s * 0.025, 0, 0.09), V3(s * 0.04, 0, 0.13), V3(s * 0.042, 0, 0.15)], [0.012, 0.011, 0.01, 0.009]) for s in (-1, 1)]
    wood = S.union(grip, *arms, k=0.01)
    knots = S.displace(wood, lambda p: 0.0008 * np.sin(p[:, 2] * 90 + p[:, 0] * 40))
    wrap = S.intersect(S.offset(grip, 0.002), S.halfspace(V3(0, 0, 0.035), (0, 0, 1)), S.halfspace(V3(0, 0, -0.04), (0, 0, -1)), k=0.002)
    wrap = S.displace(wrap, lambda p: -0.0009 * (0.5 + 0.5 * np.sin(p[:, 2] * 300)))
    band = S.chain([V3(-0.042, 0, 0.142), V3(-0.02, 0.03, 0.136), V3(0, 0.05, 0.132), V3(0.02, 0.03, 0.136), V3(0.042, 0, 0.142)],
                   [0.003, 0.003, 0.003, 0.003, 0.003])
    pouch = S.rbox(V3(0, 0.05, 0.132), (0.014, 0.004, 0.009), 0.003)
    sl = S.union(knots, wrap, band, pouch)
    regions = [("leather", S.union(S.offset(wrap, 0.001), S.offset(pouch, 0.001))), ("cord", S.offset(band, 0.0008))]
    o = C.build_part(C.Part("SeedSling", sl, (-0.07, -0.03, -0.07), (0.07, 0.07, 0.17), "wood", step=0.0008, regions=regions, tris=2000), mats)
    return [o], {}


def reed_pipe(mats):
    # five reeds in a row (pan pipe), bound with two cords; grip at origin, reeds along +Z
    tubes = []
    holes = []
    for i in range(5):
        x = (i - 2) * 0.017
        ln = 0.14 - i * 0.017
        top = 0.06
        tubes.append(S.capsule(V3(x, 0, top - ln), V3(x, 0, top), 0.0082))
        holes.append(S.capsule(V3(x, 0, top - ln + 0.02), V3(x, 0, top + 0.02), 0.0052))
    reeds = S.subtract(S.union(*tubes, k=0.002), S.union(*holes), k=0.001)
    cords = [S.rbox(V3(0, 0, z), (0.046, 0.0105, 0.004), 0.003) for z in (0.035, -0.005)]
    pipe = S.union(reeds, *cords)
    regions = [("twine", S.union(*[S.offset(c, 0.001) for c in cords]))]
    o = C.build_part(C.Part("ReedPipe", pipe, (-0.06, -0.02, -0.1), (0.06, 0.02, 0.08), "reed", step=0.0006, regions=regions, tris=2000), mats)
    return [o], {}


def ember_branch(mats):
    nz = S.noise(9, 6, 70.0)
    stick = S.chain([V3(0, 0, -0.12), V3(0.004, 0, 0.05), V3(-0.006, 0.004, 0.2), V3(0.008, -0.002, 0.33), V3(0.004, 0, 0.4)],
                    [0.014, 0.013, 0.012, 0.014, 0.012])
    twigs = [S.chain([V3(0.004, 0, 0.32), V3(0.03, 0.01, 0.37), V3(0.04, 0.012, 0.39)], [0.006, 0.004, 0.002]),
             S.chain([V3(-0.004, 0, 0.36), V3(-0.025, -0.01, 0.4), V3(-0.03, -0.012, 0.425)], [0.005, 0.0035, 0.002]),
             S.chain([V3(0.0, 0, 0.12), V3(-0.02, 0.006, 0.15), V3(-0.026, 0.008, 0.16)], [0.004, 0.003, 0.0015])]
    br = S.displace(S.union(stick, *twigs, k=0.006), lambda p: 0.0012 * nz(p))
    tip = S.halfspace(V3(0, 0, 0.3), (0, 0, -1))
    regions = [("char", S.intersect(S.offset(br, 0.001), tip))]
    o = C.build_part(C.Part("EmberBranch", br, (-0.06, -0.04, -0.14), (0.06, 0.04, 0.45), "bark", step=0.0009, regions=regions, tris=1500), mats)
    return [o], {"socket_light": (0.004, 0, 0.42)}


def practice_sword(mats):
    z0, z1 = 0.07, 0.6
    wfn = lambda t: 0.019 - 0.017 * np.clip((t - 0.85) / 0.15, 0, 1) ** 1.2
    tfn = lambda t: 0.009 + 0 * t
    blade = blade_field(z0, z1, wfn, tfn, edge_round=0.004)
    guard = S.rbox(V3(0, 0, 0.062), (0.05, 0.014, 0.009), 0.006)
    grip = S.capsule(V3(0, 0, -0.06), V3(0, 0, 0.055), 0.0135)
    wrap = S.displace(S.offset(grip, 0.0015), lambda p: -0.001 * (0.5 + 0.5 * np.sin(p[:, 2] * 240)))
    pommel = S.sphere(V3(0, 0, -0.07), 0.017)
    sw = S.union(blade, guard, wrap, pommel)
    regions = [("twine", S.offset(wrap, 0.001)), ("wood", S.union(S.offset(guard, 0.001), S.offset(pommel, 0.001)))]
    o = C.build_part(C.Part("PracticeSword", sw, (-0.07, -0.03, -0.1), (0.07, 0.03, 0.62), "wood_light", step=0.001, regions=regions, tris=1500), mats)
    return [o], {}


def ysolde_staff(mats):
    # gnarled staff, grip at origin, foot at -1.0, top at +0.72 with a glowing seed-pod in a root cage
    nz = S.noise(13, 7, 30.0)
    pts = [V3(0.004 * math.sin(i * 1.7), 0.003 * math.cos(i * 2.3), z) for i, z in enumerate(np.linspace(-1.0, 0.62, 12))]
    staff = S.chain(pts, list(np.linspace(0.016, 0.019, 12)))
    knots = [S.sphere(V3(0.006, 0.0, z), 0.021) for z in (-0.55, -0.1, 0.32)]
    cage = []
    for a in range(5):
        ang = a * math.tau / 5
        d = V3(math.cos(ang), math.sin(ang), 0)
        cage.append(S.chain([V3(0, 0, 0.6), V3(0, 0, 0.62) + d * 0.04, V3(0, 0, 0.7) + d * 0.05, V3(0, 0, 0.76) + d * 0.025, V3(0, 0, 0.79)],
                            [0.008, 0.007, 0.006, 0.005, 0.004]))
    wood = S.displace(S.union(staff, *knots, *cage, k=0.01), lambda p: 0.0015 * nz(p))
    pod = S.ellipsoid(V3(0, 0, 0.705), (0.034, 0.034, 0.045))
    beads = [S.sphere(V3(0.022 * math.cos(a), 0.022 * math.sin(a), 0.5), 0.007) for a in np.linspace(0, math.tau, 9)[:-1]]
    ring = S.torus(V3(0, 0, 0.53), 0.02, 0.003)
    st = S.union(wood, pod, *beads, ring)
    regions = [("pod", S.offset(pod, 0.0015)), ("bead", S.union(*[S.offset(b, 0.001) for b in beads])), ("cord", S.offset(ring, 0.001))]
    o = C.build_part(C.Part("YsoldeStaff", st, (-0.08, -0.08, -1.02), (0.08, 0.08, 0.81), "wood", step=0.0016, regions=regions, tris=3000), mats)
    return [o], {"socket_light": (0, 0, 0.705)}


def bram_axe(mats):
    # haft along +Z, grip at origin (lower third), head at +0.5, edge facing -Y
    haft = S.chain([V3(0, 0, -0.2), V3(0, 0.004, 0.2), V3(0, 0, 0.56)], [0.017, 0.0155, 0.017])
    knob = S.ellipsoid(V3(0, 0, -0.21), (0.022, 0.022, 0.018))
    def head_f(p):
        q = p - V3(0, 0, 0.5)
        # wedge: thick at the eye, thin at the edge (towards -Y); bearded profile
        t = np.clip(-q[:, 1] / 0.13, 0, 1)
        half_th = 0.022 * (1 - t) + 0.0015
        hz = 0.035 + 0.045 * t ** 1.3
        zc = -0.012 * t
        d_th = np.abs(q[:, 0]) - half_th
        d_z = np.abs(q[:, 2] - zc) - hz
        d_y = np.maximum(-q[:, 1] - 0.13, q[:, 1] - 0.03)
        return np.maximum(np.maximum(d_th, d_z), d_y)
    eye = S.rbox(V3(0, 0.0, 0.5), (0.024, 0.03, 0.04), 0.008)
    head = S.union(head_f, eye, k=0.008)
    wrap = S.intersect(S.offset(haft, 0.002), S.halfspace(V3(0, 0, 0.06), (0, 0, 1)), S.halfspace(V3(0, 0, -0.07), (0, 0, -1)), k=0.002)
    wrap = S.displace(wrap, lambda p: -0.001 * (0.5 + 0.5 * np.sin(p[:, 2] * 250)))
    axe = S.union(haft, knob, head, wrap)
    edge = S.halfspace(V3(0, -0.115, 0), (0, -1, 0))
    regions = [("steel_edge", S.intersect(S.offset(head, 0.001), edge)), ("iron", S.offset(head, 0.001)), ("leather", S.offset(wrap, 0.001))]
    o = C.build_part(C.Part("BramAxe", axe, (-0.05, -0.16, -0.24), (0.05, 0.06, 0.6), "wood", step=0.0012, regions=regions, tris=2200), mats)
    return [o], {}


def fen_wings(mats):
    """Four flat wings (cutout texture painted in numpy), pivot at the body centre. Separate objects
    wing_FL/FR/BL/BR so Unity can flap them about their local Z (the hinge at the body)."""
    tex = 512
    img = paint_wing(tex)
    path = os.path.join(C.TEX_OUT, "T_FenWings_albedo.png")
    B.save_png(img, path, srgb=False)
    m = bpy.data.materials.new("M_FenWings")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = bpy.data.images.load(path)
    nt.links.new(ti.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(ti.outputs["Alpha"], bs.inputs["Alpha"])
    nt.links.new(ti.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.6
    m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
    objs = []
    # wing shapes: front pair larger (rounded tips), back pair smaller; UV halves: front wing left half, back wing right half
    for nm, side, front in (("wing_FL", 1, True), ("wing_FR", -1, True), ("wing_BL", 1, False), ("wing_BR", -1, False)):
        L = 0.055 if front else 0.04
        W = 0.034 if front else 0.03
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        nx, ny = 6, 4
        grid = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                u, v = i / nx, j / ny
                # wing plane: X outward, Y back/forward sweep, slight droop in Z
                x = side * u * L
                y = (v - 0.5) * W + (0.012 if not front else -0.006) + (u * 0.012 if not front else -u * 0.006)
                z = -0.004 * u * u + (0.0 if front else -0.006)
                row.append((bm.verts.new((x, y, z)), (u * 0.5 + (0 if front else 0.5), v)))
            grid.append(row)
        for j in range(ny):
            for i in range(nx):
                vs = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
                if side < 0:
                    vs = vs[::-1]
                f = bm.faces.new([a[0] for a in vs])
                for l, (_, uv) in zip(f.loops, vs):
                    l[uvl].uv = uv
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        o = bpy.data.objects.new(nm, me)
        C.link(o)
        C.ensure_white_col(o)
        objs.append(o)
    B.manifest_set("M_FenWings", B.manifest_entry(path, shader="cutout", smoothness=0.4, double_sided=True, alpha_clip=0.4,
                                                  emission="#fff4dc", emission_strength=0.6))
    return objs, {}


def paint_wing(n):
    """Two wing textures side by side (front | back): pale veined moth wings with alpha."""
    h, w = n, n * 2
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    img = np.zeros((h, w, 4))
    for half in (0, 1):
        x0 = half * n
        u = (xx - x0) / n
        v = yy / h
        inside_half = (xx >= x0) & (xx < x0 + n)
        # wing outline: teardrop from the hinge (u=0, v=0.5) outwards
        if half == 0:
            r = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.5) / (0.42 * (0.55 + 0.45 * np.sin(np.clip(u, 0, 1) * math.pi * 0.9)))) ** 2)
        else:
            r = np.sqrt(((u - 0.46) / 0.48) ** 2 + ((v - 0.52) / (0.4 * (0.5 + 0.5 * np.sin(np.clip(u, 0, 1) * math.pi * 0.85)))) ** 2)
        a = np.clip((1.0 - r) * 30, 0, 1) * inside_half
        ang = np.arctan2(v - 0.5, u + 0.02)
        rad = np.sqrt((u + 0.02) ** 2 + (v - 0.5) ** 2)
        veins = np.abs(np.sin(ang * 9)) < 0.08 + 0.05 * (1 - rad)
        cross = np.abs(np.sin(rad * 22)) < 0.05
        base = np.stack([0.98 - 0.1 * rad, 0.96 - 0.12 * rad, 0.86 - 0.05 * rad], -1)
        edge = np.clip((r - 0.82) * 6, 0, 1)
        col = base * (1 - 0.25 * edge[..., None]) + np.array((0.85, 0.75, 0.55)) * 0.25 * edge[..., None]
        col = np.where((veins | cross)[..., None] & (r < 0.95)[..., None], col * 0.82, col)
        eye_spot = np.exp(-(((u - 0.62) / 0.07) ** 2 + ((v - 0.5) / 0.07) ** 2))
        col = col * (1 - 0.3 * eye_spot[..., None]) + np.array((0.95, 0.8, 0.45)) * 0.3 * eye_spot[..., None]
        sel = inside_half
        img[sel, :3] = col[sel]
        img[sel, 3] = a[sel] * (0.85 + 0.15 * (1 - rad[sel]))
    img = img[::-1]   # Blender pixel rows go bottom-up; keep v up
    return img


PROPS = {
    "Wayblade": wayblade, "Sheath": sheath, "BarkShield": bark_shield, "SeedSling": seed_sling,
    "ReedPipe": reed_pipe, "EmberBranch": ember_branch, "FenWings": fen_wings,
    "PracticeSword": practice_sword, "YsoldeStaff": ysolde_staff, "BramAxe": bram_axe,
}
TEX_SIZE = {"YsoldeStaff": 1024, "BarkShield": 1024, "Wayblade": 1024}


def build_prop(pid):
    C.reset_scene()
    mats = []
    objs, sockets = PROPS[pid](mats)
    if pid != "FenWings":
        o = objs[0] if len(objs) == 1 else C.join(objs, pid)
        o.name = pid
        B.setup_region_materials(o, MATS)
        B.set_tint(o, np.ones((len(o.data.vertices), 3)))
        PL.set_attr(o, "uvgroup", 0)
        size = TEX_SIZE.get(pid, 512)
        B.unwrap(o, {0: 1.0}, size=size)
        alb, mask = B.bake_character(o, pid, size=size, ao=(0.08, 0.01), ao_mix=(0.4, 0.4))
        glow = [s.material for s in o.material_slots if s.material and s.material.name == "R_pod"]
        if glow:
            # emissive part as a second material
            me = o.data
            pod_idx = [i for i, s in enumerate(o.material_slots) if s.material and s.material.name == "R_pod"][0]
            mi = np.zeros(len(me.polygons), dtype=np.int32)
            me.polygons.foreach_get("material_index", mi)
            B.final_material(o, pid, alb, mask)
            gm = bpy.data.materials.new(f"M_{pid}_Glow")
            gm.use_nodes = True
            bs = gm.node_tree.nodes.get("Principled BSDF")
            bs.inputs["Base Color"].default_value = (*C.srgb("#c8f088"), 1)
            bs.inputs["Emission Color"].default_value = (*C.srgb("#b8ff70"), 1)
            bs.inputs["Emission Strength"].default_value = 3.0
            me.materials.append(gm)
            me.polygons.foreach_set("material_index", (mi == pod_idx).astype(np.int32))
            me.update()
            B.manifest_set(f"M_{pid}_Glow", B.manifest_entry(alb, shader="emissive", emission="#b8ff70", emission_strength=3.0, smoothness=0.5))
        else:
            B.final_material(o, pid, alb, mask)
        B.manifest_set(f"M_{pid}", B.manifest_entry(alb, mask, shader="lit", smoothness=0.4))
        for nm in ("uvgroup", "tint"):
            if nm in o.data.attributes:
                o.data.attributes.remove(o.data.attributes[nm])
        C.ensure_white_col(o)
        objs = [o]
        print("[char] prop", pid, "tris", C.tri_count(o))
    empties = []
    for sn, pos in sockets.items():
        e = bpy.data.objects.new(sn, None)
        e.location = pos
        C.link(e)
        empties.append(e)
    C.export_fbx(os.path.join(C.PROP_OUT, f"{pid}.fbx"), objs + empties, anim=False)
    # preview
    cam = R.setup(res=(420, 560))
    bpy.data.objects["_prev_ground"].hide_render = True
    zs = np.concatenate([C.verts_np(o)[:, 2] for o in objs])
    cz = (zs.min() + zs.max()) / 2
    span = max(zs.max() - zs.min(), 0.15)
    paths = []
    for yaw in (20, 110):
        R.aim(cam, (0, 0, cz), yaw, 10, span * 1.6 + 0.1, 50)
        paths.append(R.render(os.path.join(C.RENDER_OUT, f"_p_{pid}_{yaw}.png")))
    gr = bpy.data.objects.get("_prev_ground")
    return paths


if __name__ == "__main__":
    args = C.args_after_dashes()
    ids = args or list(PROPS)
    allp = []
    for pid in ids:
        allp += build_prop(pid)
    R.sheet(allp, os.path.join(C.RENDER_OUT, "props_" + ("all" if not args else "_".join(args)) + ".png"), 6)
