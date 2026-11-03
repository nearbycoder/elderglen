"""2D UI art for Elderglen -> Assets/Game/Art/UI/

    .venv/bin/python Tools/textures/gen_ui.py [group ...]      groups: hearts icons panels glyphs menu
                                                               ornaments minimap touch hud keys logo

Everything is hand-painted in the game's one UI language: dark stitched leather, cream parchment,
brass (gold) ornaments with a dark rim and a sheen, green gem bosses.  All transparent PNG (RGBA,
straight alpha), drawn supersampled 4x then downsampled.  9-slice borders are listed where a sprite
is meant to be stretched (set them in the importer / Sprite Editor; everything else is "Simple").

  Hearts/UI_Heart_{Full,3Q,Half,1Q,Empty}.png   128^2 (quarters fill clockwise from the top-left lobe)
  Icons/UI_Icon_Glimmer.png, UI_Icon_Key.png     128^2
  Icons/UI_Cursor_Leaf.png                       128^2   brass leaf pointing right: menu selection marker
  Icons/UI_Icon_Fen.png                          128^2   glowing lantern-moth (the "ask Fen" button)
  Icons/UI_Icon_Compass_Small.png                128^2   tiny compass rose
  Panels/UI_Panel_Dialogue.png                  512x256, 9-slice borders 64 px all round
  Panels/UI_Panel_Parchment.png                 256^2, 9-slice borders 48 px (menus / item cards)
  Panels/UI_Panel_Small.png                     128x64, 9-slice borders 24 px (HUD backers)
  Panels/UI_Panel_Menu.png                      1024x768, 9-slice borders 96 px all round: the pause menu
                                                (dark leather frame, brass corners, parchment field;
                                                 the leather band is 64 px wide, so the corner cells
                                                 hold the parchment corner and its burnt edge)
  Panels/UI_Panel_Toast.png                     512x128, 9-slice borders 40 px all round: toast strip
  Panels/UI_Tab_Underline.png                   512x32   brass filigree under the selected menu tab
  Panels/UI_Divider.png                         1024x64  leaf-and-antler flourish under headers
  Hud/UI_AreaBanner.png                         1024x160, 9-slice borders 120 px left/right, 0 top/bottom
  Hud/UI_Hud_ButtonRing.png                     256^2    thin brass ring (transparent centre)
  Hud/UI_Hud_ButtonBack.png                     256^2    dark translucent leather disc
  Minimap/UI_Minimap_Frame.png                  512^2    round brass + leather ring, r 200..256, NESW ticks,
                                                         leaf at north; centre r<200 fully transparent
  Minimap/UI_Minimap_Mask.png                   512^2    white disc r 200 (use as the Mask image)
  Minimap/UI_Minimap_Hero.png                   64^2     gold arrow (points up = north-up heading)
  Minimap/UI_Minimap_Pin.png                    64^2     red dot pin
  Touch/UI_Touch_StickBase.png 256^2, UI_Touch_StickKnob.png 128^2   translucent leather/brass thumbstick
  Touch/UI_Touch_Button.png                     256^2    neutral grey-leather button face (tint in code)
  Touch/UI_Touch_{Pause,Lock,Shield}.png        128^2    ivory glyphs with a dark rim (tintable)
  Keys/UI_Key_Generic.png 128^2, UI_Key_Wide.png 256x128   bone keycaps; draw the key name over them
  Logo/UI_Logo_Small.png                        512x128  the ELDERGLEN wordmark alone
  Glyphs/UI_Btn_{A,B,X,Y,LB,RB,LT,RT,Start,Back,LStick,RStick,DPad}.png   128^2
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import ROOT, fbm, fft_noise, hexrgb, leaf_outline, norm01, ramp, smoothstep  # noqa: E402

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

# face-button letters: lifted a step brighter than the Xbox tints and drawn with a dark stroke so
# they still read at HUD size (~20 px)
GLYPH_COL = {"A": "#8ae36a", "B": "#ff6a5e", "X": "#6aa6ff", "Y": "#ffd04a"}
GLYPH_INK = (16, 16, 20, 255)
GLYPH_IVORY = (250, 246, 236, 255)


def glyph_base(N):
    return Image.new("RGBA", (N, N), (0, 0, 0, 0))


def draw_text_center(d, box, text, f, fill, stroke=0, stroke_fill=GLYPH_INK):
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    x0, y0, x1, y1 = box
    d.text(((x0 + x1) / 2 - (l + r) / 2, (y0 + y1) / 2 - (t + b) / 2), text, font=f, fill=fill,
           stroke_width=stroke, stroke_fill=stroke_fill)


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
    f = font("Cinzel-VariableWeight.ttf", 72 * SS, 900)
    draw_text_center(d, (0, 0, N, N - 4 * SS), letter, f, c + (255,), stroke=int(2.5 * SS))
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
    f = font("Cinzel-VariableWeight.ttf", 42 * SS, 900)
    draw_text_center(d, box, label, f, GLYPH_IVORY, stroke=int(1.5 * SS))
    return down(img, (128, 128))


def small_round(kind):
    N = 128 * SS
    img = glyph_base(N)
    d = ImageDraw.Draw(img)
    m = 18 * SS
    d.ellipse([m + 3 * SS, m + 4 * SS, N - m + 3 * SS, N - m + 4 * SS], fill=(0, 0, 0, 110))
    d.ellipse([m, m, N - m, N - m], fill=(28, 28, 32, 255))
    d.ellipse([m + 5 * SS, m + 5 * SS, N - m - 5 * SS, N - m - 5 * SS], fill=(56, 56, 62, 255))
    w = GLYPH_IVORY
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
    w = GLYPH_IVORY
    for a in range(4):
        ang = a * math.pi / 2
        cx, cy = N / 2 + math.cos(ang) * 50 * SS, N / 2 + math.sin(ang) * 50 * SS
        tip = (cx + math.cos(ang) * 6 * SS, cy + math.sin(ang) * 6 * SS)
        l = (cx - math.sin(ang) * 6 * SS, cy + math.cos(ang) * 6 * SS)
        r = (cx + math.sin(ang) * 6 * SS, cy - math.cos(ang) * 6 * SS)
        d.polygon([tip, l, r], fill=w)
    f = font("Cinzel-VariableWeight.ttf", 36 * SS, 900)
    draw_text_center(d, (0, 0, N, N), label, f, w, stroke=int(1.5 * SS))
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
    w = GLYPH_IVORY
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


# ----------------------------------------------------------------------------- painterly helpers
# One palette for every new sprite: the dialogue panel's leather, parchment and gold.
LEATHER = [(0, "#3a2214"), (0.5, "#5a3620"), (1, "#7a4c2c")]
LEATHER_DARK = [(0, "#1c0f08"), (0.5, "#36200f"), (1, "#53321c")]
PARCH = [(0, "#d6c096"), (0.6, "#e8d8b0"), (1, "#f2e6c6")]
GOLD, GOLD_DARK, GOLD_LITE = (206, 164, 70), (110, 74, 26), (250, 222, 140)
GOLD_RIM = (58, 36, 12)
GOLD_RULE = (200, 160, 72, 255)
THREAD = (222, 196, 140, 255)
THREAD_SHADOW = (30, 16, 8, 160)
GEM, GEM_LITE, GEM_DARK = (46, 120, 70), (180, 240, 190), (18, 60, 34)
IVORY, INK = (244, 238, 222), (42, 28, 16)


def _noise_img(arr, Ws, Hs):
    return np.asarray(Image.fromarray((arr * 255).astype(np.uint8)).resize((Ws, Hs), Image.BICUBIC), np.float32) / 255


def leather_rgb(Ws, Hs, seed, stops=LEATHER):
    """Hand-painted leather: soft fBm blotches + fine grain, at the same physical grain size
    (~64 px blotches, ~13 px grain at 1x) whatever the canvas size."""
    n = 512
    base = max(2, int(round(max(Ws, Hs) / (64 * SS))))
    n1 = _noise_img(fbm(n, base, 5, 0.5, seed), Ws, Hs)
    lo = max(4.0, max(Ws, Hs) / (12.8 * SS))
    grain = _noise_img(fft_noise(n, lo, min(n / 2, lo * 3.2), 0.0, seed + 1), Ws, Hs)
    return ramp(n1 * 0.6 + grain * 0.4, stops) * 255


def parchment_rgb(Ws, Hs, seed):
    n = 512
    base = max(2, int(round(max(Ws, Hs) / (128 * SS))))
    p1 = _noise_img(fbm(n, base, 6, 0.55, seed), Ws, Hs)
    return ramp(p1, PARCH) * 255


def brass(mask, light=(-1, -1), depth=3.0, strength=1.0, rim=1.2, sheen=0.35, cols=(GOLD_LITE, GOLD, GOLD_DARK), box=None):
    """Shade an L mask (supersampled px) as brass: vertical gradient lite -> gold -> dark across `box`
    (default: the mask's bounding box), emboss lighting from the mask's edge (depth in 1x px), a
    diagonal sheen and a dark rim `rim` px (1x) wide.  Returns an RGBA image."""
    a = np.asarray(mask, np.float32) / 255
    H, W = a.shape
    ys, xs = np.nonzero(a > 0.02)
    if len(ys) == 0:
        return Image.new("RGBA", mask.size, (0, 0, 0, 0))
    x0, y0, x1, y1 = box if box else (xs.min(), ys.min(), xs.max(), ys.max())
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip((yy - y0) / max(1, y1 - y0), 0, 1)
    u = np.clip((xx - x0) / max(1, x1 - x0), 0, 1)
    lite, gold, dark = (np.array(c, np.float32) for c in cols)
    tt = t[..., None]
    rgb = np.where(tt < 0.5, lite + (gold - lite) * tt * 2, gold + (dark - gold) * (tt - 0.5) * 2)
    rgb = rgb * shade_from_alpha(mask, light=light, depth=max(1, int(depth * SS)), strength=strength)[..., None]
    if sheen > 0:
        band = np.exp(-(((u + t) * 0.5 - 0.42) / 0.09) ** 2) * sheen
        rgb = rgb + (255 - rgb) * band[..., None]
    if rim > 0:
        k = max(1, int(rim * SS)) * 2 + 1
        er = np.asarray(mask.filter(ImageFilter.MinFilter(k)), np.float32) / 255
        ring = np.clip(a - er, 0, 1) * 0.9
        rgb = rgb * (1 - ring[..., None]) + np.array(GOLD_RIM, np.float32) * ring[..., None]
    out = np.concatenate([np.clip(rgb, 0, 255), a[..., None] * 255], -1)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def shadow_of(mask, dx=2, dy=3, blur=4, opacity=0.55, colour=(0, 0, 0)):
    """Soft drop shadow (RGBA) of an L mask; offsets and blur in 1x px."""
    sh = Image.new("RGBA", mask.size, tuple(colour) + (0,))
    sm = mask.filter(ImageFilter.GaussianBlur(blur * SS)).point(lambda v: int(v * opacity))
    sh.putalpha(ImageChops.offset(sm, int(dx * SS), int(dy * SS)))
    return sh


def glow_of(mask, blur=6, opacity=0.5, colour=(255, 200, 90)):
    return shadow_of(mask, 0, 0, blur, opacity, colour)


def over(*layers):
    out = layers[0]
    for l in layers[1:]:
        out = Image.alpha_composite(out, l)
    return out


def textured(mask, rgb):
    """RGBA image: `rgb` float array (H, W, 3) under the alpha of `mask` (L)."""
    a = np.asarray(mask, np.float32)[..., None]
    return Image.fromarray(np.clip(np.concatenate([rgb, a], -1), 0, 255).astype(np.uint8), "RGBA")


def round_rect_path(box, r, step=8.0):
    """Dense closed polyline around a rounded rectangle (clockwise from the top-left corner)."""
    x0, y0, x1, y1 = box
    pts = []

    def arc(cx, cy, a0, a1):
        n = max(2, int(abs(a1 - a0) * r / step))
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))

    def seg(p, q):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / step))
        for i in range(1, n + 1):
            pts.append((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n))

    pts.append((x0 + r, y0))
    seg((x0 + r, y0), (x1 - r, y0))
    arc(x1 - r, y0 + r, -math.pi / 2, 0)
    seg((x1, y0 + r), (x1, y1 - r))
    arc(x1 - r, y1 - r, 0, math.pi / 2)
    seg((x1 - r, y1), (x0 + r, y1))
    arc(x0 + r, y1 - r, math.pi / 2, math.pi)
    seg((x0, y1 - r), (x0, y0 + r))
    arc(x0 + r, y0 + r, math.pi, 1.5 * math.pi)
    return pts


def circle_path(cx, cy, r, step=8.0, a0=0.0):
    n = max(8, int(math.tau * r / step))
    return [(cx + math.cos(a0 + i / n * math.tau) * r, cy + math.sin(a0 + i / n * math.tau) * r) for i in range(n + 1)]


def dashed_path(d, pts, dash, gap, fill, width, phase=0.0):
    """Draw dashes along a polyline (lengths in canvas px)."""
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    total = L[-1]

    def at(s):
        i = int(np.searchsorted(L, s, side="right")) - 1
        i = min(max(i, 0), len(pts) - 2)
        seg = L[i + 1] - L[i]
        t = 0 if seg == 0 else (s - L[i]) / seg
        return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t), i

    s = phase
    while s < total:
        e = min(s + dash, total)
        p0, i0 = at(s)
        p1, i1 = at(e)
        poly = [p0] + pts[i0 + 1:i1 + 1] + [p1]
        d.line(poly, fill=fill, width=width, joint="curve")
        s += dash + gap


def stitches(d, pts, dash=9, gap=7, width=2.0):
    """Saddle stitching along a path: a dark groove, then the thread (sizes in 1x px)."""
    dashed_path(d, [(x + 1 * SS, y + 1 * SS) for x, y in pts], dash * SS, gap * SS, THREAD_SHADOW, int(width * SS) + SS)
    dashed_path(d, pts, dash * SS, gap * SS, THREAD, int(width * SS))


def bezier(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def tapered_stroke(pts, w0, w1, power=1.0):
    """Polygon of a stroke along `pts` whose width goes from w0 to w1."""
    left, right = [], []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        j0, j1 = max(0, i - 1), min(n - 1, i + 1)
        dx, dy = pts[j1][0] - pts[j0][0], pts[j1][1] - pts[j0][1]
        l = math.hypot(dx, dy) or 1
        nx, ny = -dy / l, dx / l
        t = (i / (n - 1)) ** power
        w = (w0 + (w1 - w0) * t) * 0.5
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def leaf_pts(cx, cy, length, width, angle, curve=0.0, tip=0.85):
    return leaf_outline(cx, cy, length, width, angle, tip=tip, steps=28, curve=curve)


def leaf_veins(d, cx, cy, length, width, angle, curve=0.0, colour=GOLD_RIM + (210,), lite=GOLD_LITE + (170,), width_px=1.0, n=4):
    """Engraved midrib + side veins on a brass leaf, plus a thin light line along the upper side."""
    ca, sa = math.cos(angle), math.sin(angle)

    def P(x, y):
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)

    def mid(t):
        return (t * length, curve * length * t * t)

    rib = [P(*mid(i / 20)) for i in range(0, 20)]
    d.line(rib, fill=colour, width=max(1, int(width_px * SS)), joint="curve")
    for k in range(n):
        t = 0.22 + 0.5 * k / max(1, n - 1)
        x, y = mid(t)
        vl = width * 0.42 * math.sin(math.pi * min(1, t + 0.15))
        for s in (-1, 1):
            d.line([P(x, y), P(x + vl * 0.9, y + s * vl)], fill=colour, width=max(1, int(width_px * 0.7 * SS)))
    hi = [P(t * length, -width * 0.12 * math.sin(math.pi * t) + curve * length * t * t) for t in np.linspace(0.12, 0.8, 12)]
    d.line(hi, fill=lite, width=max(1, int(width_px * 0.8 * SS)), joint="curve")


def gem(d, cx, cy, r):
    """Green cabochon with a brass bezel (r in canvas px)."""
    d.ellipse([cx - r * 1.35, cy - r * 1.35, cx + r * 1.35, cy + r * 1.35], fill=GOLD_RIM + (255,))
    d.ellipse([cx - r * 1.2, cy - r * 1.2, cx + r * 1.2, cy + r * 1.2], fill=GOLD + (255,))
    d.ellipse([cx - r * 1.15, cy - r * 1.2, cx + r * 0.5, cy - r * 0.2], fill=GOLD_LITE + (255,))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GEM_DARK + (255,))
    d.ellipse([cx - r * 0.86, cy - r * 0.86, cx + r * 0.86, cy + r * 0.86], fill=GEM + (255,))
    d.ellipse([cx - r * 0.75, cy - r * 0.2, cx + r * 0.75, cy + r * 0.8], fill=(70, 150, 95, 255))
    d.ellipse([cx - r * 0.62, cy - r * 0.68, cx - r * 0.08, cy - r * 0.18], fill=GEM_LITE + (255,))


# ----------------------------------------------------------------------------- menu panel, toast, banner

def corner_bracket(size, sx, sy, light=(-1, -1)):
    """Brass corner ornament for the menu panel, drawn in a size x size (1x px) cell for the
    top-left corner and mirrored with sx/sy; lighting stays top-left for every corner."""
    C = size * SS
    mask = Image.new("L", (C, C), 0)
    dm = ImageDraw.Draw(mask)

    def P(x, y):
        return ((x if sx > 0 else size - x) * SS, (y if sy > 0 else size - y) * SS)

    def ang(a):   # mirror an angle (radians, screen coords)
        ca, sa = math.cos(a) * sx, math.sin(a) * sy
        return math.atan2(sa, ca)

    hub = (36, 36)
    leaves = ((46, 34, 48, 21, 0.0, 0.05), (34, 46, 48, 21, math.pi / 2, -0.05))
    for lx, ly, L, Wd, a, cv in leaves:
        dm.polygon(leaf_pts(*P(lx, ly), L * SS, Wd * SS, ang(a), curve=cv * (sy if a == 0 else sx)), fill=255)
    # tendril curling towards the parchment corner
    cx, cy = hub
    curl = bezier((cx + 8, cy + 8), (cx + 16, cy + 14), (cx + 24, cy + 14), (cx + 28, cy + 22), 20)
    curl += bezier((cx + 28, cy + 22), (cx + 30, cy + 28), (cx + 23, cy + 31), (cx + 21, cy + 26), 12)
    dm.polygon(tapered_stroke([P(*p) for p in curl], 3.6 * SS, 1.2 * SS), fill=255)
    # the two short diagonal spurs into the corner
    for a in (-math.pi * 0.78, -math.pi * 0.72):
        tip = (cx + math.cos(a) * 22, cy + math.sin(a) * 22)
        dm.polygon(tapered_stroke([P(*p) for p in bezier(hub, (cx + math.cos(a) * 8, cy + math.sin(a) * 8), tip, tip, 10)], 4 * SS, 0.8 * SS), fill=255)
    r = 13.5
    dm.ellipse([P(cx - r, cy - r), P(cx + r, cy + r)] if sx > 0 and sy > 0 else
               [min(P(cx - r, cy - r)[0], P(cx + r, cy + r)[0]), min(P(cx - r, cy - r)[1], P(cx + r, cy + r)[1]),
                max(P(cx - r, cy - r)[0], P(cx + r, cy + r)[0]), max(P(cx - r, cy - r)[1], P(cx + r, cy + r)[1])], fill=255)
    img = brass(mask, light=light, depth=2.2, rim=1.1, sheen=0.3)
    d = ImageDraw.Draw(img)
    for lx, ly, L, Wd, a, cv in leaves:
        leaf_veins(d, *P(lx, ly), L * SS, Wd * SS, ang(a), curve=cv * (sy if a == 0 else sx), n=4 if Wd > 16 else 3)
    hx, hy = P(cx, cy)
    gem(d, hx, hy, 7.4 * SS)
    return over(shadow_of(mask, 1.5, 2.5, 2.5, 0.5), img)


def menu_panel(W=1024, H=768, border=96, band=64, corner_r=34, seed=11):
    """Pause menu: dark stitched leather frame, double gold rule, parchment field, brass corners.
    9-slice borders = `border` on every side (the corner cells hold the brass and the parchment corner)."""
    Ws, Hs = W * SS, H * SS
    m = 5 * SS
    shape = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(shape).rounded_rectangle([m, m, Ws - 1 - m, Hs - 1 - m], radius=corner_r * SS, fill=255)
    inset = band * SS
    inner = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(inner).rounded_rectangle([inset, inset, Ws - 1 - inset, Hs - 1 - inset], radius=14 * SS, fill=255)
    leather = leather_rgb(Ws, Hs, seed, LEATHER_DARK)
    parch = parchment_rgb(Ws, Hs, seed + 2)
    yy, xx = np.mgrid[0:Hs, 0:Ws].astype(np.float32)
    edge_d = np.minimum(np.minimum(xx - inset, Ws - 1 - inset - xx), np.minimum(yy - inset, Hs - 1 - inset - yy))
    burn = smoothstep(0, 26 * SS, edge_d)
    parch = parch * (0.72 + 0.28 * burn[..., None])
    # a slow warm vignette on the leather so the band reads as a soft cushion
    dist_out = np.minimum(np.minimum(xx - m, Ws - 1 - m - xx), np.minimum(yy - m, Hs - 1 - m - yy))
    cushion = 0.86 + 0.26 * np.clip(np.sin(np.clip(dist_out / (inset - m), 0, 1) * math.pi), 0, 1) ** 1.5
    leather = leather * cushion[..., None]
    del xx, yy, edge_d, dist_out
    im = np.asarray(inner, np.float32)[..., None] / 255
    rgb = leather * (1 - im) + parch * im
    del leather, parch
    sh = shade_from_alpha(shape, depth=5 * SS, strength=0.55) * shade_from_alpha(inner, light=(1, 1), depth=3 * SS, strength=0.8)
    rgb = rgb * sh[..., None]
    del sh
    img = textured(shape, rgb)
    del rgb
    d = ImageDraw.Draw(img)
    st = m + 19 * SS
    stitches(d, round_rect_path([st, st, Ws - 1 - st, Hs - 1 - st], (corner_r - 19) * SS, step=2 * SS), dash=9, gap=7, width=2.0)
    d.rounded_rectangle([inset - 7 * SS, inset - 7 * SS, Ws - 1 - inset + 7 * SS, Hs - 1 - inset + 7 * SS], radius=19 * SS,
                        outline=GOLD_RULE, width=int(2.5 * SS))
    d.rounded_rectangle([inset - 13 * SS, inset - 13 * SS, Ws - 1 - inset + 13 * SS, Hs - 1 - inset + 13 * SS], radius=24 * SS,
                        outline=(176, 134, 58, 230), width=int(1.2 * SS))
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        orn = corner_bracket(border, sx, sy)
        px = 0 if sx > 0 else Ws - orn.width
        py = 0 if sy > 0 else Hs - orn.height
        img.alpha_composite(orn, (px, py))
    out = over(shadow_of(shape, 0, 2, 4, 0.6), img)
    return down(out, (W, H))


def toast_panel(W=512, H=128, corner_r=22, seed=21):
    """Dark leather strip with stitches and a gold hairline. 9-slice borders 40 px."""
    Ws, Hs = W * SS, H * SS
    m = 4 * SS
    shape = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(shape).rounded_rectangle([m, m, Ws - 1 - m, Hs - 1 - m], radius=corner_r * SS, fill=255)
    rgb = leather_rgb(Ws, Hs, seed, LEATHER_DARK)
    yy, xx = np.mgrid[0:Hs, 0:Ws].astype(np.float32)
    dist = np.minimum(np.minimum(xx - m, Ws - 1 - m - xx), np.minimum(yy - m, Hs - 1 - m - yy))
    rgb = rgb * (0.82 + 0.3 * smoothstep(0, 30 * SS, dist))[..., None]
    rgb = rgb * shade_from_alpha(shape, depth=4 * SS, strength=0.6)[..., None]
    img = textured(shape, rgb)
    d = ImageDraw.Draw(img)
    st = m + 11 * SS
    stitches(d, round_rect_path([st, st, Ws - 1 - st, Hs - 1 - st], (corner_r - 11) * SS, step=2 * SS), dash=7, gap=5, width=1.6)
    g = m + 18 * SS
    d.rounded_rectangle([g, g, Ws - 1 - g, Hs - 1 - g], radius=(corner_r - 16) * SS, outline=GOLD_RULE, width=int(1.6 * SS))
    out = over(shadow_of(shape, 0, 2, 3, 0.55), img)
    return down(out, (W, H))


def area_banner(W=1024, H=160, seed=31):
    """Soft dark ribbon behind area names: swallow-tailed ends, soft edges, brass hairlines.
    9-slice borders 120 px left/right, 0 top/bottom."""
    Ws, Hs = W * SS, H * SS
    top, bot, notch = 28 * SS, 132 * SS, 42 * SS
    body = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(body).polygon([(0, top), (Ws, top), (Ws - notch, (top + bot) / 2), (Ws, bot), (0, bot), (notch, (top + bot) / 2)], fill=255)
    body = body.filter(ImageFilter.GaussianBlur(int(1.5 * SS)))
    a = np.asarray(body, np.float32) / 255
    xx = np.arange(Ws, dtype=np.float32)[None, :]
    fade = smoothstep(0, 84 * SS, xx) * smoothstep(0, 84 * SS, Ws - 1 - xx)
    a = a * (0.25 + 0.75 * fade) * 0.86
    rgb = leather_rgb(Ws, Hs, seed, [(0, "#120a06"), (0.5, "#231409"), (1, "#3a2412")])
    yy = np.arange(Hs, dtype=np.float32)[:, None]
    rgb = rgb * (0.9 + 0.25 * np.exp(-((yy - (top + bot) / 2) / (40 * SS)) ** 2))[..., None]
    img = Image.fromarray(np.clip(np.concatenate([rgb, a[..., None] * 255], -1), 0, 255).astype(np.uint8), "RGBA")
    # brass hairlines with pointed ends, fading with the ribbon
    line = Image.new("L", (Ws, Hs), 0)
    dl = ImageDraw.Draw(line)
    for y in (top + 10 * SS, bot - 10 * SS):
        pts = [(x, y) for x in np.linspace(70 * SS, Ws - 70 * SS, 40)]
        dl.polygon(tapered_stroke(pts, 0.5 * SS, 3.0 * SS), fill=255)
        dl.polygon(tapered_stroke(pts[::-1], 0.5 * SS, 3.0 * SS), fill=255)
    la = (np.asarray(line, np.float32) / 255) * (0.95 * fade) * 0.9
    hair = Image.fromarray(np.concatenate([np.broadcast_to(np.array(GOLD, np.float32), (Hs, Ws, 3)), la[..., None] * 255], -1).astype(np.uint8), "RGBA")
    return down(over(img, hair), (W, H))


def gen_menu():
    save(menu_panel(), "Panels", "UI_Panel_Menu.png")
    save(toast_panel(), "Panels", "UI_Panel_Toast.png")
    save(area_banner(), "Hud", "UI_AreaBanner.png")



# ----------------------------------------------------------------------------- brass ornaments

def spiral_pts(cx, cy, r0, r1, a0, turns, n=40, ccw=1):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = a0 + ccw * t * turns * math.tau
        r = r0 + (r1 - r0) * t
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def disc(d, x, y, r, fill, outline=None, width=1):
    d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=outline, width=width)


def tab_underline(W=512, H=32):
    """Brass filigree under the selected tab: a lens-shaped rule, a gem diamond, two leaves, end curls."""
    Ws, Hs = W * SS, H * SS
    mask = Image.new("L", (Ws, Hs), 0)
    dm = ImageDraw.Draw(mask)
    cx, cy = Ws / 2, Hs / 2 + 1 * SS
    n = 80
    xs = np.linspace(26 * SS, Ws - 26 * SS, n)
    half = [(1.2 + 2.8 * math.sin(math.pi * i / (n - 1)) ** 0.5) * SS for i in range(n)]
    dm.polygon([(x, cy - h) for x, h in zip(xs, half)] + [(x, cy + h) for x, h in zip(xs, half)][::-1], fill=255)
    dm.polygon([(cx, cy - 11 * SS), (cx + 10 * SS, cy), (cx, cy + 11 * SS), (cx - 10 * SS, cy)], fill=255)
    leaves = [(cx + s * 15 * SS, cy - 1 * SS, 44 * SS, 14 * SS, 0.0 if s > 0 else math.pi, -0.07 * s) for s in (-1, 1)]
    for lf in leaves:
        dm.polygon(leaf_pts(*lf[:5], curve=lf[5]), fill=255)
    for s in (-1, 1):
        x_end = cx + s * (Ws / 2 - 26 * SS)
        curl = spiral_pts(x_end, cy - 6 * SS, 6.5 * SS, 1.4 * SS, math.pi / 2, 1.05, 40, ccw=-s)
        dm.polygon(tapered_stroke(curl, 2.6 * SS, 0.8 * SS), fill=255)
    img = brass(mask, light=(-1, -1), depth=1.6, rim=0.7, sheen=0.35)
    d = ImageDraw.Draw(img)
    for lf in leaves:
        leaf_veins(d, *lf[:5], curve=lf[5], n=3, width_px=0.7)
    gem(d, cx, cy, 3.6 * SS)
    return down(over(glow_of(mask, 4, 0.35), shadow_of(mask, 0.5, 1.2, 1.2, 0.45), img), (W, H))


def divider(W=1024, H=64):
    """Leaf-and-antler flourish for section headers (brass on transparent)."""
    Ws, Hs = W * SS, H * SS
    mask = Image.new("L", (Ws, Hs), 0)
    dm = ImageDraw.Draw(mask)
    cx = Ws / 2
    y_rule = 44 * SS
    leaves = []
    for s in (-1, 1):
        rule = [(cx + s * x * SS, y_rule) for x in np.linspace(18, 462, 60)]
        dm.polygon(tapered_stroke(rule, 3.8 * SS, 0.9 * SS), fill=255)
        curl = spiral_pts(cx + s * 466 * SS, y_rule - 6 * SS, 6.5 * SS, 1.2 * SS, math.pi / 2, 1.05, 40, ccw=-s)
        dm.polygon(tapered_stroke(curl, 2.4 * SS, 0.7 * SS), fill=255)
        beam = bezier((cx + s * 14 * SS, 47 * SS), (cx + s * 80 * SS, 50 * SS), (cx + s * 132 * SS, 36 * SS), (cx + s * 180 * SS, 10 * SS), 48)
        dm.polygon(tapered_stroke(beam, 5.4 * SS, 1.4 * SS), fill=255)
        for t, L in ((0.36, 16), (0.58, 14), (0.8, 12)):
            i = int(t * 48)
            bx, by = beam[i]
            tx, ty = beam[i + 1][0] - beam[i - 1][0], beam[i + 1][1] - beam[i - 1][1]
            l = math.hypot(tx, ty) or 1
            tx, ty = tx / l, ty / l
            dx, dy = tx * 0.55, -1.0
            l = math.hypot(dx, dy)
            dx, dy = dx / l, dy / l
            tip = (bx + dx * L * SS, by + dy * L * SS)
            ctrl = (bx + dx * L * SS * 0.5 - tx * 3 * SS, by + dy * L * SS * 0.5)
            dm.polygon(tapered_stroke(bezier((bx, by), ctrl, ctrl, tip, 14), 3.6 * SS, 0.5 * SS), fill=255)
        for k, (x, L, Wd) in enumerate(((236, 28, 11), (326, 24, 10), (410, 20, 8))):
            up = -1 if k % 2 == 0 else 1
            ang = (0.0 if s > 0 else math.pi) + up * s * 0.5
            leaves.append((cx + s * x * SS, y_rule + up * 1 * SS, L * SS, Wd * SS, ang, 0.08 * up * s))
    leaves.append((cx, 50 * SS, 40 * SS, 17 * SS, -math.pi / 2, 0.0))
    for s in (-1, 1):
        leaves.append((cx + s * 6 * SS, 50 * SS, 27 * SS, 11 * SS, -math.pi / 2 + s * 0.62, 0.06 * s))
    for lf in leaves:
        dm.polygon(leaf_pts(*lf[:5], curve=lf[5]), fill=255)
    disc(dm, cx, 50 * SS, 8 * SS, 255)
    img = brass(mask, light=(-1, -1), depth=1.8, rim=0.8, sheen=0.3)
    d = ImageDraw.Draw(img)
    for lf in leaves:
        leaf_veins(d, *lf[:5], curve=lf[5], n=3, width_px=0.8)
    gem(d, cx, 50 * SS, 4.6 * SS)
    return down(over(glow_of(mask, 4, 0.3), shadow_of(mask, 1, 1.5, 1.5, 0.45), img), (W, H))


def cursor_leaf(N1=128):
    """Selection marker: a brass leaf pointing right."""
    N = N1 * SS
    mask = Image.new("L", (N, N), 0)
    dm = ImageDraw.Draw(mask)
    cy = 64 * SS
    stem = bezier((10 * SS, 72 * SS), (18 * SS, 67 * SS), (28 * SS, 64 * SS), (38 * SS, 64 * SS), 12)
    dm.polygon(tapered_stroke(stem, 4.5 * SS, 7 * SS), fill=255)
    L, Wd = 88 * SS, 48 * SS
    dm.polygon(leaf_pts(30 * SS, cy, L, Wd, 0.0, curve=0.0, tip=0.8), fill=255)
    img = brass(mask, light=(-1, -1), depth=3.5, rim=1.4, sheen=0.4)
    d = ImageDraw.Draw(img)
    leaf_veins(d, 36 * SS, cy, L - 8 * SS, Wd, 0.0, n=5, width_px=1.4)
    return down(over(shadow_of(mask, 2, 3, 3, 0.5), img), (N1, N1))


def fen_icon(N1=128):
    """Fen, the lantern-moth: pale gold moth with eyespots over a warm glow."""
    N = N1 * SS
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    dd = np.hypot(xx - 64 * SS, yy - 68 * SS) / SS
    g = np.clip(1 - dd / 62, 0, 1) ** 1.5 * 0.9 + np.exp(-(dd / 26) ** 2) * 0.6
    glow = np.zeros((N, N, 4), np.float32)
    glow[..., :3] = np.array([255, 232, 160], np.float32) * (1 - 0.18 * np.clip(dd / 62, 0, 1))[..., None] + np.array([0, -30, -80], np.float32) * np.clip(dd / 62, 0, 1)[..., None] * 0.3
    glow[..., 3] = np.clip(g, 0, 1) * 255
    img = Image.fromarray(glow.astype(np.uint8), "RGBA")

    def P(x, y):
        return (x * SS, y * SS)

    def wings(sx):
        def M(p):
            return P(64 + sx * (p[0] - 64), p[1])
        fore = bezier((62, 58), (54, 42), (26, 20), (12, 24), 20) + bezier((12, 24), (2, 40), (8, 66), (24, 72), 20) + bezier((24, 72), (40, 78), (54, 76), (62, 74), 12)
        hind = bezier((62, 74), (48, 80), (34, 82), (28, 92), 14) + bezier((28, 92), (26, 103), (40, 110), (50, 104), 14) + bezier((50, 104), (58, 100), (63, 96), (63, 90), 10)
        return [M(p) for p in fore], [M(p) for p in hind]

    sil = Image.new("L", (N, N), 0)
    ds = ImageDraw.Draw(sil)
    W2 = [wings(-1), wings(1)]
    for fore, hind in W2:
        ds.polygon(hind, fill=255)
        ds.polygon(fore, fill=255)
    ds.ellipse([P(57, 46), P(71, 98)], fill=255)
    ds.ellipse([P(56, 35), P(72, 51)], fill=255)
    ant = {}
    for sx in (-1, 1):
        a = bezier((64 + sx * 3, 38), (64 + sx * 8, 28), (64 + sx * 14, 20), (64 + sx * 22, 12), 16)
        ant[sx] = [P(*p) for p in a]
        ds.line(ant[sx], fill=255, width=int(2.4 * SS), joint="curve")
        disc(ds, *P(64 + sx * 22, 12), 3.2 * SS, 255)
    halo = sil.filter(ImageFilter.MaxFilter(2 * int(2.0 * SS) + 1))
    ol = Image.new("RGBA", (N, N), (74, 46, 18, 0))
    ol.putalpha(halo.point(lambda v: int(v * 0.95)))
    img = over(img, shadow_of(sil, 1, 2, 3, 0.4), ol)
    d = ImageDraw.Draw(img)
    edge = (150, 98, 40, 255)
    for fore, hind in W2:
        d.polygon(hind, fill=(236, 204, 136, 255), outline=edge, width=int(1.4 * SS))
        d.polygon(fore, fill=(250, 230, 172, 255), outline=edge, width=int(1.4 * SS))
    for sx in (-1, 1):
        def M(x, y):
            return P(64 + sx * (x - 64), y)
        band = bezier((16, 30), (7, 44), (11, 62), (26, 70), 20)
        d.line([M(*p) for p in band], fill=(222, 176, 96, 255), width=int(3.2 * SS))
        d.line([M(*p) for p in bezier((48, 50), (36, 48), (24, 48), (14, 52), 10)], fill=(226, 186, 110, 255), width=int(1.6 * SS))
        ex, ey = M(29, 50)
        disc(d, ex, ey, 6.2 * SS, (128, 78, 28, 255))
        disc(d, ex, ey, 4.4 * SS, (238, 200, 120, 255))
        disc(d, ex, ey, 2.4 * SS, (255, 250, 226, 255))
        hx, hy = M(39, 92)
        disc(d, hx, hy, 2.6 * SS, (150, 98, 40, 255))
        d.line(ant[sx], fill=(120, 76, 28, 255), width=int(2.4 * SS), joint="curve")
        disc(d, *P(64 + sx * 22, 12), 3.2 * SS, (120, 76, 28, 255))
        disc(d, *P(64 + sx * 22, 12), 1.8 * SS, (255, 236, 170, 255))
    d.ellipse([P(57, 46), P(71, 98)], fill=(240, 206, 126, 255), outline=edge, width=int(1.3 * SS))
    for y in (58, 66, 74, 82, 90):
        d.line([P(58, y), P(70, y)], fill=(176, 122, 52, 255), width=int(1.2 * SS))
    d.ellipse([P(60, 52), P(68, 88)], fill=(255, 246, 214, 255))
    d.ellipse([P(56, 35), P(72, 51)], fill=(244, 212, 136, 255), outline=edge, width=int(1.3 * SS))
    disc(d, *P(60.5, 42), 1.3 * SS, (70, 44, 18, 255))
    disc(d, *P(67.5, 42), 1.3 * SS, (70, 44, 18, 255))
    return down(img, (N1, N1))


def compass_small(N1=128):
    """Tiny compass rose: brass bezel, parchment face, eight-point star with a red north."""
    N = N1 * SS
    c = N / 2

    def R(r):
        return [c - r * SS, c - r * SS, c + r * SS, c + r * SS]

    body = Image.new("L", (N, N), 0)
    ImageDraw.Draw(body).ellipse(R(54), fill=255)
    ring = Image.new("L", (N, N), 0)
    dr = ImageDraw.Draw(ring)
    dr.ellipse(R(54), fill=255)
    dr.ellipse(R(46), fill=0)
    dr.rounded_rectangle([c - 7 * SS, c - 62 * SS, c + 7 * SS, c - 50 * SS], radius=3 * SS, fill=255)   # crown
    face_m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(face_m).ellipse(R(47), fill=255)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.hypot(xx - c, yy - c)
    face_rgb = parchment_rgb(N, N, 7) * (0.7 + 0.3 * smoothstep(0, 12 * SS, 47 * SS - rr))[..., None]
    face = textured(face_m, face_rgb)
    d = ImageDraw.Draw(face)
    for k in range(16):
        a = k / 16 * math.tau
        r0 = 39.5 if k % 4 == 0 else 42.5
        d.line([(c + math.cos(a) * r0 * SS, c + math.sin(a) * r0 * SS), (c + math.cos(a) * 45 * SS, c + math.sin(a) * 45 * SS)],
               fill=(96, 62, 30, 255), width=int((2.0 if k % 4 == 0 else 1.3) * SS))

    def point(a, tip_r, hw, lite, dark):
        tip = (c + math.cos(a) * tip_r * SS, c + math.sin(a) * tip_r * SS)
        nx, ny = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)
        pa = (c + nx * hw * SS, c + ny * hw * SS)
        pb = (c - nx * hw * SS, c - ny * hw * SS)
        lit_a = (-nx - ny) > 0
        d.polygon([tip, (c, c), pa], fill=lite if lit_a else dark)
        d.polygon([tip, (c, c), pb], fill=dark if lit_a else lite)
        d.line([pa, tip, pb], fill=(70, 44, 20, 255), width=int(1.0 * SS))

    for k in range(4):
        point((k + 0.5) * math.pi / 2 - math.pi / 2, 27, 5, (226, 206, 160, 255), (150, 108, 56, 255))
    for k in range(4):
        a = k * math.pi / 2 - math.pi / 2
        if k == 0:
            point(a, 41, 7.5, (214, 64, 50, 255), (138, 30, 24, 255))
        else:
            point(a, 41, 7.5, (246, 232, 196, 255), (118, 80, 38, 255))
    disc(d, c, c, 6 * SS, GOLD_RIM + (255,))
    disc(d, c, c, 4.8 * SS, GOLD + (255,))
    disc(d, c - 1.4 * SS, c - 1.6 * SS, 1.8 * SS, GOLD_LITE + (255,))
    bez = brass(ring, light=(-1, -1), depth=3, rim=1.2, sheen=0.4)
    return down(over(shadow_of(body, 2, 3, 3, 0.5), face, bez), (N1, N1))


def gen_ornaments():
    save(tab_underline(), "Panels", "UI_Tab_Underline.png")
    save(divider(), "Panels", "UI_Divider.png")
    save(cursor_leaf(), "Icons", "UI_Cursor_Leaf.png")
    save(fen_icon(), "Icons", "UI_Icon_Fen.png")
    save(compass_small(), "Icons", "UI_Icon_Compass_Small.png")


# ----------------------------------------------------------------------------- minimap

def annulus(N, c, r0, r1):
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([c - r1, c - r1, c + r1, c + r1], fill=255)
    if r0 > 0:
        d.ellipse([c - r0, c - r0, c + r0, c + r0], fill=0)
    return m


def minimap_frame(N1=512):
    """Round frame for the minimap: brass rims at r 200..211 and 245..256, stitched dark leather
    between, E/S/W ticks, studs on the diagonals and a brass leaf at north. r < 200 is transparent."""
    N = N1 * SS
    c = N / 2
    band = annulus(N, c, 211 * SS, 245 * SS)
    rgb = leather_rgb(N, N, 41, LEATHER_DARK)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.hypot(xx - c, yy - c) / SS
    cushion = 0.84 + 0.3 * np.clip(np.sin(np.clip((rr - 211) / 34, 0, 1) * math.pi), 0, 1) ** 1.3
    rgb = rgb * cushion[..., None] * shade_from_alpha(band, depth=3 * SS, strength=0.5)[..., None]
    leather = textured(band, rgb)
    d = ImageDraw.Draw(leather)
    stitches(d, circle_path(c, c, 228 * SS, step=2 * SS), dash=8, gap=6, width=1.8)
    rims = ImageChops.lighter(annulus(N, c, 200 * SS, 211 * SS), annulus(N, c, 245 * SS, 256 * SS))
    orn = Image.new("L", (N, N), 0)
    do = ImageDraw.Draw(orn)
    for k in (1, 2, 3):   # E, S, W ticks pointing inward
        a = k * math.pi / 2 - math.pi / 2
        nx, ny = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        tip = (c + math.cos(a) * 214 * SS, c + math.sin(a) * 214 * SS)
        b0 = (c + math.cos(a) * 243 * SS + nx * 9 * SS, c + math.sin(a) * 243 * SS + ny * 9 * SS)
        b1 = (c + math.cos(a) * 243 * SS - nx * 9 * SS, c + math.sin(a) * 243 * SS - ny * 9 * SS)
        do.polygon([tip, b0, b1], fill=255)
    for k in range(4):   # studs on the diagonals
        a = (k + 0.5) * math.pi / 2
        disc(do, c + math.cos(a) * 228 * SS, c + math.sin(a) * 228 * SS, 5.5 * SS, 255)
    leaf = (c, c - 203 * SS, 53 * SS, 28 * SS, -math.pi / 2, 0.0)
    do.polygon(leaf_pts(*leaf[:5], curve=leaf[5]), fill=255)
    brass_img = brass(ImageChops.lighter(rims, orn), light=(-1, -1), depth=2.5, rim=1.1, sheen=0.3)
    db = ImageDraw.Draw(brass_img)
    leaf_veins(db, *leaf[:5], n=4, width_px=1.0)
    gem(db, c, c - 207 * SS, 5 * SS)
    # soft shadow of the ornaments on the leather only (keep r < 200 clean)
    sh = shadow_of(orn, 1.5, 2.5, 2.5, 0.5)
    keep = annulus(N, c, 200 * SS, 262 * SS)
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), keep))
    out = down(over(leather, sh, brass_img), (N1, N1))
    # keep the map window perfectly clear (downsampling ringing would leave a faint alpha at r < 200)
    a = np.asarray(out.getchannel("A"), np.float32)
    yy, xx = np.mgrid[0:N1, 0:N1].astype(np.float32)
    a = a * smoothstep(198.5, 200.0, np.hypot(xx - N1 / 2 + 0.5, yy - N1 / 2 + 0.5))
    out.putalpha(Image.fromarray(a.astype(np.uint8)))
    return out


def minimap_mask(N1=512):
    N = N1 * SS
    m = annulus(N, N / 2, 0, 200 * SS)
    img = Image.new("RGBA", (N, N), (255, 255, 255, 0))
    img.putalpha(m)
    return down(img, (N1, N1))


def minimap_hero(N1=64):
    N = N1 * SS
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).polygon([(32 * SS, 3 * SS), (57 * SS, 56 * SS), (32 * SS, 43 * SS), (7 * SS, 56 * SS)], fill=255)
    img = brass(mask, light=(-1, -1), depth=2.5, rim=1.3, sheen=0.3, cols=((255, 240, 170), (240, 196, 76), (156, 104, 30)))
    d = ImageDraw.Draw(img)
    d.line([(32 * SS, 10 * SS), (32 * SS, 40 * SS)], fill=GOLD_RIM + (200,), width=int(1.2 * SS))
    return down(over(shadow_of(mask, 1, 2, 2, 0.55), img), (N1, N1))


def minimap_pin(N1=64):
    N = N1 * SS
    c = N / 2
    mask = annulus(N, c, 0, 20 * SS)
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    disc(d, c, c, 20 * SS, (246, 232, 190, 255))         # ivory ring
    disc(d, c, c, 17 * SS, (120, 22, 18, 255))           # dark rim
    disc(d, c, c, 15 * SS, (206, 48, 40, 255))
    disc(d, c, c + 3 * SS, 11 * SS, (232, 70, 56, 255))
    d.ellipse([c - 9 * SS, c - 11 * SS, c + 1 * SS, c - 3 * SS], fill=(255, 196, 180, 255))
    return down(over(shadow_of(mask, 1, 2, 2.5, 0.5), img), (N1, N1))


def gen_minimap():
    save(minimap_frame(), "Minimap", "UI_Minimap_Frame.png")
    save(minimap_mask(), "Minimap", "UI_Minimap_Mask.png")
    save(minimap_hero(), "Minimap", "UI_Minimap_Hero.png")
    save(minimap_pin(), "Minimap", "UI_Minimap_Pin.png")


# ----------------------------------------------------------------------------- touch controls

def scale_alpha(img, k):
    a = img.getchannel("A").point(lambda v: int(v * k))
    img = img.copy()
    img.putalpha(a)
    return img


def touch_stick_base(N1=256):
    N = N1 * SS
    c = N / 2
    body = annulus(N, c, 0, 118 * SS)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.hypot(xx - c, yy - c) / SS
    rgb = leather_rgb(N, N, 51, LEATHER) * (0.75 + 0.35 * smoothstep(0, 60, 118 - rr))[..., None]
    rgb = rgb * shade_from_alpha(body, depth=4 * SS, strength=0.5)[..., None]
    leather = scale_alpha(textured(body, rgb), 0.55)
    d = ImageDraw.Draw(leather)
    stitches(d, circle_path(c, c, 97 * SS, step=2 * SS), dash=8, gap=7, width=1.8)
    orn = annulus(N, c, 108 * SS, 118 * SS)
    do = ImageDraw.Draw(orn)
    for k in range(4):
        a = k * math.pi / 2
        nx, ny = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        tip = (c + math.cos(a) * 78 * SS, c + math.sin(a) * 78 * SS)
        b0 = (c + math.cos(a) * 92 * SS + nx * 7 * SS, c + math.sin(a) * 92 * SS + ny * 7 * SS)
        b1 = (c + math.cos(a) * 92 * SS - nx * 7 * SS, c + math.sin(a) * 92 * SS - ny * 7 * SS)
        do.polygon([tip, b0, b1], fill=255)
    disc(do, c, c, 5 * SS, 255)
    bz = scale_alpha(brass(orn, light=(-1, -1), depth=2.5, rim=1.1, sheen=0.3), 0.85)
    return down(over(scale_alpha(shadow_of(body, 0, 2, 4, 0.5), 0.7), leather, bz), (N1, N1))


def touch_stick_knob(N1=128):
    N = N1 * SS
    c = N / 2
    body = annulus(N, c, 0, 56 * SS)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    dome = np.clip(1 - np.hypot(xx - c + 10 * SS, yy - c + 12 * SS) / (70 * SS), 0, 1) ** 2
    rgb = leather_rgb(N, N, 53, LEATHER) * (0.7 + 0.6 * dome)[..., None]
    rgb = rgb * shade_from_alpha(body, depth=5 * SS, strength=0.8)[..., None]
    leather = textured(body, rgb)
    d = ImageDraw.Draw(leather)
    stitches(d, circle_path(c, c, 42 * SS, step=2 * SS), dash=6, gap=5, width=1.6)
    bz = brass(annulus(N, c, 49 * SS, 56 * SS), light=(-1, -1), depth=2.5, rim=1.1, sheen=0.35)
    return scale_alpha(down(over(shadow_of(body, 0, 2, 3, 0.5), leather, bz), (N1, N1)), 0.92)


def touch_button(N1=256):
    """Neutral grey-leather button face (light so an Image colour tint reads true)."""
    N = N1 * SS
    c = N / 2
    body = annulus(N, c, 0, 116 * SS)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.hypot(xx - c, yy - c) / SS
    rgb = leather_rgb(N, N, 55, [(0, "#9a9692"), (0.5, "#bcb8b2"), (1, "#d8d4ce")])
    rgb = rgb * (0.8 + 0.3 * smoothstep(0, 70, 116 - rr))[..., None] * shade_from_alpha(body, depth=6 * SS, strength=0.8)[..., None]
    img = textured(body, rgb)
    d = ImageDraw.Draw(img)
    stitches(d, circle_path(c, c, 100 * SS, step=2 * SS), dash=8, gap=7, width=1.8)
    rim = annulus(N, c, 107 * SS, 116 * SS)
    rim_img = brass(rim, light=(-1, -1), depth=2.5, rim=1.2, sheen=0.3, cols=((246, 244, 240), (214, 210, 204), (150, 146, 140)))
    return scale_alpha(down(over(shadow_of(body, 0, 2, 4, 0.45), img, rim_img), (N1, N1)), 0.92)


def ivory_glyph(mask, N1, rim_px=2.6):
    """Ivory shape with a dark rim and a soft shadow (tintable)."""
    halo = mask.filter(ImageFilter.MaxFilter(2 * int(rim_px * SS) + 1))
    ol = Image.new("RGBA", mask.size, (46, 30, 16, 0))
    ol.putalpha(halo.point(lambda v: int(v * 0.92)))
    a = np.asarray(mask, np.float32) / 255
    H, W = a.shape
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    rgb = np.array(IVORY, np.float32)[None, None, :] * (1 - 0.14 * t)[..., None]
    rgb = rgb * shade_from_alpha(mask, depth=2 * SS, strength=0.5)[..., None]
    body = Image.fromarray(np.clip(np.concatenate([np.broadcast_to(rgb, (H, W, 3)), a[..., None] * 255], -1), 0, 255).astype(np.uint8), "RGBA")
    return down(over(shadow_of(halo, 1, 2, 3, 0.45), ol, body), (N1, N1))


def touch_pause(N1=128):
    N = N1 * SS
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    for x in (38, 70):
        d.rounded_rectangle([x * SS, 30 * SS, (x + 20) * SS, 98 * SS], radius=6 * SS, fill=255)
    return ivory_glyph(m, N1)


def touch_lock(N1=128):
    N = N1 * SS
    c = N / 2
    m = annulus(N, c, 36 * SS, 44 * SS)
    d = ImageDraw.Draw(m)
    for k in range(4):   # corner brackets outside the ring
        a = (k + 0.5) * math.pi / 2
        for s in (-1, 1):
            b = a + s * 0.42
            p0 = (c + math.cos(a) * 54 * SS, c + math.sin(a) * 54 * SS)
            p1 = (c + math.cos(b) * 56 * SS, c + math.sin(b) * 56 * SS)
            d.line([p0, p1], fill=255, width=int(6 * SS))
    for k in range(4):   # inner ticks
        a = k * math.pi / 2
        d.line([(c + math.cos(a) * 24 * SS, c + math.sin(a) * 24 * SS), (c + math.cos(a) * 34 * SS, c + math.sin(a) * 34 * SS)], fill=255, width=int(5 * SS))
    disc(d, c, c, 7 * SS, 255)
    return ivory_glyph(m, N1, 2.2)


def touch_shield(N1=128):
    N = N1 * SS
    m = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(m)
    top, bot = 22, 110
    left = bezier((64, bot), (40, 98), (22, 78), (22, top + 4), 24)
    right = bezier((106, top + 4), (106, 78), (88, 98), (64, bot), 24)
    outline = left + [(22, top), (64, top + 6), (106, top)] + right
    d.polygon([(x * SS, y * SS) for x, y in outline], fill=255)
    inner_l = bezier((64, bot - 12), (46, 92), (33, 76), (33, top + 12), 24)
    inner_r = bezier((95, top + 12), (95, 76), (82, 92), (64, bot - 12), 24)
    inner = inner_l + [(33, top + 9), (64, top + 14), (95, top + 9)] + inner_r
    d.polygon([(x * SS, y * SS) for x, y in inner], fill=0)
    # a leaf boss in the middle
    d.polygon(leaf_pts(64 * SS, 92 * SS, 54 * SS, 24 * SS, -math.pi / 2), fill=255)
    return ivory_glyph(m, N1)


def gen_touch():
    save(touch_stick_base(), "Touch", "UI_Touch_StickBase.png")
    save(touch_stick_knob(), "Touch", "UI_Touch_StickKnob.png")
    save(touch_button(), "Touch", "UI_Touch_Button.png")
    save(touch_pause(), "Touch", "UI_Touch_Pause.png")
    save(touch_lock(), "Touch", "UI_Touch_Lock.png")
    save(touch_shield(), "Touch", "UI_Touch_Shield.png")


# ----------------------------------------------------------------------------- HUD rings, keys, logo

def hud_button_ring(N1=256):
    N = N1 * SS
    c = N / 2
    ring = annulus(N, c, 110 * SS, 124 * SS)
    img = brass(ring, light=(-1, -1), depth=3, rim=1.3, sheen=0.4)
    sh = shadow_of(ring, 0, 2, 3, 0.5)
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), annulus(N, c, 106 * SS, 140 * SS)))
    return down(over(sh, img), (N1, N1))


def hud_button_back(N1=256):
    N = N1 * SS
    c = N / 2
    body = annulus(N, c, 0, 120 * SS)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    rr = np.hypot(xx - c, yy - c) / SS
    rgb = leather_rgb(N, N, 61, LEATHER_DARK) * (0.7 + 0.35 * smoothstep(0, 60, 120 - rr))[..., None]
    rgb = rgb * shade_from_alpha(body, depth=4 * SS, strength=0.5)[..., None]
    return scale_alpha(down(textured(body, rgb), (N1, N1)), 0.66)


def keycap(W1, H1):
    """Bone keycap, neutral face for text."""
    Ws, Hs = W1 * SS, H1 * SS
    m = 8 * SS
    side = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(side).rounded_rectangle([m, m + 2 * SS, Ws - 1 - m, Hs - 1 - m], radius=15 * SS, fill=255)
    face_m = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(face_m).rounded_rectangle([m + 4 * SS, m, Ws - 1 - m - 4 * SS, Hs - 1 - m - 13 * SS], radius=11 * SS, fill=255)
    yy = np.linspace(0, 1, Hs, dtype=np.float32)[:, None, None]
    side_rgb = np.broadcast_to(np.array([92, 78, 64], np.float32) * (1 - 0.35 * yy), (Hs, Ws, 3))
    side_img = textured(side, side_rgb)
    face_rgb = parchment_rgb(Ws, Hs, 71) * (1 - 0.1 * yy)
    face_rgb = face_rgb * shade_from_alpha(face_m, depth=3 * SS, strength=0.5)[..., None]
    face_img = textured(face_m, face_rgb)
    d = ImageDraw.Draw(face_img)
    d.rounded_rectangle([m + 4 * SS, m, Ws - 1 - m - 4 * SS, Hs - 1 - m - 13 * SS], radius=11 * SS, outline=(118, 96, 72, 255), width=int(1.4 * SS))
    halo = side.filter(ImageFilter.MaxFilter(2 * int(1.6 * SS) + 1))
    ol = Image.new("RGBA", (Ws, Hs), (52, 38, 26, 0))
    ol.putalpha(halo)
    return down(over(shadow_of(halo, 0, 3, 3, 0.5), ol, side_img, face_img), (W1, H1))


def logo_small(W1=512, H1=128):
    """The ELDERGLEN wordmark alone: gold bevelled Cinzel Decorative over a dark green rim."""
    Ws, Hs = W1 * SS, H1 * SS
    text = "ELDERGLEN"
    size = 400
    while True:
        f = ImageFont.truetype(os.path.join(FONTS, "CinzelDecorative-Black.ttf"), size)
        l, t, r, b = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=f)
        if r - l <= Ws - 44 * SS or size < 40:
            break
        size -= 8
    mask = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(mask).text((Ws / 2 - (l + r) / 2, Hs / 2 - (t + b) / 2 - 2 * SS), text, font=f, fill=255)
    gold = brass(mask, light=(-1, -1), depth=2.6, strength=0.9, rim=0.0, sheen=0.3, cols=((255, 230, 156), (238, 184, 88), (196, 126, 44)))
    halo = mask.filter(ImageFilter.MaxFilter(2 * int(2.4 * SS) + 1))
    ol = Image.new("RGBA", (Ws, Hs), (30, 52, 24, 0))
    ol.putalpha(halo)
    return down(over(shadow_of(halo, 2, 4, 4, 0.6), ol, gold), (W1, H1))


def gen_hud():
    save(hud_button_ring(), "Hud", "UI_Hud_ButtonRing.png")
    save(hud_button_back(), "Hud", "UI_Hud_ButtonBack.png")


def gen_keys():
    save(keycap(128, 128), "Keys", "UI_Key_Generic.png")
    save(keycap(256, 128), "Keys", "UI_Key_Wide.png")


def gen_logo():
    save(logo_small(), "Logo", "UI_Logo_Small.png")


GROUPS = {
    "hearts": gen_hearts,
    "icons": lambda: (save(glimmer_icon(), "Icons", "UI_Icon_Glimmer.png"), save(key_icon(), "Icons", "UI_Icon_Key.png")),
    "panels": gen_panels,
    "glyphs": gen_glyphs,
    "menu": gen_menu,
    "ornaments": gen_ornaments,
    "minimap": gen_minimap,
    "touch": gen_touch,
    "hud": gen_hud,
    "keys": gen_keys,
    "logo": gen_logo,
}


def main(argv):
    names = argv or list(GROUPS)
    for n in names:
        GROUPS[n]()
        print("  ", n)
    print("UI written to", UI)


if __name__ == "__main__":
    main(sys.argv[1:])
