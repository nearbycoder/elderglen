"""Close-up QA renders of specific spots on exported FBX (polish pass).

    blender -b -P ArtSource/environment/closeups.py -- <Category>/<AssetId> name:x,y,z:tx,ty,tz[:fov] ...

Writes ArtSource/_renders/environment/_audit/_close/<AssetId>_<name>.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402

import audit_views as AV  # noqa: E402
import env_core as C  # noqa: E402


def main():
    a = C.args()
    cat_id = a[0]
    C.reset()
    C.setup_studio(res=900)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1200, 800
    AV.load(os.path.join(C.ENV_OUT, cat_id + ".fbx"))
    cam = bpy.data.objects["PreviewCam"]
    for spec in a[1:]:
        parts = spec.split(":")
        name = parts[0]
        loc = C.V(*[float(x) for x in parts[1].split(",")])
        tgt = C.V(*[float(x) for x in parts[2].split(",")])
        cam.data.angle = math.radians(float(parts[3]) if len(parts) > 3 else 50)
        cam.data.clip_start = 0.02
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        out = os.path.join(C.RENDERS, "_audit", "_close", os.path.basename(cat_id) + "_" + name + ".png")
        C.render(out)
        print("CLOSE", out, flush=True)


if __name__ == "__main__":
    main()
