"""Environment kit material textures (tiling surfaces) for Elderglen.

    .venv/bin/python Tools/textures/gen_env_textures.py [name ...]

Writes Assets/Game/Art/Textures/env/T_<Name>_{albedo,normal,mask}.png (1024^2, seamless).
`METRES` gives the real-world size one texture tile covers; the Blender kit generators map UVs
with the same numbers (ArtSource/lib/env_materials.py), so the manifest tiling stays [1, 1].
U runs horizontally / around, V vertically / along (bark, roots and rope grain run along V).
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import (Canvas, contrast, ROOT, ao_from_height, blade_outline, blur, edt_wrap, fbm, fft_noise,
                        hexrgb, hsv_jitter, jittered_grid, leaf_outline, lerp, norm01, normal_from_height,
                        poisson_points, ramp, ridged, rounded_cells, save_set, smoothstep, tile_preview,
                        voronoi, warp)

N = 1024
PREV = os.path.join(ROOT, "ArtSource", "_renders", "environment", "textures")
YY, XX = np.mgrid[0:N, 0:N].astype(np.float32)


def sample(a, x, y):
    n = a.shape[0]
    return a[int(y) % n, int(x) % n]


# ----------------------------------------------------------------------------- bark

def bark_oak():
    """Deep vertical furrows broken into plates, moss in the furrows, lichen."""
    wx = (fbm(N, 3, 4, 0.5, 1) - 0.5) * 40
    wy = (fbm(N, 2, 3, 0.5, 2) - 0.5) * 80
    # plates: voronoi stretched along V (vertical)
    pts = jittered_grid(9, 5, N, 0.9, 3)
    f1, f2, idx = voronoi(N, pts, wx, wy * 0.2)
    # anisotropic: compress vertical distances so plates are tall
    ridges = fft_noise(N, 6, 60, 0.6, 4, aniso=(1.0, 9.0))
    ridges = warp(ridges, wx * 0.5, wy * 0.3)
    furrow = 1 - smoothstep(0.0, 0.5, np.abs(ridges - 0.5) * 2)          # 1 in furrow
    plate_e = smoothstep(0.0, 10.0, f2 - f1)
    fine = fft_noise(N, 30, 300, 0.6, 5, aniso=(1.0, 4.0))
    h = norm01((1 - furrow) * 0.6 + plate_e * 0.15 + fine * 0.25)
    h = blur(h, 0.7)
    base = ramp(norm01(fbm(N, 6, 5, 0.5, 6) * 0.5 + fine * 0.5),
                [(0, "#4a4036"), (0.4, "#665a4c"), (0.7, "#81756a"), (1, "#9a8f80")])
    col = base * (0.35 + 0.85 * h[..., None])
    moss = smoothstep(0.55, 0.75, fbm(N, 4, 4, 0.5, 7)) * smoothstep(0.45, 0.15, h)
    col = lerp(col, hexrgb("#4a6a22") * (0.7 + 0.5 * fine[..., None]), moss * 0.75)
    lich = smoothstep(0.8, 0.88, fft_noise(N, 30, 160, 0.6, 8)) * smoothstep(0.5, 0.7, h)
    col = lerp(col, hexrgb("#a9ad8a"), lich * 0.5)
    ao = ao_from_height(h, 6, 1.6)
    col = col * (0.7 + 0.3 * ao[..., None])
    return col, h, ao, 0.12 + 0.1 * h, 7.0


def bark_ancient():
    """Giant ancient trees / stump houses (seen at 2-5 m in the village): 2048^2 over 2.4 m. Thick,
    vertically elongated corky ridges split by deep mossy furrows that braid and merge, horizontal
    checks breaking the ridges into plates, lichen rosettes."""
    n = N
    wx = (fbm(n, 2, 4, 0.5, 101) - 0.5) * 110
    wy = (fbm(n, 2, 3, 0.5, 102) - 0.5) * 60
    r1 = warp(fft_noise(n, 4, 40, 0.9, 104, aniso=(1.0, 11.0)), wx, wy)
    r2 = warp(fft_noise(n, 9, 70, 0.8, 114, aniso=(1.0, 7.0)), wx * 0.7, wy)
    ridge = np.minimum(np.abs(r1 - 0.5) * 2, 1.0)
    furrow = 1 - smoothstep(0.0, 0.42, ridge)                      # 1 deep in a furrow
    furrow = np.maximum(furrow, (1 - smoothstep(0.0, 0.2, np.abs(r2 - 0.5) * 2)) * 0.6)
    checks = fft_noise(n, 5, 40, 0.8, 105, aniso=(6.0, 1.0))      # a few horizontal checks across the ridges
    checks = (1 - smoothstep(0.0, 0.1, np.abs(checks - 0.5))) * smoothstep(0.62, 0.8, fbm(n, 4, 3, 0.5, 106)) * (1 - furrow)
    fine = fft_noise(n, 50, 700, 0.55, 107, aniso=(1.0, 3.0))
    plate = (1 - furrow) ** 0.55
    h = norm01(plate * 0.7 + fine * 0.18 + fft_noise(n, 12, 120, 0.7, 115) * 0.12)
    h = h * (1 - 0.35 * checks)
    h = blur(h, 1.0)
    base = ramp(norm01(fbm(n, 5, 6, 0.55, 109) * 0.55 + fine * 0.45),
                [(0, "#3a3129"), (0.35, "#564a3e"), (0.7, "#726556"), (1, "#8f8270")])
    col = base * (0.28 + 0.92 * h[..., None])
    mossmask = smoothstep(0.45, 0.7, fbm(n, 3, 5, 0.5, 110)) * smoothstep(0.5, 0.2, h)
    col = lerp(col, hexrgb("#41592a") * (0.6 + 0.6 * fine[..., None]), mossmask * 0.6)
    lich = smoothstep(0.8, 0.87, fft_noise(n, 22, 160, 0.6, 111)) * smoothstep(0.55, 0.75, h)
    col = lerp(col, hexrgb("#a7ae88"), lich * 0.5)
    ao = ao_from_height(h, 12, 1.8)
    col = col * (0.6 + 0.4 * ao[..., None])
    return col, h, ao, 0.1 + 0.12 * h, 10.0


def bark_birch():
    rng = np.random.default_rng(11)
    base = ramp(fbm(N, 6, 5, 0.5, 12), [(0, "#cfc8b8"), (0.6, "#e6e0d2"), (1, "#f2eee4")])
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", base)
    cv.set_base("h", np.full((N, N), 0.6, np.float32))
    # horizontal lenticels (dark dashes) and peeling bands
    for x, y in poisson_points(N, 16, 13):
        L = rng.uniform(8, 40)
        w = rng.uniform(1.5, 3.5)
        c = hsv_jitter(hexrgb("#3a3430"), rng, 0.02, 0.2, 0.3)
        cv.line([(x, y), (x + L, y + rng.uniform(-1.5, 1.5))], w, {"rgb": c, "h": 0.35})
    for x, y in poisson_points(N, 120, 14):
        if rng.random() < 0.5:
            continue
        # dark rough patches (diamond-ish)
        r = rng.uniform(20, 55)
        poly = [(x + r * math.cos(a) * rng.uniform(0.6, 1.0) * 1.4, y + r * math.sin(a) * rng.uniform(0.4, 0.9) * 0.6)
                for a in np.linspace(0, 6.28, 12, endpoint=False)]
        cv.poly(poly, {"rgb": hsv_jitter(hexrgb("#2e2a26"), rng, 0.02, 0.2, 0.3), "h": 0.25})
    col = cv.get("rgb")
    h = cv.get("h")
    fine = fbm(N, 40, 4, 0.6, 15)
    h = norm01(h + fine * 0.2)
    col = col * (0.85 + 0.2 * fine[..., None])
    peel = smoothstep(0.7, 0.8, fft_noise(N, 10, 60, 0.6, 16, aniso=(5.0, 1.0)))
    col = lerp(col, hexrgb("#c99a74"), peel * 0.35)
    ao = ao_from_height(h, 4, 1.2)
    return col * (0.8 + 0.2 * ao[..., None]), h, ao, 0.25, 4.0


def bark_pine():
    rng = np.random.default_rng(21)
    wx = (fbm(N, 4, 4, 0.5, 22) - 0.5) * 30
    wy = (fbm(N, 4, 4, 0.5, 23) - 0.5) * 30
    pts = jittered_grid(7, 9, N, 0.8, 24, offset_rows=True)
    f1, f2, idx = voronoi(N, pts, wx, wy)
    mask, inner = rounded_cells(f1, f2, 4.0, 3.0)
    plate = np.clip(inner / 18, 0, 1) ** 0.6
    fine = fbm(N, 30, 5, 0.6, 25)
    flakes = fft_noise(N, 40, 200, 0.5, 26, aniso=(1.0, 2.0))
    h = norm01(plate * 0.6 + fine * 0.2 + flakes * 0.2) * mask + (1 - mask) * 0.05
    n = len(pts)
    tone = rng.uniform(0.8, 1.15, n)[np.clip(idx, 0, n - 1)]
    col = ramp(norm01(fine * 0.6 + flakes * 0.4), [(0, "#5a3222"), (0.5, "#7e4a30"), (1, "#a26a44")])
    col = col * tone[..., None] * (0.7 + 0.4 * plate[..., None])
    col = lerp(hexrgb("#1f1712")[None, None, :] * np.ones_like(col), col, blur(mask.astype(np.float32), 0.8))
    ao = ao_from_height(h, 6, 1.5)
    return col * (0.75 + 0.25 * ao[..., None]), h, ao, 0.15, 7.0


def root_bark():
    """Smoother twisting root skin with fine fibres (V along the root)."""
    fib = fft_noise(N, 6, 200, 0.5, 31, aniso=(1.0, 14.0))
    wx = (fbm(N, 3, 4, 0.5, 32) - 0.5) * 50
    fib = warp(fib, wx, wx * 0)
    knots = smoothstep(0.75, 0.9, fft_noise(N, 4, 16, 1.0, 33))
    fine = fbm(N, 40, 4, 0.6, 34)
    h = norm01(fib * 0.6 + fine * 0.2 + knots * 0.3)
    col = ramp(h, [(0, "#2f251c"), (0.45, "#4e3e2e"), (0.8, "#6a5743"), (1, "#7e6a54")])
    moss = smoothstep(0.62, 0.8, fbm(N, 3, 4, 0.5, 35))
    col = lerp(col, hexrgb("#4a6420") * (0.7 + 0.5 * fine[..., None]), moss * 0.45)
    ao = ao_from_height(h, 5, 1.3)
    return col * (0.8 + 0.2 * ao[..., None]), h, ao, 0.2 + 0.1 * h, 5.0


# ----------------------------------------------------------------------------- wood

def wood_grain():
    """Weathered, slightly silvered wood grain along U (planks are modelled as geometry)."""
    # grain lines: y-periodic sine bands displaced by smooth noise that varies slowly along x
    disp = (fft_noise(N, 1, 4, 1.0, 41, aniso=(1.0, 0.6)) - 0.5) * 1.6
    disp += (fft_noise(N, 4, 20, 0.8, 42, aniso=(3.0, 1.0)) - 0.5) * 0.5
    knots_p = poisson_points(N, 380, 44)
    for x, y in knots_p:
        dx = (XX - x + N / 2) % N - N / 2
        dy = (YY - y + N / 2) % N - N / 2
        disp += np.exp(-((dx / 60) ** 2 + (dy / 14) ** 2)) * 0.7 * np.tanh(dy / 6)
    phase = YY / N * 52 + disp
    lines = (np.sin(phase * 2 * math.pi) * 0.5 + 0.5) ** 4          # thin dark latewood lines
    fine = fft_noise(N, 4, 400, 0.3, 43, aniso=(16.0, 1.0))
    g = norm01((1 - lines) * 0.45 + fine * 0.55)
    pores = smoothstep(0.72, 0.86, fft_noise(N, 100, 512, 0.0, 45, aniso=(8.0, 1.0)))
    h = norm01(g * 0.8 - pores * 0.3)
    col = ramp(g, [(0, "#54443a"), (0.35, "#6c5848"), (0.7, "#86705c"), (1, "#9a8670")])
    silver = smoothstep(0.4, 0.7, fbm(N, 3, 4, 0.5, 46))
    col = lerp(col, col * 0.55 + hexrgb("#8a8478") * 0.45, silver * 0.35)
    col = col * (1 - pores[..., None] * 0.2)
    ao = ao_from_height(h, 3, 1.0)
    return col, h, ao, 0.18 + 0.12 * g, 3.0


def end_grain():
    """Cut log face: concentric growth rings, radial cracks, dark bark rim (not tiling: UV 0..1 on the disc)."""
    r = np.sqrt((XX - N / 2) ** 2 + (YY - N / 2) ** 2) / (N / 2)
    ang = np.arctan2(YY - N / 2, XX - N / 2)
    wob = (fbm(N, 3, 4, 0.5, 51) - 0.5) * 0.06
    rr = r + wob
    rings = np.sin(rr * 2 * math.pi * 18) * 0.5 + 0.5
    rings = rings ** 2
    cracks = np.zeros((N, N), np.float32)
    rng = np.random.default_rng(52)
    for _ in range(7):
        a0 = rng.random() * 6.28
        da = np.abs(((ang - a0 + math.pi) % (2 * math.pi)) - math.pi)
        L = rng.uniform(0.4, 0.95)
        cracks = np.maximum(cracks, (1 - smoothstep(0.0, 0.012 * (1.2 - r), da)) * smoothstep(1 - L, 1.0, r))
    fine = fbm(N, 30, 4, 0.6, 53)
    col = ramp(rings * 0.6 + fine * 0.4, [(0, "#7a6650"), (0.5, "#988068"), (1, "#ad987c")])
    col = lerp(col, hexrgb("#6a4a30"), smoothstep(0.0, 0.3, r) * 0 + (1 - smoothstep(0, 0.12, r)) * 0.5)
    col = col * (1 - cracks[..., None] * 0.7)
    bark = smoothstep(0.9, 0.94, r)
    col = lerp(col, hexrgb("#3e3024") * (0.8 + 0.3 * fine[..., None]), bark)
    h = norm01(rings * 0.2 + fine * 0.3 - cracks * 0.6 + bark * 0.3)
    ao = ao_from_height(h, 4, 1.2)
    return col, h, ao, 0.2, 4.0


# ----------------------------------------------------------------------------- stone

def stone_blocks():
    """Dungeon / ruin masonry: courses of rough-cut blocks. Tile = 2 x 2 m: 5 courses of 0.4 m."""
    rng = np.random.default_rng(61)
    courses = 5
    ch = N // courses
    cell = np.zeros((N, N), np.int32)
    inner = np.zeros((N, N), np.float32)
    mask = np.zeros((N, N), bool)
    cid = 0
    lab = np.zeros((N, N), np.int32)
    for c in range(courses):
        y0 = c * ch
        x = rng.uniform(0, N)
        widths = []
        total = 0
        while total < N:
            w = rng.uniform(0.18, 0.4) * N
            widths.append(w)
            total += w
        scale = N / total
        xs = x
        for w in widths:
            w *= scale
            x0 = int(xs) % N
            for dx in range(int(round(w))):
                lab[y0:y0 + ch, (x0 + dx) % N] = cid
            cid += 1
            xs += w
    wx = (fbm(N, 8, 4, 0.5, 62) - 0.5) * 10
    wy = (fbm(N, 8, 4, 0.5, 63) - 0.5) * 10
    from scipy import ndimage as ndi
    labw = ndi.map_coordinates(lab, [YY + wy, XX + wx], order=0, mode="grid-wrap").astype(np.int32)
    bd = np.zeros((N, N), bool)
    for ax in (0, 1):
        for sh in (1, -1):
            bd |= np.roll(labw, sh, axis=ax) != labw
    dist = edt_wrap(~bd)
    joint = 5.0 + (fbm(N, 12, 3, 0.5, 68) - 0.5) * 5
    m = dist > joint
    m = blur(m.astype(np.float32), 2.0) > 0.5
    inner = np.maximum(dist - joint, 0)
    bevel = np.clip(inner / 16, 0, 1) ** 0.6
    n = cid
    tone = rng.uniform(0.85, 1.12, n)[labw]
    tilt = rng.normal(0, 0.12, (n, 2))
    surf = fbm(N, 16, 6, 0.6, 64)
    chips = smoothstep(0.7, 0.85, fft_noise(N, 20, 120, 0.5, 65)) * (1 - bevel * 0.7)
    h = np.where(m, 0.4 + 0.35 * bevel + (surf - 0.5) * 0.18 - chips * 0.1 + tilt[labw, 0] * (XX % 50) / 400, 0.1 + surf * 0.08)
    h = blur(h.astype(np.float32), 0.6)
    col = ramp(norm01(surf * 0.7 + fbm(N, 4, 4, 0.5, 66) * 0.3),
               [(0, "#575049"), (0.4, "#6f675d"), (0.75, "#867c6e"), (1, "#9a8f7e")])
    col = col * tone[..., None] * (0.82 + 0.22 * bevel[..., None])
    col = col * (1 - chips[..., None] * 0.25)
    mortar = ramp(surf, [(0, "#2a241e"), (1, "#4a4036")])
    mm = blur(m.astype(np.float32), 0.8)
    col = lerp(mortar, col, mm)
    # damp streaks running down from joints
    streak = fft_noise(N, 3, 60, 0.6, 67, aniso=(1.0, 14.0))
    col = col * (1 - smoothstep(0.65, 0.9, streak)[..., None] * 0.12)
    ao = ao_from_height(h, 8, 1.5)
    col = col * (0.68 + 0.32 * ao[..., None])
    return col, h, ao, 0.12 + 0.15 * bevel * mm, 6.0


def stone_floor():
    """Large worn flagstones (tile 2 x 2 m, ~4-6 slabs across)."""
    rng = np.random.default_rng(71)
    pts = jittered_grid(4, 4, N, 0.7, 72)
    wx = (fbm(N, 6, 4, 0.5, 73) - 0.5) * 30
    wy = (fbm(N, 6, 4, 0.5, 74) - 0.5) * 30
    f1, f2, idx = voronoi(N, pts, wx, wy)
    m, inner = rounded_cells(f1, f2, 5.0, 3.0)
    bevel = np.clip(inner / 14, 0, 1) ** 0.6
    n = len(pts)
    surf = fbm(N, 12, 6, 0.6, 75)
    grain = fft_noise(N, 150, 512, 0.0, 76)
    worn = fbm(N, 3, 4, 0.5, 77)
    cracks = (1 - smoothstep(0.0, 1.5, np.abs(fft_noise(N, 6, 40, 0.8, 78) - 0.5) * 60)) * smoothstep(0.6, 0.7, fbm(N, 4, 3, 0.5, 79))
    h = np.where(m, 0.45 + 0.3 * bevel + (surf - 0.5) * 0.15 - cracks * 0.2, 0.1 + surf * 0.06).astype(np.float32)
    h = blur(h, 0.6)
    tone = rng.uniform(0.86, 1.1, n)[idx]
    col = ramp(norm01(surf * 0.6 + worn * 0.4), [(0, "#4f4943"), (0.4, "#665e55"), (0.75, "#7c7266"), (1, "#918677")])
    col = col * tone[..., None] * (0.86 + 0.18 * bevel[..., None]) * (0.92 + 0.14 * grain[..., None])
    col = col * (1 - cracks[..., None] * 0.5)
    mortar = ramp(surf, [(0, "#2a2a1e"), (1, "#3e4a26")])
    mm = blur(m.astype(np.float32), 0.8)
    col = lerp(mortar, col, mm)
    ao = ao_from_height(h, 8, 1.4)
    col = col * (0.7 + 0.3 * ao[..., None])
    return col, h, ao, 0.15 + 0.2 * worn * mm, 6.0


def stone_carved():
    """Weathered worked stone for statues, pillars, arches: fine grain, pitting, rain streaks."""
    surf = fbm(N, 6, 7, 0.55, 81)
    grain = fft_noise(N, 120, 512, 0.0, 82)
    pits = smoothstep(0.78, 0.9, fft_noise(N, 60, 300, 0.3, 83))
    streak = fft_noise(N, 4, 80, 0.6, 84, aniso=(1.0, 16.0))
    h = norm01(surf * 0.6 + grain * 0.15 - pits * 0.3)
    col = ramp(norm01(surf * 0.7 + fbm(N, 3, 4, 0.5, 85) * 0.3),
               [(0, "#635d55"), (0.4, "#7a736a"), (0.75, "#928a7e"), (1, "#a69d8f")])
    col = col * (0.9 + 0.14 * grain[..., None]) * (1 - pits[..., None] * 0.3)
    col = col * (1 - smoothstep(0.55, 0.85, streak)[..., None] * 0.22)
    lich = smoothstep(0.8, 0.88, fft_noise(N, 20, 120, 0.7, 86))
    col = lerp(col, hexrgb("#b5b394"), lich * 0.4)
    lich2 = smoothstep(0.84, 0.9, fft_noise(N, 25, 140, 0.7, 87))
    col = lerp(col, hexrgb("#c8a24a"), lich2 * 0.3)
    ao = ao_from_height(h, 5, 1.2)
    return col * (0.8 + 0.2 * ao[..., None]), h, ao, 0.14 + 0.1 * surf, 4.0


def moss():
    rng = np.random.default_rng(91)
    cush = fbm(N, 8, 6, 0.55, 92)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    base = ramp(cush, [(0, "#1a2410"), (0.5, "#2e4216"), (0.8, "#465e22"), (1, "#5e7430")])
    cv.set_base("rgb", base)
    cv.set_base("h", cush * 0.5)
    # tiny star-shaped moss shoots
    items = []
    for x, y in poisson_points(N, 4.2, 93):
        hh = sample(cush, x, y)
        col = hsv_jitter(lerp(hexrgb("#3e5a1e"), hexrgb("#7a8e3a"), hh), rng, 0.04, 0.15, 0.22)
        items.append((hh + rng.random() * 0.3, x, y, col))
    items.sort(key=lambda t: t[0])
    for hv, x, y, col in items:
        for k in range(5):
            a = rng.random() * 6.28
            cv.poly(blade_outline(x, y, rng.uniform(3, 6), 1.6, a, 0.0, 3), {"rgb": col * rng.uniform(0.8, 1.1), "h": min(1, 0.4 + hv * 0.6)})
    col = cv.get("rgb")
    h = cv.get("h")
    ao = ao_from_height(h, 4, 1.4)
    return col * (0.7 + 0.3 * ao[..., None]), h, ao, 0.1, 5.0


def shingles():
    """Wooden roof shingles, mossy. Courses run along U; V points UP-slope (eave at v=0): each
    course is darker at its top (shadowed by the butt of the course above) and has a thick,
    light butt edge at the bottom. Tile = 1.2 x 1.2 m, 6 courses."""
    rng = np.random.default_rng(101)
    rows = 6
    rh = N / rows
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", np.full((N, N, 3), 0.08, np.float32))
    cv.set_base("h", np.zeros((N, N), np.float32))
    grain = fft_noise(N, 2, 200, 0.5, 102, aniso=(1.0, 14.0))
    for r in range(rows):
        y0 = r * rh
        x = rng.uniform(0, 140)
        first = x
        while x < first + N:
            w = rng.uniform(70, 140)
            if x + w > first + N - 40:
                w = first + N - x - 4
            tone = rng.uniform(0.75, 1.15)
            col = hsv_jitter(hexrgb("#6b5640"), rng, 0.02, 0.15, 0.1) * tone
            # image rows grow downwards = down-slope; butt edge at the bottom of each course
            for k in range(6):
                t0, t1 = k / 6, (k + 1) / 6
                ya, yb = y0 + rh * t0, y0 + rh * t1 - (rng.uniform(0, 4) if k == 5 else 0)
                inset = 2.5
                cv.poly([(x + inset, ya), (x + w - inset, ya), (x + w - inset, yb), (x + inset, yb)],
                        {"rgb": np.clip(col * (0.45 + 0.65 * t1), 0, 1), "h": 0.15 + 0.6 * t1})
            if rng.random() < 0.25:  # split shingle
                sx = x + w * rng.uniform(0.3, 0.7)
                cv.line([(sx, y0 + rh * 0.3), (sx + rng.uniform(-3, 3), y0 + rh)], 2.0, {"rgb": col * 0.35, "h": 0.1})
            x += w + rng.uniform(3, 7)
    col = cv.get("rgb")
    h = cv.get("h")
    col = col * (0.75 + 0.4 * grain[..., None])
    mossm = smoothstep(0.55, 0.75, fbm(N, 4, 5, 0.5, 103)) * smoothstep(0.5, 0.25, h)
    mossm = np.maximum(mossm, smoothstep(0.66, 0.82, fbm(N, 6, 5, 0.5, 104)) * 0.75)
    mos = ramp(fbm(N, 30, 4, 0.6, 105), [(0, "#2a3c14"), (0.6, "#4a6422"), (1, "#6a8030")])
    col = lerp(col, mos, mossm * 0.8)
    h = norm01(h + mossm * 0.2 + grain * 0.1)
    ao = ao_from_height(h, 6, 1.6)
    return col * (0.72 + 0.28 * ao[..., None]), h, ao, 0.15, 6.0


def thatch():
    rng = np.random.default_rng(111)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", np.full((N, N, 3), 0.18, np.float32) * hexrgb("#8a7040"))
    cv.set_base("h", np.zeros((N, N), np.float32))
    strands = []
    for x, y in poisson_points(N, 3.2, 112):
        L = rng.uniform(40, 120)
        a = math.pi / 2 + rng.uniform(-0.12, 0.12)
        col = hsv_jitter(hexrgb(["#b4924e", "#9a7a3e", "#c8a862", "#8a6c38", "#a68a50"][rng.integers(5)]), rng, 0.02, 0.15, 0.2)
        strands.append((rng.random(), x, y, L, a, col))
    strands.sort(key=lambda s: s[0])
    for hv, x, y, L, a, col in strands:
        p0 = (x, y)
        p1 = (x + math.cos(a) * L, y + math.sin(a) * L)
        cv.line([p0, p1], rng.uniform(1.4, 2.6), {"rgb": col * (0.75 + 0.35 * hv), "h": 0.3 + hv * 0.7})
    col = cv.get("rgb")
    h = cv.get("h")
    bands = (np.sin(YY / N * 2 * math.pi * 5 + fbm(N, 4, 3, 0.5, 113) * 2) * 0.5 + 0.5)
    col = col * (0.8 + 0.25 * bands[..., None])
    mossm = smoothstep(0.62, 0.78, fbm(N, 4, 5, 0.5, 114))
    col = lerp(col, hexrgb("#55702a") * (0.8 + 0.3 * h[..., None]), mossm * 0.6)
    h = norm01(h * 0.7 + bands * 0.3)
    ao = ao_from_height(h, 4, 1.4)
    return col * (0.7 + 0.3 * ao[..., None]), h, ao, 0.12, 5.0


def hay():
    """Loose hay / straw (haycock, hay cart, bee skep): golden tangled strands in every direction,
    no moss (the Thatch set is a combed, mossy roof). 1 tile = 1 m."""
    rng = np.random.default_rng(116)
    cv = Canvas(N, 2, layers=("rgb", "h"))
    cv.set_base("rgb", np.full((N, N, 3), 0.18, np.float32) * hexrgb("#8a6c34"))
    cv.set_base("h", np.zeros((N, N), np.float32))
    strands = []
    for x, y in poisson_points(N, 3.0, 117):
        L = rng.uniform(50, 160)
        a = rng.uniform(0, math.pi) + rng.normal(0, 0.1)
        col = hsv_jitter(hexrgb(["#c8a44e", "#b08c3c", "#d8b866", "#9a7a34", "#bca050", "#e0c878"][rng.integers(6)]), rng, 0.02, 0.15, 0.2)
        strands.append((rng.random(), x, y, L, a, col))
    strands.sort(key=lambda s: s[0])
    for hv, x, y, L, a, col in strands:
        bend = rng.uniform(-0.25, 0.25)
        pts = [(x + math.cos(a + bend * t) * L * t, y + math.sin(a + bend * t) * L * t) for t in (0, 0.33, 0.66, 1.0)]
        cv.line(pts, rng.uniform(1.3, 2.4), {"rgb": col * (0.7 + 0.4 * hv), "h": 0.3 + hv * 0.7})
    col = cv.get("rgb")
    h = cv.get("h")
    shade = fbm(N, 4, 4, 0.5, 118)
    col = col * (0.82 + 0.28 * shade[..., None])
    ao = ao_from_height(h, 4, 1.4)
    return col * (0.72 + 0.28 * ao[..., None]), h, ao, 0.12, 5.0


def plaster():
    surf = fbm(N, 4, 7, 0.55, 121)
    trowel = fft_noise(N, 6, 60, 0.7, 122)
    h = norm01(surf * 0.6 + trowel * 0.4)
    col = ramp(norm01(surf * 0.5 + fbm(N, 2, 4, 0.5, 123) * 0.5),
               [(0, "#b5a688"), (0.5, "#cdbf9f"), (1, "#ddd2b6")])
    stain = smoothstep(0.55, 0.8, fft_noise(N, 3, 40, 0.8, 124, aniso=(1.0, 5.0)))
    col = col * (1 - stain[..., None] * 0.18)
    straw = smoothstep(0.82, 0.9, fft_noise(N, 80, 300, 0.2, 125, aniso=(0.3, 1.0)))
    col = lerp(col, hexrgb("#a88a4a"), straw * 0.4)
    ao = ao_from_height(h, 5, 1.0)
    return col * (0.85 + 0.15 * ao[..., None]), h, ao, 0.1, 3.0


def rope():
    """Twisted 3-ply rope along V (1 tile = 0.25 m)."""
    ph = (XX / N * 3 + YY / N * 8) % 1.0
    ply = np.sin(ph * 2 * math.pi) * 0.5 + 0.5
    fib = fft_noise(N, 20, 400, 0.4, 131, aniso=(0.4, 1.0))
    fib = warp(fib, XX * 0, XX * 0.3)
    h = norm01(ply * 0.7 + fib * 0.3)
    col = ramp(h, [(0, "#4a3a24"), (0.5, "#8a744e"), (1, "#b49c70")])
    ao = ao_from_height(h, 4, 1.2)
    return col, h, ao, 0.12, 6.0


def cloth():
    u = XX / N * 160 * 2 * math.pi
    v = YY / N * 160 * 2 * math.pi
    checker = (np.floor(XX / N * 160) + np.floor(YY / N * 160)) % 2
    weave = np.where(checker > 0, np.sin(u) * 0.5 + 0.5, np.sin(v) * 0.5 + 0.5)
    slub = fft_noise(N, 8, 100, 0.6, 141, aniso=(8.0, 1.0))
    h = norm01(weave * 0.6 + slub * 0.4)
    col = ramp(norm01(slub * 0.5 + fbm(N, 4, 4, 0.5, 142) * 0.5), [(0, "#c8bea8"), (1, "#e8e0cc")])
    col = col * (0.88 + 0.12 * weave[..., None])
    stain = smoothstep(0.6, 0.85, fbm(N, 3, 4, 0.5, 143))
    col = col * (1 - stain[..., None] * 0.12)
    ao = ao_from_height(h, 2, 0.8)
    return col, h, ao, 0.08, 3.0


def iron():
    surf = fbm(N, 8, 6, 0.6, 151)
    dents = fft_noise(N, 10, 40, 1.0, 152)
    rust = smoothstep(0.62, 0.85, fbm(N, 3, 6, 0.5, 153)) * 0.8 + smoothstep(0.8, 0.95, fft_noise(N, 40, 200, 0.4, 156)) * 0.4
    pits = smoothstep(0.78, 0.9, fft_noise(N, 80, 400, 0.2, 154))
    h = norm01(dents * 0.6 + surf * 0.3 - pits * 0.2 + rust * 0.15)
    col = ramp(surf, [(0, "#3a3a3c"), (1, "#5c5a58")])
    rcol = ramp(fbm(N, 30, 4, 0.6, 155), [(0, "#4a2614"), (0.5, "#7a3e1c"), (1, "#a0602c")])
    col = lerp(col, rcol, rust * 0.8)
    metal = np.clip(0.85 - rust * 0.85, 0, 1)
    smooth = 0.45 * (1 - rust) + 0.1
    ao = ao_from_height(h, 4, 1.0)
    return col, h, ao, smooth, 3.0, metal


def gold():
    surf = fbm(N, 3, 6, 0.45, 161)
    scratches = smoothstep(0.88, 0.96, fft_noise(N, 40, 400, 0.2, 162, aniso=(5.0, 1.0)))
    tarnish = smoothstep(0.6, 0.85, fbm(N, 3, 5, 0.45, 163))
    h = norm01(surf * 0.7 - scratches * 0.2)
    col = ramp(surf, [(0, "#a07a30"), (0.6, "#d0a848"), (1, "#e8c86a")])
    col = lerp(col, hexrgb("#6a5428"), tarnish * 0.35)
    metal = np.full((N, N), 1.0, np.float32) - tarnish * 0.3
    smooth = 0.7 - tarnish * 0.35 - scratches * 0.2
    ao = ao_from_height(h, 4, 1.0)
    return col, h, ao, smooth, 2.0, metal


def clay():
    surf = fbm(N, 6, 6, 0.55, 171)
    wheel = np.sin(YY / N * 2 * math.pi * 90 + fbm(N, 2, 3, 0.5, 172) * 4) * 0.5 + 0.5
    h = norm01(surf * 0.85 + wheel * 0.15)
    col = ramp(surf, [(0, "#9a5a36"), (0.5, "#b46e44"), (1, "#c88a5c")])
    col = col * (0.96 + 0.04 * wheel[..., None])
    dirt = smoothstep(0.55, 0.8, fbm(N, 3, 4, 0.5, 173))
    col = lerp(col, hexrgb("#5a4632"), dirt * 0.3)
    ao = ao_from_height(h, 4, 1.0)
    return col, h, ao, 0.2, 2.0


def leather():
    pts = poisson_points(N, 9, 181)
    f1, f2, _ = voronoi(N, pts)
    cells = norm01(f1)
    h = norm01(1 - cells ** 0.6 + fbm(N, 8, 4, 0.5, 182) * 0.4)
    col = ramp(fbm(N, 4, 5, 0.5, 183), [(0, "#4a2e1a"), (0.6, "#6e4628"), (1, "#8c5e38")])
    col = col * (0.85 + 0.2 * h[..., None])
    ao = ao_from_height(h, 3, 1.0)
    return col, h, ao, 0.3, 3.0


def parchment():
    surf = fbm(N, 4, 7, 0.55, 191)
    fib = fft_noise(N, 60, 400, 0.3, 192)
    col = ramp(norm01(surf * 0.7 + fib * 0.3), [(0, "#c8ad7e"), (0.5, "#dcc79c"), (1, "#eadbb8")])
    stain = smoothstep(0.6, 0.85, fbm(N, 3, 4, 0.5, 193))
    col = col * (1 - stain[..., None] * 0.15)
    h = norm01(surf * 0.5 + fib * 0.5)
    return col, h, np.ones((N, N), np.float32), 0.1, 1.5


def far_rock():
    """Horizon mountains (512^2 tiled over 40 m, `M_FarMountain`): pale, cool, low-contrast rock with
    faint strata and cracks. The real colour (rock / scree / snow) comes from vertex colour, which
    multiplies this, so it stays light and neutral."""
    strata = fft_noise(N, 3, 30, 0.8, 201, aniso=(1.0, 6.0))
    surf = fbm(N, 4, 6, 0.55, 202)
    crack = 1 - smoothstep(0.0, 0.12, np.abs(fft_noise(N, 5, 40, 0.8, 203) - 0.5) * 2)
    h = norm01(surf * 0.55 + strata * 0.35 - crack * 0.25)
    col = ramp(norm01(surf * 0.6 + strata * 0.4), [(0, "#b4b8be"), (0.5, "#d0d2d6"), (1, "#e8e8ea")])
    col = col * (1 - crack[..., None] * 0.2)
    ao = ao_from_height(h, 5, 1.0)
    return col * (0.88 + 0.12 * ao[..., None]), h, ao, 0.1, 3.0


SETS = {
    "BarkOak": bark_oak, "BarkAncient": bark_ancient, "BarkBirch": bark_birch, "BarkPine": bark_pine, "RootBark": root_bark,
    "Wood": wood_grain, "EndGrain": end_grain, "StoneBlocks": stone_blocks, "StoneFloor": stone_floor,
    "StoneCarved": stone_carved, "Moss": moss, "Shingles": shingles, "Thatch": thatch, "Plaster": plaster,
    "Rope": rope, "Cloth": cloth, "Iron": iron, "Gold": gold, "Clay": clay, "Leather": leather,
    "Parchment": parchment, "FarRock": far_rock, "Hay": hay,
}


# sets authored at a higher resolution (seen close up); the generators read the module-level N
SIZES = {"BarkAncient": 2048, "StoneCarved": 2048, "FarRock": 512}


def main(names):
    global N, YY, XX
    for name in names or SETS:
        t = time.time()
        N = SIZES.get(name, 1024)
        YY, XX = np.mgrid[0:N, 0:N].astype(np.float32)
        out = SETS[name]()
        col, h, ao, smooth, strength = out[:5]
        metal = out[5] if len(out) > 5 else None
        normal = normal_from_height(blur(h, 0.7 * N / 1024), strength * 1.6 * N / 1024)
        save_set("env", name, col, height=h, normal=normal, ao=ao, smooth=smooth, metal=metal)
        tile_preview(os.path.join(PREV, f"env_{name}_3x3.png"), col, reps=2, size=512)
        print(f"{name}: {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
