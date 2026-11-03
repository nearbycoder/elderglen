"""Import exported FBXs and render them side by side (a final check of the *exported* assets).

    blender -b -P ArtSource/characters/lineup.py -- [humans|enemies]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
from humanoid_build import textured_material  # noqa: E402

SETS = {
    "humans": ["Bram", "Pell", "Ysolde", "Wren", "Tamsin", "Kit", "Lia"],
    "enemies": ["Barkknight", "Twigling", "Snapvine", "Podspitter", "Thornling", "Duskwing"],
}


def main():
    which = (C.args_after_dashes() or ["humans"])[0]
    C.reset_scene()
    x = 0.0
    xs = []
    for cid in SETS[which]:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(C.CHAR_OUT, f"{cid}.fbx"))
        new = [o for o in bpy.data.objects if o not in before]
        arm = [o for o in new if o.type == "ARMATURE"][0]
        meshes = [o for o in new if o.type == "MESH"]
        for m in meshes:
            for slot in m.material_slots:
                if slot.material:
                    slot.material = textured_material(slot.material.name.split(".")[0])
        act = [a for a in bpy.data.actions if a.name.endswith("|idle") and a.name.split("|")[0] == arm.name]
        if arm.animation_data and act:
            arm.animation_data.action = act[-1]
            if act[-1].slots:
                arm.animation_data.action_slot = act[-1].slots[0]   # imported actions need their slot bound
        w = max(m.dimensions.x for m in meshes)
        w = max(w, 0.5)
        x += w * 0.5 + 0.15
        holder = bpy.data.objects.new("_hold_" + cid, None)
        C.link(holder)
        holder.location = (x, 0, 1.1 if cid == "Duskwing" else 0)
        arm.parent = holder
        xs.append(x)
        x += w * 0.5 + 0.15
    bpy.context.scene.frame_set(0)
    cx = x * 0.5
    span = x
    cam = R.setup(res=(1800, 760), scale=max(1.0, span / 4))
    R.aim(cam, (cx, 0, 0.85), 8, 6, span * 1.25, 50)
    out = os.path.join(C.RENDER_OUT, f"lineup_{which}.png")
    R.render(out)
    print("LINEUP", out)


main()
