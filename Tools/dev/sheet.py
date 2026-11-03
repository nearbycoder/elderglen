"""Tile screenshots into labelled contact sheets: sheet.py <dir> <out_prefix> [cols] [width]"""
import sys, os, glob
from PIL import Image, ImageDraw
d, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
w = int(sys.argv[4]) if len(sys.argv) > 4 else 640
files = sorted(glob.glob(os.path.join(d, "*.jpg")) + glob.glob(os.path.join(d, "*.png")))
per = cols * 3
for s in range(0, len(files), per):
    chunk = files[s:s + per]
    ims = [Image.open(f).convert("RGB") for f in chunk]
    h = int(w * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for i, (im, f) in enumerate(zip(ims, chunk)):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im.resize((w, h)), (x, y))
        dr.rectangle([x, y, x + 260, y + 18], fill=(0, 0, 0))
        dr.text((x + 4, y + 3), os.path.basename(f), fill=(255, 255, 0))
    p = f"{out}_{s // per + 1}.jpg"
    sheet.save(p, quality=85)
    print(p)
