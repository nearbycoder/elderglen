"""Small foliage: grass clumps, flower patches, ferns, bushes (incl. cuttable), mushrooms, reeds,
lily pads -> Assets/Game/Art/Environment/Foliage/*.fbx

    blender -b -P ArtSource/environment/build_foliage.py -- [asset ids...]

Cards use the foliage shader: vertex colour R = wind weight (0 at the ground -> 1 at the tips),
G = random phase per clump, B = flutter. Card normals are bent upwards/outwards (custom split
normals) so clumps shade softly like the terrain instead of as flat planes.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402
import env_plants as P  # noqa: E402

V = C.V
CAT = "Foliage"
UP = lambda co: (0.0, 0.0, 1.0)  # noqa: E731


def crossed_cards(b, rnd, material, rects, w, h, n=3, spread=0.0, phase=None, flutter=0.25, bend=0.12, center=(0, 0, 0)):
    phase = rnd.random() if phase is None else phase
    a0 = rnd.random() * math.pi
    for k in range(n):
        a = a0 + k * math.pi / n + rnd.uniform(-0.15, 0.15)
        nrm = V((math.sin(a), -math.cos(a), 0))
        off = V(center) + V((rnd.uniform(-spread, spread), rnd.uniform(-spread, spread), 0))
        hh = h * rnd.uniform(0.85, 1.1)
        card = C.bm_card(off, w * rnd.uniform(0.9, 1.1), hh, rects[rnd.randrange(len(rects))], normal=nrm, bend=bend * hh, segs_v=2)
        b.add(card, material, uv="keep", wind=C.wind_grass(hh, phase, flutter), normal_fn=UP, normal_blend=0.65)


def grass(asset_id, cell, w, h, seed, n=3):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    crossed_cards(b, rnd, "M_GrassCards", [EM.ATLAS4[cell]], w, h, n)
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=f"grass clump ({n} crossed cards, atlas cell {cell}), ~{w:.1f} m wide",
                   render_kw=dict(pitch=15))


def grass_patch(asset_id, seed, size=2.6, clumps=12, cells=(0, 1)):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    for k in range(clumps):
        r = size / 2 * math.sqrt(rnd.random())
        a = rnd.random() * math.tau
        cell = cells[rnd.randrange(len(cells))]
        s = rnd.uniform(0.6, 0.95)
        crossed_cards(b, rnd, "M_GrassCards", [EM.ATLAS4[cell]], s, s * 0.85, 2, center=(math.cos(a) * r, math.sin(a) * r, 0))
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=f"grass patch ~{size} m across ({clumps} clumps)", render_kw=dict(pitch=22))


def flowers(asset_id, cell, seed, w=0.75):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    crossed_cards(b, rnd, "M_Flowers", [EM.ATLAS4[cell]], w, w, 3, spread=0.08)
    crossed_cards(b, rnd, "M_GrassCards", [EM.ATLAS4[0]], w * 0.8, w * 0.55, 2, spread=0.15)
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=f"flower patch (Flowers atlas cell {cell}) + grass", render_kw=dict(pitch=15))


def fern(asset_id, seed, fronds=10, length=1.1):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    for k in range(fronds):
        a = k / fronds * math.tau + rnd.uniform(-0.25, 0.25)
        d = V((math.cos(a), math.sin(a), 0))
        L = length * rnd.uniform(0.75, 1.1)
        el0 = math.radians(rnd.uniform(64, 82))
        pts = []
        p = V((0, 0, 0.02)) + d * 0.04
        for i in range(7):
            t = i / 6
            el = el0 * (1 - t) ** 1.3 - math.radians(30) * t * t
            if i:
                p = p + (d * math.cos(el) + V((0, 0, math.sin(el)))) * (L / 6)
            pts.append(p.copy())
        widths = [0.06 + 0.36 * math.sin(math.pi * min(1, t / 0.95)) ** 0.7 for t in [i / 6 for i in range(7)]]
        side = d.cross(V((0, 0, 1))).normalized()
        strip = P.bm_strip(pts, widths, EM.ATLAS2[k % 2], side=side)
        phase = rnd.random()
        b.add(strip, "M_Fern", uv="keep", wind=lambda co, L=L, ph=phase: (min(1, math.hypot(co.x, co.y) / L), ph, 0.5),
              normal_fn=lambda co: (co.x * 0.4, co.y * 0.4, 1.0), normal_blend=0.7)
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=f"fern, {fronds} arching fronds, ~{length * 1.6:.1f} m across", render_kw=dict(pitch=30))


def bush(asset_id, seed, radius=0.55, height=1.0, cards=34, leaf="M_LeafBroad", cuttable=False):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    centre = V((0, 0, height * 0.52))
    # woody base: a few twigs fanning out of the ground
    for k in range(6):
        a = rnd.random() * math.tau
        d = V((math.cos(a) * 0.6, math.sin(a) * 0.6, 1)).normalized()
        L = height * rnd.uniform(0.5, 0.75)
        pts = [V((0, 0, -0.05)), d * L * 0.5 + V((rnd.uniform(-.05, .05), 0, 0)), d * L]
        b.add(C.bm_tube(pts, [0.035, 0.022, 0.008], segs=5, cap_start=False, uv_metres=1.0, tip_point=True), "M_BarkOak", uv="keep")
    phase = rnd.random()
    for k in range(cards):
        # points on an upper-heavy ellipsoid shell
        z = rnd.uniform(-0.55, 1.0)
        a = rnd.random() * math.tau
        rr = math.sqrt(max(0, 1 - z * z))
        dirv = V((math.cos(a) * rr, math.sin(a) * rr, z))
        c = centre + V((dirv.x * radius * 0.75, dirv.y * radius * 0.75, dirv.z * height * 0.36))
        nrm = (dirv + V((rnd.gauss(0, .3), rnd.gauss(0, .3), rnd.gauss(0, .3)))).normalized()
        s = radius * rnd.uniform(1.0, 1.3)
        card = P.bm_card_oriented(c, s, s, EM.ATLAS4[rnd.randrange(4)], nrm, (0, 0, 1), rnd.uniform(-0.8, 0.8))
        b.add(card, leaf, uv="keep", wind=lambda co, h=height, ph=phase: (min(1, max(0.1, co.z / h)), ph, 0.7),
              normal_center=centre - V((0, 0, height * 0.25)))
    ob = b.build(ao_dist=0.5)
    objs = [ob]
    pts = [V((math.cos(a) * radius * 0.85, math.sin(a) * radius * 0.85, z)) for a in [i * math.tau / 8 for i in range(8)]
           for z in (0.0, height * 0.75)] + [V((0, 0, height))]
    objs.append(C.collider_hull(pts))
    note = f"bush ~{radius * 2:.1f} m wide, {height:.1f} m tall"
    if cuttable:
        note += "; CUTTABLE (sword): swap for leaf-burst VFX + drop on hit"
    C.finish_asset(objs, CAT, asset_id, notes=note, render_kw=dict(pitch=18))


def mushrooms(asset_id, seed, kind="red", count=3):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    cap_mat = {"red": "M_MushroomRed", "brown": "M_MushroomBrown", "glow": "M_MushroomGlow", "pale": "M_Mushroom"}[kind]
    for k in range(count):
        a = rnd.random() * math.tau
        r = 0.0 if k == 0 else rnd.uniform(0.12, 0.3)
        base = V((math.cos(a) * r, math.sin(a) * r, 0))
        s = (1.0 if k == 0 else rnd.uniform(0.45, 0.8)) * {"red": 1.0, "brown": 0.8, "glow": 0.9, "pale": 1.1}[kind]
        h = 0.28 * s * (1.5 if kind in ("pale", "glow") else 1.0)
        cr = 0.14 * s * (0.8 if kind in ("pale", "glow") else 1.0)
        lean = V((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 1)).normalized()
        stem_top = base + lean * h
        sp_, sr_ = C.smooth_path([base - V((0, 0, 0.02)), base + lean * h * 0.08, base + lean * h * 0.5, stem_top],
                                 [cr * 0.42, cr * 0.36, cr * 0.24, cr * 0.21], sub=3)       # bulbous foot, slender stem
        b.add(C.bm_tube(sp_, sr_, segs=14, cap_start=False, uv_metres=0.3), "M_Mushroom", uv="keep", smooth=True)
        if kind == "red":   # skirt (annulus) under the cap
            ring = [stem_top - lean * h * 0.22 + V((math.cos(t) * cr * 0.3, math.sin(t) * cr * 0.3, 0)) for t in
                    [i * math.tau / 16 for i in range(17)]]
            b.add(C.bm_tube(ring, [cr * 0.06] * 17, segs=5, cap_start=False, cap_end=False, flat=0.5), "M_Mushroom", uv="box",
                  smooth=True)
        dome = 0.55 if kind == "red" else (0.85 if kind in ("pale", "glow") else 0.45)
        prof = [(cr * 0.2, -0.01), (cr * 0.85, -0.02), (cr, 0.0)]
        for i in range(1, 6):
            t = i / 6
            prof.append((cr * math.cos(t * math.pi / 2) ** 0.8, cr * dome * math.sin(t * math.pi / 2)))
        prof.append((0.0, cr * dome))
        cap = C.bm_lathe(prof, segs=20, uv_metres=0.4, close_bottom=True, close_top=False)
        C.transform(cap, loc=stem_top, rot=(lean.y * -0.6, lean.x * 0.6, 0))
        b.add(cap, cap_mat, uv="keep", smooth=True)
        if kind == "red":
            for j in range(rnd.randint(5, 8)):
                aa = rnd.random() * math.tau
                tt = rnd.uniform(0.2, 0.85)
                sp = V((math.cos(aa) * cr * math.cos(tt * math.pi / 2) * 0.95, math.sin(aa) * cr * math.cos(tt * math.pi / 2) * 0.95,
                        cr * dome * math.sin(tt * math.pi / 2) * 1.02)) + stem_top
                b.add(C.bm_sphere(cr * 0.11, sp, (1, 1, 0.45), subd=2), "M_Mushroom", smooth=True)
    ob = b.build(ao_dist=0.25)
    C.finish_asset([ob], CAT, asset_id, notes=f"mushroom cluster ({kind}), {count} caps", render_kw=dict(pitch=25))


def reeds(asset_id, seed, h=1.8, n=4, spread=0.25):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    crossed_cards(b, rnd, "M_Reeds", EM.ATLAS2, h * 0.5, h, n, spread=spread, flutter=0.15, bend=0.05)
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=f"reeds/cattails {h} m tall (waterside)", render_kw=dict(pitch=10))


def lilypads(asset_id, seed, count=6):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    for k in range(count):
        a = rnd.random() * math.tau
        r = rnd.uniform(0, 0.7)
        c = V((math.cos(a) * r, math.sin(a) * r, 0.01))
        pr = rnd.uniform(0.12, 0.22)
        notch = rnd.random() * math.tau
        outline = []
        for i in range(18):
            t = notch + 0.35 + i / 17 * (math.tau - 0.7)
            outline.append((c.x + math.cos(t) * pr, c.y + math.sin(t) * pr))
        outline.append((c.x, c.y))
        pad = C.bm_extrude(outline, 0.0, 0.012)
        b.add(pad, "M_WoodGreen" if False else "M_LilyPad", smooth=40)
        if rnd.random() < 0.35:
            fl = V((c.x, c.y, 0.02))
            for i in range(8):
                aa = i / 8 * math.tau
                petal = C.bm_sphere(0.03, fl + V((math.cos(aa) * 0.035, math.sin(aa) * 0.035, 0.02)), (1.6, 0.7, 0.5), subd=2)
                C.transform(petal)
                b.add(petal, "M_Mushroom", smooth=True)
            b.add(C.bm_sphere(0.02, fl + V((0, 0, 0.03)), subd=2), "M_ClothYellow", smooth=True)
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes="lily pads floating at Z=0 (place on the water surface)", render_kw=dict(pitch=45))


ASSETS = {
    "Grass_A": lambda: grass("Grass_A", 0, 0.85, 0.75, 1),
    "Grass_B": lambda: grass("Grass_B", 1, 0.95, 1.0, 2),
    "Grass_C": lambda: grass("Grass_C", 2, 0.85, 0.8, 3),
    "Grass_D": lambda: grass("Grass_D", 3, 0.85, 0.8, 4),
    "GrassPatch_A": lambda: grass_patch("GrassPatch_A", 5),
    "GrassPatch_B": lambda: grass_patch("GrassPatch_B", 6, 3.0, 14, (0, 1, 2, 3)),
    "Flowers_Daisy": lambda: flowers("Flowers_Daisy", 0, 11),
    "Flowers_Bluebell": lambda: flowers("Flowers_Bluebell", 1, 12),
    "Flowers_Poppy": lambda: flowers("Flowers_Poppy", 2, 13),
    "Flowers_Lupin": lambda: flowers("Flowers_Lupin", 3, 14, 0.9),
    "Fern_A": lambda: fern("Fern_A", 21, 10, 1.0),
    "Fern_B": lambda: fern("Fern_B", 22, 13, 1.35),
    "Bush_Cuttable_A": lambda: bush("Bush_Cuttable_A", 31, 0.5, 0.95, 32, cuttable=True),
    "Bush_Cuttable_B": lambda: bush("Bush_Cuttable_B", 32, 0.55, 0.85, 34, "M_LeafOak", cuttable=True),
    "Bush_Large_A": lambda: bush("Bush_Large_A", 33, 1.1, 1.8, 70),
    "Bush_Large_B": lambda: bush("Bush_Large_B", 34, 1.4, 1.6, 90, "M_LeafOak"),
    "Mushroom_Red": lambda: mushrooms("Mushroom_Red", 41, "red", 3),
    "Mushroom_Brown": lambda: mushrooms("Mushroom_Brown", 42, "brown", 6),
    "Mushroom_Pale": lambda: mushrooms("Mushroom_Pale", 43, "pale", 4),
    "Mushroom_Glow": lambda: mushrooms("Mushroom_Glow", 44, "glow", 5),
    "Reeds_A": lambda: reeds("Reeds_A", 51, 1.8, 4),
    "Reeds_B": lambda: reeds("Reeds_B", 52, 1.4, 3, 0.15),
    "LilyPads_A": lambda: lilypads("LilyPads_A", 61),
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=6, cell=260)


if __name__ == "__main__":
    main()
