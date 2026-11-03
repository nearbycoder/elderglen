"""Contact sheet of images with labels.

    .venv/bin/python Tools/textures/contact.py out.png cell_px cols img1 img2 ...
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def sheet(out, cell, cols, paths, bg=(28, 28, 30)):
    rows = (len(paths) + cols - 1) // cols
    lab = 22
    im = Image.new("RGB", (cols * cell, rows * (cell + lab)), bg)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype(os.path.join(ROOT, "Assets/Game/Art/Fonts/Alegreya-VariableWeight.ttf"), 16)
    except OSError:
        f = ImageFont.load_default()
    for i, p in enumerate(paths):
        x, y = (i % cols) * cell, (i // cols) * (cell + lab)
        try:
            t = Image.open(p).convert("RGBA")
        except OSError:
            continue
        t.thumbnail((cell, cell))
        im.paste(t, (x + (cell - t.width) // 2, y + (cell - t.height) // 2), t)
        name = os.path.splitext(os.path.basename(p))[0]
        d.text((x + 6, y + cell + 2), name[:40], fill=(220, 220, 210), font=f)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out)


if __name__ == "__main__":
    sheet(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
