"""UV usage of exported character FBXs: blender -b -P ArtSource/characters/uv_stats.py -- Wren Ysolde ..."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import char_core as C  # noqa: E402

for cid in C.args_after_dashes():
    C.reset_scene()
    p = os.path.join(C.CHAR_OUT, f"{cid}.fbx")
    if not os.path.exists(p):
        p = os.path.join(C.PROP_OUT, f"{cid}.fbx")
    bpy.ops.import_scene.fbx(filepath=p)
    tot = 0.0
    N = 1024
    hits = np.zeros((N, N), np.int16)
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        me = o.data
        me.calc_loop_triangles()
        uv = np.zeros(len(me.uv_layers.active.data) * 2)
        me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        lt = np.array([t.loops[:] for t in me.loop_triangles])
        a, b, c = uv[lt[:, 0]], uv[lt[:, 1]], uv[lt[:, 2]]
        tot += float(np.abs(np.cross(b - a, c - a)).sum() * 0.5)
        # overlap: texels whose centre lies strictly inside two or more triangles
        for P in np.stack([a, b, c], 1) * N:
            x0, y0 = np.maximum(np.floor(P.min(0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(P.max(0)).astype(int), N - 1)
            if x1 < x0 or y1 < y0:
                continue
            yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
            (ax, ay), (bx, by), (cx, cy) = P
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            l1 = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / den
            l2 = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / den
            inside = (l1 > 1e-4) & (l2 > 1e-4) & (1 - l1 - l2 > 1e-4)
            hits[y0:y1 + 1, x0:x1 + 1] += inside
    ov = float((hits > 1).sum()) / max(float((hits > 0).sum()), 1)
    print(f"UVSTAT {cid:12s} coverage {tot * 100:5.1f}%  overlapping texels {ov * 100:5.2f}%")
