"""LOD0 vs LOD2 (impostor) comparison renders of the exported tree FBX.

    blender -b -P ArtSource/environment/impostor_check.py -- [Tree ids...]

For each tree: the real tree (LOD0) and its impostor cards (LOD2) side by side, seen from the front,
from a 45 degree angle and from the side at a distance where LOD2 would be active, plus a close look
at the cards. -> ArtSource/_renders/environment/_audit/_impostor/<Id>.png
"""
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402

import audit_views as AV  # noqa: E402
import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

OUT = os.path.join(C.RENDERS, "_audit", "_impostor")


def main():
    ids = C.args() or list(EM.IMPOSTOR_TREES)
    C.reset()
    C.setup_studio(res=520)
    sc = bpy.context.scene
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 24
    for aid in ids:
        C.clear_objects()
        objs = AV.load(os.path.join(C.ENV_OUT, "Trees", aid + ".fbx"))
        lod0 = [o for o in objs if o.name.split(".")[0].endswith("_LOD0")]
        lod2 = [o for o in objs if o.name.split(".")[0].endswith("_LOD2")]
        if not lod0 or not lod2:
            print("SKIP", aid, "no LOD0/LOD2")
            continue
        pts = [o.matrix_world @ C.V(c) for o in lod0 for c in o.bound_box]
        w = max(p.x for p in pts) - min(p.x for p in pts)
        h = max(p.z for p in pts)
        gap = w * 1.3
        for o in objs:
            o.hide_render = not (o in lod0 or o in lod2)
        for o in lod2:
            o.hide_render = False
            o.location.x += gap           # impostor on the right
        shots = []
        cam = bpy.data.objects["PreviewCam"]
        for name, yaw, pitch, dist_k in (("front", 0, 6, 3.2), ("angle45", -45, 10, 3.2), ("side", -90, 4, 3.2), ("from_above", -30, 35, 2.6)):
            tgt = C.V((gap / 2, 0, h * 0.5))
            d = max(w * 2, h) * dist_k
            yr, pr = math.radians(yaw), math.radians(pitch)
            eye = tgt + C.V((math.sin(yr) * math.cos(pr), -math.cos(yr) * math.cos(pr), math.sin(pr))) * d
            cam.data.angle = math.radians(26)
            cam.data.clip_end = 5000
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(OUT, "_tmp", f"{aid}_{name}.png")
            C.render(p)
            shots.append(p)
        out = os.path.join(OUT, aid + ".png")
        subprocess.run([C.VENV_PY, os.path.join(C.ROOT, "Tools", "textures", "contact.py"), out, "520", "2"] + shots, check=False)
        print("IMPOSTOR", out, flush=True)


if __name__ == "__main__":
    main()
