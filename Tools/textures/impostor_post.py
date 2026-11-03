"""Compose a tree impostor (LOD2) texture set from Blender's two orthographic bakes.

    .venv/bin/python Tools/textures/impostor_post.py <Id> <cols|rows> front.png side.png

`cols`: the two views sit side by side (each 512 x 1024, tall trees); `rows`: stacked (each 1024 x 512,
wide crowns). Writes Assets/Game/Art/Textures/env/T_Impostor_<Id>_{albedo,normal,mask}.png (1024^2):
  albedo  RGBA, colour dilated into the transparent texels (no dark fringes on the clipped edge)
  normal  tangent space (OpenGL): bends out from the trunk axis (red) and away from the crown centre
          (green), so the flat card still shades like a rounded crown
  mask    R metal 0, G AO (denser canopy = darker interior), B 0.5, A smoothness 0.25
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from env_texlib import ROOT, blur, dilate_rgb, save_set, smoothstep, to_u8

PREV = os.path.join(ROOT, "ArtSource", "_renders", "environment", "textures")
N = 1024


def main(aid, layout, fpath, spath):
    rgb = np.zeros((N, N, 3), np.float32)
    a = np.zeros((N, N), np.float32)
    nrm = np.zeros((N, N, 3), np.float32)
    nrm[..., 2] = 1.0
    for i, p in enumerate((fpath, spath)):
        c = np.asarray(Image.open(p).convert("RGBA")).astype(np.float32) / 255
        h, w = c.shape[:2]
        if layout == "cols":
            y0, x0 = 0, i * (N // 2)
        else:
            y0, x0 = i * (N // 2), 0
        crgb, ca = c[..., :3], c[..., 3]
        rgb[y0:y0 + h, x0:x0 + w] = crgb
        a[y0:y0 + h, x0:x0 + w] = ca
        m = ca > 0.5
        if m.any():
            ys, xs = np.nonzero(m)
            wgt = ca[m]
            cx = float((xs * wgt).sum() / wgt.sum())
            cy = float((ys * wgt).sum() / wgt.sum())
            half_w = max(1.0, (xs.max() - xs.min()) / 2)
            half_h = max(1.0, (ys.max() - ys.min()) / 2)
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            xn = np.clip((xx - cx) / half_w, -1, 1) * 0.72
            yn = np.clip((cy - yy) / half_h, -1, 1) * 0.38          # image rows grow downwards; green = up
            zn = np.sqrt(np.clip(1 - xn * xn - yn * yn, 0.08, 1))
            l = np.sqrt(xn * xn + yn * yn + zn * zn)
            cell_n = np.stack([xn / l, yn / l, zn / l], -1) * 0.5 + 0.5
            nrm[y0:y0 + h, x0:x0 + w] = cell_n
    rgb = dilate_rgb(rgb, a)
    alpha = np.clip(blur(a, 0.8) * 1.4, 0, 1)        # slightly fat: mip levels keep the canopy above the clip threshold
    dens = blur((a > 0.5).astype(np.float32), 14)
    ao = 1 - 0.4 * smoothstep(0.35, 0.95, dens)
    save_set("env", f"Impostor_{aid}", rgb, normal=nrm, ao=ao, smooth=0.25, alpha=alpha)
    bg = np.array([0.42, 0.45, 0.5], np.float32)
    comp = rgb * alpha[..., None] + bg * (1 - alpha[..., None])
    os.makedirs(PREV, exist_ok=True)
    Image.fromarray(to_u8(comp)).resize((512, 512)).save(os.path.join(PREV, f"impostor_{aid}.png"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
