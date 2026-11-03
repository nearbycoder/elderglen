"""Build pipeline for humanoid characters (Wren + NPCs): geometry -> skin -> join -> face keys ->
bake -> rig -> animations -> FBX -> verification renders."""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import char_bake as B  # noqa: E402
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402
import humanoid as Hm  # noqa: E402
import pipeline as PL  # noqa: E402


def build_geometry(mod):
    materials = []
    t = time.time()
    parts, info = mod.build(materials)
    PL.log("geometry", f"{time.time() - t:.1f}s", [(p[0].name, C.tri_count(p[0])) for p in parts])
    by_name = {p[0].name: p[0] for p in parts}
    # keep the full body surface (before hidden faces go) as the weight source for garments
    full = by_name["body"].copy()
    full.data = by_name["body"].data.copy()
    full.name = "_body_full"
    info["_body_full"] = full
    PL.delete_hidden(by_name, info.get("hide", []))
    return parts, info, materials


def skin_and_join(cid, parts, info, materials, arm):
    full = info.pop("_body_full", None)
    if full is not None:
        PL.snapshot_follow_source(full, arm)
        bpy.data.objects.remove(full) if full.name in bpy.data.objects else None
    for i, (o, mode, bones, uvg) in enumerate(parts):
        names, W = PL.compute_weights(o, arm, mode, bones)
        C.assign_weights(o, names, W)
        PL.set_attr(o, "uvgroup", uvg)
        PL.set_attr(o, "part", i)
        lid = 0
        for j, bl in enumerate(info.get("blink", [])):
            if bl[0] == o.name:
                lid = j + 1
        PL.set_attr(o, "lidup", lid)
    objs = [p[0] for p in parts]
    C.unify_materials(objs, materials)
    body = C.join(objs, cid)
    return body


def face_keys(body, info, head_parts=("head", "mouthbag")):
    v = C.verts_np(body)
    lid = PL.get_attr(body, "lidup")
    part = PL.get_attr(body, "part")
    E_list, angs, axes, masks = [], [], [], []
    for j, (name, E, side, ang) in enumerate(info["blink"]):
        tilt = math.radians(info["body"].P["eye_tilt"])
        ax = np.array((math.cos(tilt * side), 0.0, math.sin(tilt * side) * -1)) * 1.0
        E_list.append(np.asarray(E))
        angs.append(ang)
        axes.append(ax)
        masks.append(lid == j + 1)
    d_blink = Hm.blink_delta(v, masks, E_list, angs, axes)
    # lower lids rise a little too: use the 'lower' lids (named lid_lower*) via proximity to the eyes
    C.add_shape_key(body, "blink", d_blink)
    head_mask = np.isin(part, info["head_part_ids"])
    d_open, d_smile = Hm.mouth_keys(v, head_mask, info["mouth"], info["body"].hs)
    C.add_shape_key(body, "mouth_open", d_open)
    C.add_shape_key(body, "smile", d_smile)


def build_humanoid(mod, cid, stage, args):
    C.reset_scene()
    C.KEEP_HIGH = "--nonormal" not in args and stage != "geo"
    parts, info, materials = build_geometry(mod)
    part_names = [p[0].name for p in parts]
    high = None
    if C.KEEP_HIGH:
        PL.delete_hidden({p[0].name + "_hi": bpy.data.objects.get(p[0].get("hi", "")) for p in parts if p[0].get("hi")},
                         [(n + "_hi", f, m) for n, f, m in info.get("hide", [])])
        high = B.high_object([p[0] for p in parts])
    if stage == "geo":
        for o, *_ in parts:
            PL.flat_preview_materials(o, mod.MATS)
        b = info["body"]
        PL.turnaround(cid, [p[0] for p in parts], "geo", height=b.P["H"], face_target=tuple(b.HC + np.array((0, 0, -0.01))))
        return
    import rig_humanoid as RH
    b = info["body"]
    arm = C.build_armature(Hm.skeleton(b))
    info["head_part_ids"] = [i for i, p in enumerate(parts) if p[0].name in ("head", "mouthbag")]
    body = skin_and_join(cid, parts, info, materials, arm)
    face_keys(body, info)
    PL.log("tris", C.tri_count(body))
    # tint + materials + bake
    tint = mod.tint(body, info, None)
    B.set_tint(body, tint)
    B.setup_region_materials(body, mod.MATS)
    size = 2048 if "--quick" not in args else 1024
    B.unwrap(body, mod.UV_DENSITY, size=size, split_regions=True)
    t = time.time()
    # eyelids: no baked socket shadow (they would look dirty when closed)
    me = body.data
    pv = PL.get_attr(body, "part")
    lid_parts = [i for i, n in enumerate(part_names) if n.startswith("lid_")]
    first = np.array([p.vertices[0] for p in me.polygons])
    lift = np.isin(pv[first], lid_parts)
    alb, mask = B.bake_character(body, cid, size=size, lift_faces=lift)
    nrm = None
    if high is not None:
        nrm = B.bake_normal(body, high, cid, size)
        bpy.data.objects.remove(high)
    PL.log("bake", f"{time.time() - t:.1f}s")
    B.final_material(body, cid, alb, mask, nrm)
    B.manifest_set(f"M_{cid}", B.manifest_entry(alb, mask, nrm, shader="character", smoothness=0.35))
    # clean attributes not needed in the FBX (the part ids go back on after export, for the clip audit)
    part_ids = PL.get_attr(body, "part")
    for nm in ("uvgroup", "part", "lidup", "tint", "eye_uv"):
        if nm in body.data.attributes:
            body.data.attributes.remove(body.data.attributes[nm])
    C.ensure_white_col(body)
    C.bind(body, arm)
    # animations
    if "--noanim" not in args:
        RH.build_actions(arm, mod, b)
    export_path = os.path.join(C.CHAR_OUT, f"{cid}.fbx")
    C.export_fbx(export_path, [arm, body], anim="--noanim" not in args)
    PL.store_debug_parts(body, part_ids, part_names)
    # previews
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.RENDER_OUT, f"{cid}_debug.blend"))
    attach_preview_props(arm, mod)
    RH.preview(cid, arm, body, b, mod)
    if "--nosheets" not in args:
        # contact sheets with the props each clip carries (see anim_audit.prop_config)
        import anim_audit as AU
        acts = sorted([a for a in bpy.data.actions if not a.name.startswith("_")], key=lambda a: a.name)
        only = args[args.index("--sheets") + 1].split(",") if "--sheets" in args else None
        if only:
            acts = [a for a in acts if a.name in only]
        props = {inst: (None, None, sock, clips, None) for inst, pid, sock, clips, *_ in AU.prop_config(cid, [a.name for a in acts])}
        for i in range(0, len(acts), 8):
            AU.sheet(cid, arm, acts[i:i + 8], props, f"anim{i // 8}", out_name=f"{cid}_anim{i // 8}.png")


def attach_preview_props(arm, mod):
    """Preview-only stand-ins (or real prop meshes when built) on the sockets; never exported."""
    import bmesh
    props = getattr(mod, "PREVIEW_PROPS", {"socket_weapon": "Wayblade", "socket_shield": "BarkShield"})
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    for sock, pid in props.items():
        path = os.path.join(C.PROP_OUT, f"{pid}.fbx")
        obj = None
        if os.path.exists(path):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=path)
            new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
            if new:
                obj = new[0]
                for o in new[1:]:
                    bpy.data.objects.remove(o)
                obj.parent = None
                obj.matrix_world = Matrix.Identity(4)
                # prop axes -> socket axes (see README): prop Blender Z -> bone Y, prop -Y -> bone Z
                me = obj.data
                me.transform(Matrix.Rotation(-math.pi / 2, 4, "X"))
                for slot in obj.material_slots:
                    if slot.material:
                        slot.material = textured_material(slot.material.name.split(".")[0])
        if obj is None:
            bm = bmesh.new()
            if sock == "socket_weapon":
                bmesh.ops.create_cube(bm, size=1.0)
                bmesh.ops.scale(bm, vec=(0.012, 0.72, 0.04), verts=bm.verts)
                bmesh.ops.translate(bm, vec=(0, 0.36, 0), verts=bm.verts)
            else:
                bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.2, radius2=0.2, depth=0.03)
                bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(0, 3, "X"))
            me = bpy.data.meshes.new("_pp_" + pid)
            bm.to_mesh(me)
            obj = bpy.data.objects.new("_pp_" + pid, me)
            C.link(obj)
            me.materials.append(C.flat_material("_pp_propmat", "#b0b4b8", 0.3, 0.8))
        obj.name = "_pp_" + pid
        bone = sock.split("#")[0]     # "socket#tag" lets two props share a socket (Sheath + Wayblade)
        obj.parent = arm
        obj.parent_type = "BONE"
        obj.parent_bone = bone
        obj.matrix_world = arm.matrix_world @ arm.pose.bones[bone].matrix
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()


def textured_material(name):
    """Preview material for an imported prop: rebuild from the baked textures."""
    pid = name[2:] if name.startswith("M_") else name
    alb = os.path.join(C.TEX_OUT, f"T_{pid}_albedo.png")
    m = bpy.data.materials.new(name + "_prev")
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if name.endswith("_Glow"):
        bs.inputs["Emission Color"].default_value = (*C.srgb("#b8ff70"), 1)
        bs.inputs["Emission Strength"].default_value = 3.0
        return m
    if os.path.exists(alb):
        ti = m.node_tree.nodes.new("ShaderNodeTexImage")
        ti.image = bpy.data.images.load(alb, check_existing=True)
        m.node_tree.links.new(ti.outputs["Color"], bs.inputs["Base Color"])
    msk = os.path.join(C.TEX_OUT, f"T_{pid}_mask.png")
    if os.path.exists(msk):
        tm = m.node_tree.nodes.new("ShaderNodeTexImage")
        tm.image = bpy.data.images.load(msk, check_existing=True)
        tm.image.colorspace_settings.name = "Non-Color"
        sep = m.node_tree.nodes.new("ShaderNodeSeparateColor")
        m.node_tree.links.new(tm.outputs["Color"], sep.inputs[0])
        m.node_tree.links.new(sep.outputs[0], bs.inputs["Metallic"])
        bs.inputs["Roughness"].default_value = 0.4
    return m
