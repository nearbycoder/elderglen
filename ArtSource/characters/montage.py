"""Stack PNGs vertically (same width): blender -b -P ArtSource/characters/montage.py -- out.png a.png b.png ..."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import char_core as C  # noqa: E402
import char_render as R  # noqa: E402

args = C.args_after_dashes()
out, ins = args[0], [p for p in args[1:] if os.path.exists(p)]
imgs = [R.load_np(p) for p in ins]
w = max(i.shape[1] for i in imgs)
canvas = np.concatenate([np.pad(i, ((0, 0), (0, w - i.shape[1]), (0, 0))) for i in imgs[::-1]], 0)   # rows go bottom-up
img = bpy.data.images.new("_m", w, canvas.shape[0], alpha=True)
img.pixels.foreach_set(canvas.astype(np.float32).ravel())
img.filepath_raw = out
img.file_format = "PNG"
img.save()
for p in ins:
    os.remove(p)
print("MONTAGE", out)
