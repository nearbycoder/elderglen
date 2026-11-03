"""Re-import an exported character FBX into an empty scene and check the contract (DESIGN 3.3).

    blender -b -P ArtSource/characters/verify_fbx.py -- Assets/Game/Art/Characters/Wren.fbx [--expect a,b,c]
"""
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
path = args[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=path)
HUMANOID = ["root", "hips", "spine", "chest", "neck", "head"] + [f"{b}.{s}" for s in "LR" for b in (
    "shoulder", "upper_arm", "forearm", "hand", "fingers", "thumb", "thigh", "shin", "foot", "toe")] + [
    "socket_weapon", "socket_shield", "socket_back", "socket_head_top", "socket_sheath"]
ok = True
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("VERIFY file", path)
print("VERIFY objects", [(o.name, o.type) for o in bpy.data.objects])
if arms:
    a = arms[0]
    print("VERIFY armature name", a.name, "bones", len(a.data.bones))
    names = [b.name for b in a.data.bones]
    if "--humanoid" in args:
        missing = [n for n in HUMANOID if n not in names]
        print("VERIFY missing humanoid bones", missing)
        ok &= not missing
    print("VERIFY bones", names)
acts = sorted(a.name for a in bpy.data.actions)
print("VERIFY actions", len(acts), acts)
if "--expect" in args:
    exp = args[args.index("--expect") + 1].split(",")
    got = set(n.split("|")[-1] for n in acts)
    miss = [e for e in exp if e not in got]
    print("VERIFY missing actions", miss)
    ok &= not miss
for m in meshes:
    sk = [k.name for k in m.data.shape_keys.key_blocks] if m.data.shape_keys else []
    dg = bpy.context.evaluated_depsgraph_get()
    v = np.array([m.matrix_world @ x.co for x in m.data.vertices])
    tris = sum(len(p.vertices) - 2 for p in m.data.polygons)
    print("VERIFY mesh", m.name, "tris", tris, "materials", [s.material.name for s in m.material_slots if s.material],
          "shape_keys", sk, "uv", [u.name for u in m.data.uv_layers], "colors", [c.name for c in m.data.color_attributes],
          "bbox min", v.min(0).round(3).tolist(), "max", v.max(0).round(3).tolist(),
          "groups", len(m.vertex_groups))
    # facing: the face (eyes/nose) is the most -Y part of the head region
    top = v[:, 2] > v[:, 2].max() - 0.25
    if top.sum():
        print("VERIFY head-region y range", v[top, 1].min().round(3), v[top, 1].max().round(3), "(front should be the negative side)")
for o in bpy.data.objects:
    if o.type == "EMPTY":
        print("VERIFY empty", o.name, tuple(round(x, 3) for x in o.matrix_world.translation))
# frame ranges
for act in bpy.data.actions[:60]:
    print("VERIFY range", act.name, tuple(act.frame_range))
print("VERIFY RESULT", "OK" if ok else "FAIL")
