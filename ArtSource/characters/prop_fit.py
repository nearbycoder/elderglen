"""Check and render the Wayblade sitting in its Sheath (both FBXs, Wayblade parented with identity).

    blender -b -P ArtSource/characters/prop_fit.py
Prints the number of intersecting triangle pairs (blade through the scabbard wall) and renders
_renders/characters/sheath_fit.png (front, side, and a cut-away with the scabbard half hidden).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import bpy  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
from humanoid_build import textured_material  # noqa: E402

C.reset_scene()


def imp(pid):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(C.PROP_OUT, f"{pid}.fbx"))
    o = [x for x in bpy.data.objects if x not in before and x.type == "MESH"][0]
    for s in o.material_slots:
        s.material = textured_material(s.material.name.split(".")[0])
    return o


sh, sw = imp("Sheath"), imp("Wayblade")
dg = bpy.context.evaluated_depsgraph_get()
t1, t2 = BVHTree.FromObject(sh, dg), BVHTree.FromObject(sw, dg)
pairs = t1.overlap(t2)
zs = sorted(set(round((sw.matrix_world @ sw.data.vertices[sw.data.polygons[b].vertices[0]].co).z, 3) for a, b in pairs))
print("FIT overlaps", len(pairs), "at world z (Unity y)", zs[:6], "...", zs[-6:] if zs else "")
bb = [sh.matrix_world @ v.co for v in sh.data.vertices]
print("FIT sheath z range", round(min(v.z for v in bb), 3), round(max(v.z for v in bb), 3))
cam = R.setup(res=(300, 760))
bpy.data.objects["_prev_ground"].hide_render = True
paths = []
for yaw, cut in ((0, False), (90, False), (20, True)):
    if cut:
        # hide the scabbard's front half to show the blade inside
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(sh.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < 0], context="FACES")
        bm.to_mesh(sh.data)
        bm.free()
    R.aim(cam, (0, 0, 0.32), yaw, 6, 1.25, 50)
    paths.append(R.render(os.path.join(C.RENDER_OUT, f"_fit_{yaw}.png")))
R.sheet(paths, os.path.join(C.RENDER_OUT, "sheath_fit.png"), 3)
