"""App icon: a gilded E on a deep forest-green crest with leaf sprigs. Writes Assets/Game/Art/Icon/app_icon.png (1024²)."""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
# background: radial forest green with a vignette
bg = Image.new("RGBA", (S, S))
px = bg.load()
for y in range(S):
    for x in range(S):
        d = math.hypot(x - S * 0.5, y - S * 0.42) / (S * 0.75)
        g = max(0.0, 1.0 - d)
        px[x, y] = (int(18 + 40 * g), int(52 + 70 * g), int(30 + 38 * g), 255)
img.alpha_composite(bg)
d = ImageDraw.Draw(img)
# gold ring
for r, w, col in [(440, 26, (120, 84, 30, 255)), (432, 14, (232, 190, 96, 255)), (400, 4, (250, 220, 140, 200))]:
    d.ellipse([S/2 - r, S/2 - r, S/2 + r, S/2 + r], outline=col, width=w)
# leaf sprigs
def leaf(cx, cy, ang, ln, wd, col):
    pts = []
    for i in range(41):
        t = i / 40
        side = math.sin(t * math.pi) * wd
        pts.append((t * ln, side))
    for i in range(40, -1, -1):
        t = i / 40
        pts.append((t * ln, -math.sin(t * math.pi) * wd))
    ca, sa = math.cos(ang), math.sin(ang)
    d.polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts], fill=col)
for side in (-1, 1):
    for i in range(5):
        a = math.radians(90 + side * (40 + i * 22))
        cx = S / 2 + math.cos(a) * 330
        cy = S / 2 + math.sin(a) * 330
        leaf(cx, cy, a + side * math.radians(80), 120, 34, (120, 170, 70, 255) if i % 2 else (90, 140, 55, 255))
# the E
font_path = os.path.join(ROOT, "Assets/Game/Art/Fonts/CinzelDecorative-Black.ttf")
font = ImageFont.truetype(font_path, 560)
txt = "E"
bb = d.textbbox((0, 0), txt, font=font)
tw, th = bb[2] - bb[0], bb[3] - bb[1]
pos = (S / 2 - tw / 2 - bb[0], S / 2 - th / 2 - bb[1] - 10)
shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(shadow).text((pos[0] + 10, pos[1] + 16), txt, font=font, fill=(0, 0, 0, 170))
img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).text(pos, txt, font=font, fill=255)
gold = Image.new("RGBA", (S, S))
gp = gold.load()
for y in range(S):
    t = y / S
    c = (int(255 - 60 * t), int(222 - 90 * t), int(140 - 90 * t), 255)
    for x in range(S):
        gp[x, y] = c
img.paste(gold, (0, 0), mask)
edge = mask.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
img.paste(Image.new("RGBA", (S, S), (110, 70, 24, 255)), (0, 0), edge)
# round-cornered square (platforms mask further themselves)
out = os.path.join(ROOT, "Assets/Game/Art/Icon/app_icon.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
img.save(out)
print(out)
