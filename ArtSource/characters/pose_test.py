"""Pose test harness: open a character's debug .blend and render candidate poses.

    blender -b ArtSource/_renders/characters/Wren_debug.blend -P ArtSource/characters/pose_test.py -- <module.attr or python-literal list of pose dicts> [yaw]
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import bpy  # noqa: E402
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
import rig_humanoid as RH  # noqa: E402
import anim_humanoid as A  # noqa: E402
from humanoid_build import attach_preview_props  # noqa: E402

args = C.args_after_dashes()
poses = ast.literal_eval(args[0])
yaw = float(args[1]) if len(args) > 1 else 20
arm = bpy.data.objects["Armature"]
if arm.animation_data:
    arm.animation_data.action = None


class M:
    PREVIEW_PROPS = dict(ast.literal_eval(args[2])) if len(args) > 2 else {"socket_weapon": "Wayblade", "socket_shield": "BarkShield"}


attach_preview_props(arm, M)
cam = R.setup(res=(360, 460))
paths = []
for i, p in enumerate(poses):
    base = getattr(A, p.pop("_base", "STAND"))
    RH.apply_pose(arm, RH.merge(base, p))
    bpy.context.view_layer.update()
    R.aim(cam, (0, 0, 0.8), yaw, 6, 3.2, 50)
    paths.append(R.render(os.path.join(C.RENDER_OUT, f"_pt{i}.png")))
R.sheet(paths, os.path.join(C.RENDER_OUT, "pose_test.png"), len(paths))
