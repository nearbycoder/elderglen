"""Alpha-clipped foliage atlases for Elderglen (leaf clusters, needles, fern, grass, flowers,
reeds, hanging roots, vines, cobweb).

    .venv/bin/python Tools/textures/gen_foliage_textures.py [name ...]

Writes Assets/Game/Art/Textures/env/T_<Name>_{albedo(RGBA),normal,mask}.png, 1024^2.
Atlas layouts (the Blender generators use the same cells, see ArtSource/lib/env_materials.py ATLAS):
  2x2 cells (512^2 each, cell 0 = top-left, row-major): LeafOak, LeafBroad, LeafBirch, PineNeedles,
                                                       GrassCards, Flowers
  2x1 cells (512 x 1024 each, left/right):             Fern, Reeds, HangingRoots
  single tile (tiles in both directions):              Vines
  single (not tiling):                                  Cobweb
  2x2 moss blobs (floor / wall moss cards):            MossPatch
  512 x 2048 strip (0.8 x 3 m torn banner):            BannerTorn
Cluster/clump cards have their stem base at the bottom centre of each cell.
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import (Canvas, ROOT, ao_from_height, blade_outline, blur, dilate_rgb, fbm, fft_noise, hexrgb, hsv_jitter,
                        leaf_outline, lerp, norm01, normal_from_height, poisson_points, ramp, save_set, smoothstep, to_u8)

N = 1024
PREV = os.path.join(ROOT, "ArtSource", "_renders", "environment", "textures")


# ----------------------------------------------------------------------------- leaf shapes

def outline(shape, x, y, L, W, ang, rng, steps=14, curve=0.0):
    """Leaf outline from base (x,y) along ang. Returns polygon in pixels."""
    pts_l, pts_r = [], []
    lobe_phase = rng.random() * 0.3
    if shape == "oak":
        steps = 40
    for i in range(steps + 1):
        t = i / steps
        if shape == "oak":
            w = math.sin(math.pi * min(1, t ** 0.85)) * (1 - 0.45 * (1 - abs(math.sin((t + lobe_phase) * math.pi * 4.5))) ** 4)
            w *= 0.6 + 0.4 * t ** 0.3
        elif shape == "birch":
            w = math.sin(math.pi * t ** 0.55) * (1 - 0.08 * (i % 2))
        elif shape == "narrow":
            w = math.sin(math.pi * t ** 0.9) * 0.6
        elif shape == "pinna":
            w = math.sin(math.pi * t ** 0.7) * (0.7 + 0.3 * abs(math.sin(t * math.pi * 6)))
        elif shape == "ivy":
            w = math.sin(math.pi * t ** 0.5) * (0.8 + 0.25 * abs(math.sin(t * math.pi * 2.5)))
        else:  # broad / elliptic
            w = math.sin(math.pi * t ** 0.8)
        w *= W * 0.5
        bend = curve * L * t * t
        pts_l.append((t * L, w + bend))
        pts_r.append((t * L, -w + bend))
    pts = pts_l + pts_r[::-1]
    ca, sa = math.cos(ang), math.sin(ang)
    return [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts], pts_l, (ca, sa)


def paint_leaf(cv, x, y, L, W, ang, col, shape, rng, depth=0.5, veins=True, curve=None):
    curve = rng.uniform(-0.12, 0.12) if curve is None else curve
    poly, left, (ca, sa) = outline(shape, x, y, L, W, ang, rng, curve=curve)
    h0 = 0.3 + depth * 0.5
    edge = np.clip(col * 0.72, 0, 1)
    cv.poly(poly, {"rgb": edge, "h": h0, "a": 1.0})
    # inset body (darker rim = painterly edge)
    cx, cy = x + ca * L * 0.5, y + sa * L * 0.5
    inner = [(cx + (px - cx) * 0.9, cy + (py - cy) * 0.9) for px, py in poly]
    cv.poly(inner, {"rgb": col, "h": h0 + 0.05})
    # lit half: one side of the midrib lighter (leaf folded along the rib)
    m = len(poly) // 2
    half = poly[:m + 1]
    halfi = [(cx + (px - cx) * 0.88, cy + (py - cy) * 0.88) for px, py in half]
    cv.poly(halfi + [(x + ca * L * 0.05, y + sa * L * 0.05)], {"rgb": np.clip(col * 1.12 + 0.02, 0, 1), "h": h0 + 0.08})
    # dome highlight
    inner2 = [(cx + (px - cx) * 0.5, cy + (py - cy) * 0.5) for px, py in poly]
    cv.poly(inner2, {"h": h0 + 0.12})
    if veins:
        def P(px, py):
            return (x + px * ca - py * sa, y + px * sa + py * ca)
        rib = [P(t * L, curve * L * t * t) for t in np.linspace(0, 0.95, 6)]
        cv.line(rib, max(0.8, L * 0.025), {"rgb": np.clip(col * 1.3 + 0.05, 0, 1), "h": h0 + 0.1})
        nv = 4 if shape != "oak" else 4
        for k in range(1, nv + 1):
            t = k / (nv + 1)
            bx, by = t * L, curve * L * t * t
            for side in (1, -1):
                wv = left[int(min(len(left) - 1, (t + 0.12) * (len(left) - 1)))][1] - curve * L * t * t
                ex, ey = bx + L * 0.16, by + side * abs(wv) * 0.8
                cv.line([P(bx, by), P(ex, ey)], max(0.6, L * 0.012), {"rgb": np.clip(col * 1.15, 0, 1)})
    # occasional browning at the tip
    if rng.random() < 0.15:
        tip = poly[m - 3:m + 4]
        cv.poly(tip + [tip[0]], {"rgb": np.clip(col * 0.6 + hexrgb("#6a4a20") * 0.4, 0, 1)})


def branch_points(rng, x0, y0, x1, y1, n, wobble=0.15):
    pts = []
    for i in range(n + 1):
        t = i / n
        px = x0 + (x1 - x0) * t + math.sin(t * 3.1 + rng.random()) * wobble * abs(y1 - y0) * 0.3
        py = y0 + (y1 - y0) * t
        pts.append((px, py))
    return pts


def leaf_cluster(cv, cx, cy, size, shape, palette, rng, n_leaves=26, Lr=(0.2, 0.3), Wr=0.55, twig="#4a3a2a"):
    """A sprig filling a size x size cell centred at (cx, cy); stem enters at the bottom centre."""
    bottom = (cx + rng.uniform(-0.05, 0.05) * size, cy + size * 0.5)
    items = []
    # main twig + 3-4 side twigs
    main = branch_points(rng, bottom[0], bottom[1], cx + rng.uniform(-0.1, 0.1) * size, cy - size * 0.35, 6)
    twigs = [main]
    for k in range(rng.integers(3, 5) + n_leaves // 40):
        t = rng.uniform(0.2, 0.8)
        sx, sy = main[int(t * (len(main) - 1))]
        side = 1 if k % 2 == 0 else -1
        ex = cx + side * rng.uniform(0.25, 0.4) * size
        ey = sy - rng.uniform(0.1, 0.3) * size
        twigs.append(branch_points(rng, sx, sy, ex, ey, 4, 0.1))
    tw = hexrgb(twig)
    for tw_pts in twigs:
        items.append((0.05, "twig", tw_pts))
    leaf_sites = []
    for tw_pts in twigs:
        for i in range(1, len(tw_pts)):
            leaf_sites.append((tw_pts[i], tw_pts[i - 1]))
    for k in range(n_leaves):
        (px, py), (qx, qy) = leaf_sites[rng.integers(len(leaf_sites))]
        d = math.atan2(py - qy, px - qx)
        f = rng.random()
        px, py = qx + (px - qx) * f, qy + (py - qy) * f
        ang = d + rng.choice([-1, 1]) * rng.uniform(0.4, 1.3)
        L = rng.uniform(*Lr) * size
        depth = rng.random()
        base = hexrgb(palette[rng.integers(len(palette))])
        col = hsv_jitter(base, rng, 0.02, 0.12, 0.12) * (0.72 + 0.4 * depth)
        items.append((depth, "leaf", (px, py, L, L * Wr, ang, np.clip(col, 0, 1))))
    items.sort(key=lambda t: t[0])
    for depth, kind, g in items:
        if kind == "twig":
            for i in range(len(g) - 1):
                wdt = max(1.5, size * 0.018 * (1 - i / len(g)))
                cv.line([g[i], g[i + 1]], wdt, {"rgb": tw, "h": 0.4, "a": 1.0})
        else:
            px, py, L, W, ang, col = g
            paint_leaf(cv, px, py, L, W, ang, col, shape, rng, depth)


def finish(cv, name, smooth=0.3, strength=5.0, ao_strength=1.0, preview_bg="#7a8a9a", cells=None):
    rgb = cv.get("rgb")
    h = cv.get("h")
    a = cv.get("a")
    if cells:  # keep every atlas cell clean of its neighbours' strokes (3 px gutter)
        gx, gy = cells
        m = np.ones_like(a)
        for i in range(1, gx):
            x = i * N // gx
            m[:, x - 3:x + 3] = 0
        for j in range(1, gy):
            y = j * N // gy
            m[y - 3:y + 3, :] = 0
        m[:3, :] = 0
        m[:, :3] = 0
        m[:, -3:] = 0
        a = a * m
    ao = ao_from_height(h, 5, ao_strength) * (0.6 + 0.4 * smoothstep(0.2, 0.7, h))
    rgb = rgb * (0.8 + 0.2 * ao[..., None])
    rgb = dilate_rgb(rgb, a)
    alpha = np.where(a > 0.5, 1.0, 0.0).astype(np.float32)
    alpha = np.clip(blur(a, 0.4) * 1.0, 0, 1)
    normal = normal_from_height(blur(h, 0.8), strength)
    sm = np.full(h.shape, smooth, np.float32)
    save_set("env", name, rgb, height=h, normal=normal, ao=ao, smooth=sm, alpha=alpha)
    # preview over a flat background
    bg = hexrgb(preview_bg)
    comp = rgb * alpha[..., None] + bg * (1 - alpha[..., None])
    from PIL import Image
    os.makedirs(PREV, exist_ok=True)
    Image.fromarray(to_u8(comp)).resize((512, 512)).save(os.path.join(PREV, f"foliage_{name}.png"))


def new_canvas():
    cv = Canvas(N, 2, layers=("rgb", "h", "a"), wrap=False)
    return cv


CELLS4 = [(256, 256), (768, 256), (256, 768), (768, 768)]


# ----------------------------------------------------------------------------- atlases

def leaves(name, shape, palette, seed, n_leaves, Lr, Wr, twig="#4a3a2a"):
    rng = np.random.default_rng(seed)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb(palette[0]))
    for cx, cy in CELLS4:
        leaf_cluster(cv, cx, cy, 470, shape, palette, rng, n_leaves, Lr, Wr, twig)
    finish(cv, name, 0.35, 5.0, cells=(2, 2))


def pine():
    """Needle sprays over a brown twig skeleton. Needles are MID-green (the old atlas averaged a
    near-black 0.21/0.33/0.21 and the pines read as black cones in-game), drawn as two-tone tapered
    strokes with a lit edge and a pale yellow-green tip, lighter towards the spray ends (new growth),
    so the needle structure reads at a few metres instead of a smudge."""
    rng = np.random.default_rng(301)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#3d7038"))
    pal = ["#3b7638", "#448a42", "#4f9848", "#3a6c36", "#5aa650", "#467f3c"]
    tipc = hexrgb("#b4dc70")
    for cx, cy in CELLS4:
        size = 480
        # a spray: main twig from bottom centre up, side twigs, needles fanning off every twig
        main = branch_points(rng, cx, cy + size * 0.48, cx + rng.uniform(-30, 30), cy - size * 0.45, 10, 0.05)
        twigs = [(main, 0.6)]
        for k in range(9):
            t = 0.1 + 0.78 * k / 9
            sx, sy = main[int(t * (len(main) - 1))]
            side = 1 if k % 2 == 0 else -1
            L = size * (0.44 - 0.3 * t) * rng.uniform(0.8, 1.1)
            twigs.append((branch_points(rng, sx, sy, sx + side * L, sy - L * 0.5, 5, 0.05), 1.0 - t * 0.5))
        needles = []
        for tw, young in twigs:
            n_seg = len(tw) - 1
            for i in range(n_seg):
                (x0, y0), (x1, y1) = tw[i], tw[i + 1]
                d = math.atan2(y1 - y0, x1 - x0)
                tipness = ((i + 1) / n_seg) ** 2 * young      # needles near a twig's end are the palest (new growth)
                for k in range(14):
                    t = rng.random()
                    px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    a = d + rng.choice([-1, 1]) * rng.uniform(0.45, 1.05)
                    L = rng.uniform(30, 48)
                    depth = rng.random()
                    col = hsv_jitter(hexrgb(pal[rng.integers(len(pal))]), rng, 0.02, 0.1, 0.12) * (0.8 + 0.35 * depth)
                    col = col * (1 - 0.4 * tipness) + tipc * (0.4 * tipness)
                    needles.append((depth, (px, py), a, L, np.clip(col, 0, 1)))
        for tw, _ in twigs:
            cv.line(tw, 4.5, {"rgb": hexrgb("#6a4a30"), "h": 0.4, "a": 1.0})
        needles.sort(key=lambda n: n[0])
        for depth, (px, py), a, L, col in needles:
            ex, ey = px + math.cos(a) * L, py + math.sin(a) * L
            mx, my = px + math.cos(a) * L * 0.55, py + math.sin(a) * L * 0.55
            # needle body: darker base half, lighter outer half, pale tip, lit edge along one side
            cv.line([(px, py), (mx, my)], 3.4, {"rgb": np.clip(col * 0.8, 0, 1), "h": 0.45 + depth * 0.4, "a": 1.0})
            cv.line([(mx, my), (ex, ey)], 2.8, {"rgb": col, "h": 0.5 + depth * 0.45, "a": 1.0})
            cv.line([(px + math.cos(a) * L * 0.8, py + math.sin(a) * L * 0.8), (ex, ey)], 1.6,
                    {"rgb": np.clip(col * 0.5 + tipc * 0.55, 0, 1), "h": 0.6 + depth * 0.4})
            nx, ny = -math.sin(a) * 1.1, math.cos(a) * 1.1
            cv.line([(px + nx, py + ny), (mx + nx, my + ny)], 1.0, {"rgb": np.clip(col * 1.3, 0, 1)})
    finish(cv, "PineNeedles", 0.3, 4.0, cells=(2, 2))


def fern():
    rng = np.random.default_rng(311)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#3e6a26"))
    pal = ["#4e7a2c", "#5a8a32", "#46702a", "#68963a"]
    for cell in (0, 1):
        cx = 256 + cell * 512
        base = (cx, N - 10)
        tip = (cx + rng.uniform(-40, 40), 30)
        # rachis curve (slight S)
        rach = []
        for i in range(41):
            t = i / 40
            x = base[0] + (tip[0] - base[0]) * t + math.sin(t * math.pi) * 40 * (1 if cell else -1)
            y = base[1] + (tip[1] - base[1]) * t
            rach.append((x, y))
        cv.line(rach, 5.0, {"rgb": hexrgb("#4a6a2a"), "h": 0.5, "a": 1.0})
        items = []
        for i in range(4, 40, 2):
            t = i / 40
            x, y = rach[i]
            (qx, qy) = rach[i - 1]
            d = math.atan2(y - qy, x - qx)
            env = math.sin(math.pi * min(1, (t - 0.05) / 0.98)) ** 0.7
            L = 220 * env * (1 - 0.35 * t) + 12
            for side in (1, -1):
                a = d + side * (1.25 - 0.3 * t)
                col = hsv_jitter(hexrgb(pal[rng.integers(len(pal))]), rng, 0.02, 0.1, 0.12)
                items.append((rng.random(), x, y, L, a, col, side))
        items.sort(key=lambda t: t[0])
        for depth, x, y, L, a, col, side in items:
            # pinna: stem + pinnules
            ex, ey = x + math.cos(a) * L, y + math.sin(a) * L
            cv.line([(x, y), (ex, ey)], 2.0, {"rgb": np.clip(col * 0.9, 0, 1), "h": 0.5, "a": 1.0})
            n = max(3, int(L / 16))
            for k in range(n):
                t = (k + 0.5) / n
                px, py = x + math.cos(a) * L * t, y + math.sin(a) * L * t
                pl = (1 - t * 0.7) * min(26, L * 0.28) + 4
                for s2 in (1, -1):
                    pa = a + s2 * 1.0 + 0.25 * side
                    c2 = np.clip(col * (0.82 + 0.35 * depth) * (1.08 if s2 > 0 else 0.92), 0, 1)
                    paint_leaf(cv, px, py, pl, pl * 0.55, pa, c2, "broad", rng, depth, veins=False, curve=0.05)
    finish(cv, "Fern", 0.3, 4.0, cells=(2, 1))


def grass_cards():
    rng = np.random.default_rng(321)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#4f7a26"))
    variants = [
        dict(pal=["#4f7a24", "#5e8a2a", "#6e9a30", "#467026", "#7aa53a"], n=110, hmin=0.45, hmax=0.95, flowers=None, seeds=False),
        dict(pal=["#6a8a2e", "#7e9a3a", "#93a848", "#a2a858", "#5e7e2a"], n=80, hmin=0.6, hmax=1.0, flowers=None, seeds=True),
        dict(pal=["#4f7a24", "#5e8a2a", "#6e9a30", "#467026"], n=90, hmin=0.4, hmax=0.85,
             flowers=[("#f4f1e6", "#e8b62a", 9, 0.45, 14), ("#f2c22b", "#d6901c", 5, 0.9, 11)], seeds=False),
        dict(pal=["#4f7a24", "#5e8a2a", "#6e9a30", "#467026"], n=90, hmin=0.4, hmax=0.85,
             flowers=[("#9a7fd0", "#f0e2a0", 5, 0.8, 12), ("#e48aa8", None, 7, 0.6, 10)], seeds=False),
    ]
    for (cx, cy), v in zip(CELLS4, variants):
        x0, y0 = cx - 256, cy - 256
        base_y = y0 + 508
        blades = []
        for k in range(v["n"]):
            bx = cx + rng.normal(0, 70)
            H = rng.uniform(v["hmin"], v["hmax"]) * 490
            lean = rng.normal(0, 0.25) + (bx - cx) / 300
            W = rng.uniform(7, 13)
            col = hsv_jitter(hexrgb(v["pal"][rng.integers(len(v["pal"]))]), rng, 0.02, 0.12, 0.15)
            blades.append((rng.random(), bx, H, lean, W, col))
        blades.sort(key=lambda b: b[0])
        for depth, bx, H, lean, W, col in blades:
            segs = 8
            prev_l = prev_r = None
            pts = []
            for i in range(segs + 1):
                t = i / segs
                x = bx + lean * H * t * t
                y = base_y - H * t * (1 - 0.15 * abs(lean) * t)
                w = W * (1 - t) ** 0.9 * 0.5 + 0.4
                pts.append((x, y, w))
            for i in range(segs):
                (xa, ya, wa), (xb, yb, wb) = pts[i], pts[i + 1]
                t = (i + 0.5) / segs
                c = np.clip(col * (0.62 + 0.6 * t) * (0.85 + 0.3 * depth), 0, 1)
                cv.poly([(xa - wa, ya), (xa + wa, ya), (xb + wb, yb), (xb - wb, yb)], {"rgb": c, "h": 0.3 + 0.5 * t, "a": 1.0})
            # light edge on one side
            cv.line([(p[0] + p[2] * 0.4, p[1]) for p in pts[2:-1]], 1.2, {"rgb": np.clip(col * 1.35, 0, 1)})
            if v["seeds"] and rng.random() < 0.35:
                tx, ty, _ = pts[-1]
                for s in range(9):
                    sy = ty + s * 7
                    cv.ellipse(tx + (s % 2 - 0.5) * 6, sy, 3.2, 6.0, {"rgb": hsv_jitter(hexrgb("#c8b06a"), rng, 0.02, 0.1, 0.1), "h": 0.8, "a": 1.0})
        if v["flowers"]:
            for petal, centre, npet, pw, size in v["flowers"]:
                for k in range(7):
                    fx = cx + rng.normal(0, 80)
                    fh = rng.uniform(0.45, 0.85) * 480
                    lean = rng.normal(0, 0.12)
                    top = (fx + lean * fh, base_y - fh)
                    cv.line([(fx, base_y), ((fx + top[0]) / 2 + lean * 20, (base_y + top[1]) / 2), top], 2.6,
                            {"rgb": hexrgb("#4a6e24"), "h": 0.5, "a": 1.0})
                    r = size * rng.uniform(0.85, 1.2)
                    rot = rng.random() * 6.28
                    pc = hsv_jitter(hexrgb(petal), rng, 0.02, 0.1, 0.08)
                    for i in range(npet):
                        a = rot + i * 2 * math.pi / npet
                        # flowers seen from the side: squash vertically
                        poly, _, _ = outline("broad", top[0], top[1], r, r * pw, a, rng, steps=6)
                        poly = [(top[0] + (px - top[0]), top[1] + (py - top[1]) * 0.55) for px, py in poly]
                        cv.poly(poly, {"rgb": np.clip(pc * (0.9 + 0.15 * math.sin(a)), 0, 1), "h": 0.9, "a": 1.0})
                    if centre:
                        cv.ellipse(top[0], top[1], r * 0.3, r * 0.22, {"rgb": hexrgb(centre), "h": 1.0})
    finish(cv, "GrassCards", 0.25, 4.0, cells=(2, 2))


def flowers():
    rng = np.random.default_rng(331)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#4a6e24"))
    stem = hexrgb("#4a6e24")

    def leaves_at_base(cx, base_y, n):
        for k in range(n):
            a = -math.pi / 2 + float(np.clip(rng.normal(0, 0.6), -1.0, 1.0))
            L = rng.uniform(90, 170)
            paint_leaf(cv, cx + rng.normal(0, 30), base_y, L, L * 0.28, a, hsv_jitter(hexrgb("#4f7a2a"), rng, 0.02, 0.1, 0.15),
                       "narrow", rng, rng.random(), veins=False, curve=rng.uniform(-0.3, 0.3))

    # 0: daisies
    cx, cy = CELLS4[0]
    by = cy + 250
    leaves_at_base(cx, by, 10)
    for k in range(15):
        fx = cx + rng.normal(0, 70)
        top = (fx + rng.normal(0, 30), by - rng.uniform(220, 440))
        cv.line([(fx, by), top], 3, {"rgb": stem, "h": 0.5, "a": 1.0})
        r = rng.uniform(26, 36)
        for i in range(14):
            a = i * 2 * math.pi / 14
            poly, _, _ = outline("narrow", top[0], top[1], r, r * 0.4, a, rng, steps=6)
            poly = [(top[0] + (px - top[0]), top[1] + (py - top[1]) * 0.5) for px, py in poly]
            cv.poly(poly, {"rgb": np.clip(hexrgb("#f6f3ea") * (0.85 + 0.15 * math.sin(a)), 0, 1), "h": 0.9, "a": 1.0})
        cv.ellipse(top[0], top[1], r * 0.3, r * 0.2, {"rgb": hexrgb("#e8b02a"), "h": 1.0})
    # 1: bluebells (arching stems with drooping bells)
    cx, cy = CELLS4[1]
    by = cy + 250
    leaves_at_base(cx, by, 12)
    for k in range(9):
        fx = cx + rng.normal(0, 60)
        H = rng.uniform(260, 420)
        side = rng.choice([-1, 1])
        pts = [(fx + side * 90 * (t ** 2), by - H * t + 40 * t ** 3) for t in np.linspace(0, 1, 10)]
        cv.line(pts, 3, {"rgb": stem, "h": 0.5, "a": 1.0})
        for i in range(4, 10):
            px, py = pts[i]
            bc = hsv_jitter(hexrgb("#5a64c8"), rng, 0.02, 0.1, 0.1)
            cv.line([(px, py), (px + side * 6, py + 16)], 2, {"rgb": stem, "h": 0.5, "a": 1.0})
            bx, byy = px + side * 8, py + 30
            cv.poly([(bx - 9, byy - 14), (bx + 9, byy - 14), (bx + 13, byy + 10), (bx + 6, byy + 6), (bx, byy + 12), (bx - 6, byy + 6), (bx - 13, byy + 10)],
                    {"rgb": bc, "h": 0.8, "a": 1.0})
            cv.poly([(bx - 4, byy - 12), (bx + 2, byy - 12), (bx + 1, byy + 6), (bx - 5, byy + 4)], {"rgb": np.clip(bc * 1.3, 0, 1), "h": 0.9})
    # 2: poppies
    cx, cy = CELLS4[2]
    by = cy + 250
    leaves_at_base(cx, by, 8)
    for k in range(9):
        fx = cx + rng.normal(0, 70)
        top = (fx + rng.normal(0, 40), by - rng.uniform(240, 440))
        cv.line([(fx, by), ((fx + top[0]) / 2 + 10, (by + top[1]) / 2), top], 3, {"rgb": stem, "h": 0.5, "a": 1.0})
        r = rng.uniform(34, 46)
        pc = hsv_jitter(hexrgb("#d8322a"), rng, 0.01, 0.1, 0.1)
        for i, a in enumerate([-2.4, -0.7, -1.6, -1.2, -2.0]):
            poly, _, _ = outline("broad", top[0], top[1] + 6, r, r * 1.1, a, rng, steps=8)
            cv.poly(poly, {"rgb": np.clip(pc * (0.85 + 0.08 * i), 0, 1), "h": 0.85, "a": 1.0})
        cv.ellipse(top[0], top[1] - 4, 9, 7, {"rgb": hexrgb("#2a2420"), "h": 1.0})
    # 3: lupin / foxglove spikes
    cx, cy = CELLS4[3]
    by = cy + 250
    leaves_at_base(cx, by, 10)
    for k in range(6):
        fx = cx + rng.normal(0, 60)
        H = rng.uniform(330, 470)
        cv.line([(fx, by), (fx + rng.normal(0, 10), by - H)], 4, {"rgb": stem, "h": 0.5, "a": 1.0})
        pc = hexrgb(["#9a5ac0", "#c870b0", "#7a6ad0"][k % 3])
        for i in range(22):
            t = 0.35 + 0.63 * i / 22
            py = by - H * t
            w = 22 * (1 - t) + 8
            for s in (-1, 1):
                c = hsv_jitter(pc, rng, 0.02, 0.1, 0.12) * (1.1 if s > 0 else 0.85)
                cv.ellipse(fx + s * w * 0.6, py, w * 0.55, 9, {"rgb": np.clip(c, 0, 1), "h": 0.85, "a": 1.0})
    finish(cv, "Flowers", 0.3, 4.0, cells=(2, 2))


def reeds():
    rng = np.random.default_rng(341)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#5a7a34"))
    for cell in (0, 1):
        cx = 256 + cell * 512
        by = N - 6
        blades = []
        for k in range(46):
            bx = cx + rng.normal(0, 60)
            H = rng.uniform(0.55, 0.98) * N
            lean = rng.normal(0, 0.12)
            col = hsv_jitter(hexrgb(["#5e7e30", "#6e8a3a", "#7e9444", "#4e6e2c", "#8a9a50"][rng.integers(5)]), rng, 0.02, 0.1, 0.15)
            blades.append((rng.random(), bx, H, lean, rng.uniform(9, 16), col))
        blades.sort(key=lambda b: b[0])
        for depth, bx, H, lean, W, col in blades:
            pts = []
            for i in range(11):
                t = i / 10
                pts.append((bx + lean * H * t * t, by - H * t, W * (1 - t) ** 0.7 * 0.5 + 0.5))
            for i in range(10):
                (xa, ya, wa), (xb, yb, wb) = pts[i], pts[i + 1]
                t = (i + 0.5) / 10
                c = np.clip(col * (0.65 + 0.6 * t) * (0.85 + 0.3 * depth), 0, 1)
                cv.poly([(xa - wa, ya), (xa + wa, ya), (xb + wb, yb), (xb - wb, yb)], {"rgb": c, "h": 0.3 + 0.5 * t, "a": 1.0})
        for k in range(5 if cell == 0 else 3):
            bx = cx + rng.normal(0, 40)
            H = rng.uniform(0.75, 0.95) * N
            top = by - H
            cv.line([(bx, by), (bx, top - 50)], 4, {"rgb": hexrgb("#6a7a3a"), "h": 0.5, "a": 1.0})
            # cattail head
            for i in range(8):
                cv.ellipse(bx, top + 40 + i * 9, 12 - abs(i - 4) * 0.6, 14, {"rgb": hsv_jitter(hexrgb("#5a3a22"), rng, 0.02, 0.1, 0.12), "h": 0.7 + i * 0.01, "a": 1.0})
            cv.ellipse(bx - 4, top + 70, 4, 28, {"rgb": hexrgb("#7a5434"), "h": 0.85})
    finish(cv, "Reeds", 0.25, 4.0, cells=(2, 1))


def hanging_roots():
    rng = np.random.default_rng(351)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#4a3a2a"))
    for cell in (0, 1):
        cx = 256 + cell * 512
        strands = []
        for k in range(16 if cell == 0 else 26):
            x = cx + rng.normal(0, 90)
            L = rng.uniform(0.4, 1.0) * N
            W = rng.uniform(5, 16) * (1.4 if cell == 0 else 0.8)
            col = hsv_jitter(hexrgb(["#4a3a2a", "#5a4632", "#3e3024", "#6a5640"][rng.integers(4)]), rng, 0.02, 0.1, 0.15)
            strands.append((rng.random(), x, L, W, col))
        strands.sort(key=lambda s: s[0])
        for depth, x, L, W, col in strands:
            pts = [(x, 0.0)]
            px = x
            for i in range(1, 16):
                t = i / 15
                px += rng.normal(0, 6)
                pts.append((px, L * t))
            for i in range(15):
                t = i / 15
                w = W * (1 - t) ** 0.7 + 1
                (xa, ya), (xb, yb) = pts[i], pts[i + 1]
                c = np.clip(col * (0.75 + 0.35 * depth) * (1.05 - 0.2 * t), 0, 1)
                cv.poly([(xa - w / 2, ya), (xa + w / 2, ya), (xb + w / 2 * 0.9, yb), (xb - w / 2 * 0.9, yb)], {"rgb": c, "h": 0.4 + 0.4 * depth, "a": 1.0})
                cv.line([(xa - w * 0.2, ya), (xb - w * 0.2, yb)], max(1, w * 0.15), {"rgb": np.clip(c * 1.3, 0, 1)})
                if rng.random() < 0.35:  # root hairs
                    a = math.pi / 2 + rng.normal(0, 0.8)
                    l = rng.uniform(10, 30)
                    cv.line([(xa, ya), (xa + math.cos(a) * l, ya + math.sin(a) * l)], 1.2, {"rgb": c * 0.9, "a": 1.0})
                if rng.random() < 0.06:  # moss tufts
                    cv.ellipse(xa, ya, w * 1.2, w * 0.9, {"rgb": hsv_jitter(hexrgb("#4e6e22"), rng, 0.02, 0.1, 0.1), "h": 0.9, "a": 1.0})
    finish(cv, "HangingRoots", 0.2, 4.0, cells=(2, 1))


def vines():
    """Tiling climbable vine mat: woody stems running vertically with ivy-like leaves."""
    rng = np.random.default_rng(361)
    cv = Canvas(N, 2, layers=("rgb", "h", "a"), wrap=True)
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#3e5a24"))
    stems = []
    for k in range(9):
        x = (k + rng.uniform(-0.3, 0.3)) * N / 9
        pts = []
        for i in range(0, 33):
            y = i * N / 32
            pts.append((x + math.sin(i * 0.6 + k) * 18 + rng.normal(0, 3), y))
        pts[-1] = (pts[0][0], N)   # close vertically so the stem tiles
        stems.append(pts)
    for pts in stems:
        cv.line(pts, rng.uniform(6, 10), {"rgb": hexrgb("#4a3a28"), "h": 0.4, "a": 1.0})
        cv.line([(p[0] - 2, p[1]) for p in pts], 2, {"rgb": hexrgb("#6a5640")})
    items = []
    for pts in stems:
        for i in range(0, len(pts) - 1):
            for k in range(2):
                x, y = pts[i]
                y += rng.uniform(0, N / 32)
                a = -math.pi / 2 + rng.choice([-1, 1]) * rng.uniform(0.6, 1.6)
                L = rng.uniform(38, 62)
                d = rng.random()
                col = hsv_jitter(hexrgb(["#3e6624", "#4a742a", "#5a8432", "#36582a"][rng.integers(4)]), rng, 0.02, 0.1, 0.12) * (0.7 + 0.45 * d)
                items.append((d, x, y, L, a, np.clip(col, 0, 1)))
    items.sort(key=lambda t: t[0])
    for d, x, y, L, a, col in items:
        paint_leaf(cv, x, y, L, L * 0.9, a, col, "ivy", rng, d)
    finish(cv, "Vines", 0.35, 4.0)


def cobweb():
    rng = np.random.default_rng(371)
    cv = new_canvas()
    cv.set_base("rgb", np.ones((N, N, 3), np.float32) * hexrgb("#e8e8e0"))
    c = (N / 2, N / 2)
    spokes = 22
    angs = sorted([i * 2 * math.pi / spokes + rng.normal(0, 0.06) for i in range(spokes)])
    col = hexrgb("#ecebe4")
    for a in angs:
        cv.line([c, (c[0] + math.cos(a) * N * 0.75, c[1] + math.sin(a) * N * 0.75)], 2.0, {"rgb": col, "h": 0.6, "a": 1.0})
    r = 18
    while r < N * 0.72:
        ring = []
        for i, a in enumerate(angs + [angs[0] + 2 * math.pi]):
            rr = r * (1 + rng.normal(0, 0.02))
            ring.append((c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr))
        # sag between spokes
        pts = []
        for i in range(len(ring) - 1):
            (xa, ya), (xb, yb) = ring[i], ring[i + 1]
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            dx, dy = mx - c[0], my - c[1]
            dl = math.hypot(dx, dy) or 1
            sag = 0.06 * math.hypot(xb - xa, yb - ya)
            pts += [(xa, ya), (mx - dx / dl * sag, my - dy / dl * sag)]
        pts.append(ring[-1])
        cv.line(pts, 1.6, {"rgb": col, "h": 0.6, "a": 1.0})
        r += rng.uniform(16, 26) * (1 + r / N)
    # broken strands
    for k in range(12):
        a = rng.random() * 6.28
        r0 = rng.uniform(0.2, 0.6) * N
        cv.line([(c[0] + math.cos(a) * r0, c[1] + math.sin(a) * r0),
                 (c[0] + math.cos(a + 0.3) * (r0 + 80), c[1] + math.sin(a + 0.3) * (r0 + 80) + 40)], 1.5, {"rgb": col, "a": 1.0})
    finish(cv, "Cobweb", 0.5, 1.0, preview_bg="#202428")


def _sample(a, x, y):
    n = a.shape[0]
    return a[int(y) % n, int(x) % n]


def moss_patch():
    """2x2 atlas of moss blobs (alpha cards laid flat on dungeon floors / walls): cushions of tiny
    shoots with a ragged, feathered outline. Cells 0/1 = big round patches, 2/3 = smaller, more broken."""
    rng = np.random.default_rng(381)
    cv = new_canvas()
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    amask = np.zeros((N, N), np.float32)
    for ci, (cx, cy) in enumerate(CELLS4):
        R = 215 if ci < 2 else 165
        for k in range(4 if ci < 2 else 6):          # overlapping lobes -> irregular outline
            a = rng.random() * 6.28
            r = 0.0 if k == 0 else R * rng.uniform(0.3, 0.55)
            lx, ly = cx + math.cos(a) * r, cy + math.sin(a) * r
            lr = R * (0.72 if k == 0 else rng.uniform(0.35, 0.58))
            d = np.sqrt((xx - lx) ** 2 + (yy - ly) ** 2)
            amask = np.maximum(amask, np.clip(1.3 - d / lr, 0, 1))
    wob = fbm(N, 14, 4, 0.5, 382)
    amask = np.clip(amask - (wob - 0.5) * 0.8, 0, 1)
    a_bin = amask > 0.45
    cv.set_base("a", a_bin.astype(np.float32))
    cush = fbm(N, 10, 5, 0.55, 383)
    base = ramp(cush, [(0, "#1c2a10"), (0.5, "#30481a"), (0.8, "#4a6424"), (1, "#647c34")])
    cv.set_base("rgb", base)
    cv.set_base("h", cush * 0.45 * a_bin)
    items = []
    for x, y in poisson_points(N, 4.5, 384):
        if not a_bin[int(y) % N, int(x) % N]:
            continue
        hv = float(_sample(cush, x, y))
        col = hsv_jitter(lerp(hexrgb("#3c5c1c"), hexrgb("#86a040"), hv), rng, 0.04, 0.15, 0.22)
        items.append((hv + rng.random() * 0.3, x, y, col))
    items.sort(key=lambda t: t[0])
    for hv, x, y, col in items:
        for k in range(5):
            a = rng.random() * 6.28
            cv.poly(blade_outline(x, y, rng.uniform(3, 6), 1.6, a, 0.0, 3),
                    {"rgb": col * rng.uniform(0.8, 1.1), "h": min(1, 0.45 + hv * 0.55), "a": 1.0})
    finish(cv, "MossPatch", 0.1, 4.0, cells=(2, 2))


def banner_torn():
    """Torn hanging cloth banner, 0.8 x 3 m -> a 512 x 2048 RGBA strip: green cloth with a gold
    leaf-and-antler emblem (the Warden's mark), a dark sleeve at the top, gold hem stripes, a ragged
    torn lower edge with loose threads, a few holes and grime towards the bottom."""
    Hh, W = 2048, 512
    rng = np.random.default_rng(391)
    cv = Canvas(Hh, 1, layers=("rgb", "h", "a"), wrap=False)      # square canvas, the strip is cropped out at the end
    x0 = (Hh - W) // 2
    yy, xx = np.mgrid[0:Hh, 0:Hh].astype(np.float32)
    weave = (np.sin(xx * 0.9) * 0.5 + 0.5) * (np.sin(yy * 0.9) * 0.5 + 0.5)
    slub = fft_noise(Hh, 6, 120, 0.6, 392, aniso=(6.0, 1.0))
    tone = fbm(Hh, 3, 5, 0.5, 393)
    base = ramp(norm01(tone * 0.6 + slub * 0.4), [(0, "#38662a"), (0.5, "#487a34"), (1, "#5a8c3e")])
    base = base * (0.9 + 0.12 * weave[..., None])
    cv.set_base("rgb", base)
    cv.set_base("h", 0.5 + (weave - 0.5) * 0.15)
    # alpha strip with a torn hem (per-column noise profile with tongues), side nicks and holes
    a = np.zeros((Hh, Hh), np.float32)
    a[:, x0:x0 + W] = 1.0
    prof = fbm(Hh, 3, 4, 0.55, 394)[0, :]
    prof2 = fbm(Hh, 12, 3, 0.5, 395)[3, :]
    hem = Hh - 60 - (prof * 300 + prof2 * 90)
    cut = yy > hem[None, :]
    a[cut] = 0.0
    holes = fbm(Hh, 6, 4, 0.5, 396)
    hole_m = (holes > 0.78) & (yy > Hh * 0.55)
    a[hole_m] = 0.0
    for k in range(7):                                    # nicks in the side edges
        y = rng.uniform(Hh * 0.3, Hh * 0.95)
        d = rng.uniform(18, 55)
        side = rng.choice([-1, 1])
        ex = x0 if side < 0 else x0 + W
        tri = [(ex, y - d * 1.3), (ex + side * 0 + (d if side < 0 else -d), y), (ex, y + d * 1.3)]
        cv.poly(tri, {"a": 0.0})
    cv.set_base("a", np.clip(a, 0, 1))
    # loose threads hanging below the hem
    for k in range(40):
        x = x0 + rng.uniform(4, W - 4)
        y = hem[int(x) % Hh] - 6
        L = rng.uniform(20, 90)
        cv.line([(x, y), (x + rng.uniform(-8, 8), y + L)], 1.6, {"a": 1.0, "rgb": hexrgb("#3c6a2e"), "h": 0.5})
    # sleeve at the top, gold stripes, emblem
    cv.poly([(x0, 0), (x0 + W, 0), (x0 + W, 70), (x0, 70)], {"rgb": hexrgb("#2a4a20"), "h": 0.55})
    gold, gold_d = hexrgb("#d8ac42"), hexrgb("#9a7428")
    for y in (92, 1330, 1370):
        cv.poly([(x0 + 12, y - 7), (x0 + W - 12, y - 7), (x0 + W - 12, y + 7), (x0 + 12, y + 7)], {"rgb": gold_d, "h": 0.6})
        cv.poly([(x0 + 12, y - 5), (x0 + W - 12, y - 5), (x0 + W - 12, y + 3), (x0 + 12, y + 3)], {"rgb": gold, "h": 0.65})
    ecx, ecy = Hh / 2, 640
    leaf = leaf_outline(ecx, ecy + 250, 500, 250, -math.pi / 2, tip=0.85, steps=14)
    cv.poly(leaf, {"rgb": gold_d, "h": 0.62})
    inner = [(ecx + (px - ecx) * 0.86, (ecy + 250) + (py - (ecy + 250)) * 0.9) for px, py in leaf]
    cv.poly(inner, {"rgb": gold, "h": 0.68})
    cv.line([(ecx, ecy + 240), (ecx, ecy - 230)], 9, {"rgb": gold_d, "h": 0.6})
    for k in range(1, 6):
        t = k / 6
        by = ecy + 240 - 470 * t
        wv = 110 * math.sin(math.pi * t ** 0.85) * (1 - 0.1 * t)
        for sgn in (-1, 1):
            cv.line([(ecx, by), (ecx + sgn * wv, by - 55)], 5, {"rgb": gold_d, "h": 0.6})
    for s in (-1, 1):                                     # antlers curling up either side of the leaf
        beam = [(ecx + s * 120, ecy + 180), (ecx + s * 175, ecy + 40), (ecx + s * 215, ecy - 110), (ecx + s * 205, ecy - 250),
                (ecx + s * 165, ecy - 330)]
        cv.line(beam, 16, {"rgb": gold_d, "h": 0.62})
        cv.line([(px - s * 2, py - 2) for px, py in beam], 10, {"rgb": gold, "h": 0.68})
        for (bx, by), (tx, ty) in (((beam[1]), (ecx + s * 120, ecy - 70)), ((beam[2]), (ecx + s * 275, ecy - 200)),
                                   ((beam[3]), (ecx + s * 150, ecy - 300))):
            cv.line([(bx, by), (tx, ty)], 12, {"rgb": gold_d, "h": 0.62})
            cv.line([(bx - s * 2, by - 2), (tx - s * 2, ty - 2)], 7, {"rgb": gold, "h": 0.68})
    rgb = cv.get("rgb")
    h = cv.get("h")
    al = cv.get("a")
    streak = fft_noise(Hh, 3, 40, 0.7, 397, aniso=(1.0, 12.0))
    grime = smoothstep(0.5, 0.9, streak) * smoothstep(0.45, 1.0, yy / Hh)
    rgb = rgb * (1 - grime[..., None] * 0.35)
    rgb = rgb * (0.78 + 0.22 * ao_from_height(h, 4, 1.0)[..., None])
    rgb, h, al = rgb[:, x0:x0 + W], h[:, x0:x0 + W], al[:, x0:x0 + W]
    rgb = dilate_rgb(rgb, al)
    alpha = np.clip(blur(al, 0.5), 0, 1)
    normal = normal_from_height(blur(h, 0.8), 3.0)
    ao = ao_from_height(h, 4, 1.0)
    save_set("env", "BannerTorn", rgb, height=h, normal=normal, ao=ao, smooth=np.full(h.shape, 0.08, np.float32),
             metal=np.zeros(h.shape, np.float32), alpha=alpha)
    from PIL import Image
    bg = hexrgb("#4a4e52")
    comp = rgb * alpha[..., None] + bg * (1 - alpha[..., None])
    os.makedirs(PREV, exist_ok=True)
    Image.fromarray(to_u8(comp)).resize((128, 512)).save(os.path.join(PREV, "foliage_BannerTorn.png"))


SETS = {
    "LeafOak": lambda: leaves("LeafOak", "oak", ["#3e6a22", "#4a7a28", "#567f2c", "#355e20", "#62882e", "#6e8e30"], 201, 120, (0.11, 0.17), 0.6),
    "LeafBroad": lambda: leaves("LeafBroad", "broad", ["#45722a", "#528030", "#5e8c34", "#3c6626", "#6a9638"], 211, 110, (0.11, 0.17), 0.5),
    "LeafBirch": lambda: leaves("LeafBirch", "birch", ["#6a8c30", "#7a9a36", "#88a63e", "#5e8030", "#96ac46"], 221, 80, (0.1, 0.15), 0.7, "#5a4a3a"),
    "PineNeedles": pine, "Fern": fern, "GrassCards": grass_cards, "Flowers": flowers, "Reeds": reeds,
    "HangingRoots": hanging_roots, "Vines": vines, "Cobweb": cobweb,
    "MossPatch": moss_patch, "BannerTorn": banner_torn,
}


def main(names):
    for name in names or SETS:
        t = time.time()
        SETS[name]()
        print(f"{name}: {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
