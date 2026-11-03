"""Build pipeline for creatures (enemies, boss): geometry parts -> envelope skinning -> join ->
bake -> optional emissive second material -> armature -> actions -> FBX -> previews.

A creature module provides: ID, MATS, UV_DENSITY (optional), GLOW (regions that become the
emissive material M_<Id>_Glow, optional), skeleton() -> [BoneSpec], build(materials) -> (parts,
info) with parts = [(obj, weight_mode, bones, uvgroup)], clips(info) -> [Clip], tint(obj, info)
(optional), TEX (atlas size), CAM (preview framing: (target_z, distance)).

Optional extras (wildlife): SHADER ("lit" | "character" | "cutout"), DOUBLE_SIDED, ALPHA_CLIP,
SMOOTHNESS (manifest entry), AO ((large, small) occlusion distances, metres), NSCALE (normal bake
cage scale), NORMAL (False skips the normal map), SIGMA (skinning softness), FREE_RECT (atlas
rectangle for the projected UVs when some faces carry hand-made UVs in a `uvfixed` attribute),
centrelines() -> polylines for `char_bake.seam_unwrap` (tube-built characters), post_textures(obj,
albedo, mask) -> (albedo, mask) to paint into the baked images (wing cards with alpha), and
PREVIEW_YAWS / NO_GROUND for the turnaround.
"""
import math
import os
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import char_bake as B  # noqa: E402
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
import pipeline as PL  # noqa: E402
import rig_humanoid as RH  # noqa: E402


def build_creature(mod, cid, stage, args):
    C.reset_scene()
    C.KEEP_HIGH = "--nonormal" not in args and stage != "geo"
    materials = []
    t = time.time()
    parts, info = mod.build(materials)
    part_names = [p[0].name for p in parts]
    PL.log("geometry", f"{time.time() - t:.1f}s", [(p[0].name, C.tri_count(p[0])) for p in parts])
    by_name = {p[0].name: p[0] for p in parts}
    full = None
    if "body" in by_name and any(p[1] == "follow" for p in parts):
        full = by_name["body"].copy()
        full.data = by_name["body"].data.copy()
    PL.delete_hidden(by_name, info.get("hide", []))
    high = B.high_object([p[0] for p in parts]) if C.KEEP_HIGH else None
    if stage == "geo":
        for o, *_ in parts:
            PL.flat_preview_materials(o, mod.MATS)
        tz, dist = getattr(mod, "CAM", (0.5, 3.0))
        cam = R.setup(res=(520, 520))
        paths = []
        for yaw in (0, 45, 90, 180):
            R.aim(cam, (0, 0, tz), yaw, 12, dist, 50)
            paths.append(R.render(os.path.join(C.RENDER_OUT, f"_g_{cid}_{yaw}.png")))
        R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_geo_turn.png"), 4)
        return
    arm = C.build_armature(mod.skeleton())
    PL.FOLLOW_SRC.clear()
    if full is not None:
        PL.snapshot_follow_source(full, arm)
        bpy.data.objects.remove(full)
    for i, (o, mode, bones, uvg) in enumerate(parts):
        names, W = PL.compute_weights(o, arm, mode, bones, sigma=getattr(mod, "SIGMA", 0.02))
        C.assign_weights(o, names, W)
        PL.set_attr(o, "uvgroup", uvg)
        PL.set_attr(o, "part", i)
    objs = [p[0] for p in parts]
    C.unify_materials(objs, materials)
    body = C.join(objs, cid)
    PL.log("tris", C.tri_count(body))
    tint = mod.tint(body, info) if hasattr(mod, "tint") else np.ones((len(body.data.vertices), 3))
    B.set_tint(body, tint)
    B.setup_region_materials(body, mod.MATS)
    glow = getattr(mod, "GLOW", [])
    me = body.data
    glow_idx = [i for i, s in enumerate(body.material_slots) if s.material and s.material.name[2:] in glow]
    mi = np.zeros(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    size = getattr(mod, "TEX", 1024) if "--quick" not in args else min(512, getattr(mod, "TEX", 1024))
    if hasattr(mod, "centrelines"):
        B.seam_unwrap(body, mod.centrelines(), getattr(mod, "UV_DENSITY", {}), size=size, margin_px=getattr(mod, "UV_MARGIN", 3))
    else:
        B.unwrap(body, getattr(mod, "UV_DENSITY", {}), size=size, split_regions=True, free_rect=getattr(mod, "FREE_RECT", None),
                 angle=getattr(mod, "UV_ANGLE", 80.0), margin_px=getattr(mod, "UV_MARGIN", 4))
    post = getattr(mod, "post_textures", None)
    alb, mask = B.bake_character(body, cid, size=size, ao=getattr(mod, "AO", (0.25, 0.03)), post=post)
    nrm = None
    if high is not None and getattr(mod, "NORMAL", True):
        nrm = B.bake_normal(body, high, cid, size, cage=0.006 * getattr(mod, "NSCALE", 1.0), dist=0.02 * getattr(mod, "NSCALE", 1.0))
    if high is not None:
        bpy.data.objects.remove(high)
    fm = B.final_material(body, cid, alb, mask, nrm)
    if getattr(mod, "ALPHA_CLIP", 0.0) > 0:
        # preview-only: alpha-clip the baked albedo like the game's cutout shader does
        nt = fm.node_tree
        ti = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.filepath.endswith("_albedo.png"))
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = mod.ALPHA_CLIP
        nt.links.new(ti.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs[0], bsdf.inputs["Alpha"])
        try:
            fm.surface_render_method = "DITHERED"
        except Exception:
            pass
        fm.use_backface_culling = False
    B.manifest_set(f"M_{cid}", B.manifest_entry(alb, mask, nrm, shader=getattr(mod, "SHADER", "lit"), smoothness=getattr(mod, "SMOOTHNESS", 0.3),
                                                 double_sided=getattr(mod, "DOUBLE_SIDED", False), alpha_clip=getattr(mod, "ALPHA_CLIP", 0.0)))
    if glow_idx:
        gspec = mod.MATS[glow[0]]
        gm = bpy.data.materials.new(f"M_{cid}_Glow")
        gm.use_nodes = True
        bs = gm.node_tree.nodes.get("Principled BSDF")
        ti = gm.node_tree.nodes.new("ShaderNodeTexImage")
        ti.image = bpy.data.images.load(alb, check_existing=True)
        gm.node_tree.links.new(ti.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Emission Color"].default_value = (*C.srgb(gspec.get("emit", gspec["base"])), 1)
        bs.inputs["Emission Strength"].default_value = gspec.get("emit_strength", 3.0)
        me.materials.append(gm)
        me.polygons.foreach_set("material_index", np.isin(mi, glow_idx).astype(np.int32))
        me.update()
        B.manifest_set(f"M_{cid}_Glow", B.manifest_entry(alb, shader="emissive", emission=gspec.get("emit", gspec["base"]),
                                                         emission_strength=gspec.get("emit_strength", 3.0), smoothness=0.6))
    part_ids = PL.get_attr(body, "part")
    for nm in ("uvgroup", "tint", "part", "lidup", "eye_uv"):
        if nm in me.attributes:
            me.attributes.remove(me.attributes[nm])
    C.ensure_white_col(body)
    C.bind(body, arm)
    if hasattr(mod, "shape_keys"):
        mod.shape_keys(body, info)
    clips = mod.clips(info)
    for c in clips:
        RH.bake_clip(arm, c)
    arm.animation_data.action = bpy.data.actions.get("idle")
    C.export_fbx(os.path.join(C.CHAR_OUT, f"{cid}.fbx"), [arm, body], anim=True)
    PL.store_debug_parts(body, part_ids, part_names)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.RENDER_OUT, f"{cid}_debug.blend"))
    preview(cid, arm, mod, args)


def preview(cid, arm, mod, args):
    tz, dist = getattr(mod, "CAM", (0.5, 3.0))
    cam = R.setup(res=(480, 480), scale=max(1.0, dist / 3.0))
    if getattr(mod, "NO_GROUND", False):
        bpy.data.objects["_prev_ground"].hide_render = True
    sc = bpy.context.scene
    paths = []
    pa = getattr(mod, "PREVIEW_ACTION", ("idle", 0))
    arm.animation_data.action = bpy.data.actions.get(pa[0])
    sc.frame_set(pa[1])
    for yaw in getattr(mod, "PREVIEW_YAWS", (0, 45, 90, 180)):
        R.aim(cam, (0, 0, tz), yaw, getattr(mod, "PREVIEW_PITCH", 12), dist, 50)
        paths.append(R.render(os.path.join(C.RENDER_OUT, f"_c_{cid}_{yaw}.png")))
    R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_turn.png"), 4)
    if "--nosheets" in args:
        return
    cam = R.setup(res=(300, 300), scale=max(1.0, dist / 3.0))
    if getattr(mod, "NO_GROUND", False):
        bpy.data.objects["_prev_ground"].hide_render = True
    rows = []
    for a in sorted(bpy.data.actions, key=lambda a: a.name):
        arm.animation_data.action = a
        L = int(a.frame_range[1])
        for i in range(6):
            sc.frame_set(round(i * L / 5))
            R.aim(cam, (0, 0, tz), 35, 12, dist, 50)
            rows.append(R.render(os.path.join(C.RENDER_OUT, f"_ca_{cid}_{a.name}_{i}.png")))
    R.sheet(rows, os.path.join(C.RENDER_OUT, f"{cid}_anim.png"), 6)
