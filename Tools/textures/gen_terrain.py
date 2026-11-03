"""Terrain layer textures for Elderglen (seamless 1024^2 albedo / normal / mask).

    .venv/bin/python Tools/textures/gen_terrain.py [name ...]

Writes Assets/Game/Art/Textures/terrain/T_Terrain<Name>_{albedo,normal,mask}.png and 3x3 tiled
previews into ArtSource/_renders/environment/textures/. Mask: R metal 0, G AO, B height, A smoothness.
Recommended Unity TerrainLayer tile sizes are listed in TILE_METRES (also in docs/progress/environment.md).
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import (Canvas, normal_from_height, rounded_cells, ROOT, ao_from_height, blade_outline, blur, contrast, fbm, fft_noise,
                        hexrgb, hsv_jitter, jittered_grid, leaf_outline, lerp, norm01, poisson_points,
                        ramp, ridged, save_set, smoothstep, tile_preview, voronoi, warp)

N = 1024
PREV = os.path.join(ROOT, "ArtSource", "_renders", "environment", "textures")

TILE_METRES = {
    "Grass": 3.0, "ForestFloor": 3.0, "DirtPath": 3.0, "Cobble": 3.0,
    "Rock": 6.0, "RiverbedSand": 2.5, "FieldFlowers": 3.0,
}


def sample(a, x, y):
    n = a.shape[0]
    return a[int(y) % n, int(x) % n]


# ----------------------------------------------------------------------------- grass

def paint_grass(seed, palette, base_stops, count=42000, flowers=None, length=(12, 30), width=(2.2, 4.2),
                dry=0.0):
    rng = np.random.default_rng(seed)
    # under-layer: soil/thatch mix seen between blades
    soil = fbm(N, 8, 6, 0.55, seed + 1)
    under = ramp(soil, base_stops)
    patch = fft_noise(N, 3, 10, 1.0, seed + 2)          # lush vs. dry patches (mid frequency, subtle)
    clump_n = fft_noise(N, 20, 60, 0.5, seed + 3)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", under)
    cv.set_base("h", soil * 0.18)

    # clumps: blades radiate from clump centres (top-down grass reads as starbursts)
    centres = poisson_points(N, 9.0, seed + 4)
    segs = []
    per = max(1, count // len(centres))
    pal = [hexrgb(c) for c in palette]
    for cx, cy in centres:
        p = sample(patch, cx, cy)
        base_col = pal[rng.integers(len(pal))]
        dry_t = np.clip((p - 0.7) * 2 + dry, 0, 1)
        for _ in range(per + rng.integers(-2, 3)):
            a = rng.random() * 2 * math.pi
            r0 = rng.random() * 5
            bx, by = cx + math.cos(a) * r0, cy + math.sin(a) * r0
            L = rng.uniform(*length) * (0.8 + 0.4 * sample(clump_n, bx, by))
            W = rng.uniform(*width)
            bend = rng.uniform(-0.25, 0.25)
            col = hsv_jitter(base_col, rng, 0.025, 0.12, 0.14)
            col = lerp(col, hexrgb("#b5a75a"), dry_t * rng.uniform(0.15, 0.5))
            hgt = rng.uniform(0.55, 1.0)
            pts = blade_outline(bx, by, L, W, a + rng.uniform(-0.4, 0.4), bend, steps=6)
            # split the blade into 3 bands (dark root -> bright tip) for z-sorted painting
            m = len(pts) // 2
            left, right = pts[:m], pts[m:][::-1]
            k = len(left)
            for b in range(3):
                i0, i1 = int(b * (k - 1) / 3), int((b + 1) * (k - 1) / 3)
                poly = left[i0:i1 + 1] + right[i0:i1 + 1][::-1]
                t = (b + 0.5) / 3
                shade = 0.48 + 0.62 * t
                c = np.clip(col * shade + np.array([0.02, 0.03, -0.01]) * t, 0, 1)
                h = 0.2 + hgt * (0.25 + 0.75 * t)
                segs.append((h, poly, c))
    segs.sort(key=lambda s: s[0])
    for h, poly, c in segs:
        cv.poly(poly, {"rgb": c, "h": h})

    if flowers:
        heads = []
        for spec in flowers:
            pts = poisson_points(N, spec["spacing"], seed + spec["seed"])
            dens = fft_noise(N, 4, 12, 1.0, seed + spec["seed"] + 1)
            for x, y in pts:
                if sample(dens, x, y) < spec.get("thresh", 0.5):
                    continue
                heads.append((x, y, spec))
        rng.shuffle(heads)
        for x, y, spec in heads:
            r = spec["size"] * rng.uniform(0.75, 1.25)
            col = hsv_jitter(hexrgb(spec["petal"]), rng, 0.02, 0.1, 0.08)
            npet = spec.get("petals", 5)
            rot = rng.random() * 6.28
            for i in range(npet):
                a = rot + i * 2 * math.pi / npet
                cv.poly(leaf_outline(x, y, r, r * spec.get("pw", 0.75), a, tip=0.6, steps=5),
                        {"rgb": col * rng.uniform(0.88, 1.05), "h": 0.97})
            if spec.get("centre"):
                cv.ellipse(x, y, r * 0.3, r * 0.3, {"rgb": hexrgb(spec["centre"]), "h": 1.0})

    rgb = cv.get("rgb")
    h = cv.get("h")
    ao = ao_from_height(h, 3, 1.4) * (0.55 + 0.45 * smoothstep(0.1, 0.6, h))
    rgb = rgb * (0.75 + 0.25 * ao[..., None])
    smooth = 0.12 + 0.22 * smoothstep(0.4, 1.0, h)
    return rgb, h, ao, smooth


def grass():
    palette = ["#4f7a22", "#5d8a28", "#6e9a2e", "#467026", "#7aa53a", "#58822c", "#3f6a24"]
    base = [(0, "#1c260f"), (0.5, "#2e3d17"), (0.8, "#4a4a22"), (1, "#5a5230")]
    return paint_grass(11, palette, base)


def field_flowers():
    palette = ["#6f9a2e", "#82a83a", "#93b244", "#5e8a2a", "#a3b44e", "#7a9e34"]
    base = [(0, "#26300f"), (0.5, "#3a4519"), (1, "#6a6236")]
    flowers = [
        dict(spacing=24, seed=40, petal="#f4f1e6", centre="#e8b62a", size=5.5, petals=9, pw=0.45, thresh=0.42),
        dict(spacing=30, seed=50, petal="#f2c22b", centre="#d6901c", size=4.0, petals=5, pw=0.9, thresh=0.5),
        dict(spacing=34, seed=60, petal="#9a7fd0", centre="#f0e2a0", size=3.6, petals=5, pw=0.8, thresh=0.55),
        dict(spacing=38, seed=70, petal="#e48aa8", size=3.2, petals=7, pw=0.6, thresh=0.6),
    ]
    return paint_grass(21, palette, base, count=34000, flowers=flowers, dry=0.05)


# ----------------------------------------------------------------------------- forest floor

def forest_floor():
    rng = np.random.default_rng(31)
    # moss base: fine bumpy cushions
    cushions = fbm(N, 16, 6, 0.55, 32)
    fine = fft_noise(N, 120, 512, 0.0, 33)
    moss_h = norm01(cushions * 0.7 + fine * 0.3)
    moss_rgb = ramp(moss_h, [(0, "#1f2c10"), (0.45, "#3d5419"), (0.75, "#5e7a24"), (1, "#86a03a")])
    soil = ramp(fbm(N, 10, 5, 0.5, 34), [(0, "#20160d"), (0.6, "#3a2817"), (1, "#54402a")])
    mossy = smoothstep(0.36, 0.52, fbm(N, 5, 5, 0.55, 35))        # where moss dominates
    base = lerp(soil, moss_rgb, mossy)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", base)
    cv.set_base("h", moss_h * 0.35 * mossy + 0.05)

    items = []
    litter = fbm(N, 6, 4, 0.5, 36)
    leaf_cols = ["#6a4426", "#7a5230", "#8e6634", "#5a3a22", "#4a3220", "#7e6a3e", "#5e5a30", "#94723e", "#3e2a1a", "#6e5a40"]
    for x, y in poisson_points(N, 7.5, 37):
        lt = sample(litter, x, y) * (1 - sample(mossy, x, y) * 0.95)
        if rng.random() > lt * 1.5:
            continue
        L = rng.uniform(14, 34)
        Wd = L * rng.uniform(0.38, 0.6)
        col = hsv_jitter(hexrgb(leaf_cols[rng.integers(len(leaf_cols))]), rng, 0.03, 0.2, 0.25) * 0.92
        a = rng.random() * 6.28
        h = rng.uniform(0.35, 0.9)
        items.append((h, "leaf", (x, y, L, Wd, a, rng.uniform(-0.3, 0.3)), col))
    for x, y in poisson_points(N, 30, 38):
        if rng.random() < 0.55:
            continue
        L = rng.uniform(25, 90)
        a = rng.random() * 6.28
        pts = [(x, y)]
        for i in range(4):
            a += rng.uniform(-0.35, 0.35)
            pts.append((pts[-1][0] + math.cos(a) * L / 4, pts[-1][1] + math.sin(a) * L / 4))
        col = hsv_jitter(hexrgb("#4a3826"), rng, 0.02, 0.1, 0.2)
        items.append((rng.uniform(0.5, 0.95), "twig", (pts, rng.uniform(1.6, 3.4)), col))
    for x, y in poisson_points(N, 9, 39):          # pine needles
        if rng.random() < 0.6:
            continue
        a = rng.random() * 6.28
        L = rng.uniform(10, 18)
        col = hsv_jitter(hexrgb("#8a6a3a"), rng, 0.03, 0.2, 0.2)
        items.append((rng.uniform(0.3, 0.7), "needle", ((x, y), (x + math.cos(a) * L, y + math.sin(a) * L)), col))
    items.sort(key=lambda s: s[0])
    for h, kind, g, col in items:
        if kind == "leaf":
            x, y, L, Wd, a, crv = g
            outline = leaf_outline(x, y, L, Wd, a, tip=0.75, steps=8, curve=crv * 0.2)
            cv.poly(outline, {"rgb": col, "h": h})
            # midrib + lighter half for a painted look
            half = leaf_outline(x, y, L, Wd * 0.5, a, tip=0.75, steps=8, curve=crv * 0.2)
            cv.poly(half[:len(half) // 2] + [(x + math.cos(a) * L, y + math.sin(a) * L)],
                    {"rgb": np.clip(col * 1.12, 0, 1), "h": h + 0.01})
            cv.line([(x, y), (x + math.cos(a) * L * 0.95, y + math.sin(a) * L * 0.95)], 0.8,
                    {"rgb": col * 0.7, "h": h + 0.015})
        elif kind == "twig":
            pts, w = g
            cv.line(pts, w, {"rgb": col, "h": h})
            cv.line([(p[0] - w * 0.25, p[1] - w * 0.25) for p in pts], max(0.6, w * 0.35), {"rgb": col * 1.35, "h": h + 0.01})
        else:
            cv.line(list(g), 1.2, {"rgb": col, "h": h})
    rgb = cv.get("rgb")
    h = cv.get("h")
    ao = ao_from_height(h, 4, 1.3)
    rgb = rgb * (0.7 + 0.3 * ao[..., None])
    smooth = 0.15 + 0.15 * (1 - mossy) * smoothstep(0.3, 0.9, h)
    return rgb, h, ao, smooth


# ----------------------------------------------------------------------------- pebbles helper

def pebble_poly(rng, x, y, r, sides=11, irr=0.22, squash=None):
    a0 = rng.random() * 6.28
    sq = squash if squash is not None else rng.uniform(0.6, 1.0)
    pts = []
    for i in range(sides):
        a = a0 + i * 2 * math.pi / sides
        rr = r * (1 + rng.uniform(-irr, irr))
        px, py = math.cos(a) * rr, math.sin(a) * rr * sq
        rot = rng.random() * 6.28 if i == 0 else rot
        pts.append((px, py))
    c, s = math.cos(a0), math.sin(a0)
    return [(x + px * c - py * s, y + px * s + py * c) for px, py in pts]


def paint_pebbles(cv, rng, points, rad, cols, hbase, dome=True, filt=None):
    """Draw pebbles as concentric shrinking polygons -> dome height + shading highlight top-left."""
    for x, y in points:
        if filt is not None and not filt(x, y):
            continue
        r = rng.uniform(*rad)
        col = hsv_jitter(hexrgb(cols[rng.integers(len(cols))]), rng, 0.02, 0.15, 0.18)
        poly = pebble_poly(rng, x, y, r)
        rings = 4 if dome else 1
        for k in range(rings):
            f = 1 - k / rings * 0.75
            ox, oy = -k * r * 0.07, -k * r * 0.07
            pp = [(x + (px - x) * f + ox, y + (py - y) * f + oy) for px, py in poly]
            cv.poly(pp, {"rgb": np.clip(col * (0.82 + 0.1 * k), 0, 1), "h": hbase + 0.12 * (k + 1) / rings})


# ----------------------------------------------------------------------------- dirt path

def dirt_path():
    rng = np.random.default_rng(41)
    n1 = fbm(N, 6, 7, 0.55, 42)
    n2 = fbm(N, 24, 5, 0.5, 43)
    f1, f2, _ = voronoi(N, poisson_points(N, 60, 44))
    cracks = 1 - smoothstep(0.0, 4.0, (f2 - f1))
    cracks = blur(cracks, 1.2) * smoothstep(0.6, 0.75, fbm(N, 6, 4, 0.5, 45)) * 0.6
    h0 = norm01(n1 * 0.6 + n2 * 0.4) * 0.35 - cracks * 0.15 + 0.2
    col = ramp(norm01(n1 * 0.5 + n2 * 0.5), [(0, "#3e3022"), (0.4, "#5e4a36"), (0.7, "#7a6448"), (1, "#97815f")])
    grit = fft_noise(N, 200, 512, 0.0, 46)
    col = col * (0.9 + 0.2 * grit[..., None])
    col = col * (1 - cracks[..., None] * 0.45)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", col)
    cv.set_base("h", np.clip(h0, 0, 1))
    stones = ["#6e6252", "#7a6e5c", "#5e5446", "#857660", "#6a5a46", "#8a7c66"]
    paint_pebbles(cv, rng, poisson_points(N, 26, 47), (2.5, 6), stones, 0.42,
                  filt=lambda x, y: rng.random() < 0.6)
    paint_pebbles(cv, rng, poisson_points(N, 90, 48), (8, 16), stones, 0.5,
                  filt=lambda x, y: rng.random() < 0.5)
    rgb = cv.get("rgb")
    h = cv.get("h")
    ao = ao_from_height(h, 4, 1.2)
    rgb = rgb * (0.72 + 0.28 * ao[..., None])
    smooth = 0.1 + 0.25 * smoothstep(0.5, 0.65, h)
    return rgb, h, ao, smooth


# ----------------------------------------------------------------------------- cobble

def cobble():
    rng = np.random.default_rng(51)
    pts = poisson_points(N, 62, 52)
    wx = (fbm(N, 6, 3, 0.5, 60) - 0.5) * 12
    wy = (fbm(N, 6, 3, 0.5, 61) - 0.5) * 12
    f1, f2, idx = voronoi(N, pts, wx, wy)
    gap = 4.0 + (fbm(N, 10, 3, 0.5, 53) - 0.5) * 4
    mask, inner = rounded_cells(f1, f2, gap, 4.0)
    dome = np.clip(inner / 16.0, 0, 1)
    dome = 1 - (1 - dome) ** 2.2                       # rounded shoulders, flattish worn tops
    surf = fbm(N, 24, 6, 0.6, 54)
    grain = fft_noise(N, 180, 512, 0.0, 62)
    chips = smoothstep(0.72, 0.85, fft_noise(N, 40, 160, 0.4, 55)) * (1 - dome * 0.6)
    n_cells = len(pts)
    idx = np.clip(idx, 0, n_cells - 1)
    cell_h = rng.uniform(0.8, 1.0, n_cells)[idx]
    h_stone = 0.35 + 0.45 * dome * cell_h + (surf - 0.5) * 0.08 - chips * 0.06
    gap_n = fbm(N, 16, 5, 0.5, 56)
    h = np.where(mask, h_stone, 0.12 + gap_n * 0.12).astype(np.float32)
    h = blur(h, 0.8)
    palette = np.stack([hexrgb(c) for c in ["#8d877b", "#7f7b72", "#9a9282", "#76726a", "#a39a86",
                                            "#857a68", "#82827c", "#958a76", "#6e665c"]])
    cell_col = palette[rng.integers(len(palette), size=n_cells)] * rng.uniform(0.9, 1.06, (n_cells, 1))
    sc = cell_col[idx]
    sc = sc * (0.8 + 0.3 * surf[..., None]) * (0.92 + 0.16 * grain[..., None])
    sc = sc * (0.72 + 0.34 * dome[..., None])          # worn bright tops, darker shoulders
    sc = lerp(sc, sc * 0.75 + hexrgb("#3a2c1e") * 0.25, chips * 0.6)
    moss_amt = smoothstep(0.35, 0.65, fbm(N, 5, 4, 0.5, 57))
    gap_col = lerp(ramp(gap_n, [(0, "#2a1e14"), (1, "#56422c")]),
                   ramp(gap_n, [(0, "#2a3c18"), (0.6, "#4c6a2a"), (1, "#7a9638")]), moss_amt)
    creep = (1 - smoothstep(0, 8, inner)) * moss_amt * smoothstep(0.35, 0.65, fft_noise(N, 40, 160, 0.3, 58))
    sc = lerp(sc, hexrgb("#5a7a2c") * (0.8 + 0.4 * gap_n[..., None]), creep * 0.85)
    lichen = smoothstep(0.8, 0.9, fft_noise(N, 30, 120, 0.5, 59)) * mask
    sc = lerp(sc, hexrgb("#b0ad88"), lichen * 0.3)
    m = blur(mask.astype(np.float32), 0.7)
    rgb = lerp(gap_col, sc, m)
    ao = ao_from_height(h, 6, 1.5) * (0.55 + 0.45 * m)
    rgb = rgb * (0.7 + 0.3 * ao[..., None])
    smooth = 0.1 + m * (0.15 + 0.15 * dome) - creep * 0.1
    return rgb, h, ao, smooth


# ----------------------------------------------------------------------------- rock / cliff

def rock():
    """Stylised cliff rock: chiselled planar facets on horizontal strata, partial fractures,
    granular speckle and lichen. Strata run along U (horizontal on cliffs with box/triplanar UVs)."""
    rng = np.random.default_rng(61)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    wx = (fbm(N, 3, 4, 0.5, 62) - 0.5) * 50
    wy = (fbm(N, 3, 4, 0.5, 63) - 0.5) * 24
    # facets: voronoi cells stretched horizontally, each a tilted plane
    pts = jittered_grid(11, 22, N, 0.9, 66)
    f1, f2, idx = voronoi(N, pts, wx, wy)
    k = len(pts)
    tilt = rng.normal(0, 1, (k, 2)) * np.array([0.35, 0.8])
    cx, cy = pts[idx, 0], pts[idx, 1]
    dx = (xx - cx + N / 2) % N - N / 2
    dy = (yy - cy + N / 2) % N - N / 2
    planes = (tilt[idx, 0] * dx + tilt[idx, 1] * dy) / 90.0 + rng.uniform(-0.3, 0.3, k)[idx]
    edge = f2 - f1
    # strata: horizontal layered ledges
    sp = (yy + wy) / N * 9 + (fbm(N, 2, 3, 0.5, 64) - 0.5) * 2.5
    strata = (sp % 1.0)
    ledge = smoothstep(0.0, 0.04, strata) * (1 - strata * 0.6)
    rid = warp(ridged(N, 6, 5, 65), wx, wy)
    fine = fbm(N, 40, 5, 0.6, 69)
    grain = fft_noise(N, 200, 512, 0.0, 70)
    # partial fractures: only some cell borders crack
    crack_keep = smoothstep(0.55, 0.7, fbm(N, 6, 3, 0.5, 67))
    cr = (1 - smoothstep(0.3, 2.5, edge)) * crack_keep
    h = planes * 0.18 + ledge * 0.12 + rid * 0.3 + fine * 0.2 - cr * 0.2
    h = norm01(blur(h, 0.6))
    c_n = norm01(fbm(N, 5, 5, 0.5, 71) * 0.75 + rng.uniform(0, 1, k)[idx] * 0.25)
    col = ramp(c_n, [(0, "#5c5750"), (0.35, "#736c64"), (0.65, "#8a8278"), (1, "#a09684")])
    warm = smoothstep(0.55, 0.8, fbm(N, 4, 4, 0.5, 72))
    col = lerp(col, col * hexrgb("#c8a888") * 1.25, warm * 0.35)  # iron-stained warm bands
    col = col * (0.85 + 0.25 * fine[..., None]) * (0.9 + 0.2 * grain[..., None])
    # light upward-facing facets (sky-lit tops), dark undersides of ledges
    facet_lit = np.clip(0.5 + tilt[idx, 1] * 0.4, 0, 1)
    col = col * (0.93 + 0.14 * facet_lit[..., None])
    col = col * (0.94 + 0.08 * ledge[..., None])
    col = col * (1 - cr[..., None] * 0.25)
    lich = smoothstep(0.8, 0.87, fft_noise(N, 40, 180, 0.6, 73)) * smoothstep(0.45, 0.6, h)
    col = lerp(col, hexrgb("#c2c0a0"), lich * 0.5)
    lich2 = smoothstep(0.83, 0.9, fft_noise(N, 50, 200, 0.6, 74))
    col = lerp(col, hexrgb("#a2a44c"), lich2 * 0.4)
    moss = smoothstep(0.55, 0.75, fbm(N, 6, 4, 0.5, 75)) * smoothstep(0.3, 0.1, h)
    col = lerp(col, hexrgb("#41601e") * (0.8 + 0.4 * fine[..., None]), moss * 0.8)
    ao = ao_from_height(h, 8, 1.6)
    col = col * (0.65 + 0.35 * ao[..., None])
    smooth = 0.1 + 0.15 * fine * (1 - moss)
    return col, h, ao, smooth


# ----------------------------------------------------------------------------- riverbed

def riverbed():
    rng = np.random.default_rng(81)
    sand_n = fbm(N, 12, 6, 0.55, 82)
    ripples = np.sin((np.mgrid[0:N, 0:N][1] / N * 18 + fbm(N, 3, 3, 0.5, 83) * 3) * 2 * math.pi) * 0.5 + 0.5
    sand_h = sand_n * 0.2 + ripples * 0.05 + 0.15
    sand = ramp(sand_n, [(0, "#6e6250"), (0.5, "#8f826a"), (1, "#b0a283")])
    sand = sand * (0.9 + 0.2 * fft_noise(N, 220, 512, 0.0, 84)[..., None])
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", sand)
    cv.set_base("h", sand_h)
    cols = ["#7d7568", "#958b7a", "#5f5a55", "#a49580", "#6c6f6c", "#8a7460", "#b8ae9a", "#55504a", "#7a6a5c"]
    dens = fbm(N, 5, 4, 0.5, 85)
    paint_pebbles(cv, rng, poisson_points(N, 18, 86), (4, 10), cols, 0.3,
                  filt=lambda x, y: rng.random() < 0.25 + sample(dens, x, y) * 0.9)
    paint_pebbles(cv, rng, poisson_points(N, 34, 87), (9, 18), cols, 0.35,
                  filt=lambda x, y: rng.random() < sample(dens, x, y) * 0.8)
    paint_pebbles(cv, rng, poisson_points(N, 9, 88), (1.5, 3.5), cols, 0.25,
                  filt=lambda x, y: rng.random() < 0.5)
    rgb = cv.get("rgb")
    h = cv.get("h")
    ao = ao_from_height(h, 4, 1.3)
    rgb = rgb * (0.7 + 0.3 * ao[..., None])
    peb = smoothstep(0.32, 0.4, h)
    smooth = 0.3 + 0.25 * peb
    return rgb, h, ao, smooth


SETS = {
    "Grass": (grass, 5.0), "FieldFlowers": (field_flowers, 5.0), "ForestFloor": (forest_floor, 5.0),
    "DirtPath": (dirt_path, 4.0), "Cobble": (cobble, 6.0), "Rock": (rock, 6.0), "RiverbedSand": (riverbed, 5.0),
}


def main(names):
    for name in names or SETS:
        t = time.time()
        fn, strength = SETS[name]
        rgb, h, ao, smooth = fn()
        normal = normal_from_height(blur(h, 0.8), strength * 1.6)
        save_set("terrain", "Terrain" + name, rgb, height=h, normal=normal, ao=ao, smooth=smooth)
        tile_preview(os.path.join(PREV, f"terrain_{name}_3x3.png"), rgb)
        print(f"{name}: {time.time() - t:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
