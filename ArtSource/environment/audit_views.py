"""Multi-angle audit renders of the EXPORTED environment FBX (polish pass QA).

    blender -b -P ArtSource/environment/audit_views.py -- [Category|AssetId ...] [--res 420]

For every FBX: front 3/4, back 3/4, side, top-down, from below (no ground) and a close-up,
composed into ArtSource/_renders/environment/_audit/<Category>/<Id>.png (3 x 2 grid).
The materials are rebuilt from the manifest, so this is what Unity gets.
"""
import glob
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bpy  # noqa: E402

import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

OUT = os.path.join(C.RENDERS, "_audit")
VIEWS = [  # name, yaw, pitch, margin, ground
    ("front", -35, 14, 1.0, True),
    ("back", 145, 14, 1.0, True),
    ("side", 90, 4, 1.0, True),
    ("top", -20, 72, 1.0, True),
    ("below", 25, -28, 1.0, False),
    ("close", -15, 8, 0.5, True),
]


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    for o in objs:
        if o.type == "MESH":
            for s in o.material_slots:
                if s.material:
                    nm = s.material.name.split(".")[0].replace("_imp_", "")   # shared materials were renamed already
                    if nm in EM.MATERIALS:
                        if not s.material.name.startswith("_imp"):
                            s.material.name = "_imp_" + nm
                        s.material = C.get_material(nm)
            if o.name.startswith("collider") or o.name.split(".")[0].endswith(("_LOD1", "_LOD2")):
                o.hide_render = True
    return objs


def main():
    a = C.args()
    res = 420
    if "--res" in a:
        res = int(a[a.index("--res") + 1])
        a = [x for i, x in enumerate(a) if x != "--res" and (i == 0 or a[i - 1] != "--res")]
    files = sorted(glob.glob(os.path.join(C.ENV_OUT, "*", "*.fbx")))
    if a:
        files = [f for f in files if os.path.basename(os.path.dirname(f)) in a or os.path.splitext(os.path.basename(f))[0] in a]
    C.reset()
    C.setup_studio(res=res)
    sc = bpy.context.scene
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 16
    for path in files:
        cat = os.path.basename(os.path.dirname(path))
        aid = os.path.splitext(os.path.basename(path))[0]
        C.clear_objects()
        objs = load(path)
        vis = [o for o in objs if o.type == "MESH" and not o.hide_render]
        shots = []
        for name, yaw, pitch, margin, ground in VIEWS:
            g = bpy.data.objects.get("PreviewGround")
            g.hide_render = not ground
            if name == "close":
                pts = [o.matrix_world @ C.V(c) for o in vis for c in o.bound_box]
                mn = [min(q[i] for q in pts) for i in range(3)]
                mx = [max(q[i] for q in pts) for i in range(3)]
                tgt = ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2] + (mx[2] - mn[2]) * 0.35)
                C.frame_camera(vis, yaw=yaw, pitch=pitch, margin=margin, target=tgt)
            else:
                C.frame_camera(vis, yaw=yaw, pitch=pitch, margin=margin)
            p = os.path.join(OUT, "_tmp", f"{aid}_{name}.png")
            C.render(p)
            shots.append(p)
        out = os.path.join(OUT, cat, aid + ".png")
        subprocess.run([C.VENV_PY, os.path.join(C.ROOT, "Tools", "textures", "contact.py"), out, str(res), "3"] + shots,
                       check=False)
        print("AUDIT", out, flush=True)


if __name__ == "__main__":
    main()
