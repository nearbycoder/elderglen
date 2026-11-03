"""Close-up renders from a debug .blend: blender -b X_debug.blend -P closeup.py -- out.png "x,y,z" yaw [dist] ..."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import bpy  # noqa: E402

import char_core as C  # noqa: E402
import char_render as R  # noqa: E402

args = C.args_after_dashes()
out = args[0]
arm = bpy.data.objects["Armature"]
if os.environ.get("PROPS"):
    # PROPS="socket_sheath#a=Sheath,socket_sheath#b=Wayblade,socket_back=BarkShield"
    from humanoid_build import attach_preview_props

    class M:
        PREVIEW_PROPS = dict(kv.split("=") for kv in os.environ["PROPS"].split(","))
    attach_preview_props(arm, M)
if os.environ.get("CLIP"):
    name, f = os.environ["CLIP"].split("@")
    arm.animation_data.action = bpy.data.actions[name]
    bpy.context.scene.frame_set(int(f))
else:
    arm.data.pose_position = "REST"
if os.environ.get("HIDE_PARTS"):
    import bmesh
    import numpy as np
    body = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm][0]
    pn = list(body["part_names"])
    pv = np.zeros(len(body.data.vertices), dtype=np.int32)
    body.data.attributes["dbg_part"].data.foreach_get("value", pv)
    hide = [pn.index(n) for n in os.environ["HIDE_PARTS"].split(",")]
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if pv[f.verts[0].index] in hide], context="FACES")
    bm.to_mesh(body.data)
    bm.free()
cam = R.setup(res=(420, 420))
paths = []
for spec in args[1:]:
    t, yaw, dist = spec.split("|")
    R.aim(cam, tuple(float(x) for x in t.split(",")), float(yaw), 6, float(dist), 50)
    paths.append(R.render(os.path.join(C.RENDER_OUT, f"_cu_{len(paths)}.png")))
R.sheet(paths, out, len(paths))
