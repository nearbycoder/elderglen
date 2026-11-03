"""2D UI art for Elderglen -> Assets/Game/Art/UI/

    .venv/bin/python Tools/textures/gen_ui.py

  Hearts/UI_Heart_{Full,3Q,Half,1Q,Empty}.png   128^2 (quarters fill clockwise from the top-left lobe)
  Icons/UI_Icon_Glimmer.png, UI_Icon_Key.png     128^2
  Panels/UI_Panel_Dialogue.png                  512x256, 9-slice borders 64 px all round
  Panels/UI_Panel_Parchment.png                 256^2, 9-slice borders 48 px (menus / item cards)
  Glyphs/UI_Btn_{A,B,X,Y,LB,RB,LT,RT,Start,Back,LStick,RStick,DPad}.png   128^2
All transparent PNG (RGBA), drawn supersampled 4x then downsampled.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import ROOT, fbm, fft_noise, hexrgb, norm01, ramp, smoothstep  # noqa: E402

UI = os.path.join(ROOT, "Assets", "Game", "Art", "UI")
FONTS = os.path.join(ROOT, "Assets", "Game", "Art", "Fonts")
SS = 4


def font(name, size, weight=None):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def save(img, *parts):
    path = os.path.join(UI, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return path


def down(img, size):
    return img.resize(size, Image.LANCZOS)


def lin_grad(w, h, c0, c1, vertical=True):
    t = np.linspace(0, 1, h if vertical else w, dtype=np.float32)
    a, b = np.array(c0, np.float32), np.array(c1, np.float32)
    g = a[None, :] + (b - a)[None, :] * t[:, None]
    if vertical:
        arr = np.repeat(g[:, None, :], w, axis=1)
    else:
        arr = np.repeat(g[None, :, :], h, axis=0)
    return Image.fromarray(arr.astype(np.uint8), "RGBA" if len(c0) == 4 else "RGB")


def shade_from_alpha(mask, light=(-1, -1), depth=6, strength=1.0):
    """Emboss-style shading for a shape mask (L image): returns float array 0..2 (1 = flat)."""
    a = np.asarray(mask.filter(ImageFilter.GaussianBlur(depth)), np.float32) / 255
    gy, gx = np.gradient(a)
    s = 1 + (gx * light[0] + gy * light[1]) * depth * 4 * strength
    return np.clip(s, 0.3, 1.8)


# ----------------------------------------------------------------------------- hearts

def heart_poly(cx, cy, s, n=200):
    pts = []
    for i in range(n):
        t = i / n * math.tau
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x / 17 * s, cy - y / 17 * s - s * 0.08))
    return pts


def heart_icon(fill):
    N = 128 * SS
    cx, cy, s = N / 2, N / 2 + 2 * SS, N * 0.44
    outline = Image.new("L", (N, N), 0)
    ImageDraw.Draw(outline).polygon(heart_poly(cx, cy, s), fill=255)
    inner = Image.new("L", (N, N), 0)
    ImageDraw.Draw(inner).polygon(heart_poly(cx, cy, s * 0.84), fill=255)
    # quarter mask: sector from the top centre clockwise, starting at the top-left lobe
    sector = Image.new("L", (N, N), 0)
    if fill >= 1:
        sector = Image.new("L", (N, N), 255)
    elif fill > 0:
        d = ImageDraw.Draw(sector)
        # quarters: top-left, top-right, bottom-right, bottom-left (sectors around the centre)
        start = 180  # PIL angles: 0 = +x, clockwise; top-left quadrant spans 180..270
        d.pieslice([cx - N, cy - s * 0.1 - N, cx + N, cy - s * 0.1 + N], start, start + 360 * fill, fill=255)
    fill_mask = ImageChops.multiply(inner, sector)
    base = np.zeros((N, N, 4), np.float32)
    # dark border (gold-brown rim)
    rim = np.asarray(outline, np.float32) / 255
    shade = shade_from_alpha(outline, depth=10, strength=0.8)
    rim_col = np.array([92, 52, 30], np.float32)
    base[..., :3] = rim_col * shade[..., None]
    base[..., 3] = rim * 255
    # empty interior: dark, slightly translucent
    inn = np.asarray(inner, np.float32) / 255
    empty_col = np.array([60, 34, 30], np.float32)
    base[..., :3] = base[..., :3] * (1 - inn[..., None]) + empty_col * inn[..., None]
    # red fill with a vertical gradient, emboss and a highlight
    fm = np.asarray(fill_mask, np.float32) / 255
    yy = np.linspace(0, 1, N, dtype=np.float32)[:, None]
    yy = np.repeat(yy, N, axis=1)
    red = np.stack([255.0 * (1 - 0.25 * yy), 60 * (1 - 0.5 * yy), 70 * (1 - 0.5 * yy)], -1)
    red = red * shade_from_alpha(inner, depth=14, strength=1.1)[..., None]
    base[..., :3] = base[..., :3] * (1 - fm[..., None]) + red * fm[..., None]
    hl = Image.new("L", (N, N), 0)
    ImageDraw.Draw(hl).ellipse([cx - s * 0.62, cy - s * 0.7, cx - s * 0.25, cy - s * 0.42], fill=255)
    hl = np.asarray(hl.filter(ImageFilter.GaussianBlur(6 * SS)), np.float32) / 255 * fm
    base[..., :3] = base[..., :3] * (1 - hl[..., None] * 0.6) + 255 * hl[..., None] * 0.6
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGBA")
    # soft drop shadow
    sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    sm = outline.filter(ImageFilter.GaussianBlur(4 * SS)).point(lambda v: int(v * 0.55))
    sh.putalpha(ImageChops.offset(sm, 2 * SS, 3 * SS))
    out = Image.alpha_composite(sh, img)
    return down(out, (128, 128))


def gen_hearts():
    for name, f in (("Full", 1.0), ("3Q", 0.75), ("Half", 0.5), ("1Q", 0.25), ("Empty", 0.0)):
        save(heart_icon(f), "Hearts", f"UI_Heart_{name}.png")


# ----------------------------------------------------------------------------- small icons

def glimmer_icon():
    N = 128 * SS
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = N / 2, N / 2
    w, h = N * 0.34, N * 0.44
    n = 10
    gir = [(cx + math.cos(a) * w, cy + math.sin(a) * h) for a in [k * math.tau / n for k in range(n)]]
    table = [(cx + math.cos(a + math.pi / n) * w * 0.55, cy + math.sin(a + math.pi / n) * h * 0.55) for a in [k * math.tau / n for k in range(n)]]
    d.polygon(gir, fill=(18, 70, 30, 255))
    cols_light = (150, 245, 160)
    for k in range(n):
        j = (k + 1) % n
        a = (k + 0.5) / n * math.tau
        lit = 0.5 + 0.5 * math.cos(a + 2.4)
        c = tuple(int(60 + (v - 60) * (0.45 + 0.55 * lit)) for v in cols_light)
        d.polygon([gir[k], gir[j], table[k]], fill=c + (255,))
        c2 = tuple(int(v * (0.55 + 0.35 * lit)) for v in (90, 220, 110))
        d.polygon([table[k], gir[j], table[j]], fill=c2 + (255,))
    d.polygon(table, fill=(120, 235, 140, 255))
    d.polygon([table[6], table[7], (cx - w * 0.1, cy - h * 0.1), (cx - w * 0.28, cy - h * 0.05)], fill=(225, 255, 228, 255))
    d.line(gir + [gir[0]], fill=(16, 50, 22, 255), width=3 * SS)
    return down(img, (128, 128))


def key_icon():
    N = 128 * SS
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = SS
    dark, mid, lite = (40, 36, 38, 255), (120, 112, 108, 255), (200, 194, 186, 255)
    # bow (leaf ring), shaft, bit (diagonal composition)
    cx, cy = 40 * s, 40 * s
    for col, grow in ((dark, 5 * s), (mid, 0)):
        d.ellipse([cx - 22 * s - grow, cy - 26 * s - grow, cx + 22 * s + grow, cy + 26 * s + grow], outline=col, width=11 * s + grow)
        d.line([(cx + 14 * s, cy + 18 * s), (100 * s, 104 * s)], fill=col, width=12 * s + 2 * grow)
        d.polygon([(82 * s, 88 * s), (96 * s, 74 * s), (108 * s, 86 * s), (94 * s, 100 * s)], fill=col)
        d.polygon([(70 * s, 76 * s), (82 * s, 64 * s), (92 * s, 74 * s), (80 * s, 86 * s)], fill=col)
    d.line([(cx - 12 * s, cy - 18 * s), (cx + 10 * s, cy + 16 * s)], fill=mid, width=4 * s)
    d.arc([cx - 22 * s, cy - 26 * s, cx + 22 * s, cy + 26 * s], 200, 290, fill=lite, width=4 * s)
    d.line([(cx + 20 * s, cy + 22 * s), (96 * s, 98 * s)], fill=lite, width=3 * s)
    return down(img, (128, 128))


# ----------------------------------------------------------------------------- panels

def leather_parchment_panel(W, H, border, corner_r, ornaments=True, seed=1):
    """Parchment centre framed by a stitched leather border with gold leaf corner ornaments."""
    Ws, Hs, B = W * SS, H * SS, border * SS
    rng = np.random.default_rng(seed)
    # leather
    n1 = np.asarray(Image.fromarray((fbm(256, 8, 5, 0.5, seed) * 255).astype(np.uint8)).resize((Ws, Hs), Image.BICUBIC), np.float32) / 255
    grain = np.asarray(Image.fromarray((fft_noise(256, 40, 128, 0.0, seed + 1) * 255).astype(np.uint8)).resize((Ws, Hs), Image.BICUBIC), np.float32) / 255
    leather = ramp(n1 * 0.6 + grain * 0.4, [(0, "#3a2214"), (0.5, "#5a3620"), (1, "#7a4c2c")]) * 255
    # parchment
    p1 = np.asarray(Image.fromarray((fbm(256, 4, 6, 0.55, seed + 2) * 255).astype(np.uint8)).resize((Ws, Hs), Image.BICUBIC), np.float32) / 255
    parch = ramp(p1, [(0, "#d6c096"), (0.6, "#e8d8b0"), (1, "#f2e6c6")]) * 255
    yy, xx = np.mgrid[0:Hs, 0:Ws].astype(np.float32)
    inset = B * 0.72
    dx = np.maximum(0, np.maximum(inset - xx, xx - (Ws - 1 - inset)))
    dy = np.maximum(0, np.maximum(inset - yy, yy - (Hs - 1 - inset)))
    edge_d = np.minimum(np.minimum(xx - inset, Ws - 1 - inset - xx), np.minimum(yy - inset, Hs - 1 - inset - yy))
    # vignette burn on the parchment edge
    burn = smoothstep(0, 22 * SS, edge_d)
    parch = parch * (0.78 + 0.22 * burn[..., None])
    shape = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(shape).rounded_rectangle([0, 0, Ws - 1, Hs - 1], radius=corner_r * SS, fill=255)
    inner = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(inner).rounded_rectangle([inset, inset, Ws - 1 - inset, Hs - 1 - inset], radius=corner_r * SS * 0.5, fill=255)
    im = np.asarray(inner, np.float32)[..., None] / 255
    rgb = leather * (1 - im) + parch * im
    sh = shade_from_alpha(shape, depth=8 * SS // 2, strength=0.7) * shade_from_alpha(inner, light=(1, 1), depth=3 * SS, strength=0.6)
    rgb = rgb * sh[..., None]
    img = Image.fromarray(np.clip(np.concatenate([rgb, np.asarray(shape, np.float32)[..., None]], -1), 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img)
    # stitching
    st = B * 0.36
    dash = 9 * SS
    for x in np.arange(corner_r * SS, Ws - corner_r * SS, dash * 2):
        for y in (st, Hs - 1 - st):
            d.line([(x, y), (x + dash, y)], fill=(222, 196, 140, 255), width=2 * SS)
    for y in np.arange(corner_r * SS, Hs - corner_r * SS, dash * 2):
        for x in (st, Ws - 1 - st):
            d.line([(x, y), (x, y + dash)], fill=(222, 196, 140, 255), width=2 * SS)
    # thin gold rule just inside the leather
    d.rounded_rectangle([inset - 4 * SS, inset - 4 * SS, Ws - 1 - inset + 4 * SS, Hs - 1 - inset + 4 * SS], radius=corner_r * SS * 0.55,
                        outline=(200, 160, 72, 255), width=2 * SS)
    if ornaments:
        for (cx, cy, sx, sy) in ((0, 0, 1, 1), (Ws - 1, 0, -1, 1), (0, Hs - 1, 1, -1), (Ws - 1, Hs - 1, -1, -1)):
            corner_ornament(d, cx + sx * B * 0.5, cy + sy * B * 0.5, sx, sy, B * 0.95)
    return down(img, (W, H))


def corner_ornament(d, cx, cy, sx, sy, size):
    gold, dark, lite = (206, 164, 70, 255), (110, 74, 26, 255), (250, 222, 140, 255)
    # a gold leaf pair + a round boss
    for ang in (0.0, math.pi / 2):
        pts_l = []
        pts_r = []
        L = size * 0.85
        base_a = math.atan2(sy, sx) + (ang - math.pi / 4)
        for i in range(13):
            t = i / 12
            w = math.sin(math.pi * t) * size * 0.16
            px = t * L
            pts_l.append((px, w))
            pts_r.append((px, -w))
        poly = pts_l + pts_r[::-1]
        ca, sa = math.cos(base_a), math.sin(base_a)
        P = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in poly]
        d.polygon([(px + 2 * SS, py + 2 * SS) for px, py in P], fill=dark)
        d.polygon(P, fill=gold)
        d.line([(cx, cy), (cx + L * 0.9 * ca, cy + L * 0.9 * sa)], fill=dark, width=max(1, int(size * 0.025)))
        d.line([(cx + L * 0.15 * ca, cy + L * 0.15 * sa), (cx + L * 0.6 * ca - 4 * sa, cy + L * 0.6 * sa + 4 * ca)], fill=lite,
               width=max(1, int(size * 0.02)))
    r = size * 0.2
    d.ellipse([cx - r + 2 * SS, cy - r + 2 * SS, cx + r + 2 * SS, cy + r + 2 * SS], fill=dark)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=gold)
    d.ellipse([cx - r * 0.55, cy - r * 0.6, cx + r * 0.2, cy - r * 0.05], fill=lite)
    d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=(46, 120, 70, 255))   # green gem
    d.ellipse([cx - r * 0.3, cy - r * 0.32, cx - r * 0.02, cy - r * 0.08], fill=(180, 240, 190, 255))


def gen_panels():
    save(leather_parchment_panel(512, 256, 64, 28), "Panels", "UI_Panel_Dialogue.png")
    save(leather_parchment_panel(256, 256, 48, 22, seed=3), "Panels", "UI_Panel_Parchment.png")
    # plain leather strip for HUD backers (9-slice 24 px)
    save(leather_parchment_panel(128, 64, 24, 14, ornaments=False, seed=5), "Panels", "UI_Panel_Small.png")


# ----------------------------------------------------------------------------- controller glyphs

GLYPH_COL = {"A": "#5ab04a", "B": "#d8463c", "X": "#3f7fd8", "Y": "#e8b830"}


def glyph_base(N):
    return Image.new("RGBA", (N, N), (0, 0, 0, 0))


def draw_text_center(d, box, text, f, fill):
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    x0, y0, x1, y1 = box
    d.text(((x0 + x1) / 2 - (l + r) / 2, (y0 + y1) / 2 - (t + b) / 2), text, font=f, fill=fill)


def face_button(letter):
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    c = tuple(int(v * 255) for v in hexrgb(GLYPH_COL[letter]))
    m = 8 * SS
    d.ellipse([m + 3 * SS, m + 5 * SS, N - m + 3 * SS, N - m + 5 * SS], fill=(0, 0, 0, 110))
    d.ellipse([m, m, N - m, N - m], fill=(28, 28, 32, 255))
    d.ellipse([m + 6 * SS, m + 6 * SS, N - m - 6 * SS, N - m - 6 * SS], fill=(52, 52, 58, 255))
    d.ellipse([m + 10 * SS, m + 8 * SS, N - m - 10 * SS, N / 2], fill=(70, 70, 78, 255))
    f = font("Cinzel-VariableWeight.ttf", 70 * SS, 900)
    draw_text_center(d, (0, 0, N, N - 4 * SS), letter, f, c + (255,))
    return down(img.filter(ImageFilter.SMOOTH), (128, 128))


def shoulder(label, trigger=False):
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    if trigger:
        poly = [(22 * SS, 108 * SS), (22 * SS, 46 * SS), (40 * SS, 22 * SS), (88 * SS, 22 * SS), (106 * SS, 46 * SS), (106 * SS, 108 * SS)]
        d.polygon([(x + 3 * SS, y + 4 * SS) for x, y in poly], fill=(0, 0, 0, 110))
        d.polygon(poly, fill=(28, 28, 32, 255))
        inner = [(28 * SS, 102 * SS), (28 * SS, 48 * SS), (43 * SS, 28 * SS), (85 * SS, 28 * SS), (100 * SS, 48 * SS), (100 * SS, 102 * SS)]
        d.polygon(inner, fill=(56, 56, 62, 255))
        box = (0, 30 * SS, N, 110 * SS)
    else:
        d.rounded_rectangle([10 * SS, 36 * SS, 121 * SS, 98 * SS], radius=24 * SS, fill=(0, 0, 0, 110))
        d.rounded_rectangle([6 * SS, 32 * SS, 118 * SS, 94 * SS], radius=24 * SS, fill=(28, 28, 32, 255))
        d.rounded_rectangle([12 * SS, 38 * SS, 112 * SS, 88 * SS], radius=18 * SS, fill=(56, 56, 62, 255))
        box = (0, 30 * SS, N, 96 * SS)
    f = font("Cinzel-VariableWeight.ttf", 40 * SS, 800)
    draw_text_center(d, box, label, f, (236, 230, 214, 255))
    return down(img, (128, 128))


def small_round(kind):
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    m = 18 * SS
    d.ellipse([m + 3 * SS, m + 4 * SS, N - m + 3 * SS, N - m + 4 * SS], fill=(0, 0, 0, 110))
    d.ellipse([m, m, N - m, N - m], fill=(28, 28, 32, 255))
    d.ellipse([m + 5 * SS, m + 5 * SS, N - m - 5 * SS, N - m - 5 * SS], fill=(56, 56, 62, 255))
    w = (236, 230, 214, 255)
    c = N / 2
    if kind == "Start":   # three lines (menu)
        for k in (-1, 0, 1):
            d.rounded_rectangle([c - 22 * SS, c + k * 14 * SS - 3 * SS, c + 22 * SS, c + k * 14 * SS + 3 * SS], radius=3 * SS, fill=w)
    else:                 # Back/View: two overlapping squares
        d.rounded_rectangle([c - 22 * SS, c - 14 * SS, c + 8 * SS, c + 12 * SS], radius=4 * SS, outline=w, width=5 * SS)
        d.rounded_rectangle([c - 8 * SS, c - 2 * SS, c + 22 * SS, c + 24 * SS], radius=4 * SS, fill=w)
    return down(img, (128, 128))


def stick(label):
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    m = 6 * SS
    d.ellipse([m + 3 * SS, m + 4 * SS, N - m + 3 * SS, N - m + 4 * SS], fill=(0, 0, 0, 110))
    d.ellipse([m, m, N - m, N - m], fill=(28, 28, 32, 255))
    d.ellipse([m + 12 * SS, m + 12 * SS, N - m - 12 * SS, N - m - 12 * SS], fill=(46, 46, 52, 255))
    d.ellipse([m + 20 * SS, m + 20 * SS, N - m - 20 * SS, N - m - 20 * SS], fill=(66, 66, 74, 255))
    for k in range(10):  # grip dimples on the cap ring
        a = k / 10 * math.tau
        r = (N / 2 - m - 16 * SS)
        x, y = N / 2 + math.cos(a) * r, N / 2 + math.sin(a) * r
        d.ellipse([x - 3 * SS, y - 3 * SS, x + 3 * SS, y + 3 * SS], fill=(36, 36, 40, 255))
    # direction arrows
    w = (236, 230, 214, 255)
    for a in range(4):
        ang = a * math.pi / 2
        cx, cy = N / 2 + math.cos(ang) * 50 * SS, N / 2 + math.sin(ang) * 50 * SS
        tip = (cx + math.cos(ang) * 6 * SS, cy + math.sin(ang) * 6 * SS)
        l = (cx - math.sin(ang) * 6 * SS, cy + math.cos(ang) * 6 * SS)
        r = (cx + math.sin(ang) * 6 * SS, cy - math.cos(ang) * 6 * SS)
        d.polygon([tip, l, r], fill=w)
    f = font("Cinzel-VariableWeight.ttf", 34 * SS, 800)
    draw_text_center(d, (0, 0, N, N), label, f, w)
    return down(img, (128, 128))


def dpad():
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    a, b = 40 * SS, 88 * SS
    for col, off, grow in (((0, 0, 0, 110), 4 * SS, 0), ((28, 28, 32, 255), 0, 0), ((60, 60, 66, 255), 0, -6 * SS)):
        g = grow
        d.rounded_rectangle([a - g + off, 10 * SS - g + off, b + g + off, 118 * SS + g + off], radius=8 * SS, fill=col)
        d.rounded_rectangle([10 * SS - g + off, a - g + off, 118 * SS + g + off, b + g + off], radius=8 * SS, fill=col)
    w = (236, 230, 214, 255)
    c = N / 2
    for ang in range(4):
        t = ang * math.pi / 2
        cx, cy = c + math.cos(t) * 38 * SS, c + math.sin(t) * 38 * SS
        tip = (cx + math.cos(t) * 8 * SS, cy + math.sin(t) * 8 * SS)
        d.polygon([tip, (cx - math.sin(t) * 8 * SS, cy + math.cos(t) * 8 * SS), (cx + math.sin(t) * 8 * SS, cy - math.cos(t) * 8 * SS)], fill=w)
    return down(img, (128, 128))


def gen_glyphs():
    for L in "ABXY":
        save(face_button(L), "Glyphs", f"UI_Btn_{L}.png")
    for L in ("LB", "RB"):
        save(shoulder(L), "Glyphs", f"UI_Btn_{L}.png")
    for L in ("LT", "RT"):
        save(shoulder(L, trigger=True), "Glyphs", f"UI_Btn_{L}.png")
    save(small_round("Start"), "Glyphs", "UI_Btn_Start.png")
    save(small_round("Back"), "Glyphs", "UI_Btn_Back.png")
    save(stick("L"), "Glyphs", "UI_Btn_LStick.png")
    save(stick("R"), "Glyphs", "UI_Btn_RStick.png")
    save(dpad(), "Glyphs", "UI_Btn_DPad.png")


def main():
    gen_hearts()
    save(glimmer_icon(), "Icons", "UI_Icon_Glimmer.png")
    save(key_icon(), "Icons", "UI_Icon_Key.png")
    gen_panels()
    gen_glyphs()
    print("UI written to", UI)


if __name__ == "__main__":
    main()
