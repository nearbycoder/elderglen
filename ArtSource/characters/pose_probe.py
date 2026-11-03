"""Numeric pose check: for a clip frame (or a pose dict on a base), report how far the props stay
from the deformed body (negative = inside), and the deepest body-vs-body contacts.

    blender -b ArtSource/_renders/characters/Wren_debug.blend -P ArtSource/characters/pose_probe.py -- \
        "clip:spin_charge@0,10" ["pose:ALERT:{'upper_arm.R': (-20, 0, 70)}" ...]
"""
import ast
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import anim_audit as AU  # noqa: E402  (module import runs nothing: main() is guarded below)
import anim_humanoid as A  # noqa: E402
import char_core as C  # noqa: E402
import rig_humanoid as RH  # noqa: E402

arm = bpy.data.objects["Armature"]
body = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm][0]
cid = body.name
dg = bpy.context.evaluated_depsgraph_get()
PROPS = {"socket_weapon": "Wayblade" if cid == "Wren" else None, "socket_shield": "BarkShield" if cid == "Wren" else None}
if cid == "Ysolde":
    PROPS = {"socket_weapon": "YsoldeStaff"}
if cid == "Bram":
    PROPS = {"socket_weapon": "BramAxe"}
if cid == "Kit":
    PROPS = {"socket_back": "PracticeSword", "socket_weapon": "PracticeSword"}
loaded = {s: AU.load_prop(p) for s, p in PROPS.items() if p}
ignore_parts = {"socket_weapon": ("handR",), "socket_shield": ("handL", "bracer"), "socket_back": ()}


def body_tree():
    dg.update()
    ev = body.evaluated_get(dg)
    m = ev.to_mesh()
    m.calc_loop_triangles()
    co = np.array([v.co[:] for v in m.vertices])
    tris = np.array([t.vertices[:] for t in m.loop_triangles])
    ev.to_mesh_clear()
    return co, tris


me = body.data
pn = list(body.get("part_names", []))
pv = np.zeros(len(me.vertices), dtype=np.int32)
if "dbg_part" in me.attributes:
    me.attributes["dbg_part"].data.foreach_get("value", pv)


dom = AU.dominant_bones(body, arm)
IGN_B = {"socket_weapon": ("hand.R", "fingers.R", "thumb.R"), "socket_shield": ("forearm.L", "hand.L", "fingers.L", "thumb.L"), "socket_back": ()}


def report(tag):
    co, tris = body_tree()
    out = [tag]
    labels = np.array([f"{pn[pv[i]]}:{dom[i]}" for i in range(len(pv))]) if pn else None
    for sock, (pvv, ptt) in loaded.items():
        keep = np.array([pn[pv[t[0]]] not in ignore_parts.get(sock, ()) and dom[t[0]] not in IGN_B.get(sock, ()) for t in tris])
        M = np.array(arm.matrix_world @ arm.pose.bones[sock].matrix)
        pw = pvv @ M[:3, :3].T + M[:3, 3]
        d, lab = AU.prop_clearance(co, tris, keep, pw, ptt, labels)
        out.append(f"{PROPS[sock]}@{sock}: {d * 1000:+.0f}mm ({lab})")
    print("PROBE", "  ".join(out), flush=True)


for spec in C.args_after_dashes():
    if spec.startswith("clip:"):
        name, frames = spec[5:].split("@")
        act = bpy.data.actions[name]
        arm.animation_data.action = act
        try:
            arm.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
        for f in frames.split(","):
            bpy.context.scene.frame_set(int(f))
            report(f"{name}@{f}")
    else:
        _, base, d = spec.split(":", 2)
        arm.animation_data.action = None
        RH.apply_pose(arm, RH.merge(getattr(A, base), ast.literal_eval(d)))
        bpy.context.view_layer.update()
        report(f"{base}+{d}")
