"""Shared build pipeline for skinned characters (humanoids and creatures)."""
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)
import char_bake as B  # noqa: E402
import char_core as C  # noqa: E402
import char_render as R  # noqa: E402


def log(*a):
    print("[char]", *a, flush=True)


def snapshot_follow_source(o, arm):
    """Skin a copy of the body part as it was before hidden faces were removed; garments in
    'follow'/'skirt' mode copy their weights from it."""
    FOLLOW_SRC.clear()
    names, W = compute_weights(o, arm, "env", None)
    FOLLOW_SRC.update(verts=[tuple(x) for x in C.verts_np(o)], names=list(names), W=W)


def delete_hidden(objs_by_name, hide):
    """Delete faces of object `name` whose centre is inside `field` by more than |margin|."""
    for name, field, margin in hide:
        o = objs_by_name.get(name)
        if o is None:
            continue
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        cents = np.array([tuple(f.calc_center_median()) for f in bm.faces])
        # require all verts inside too, so edges along the cover border stay
        vco = np.array([tuple(v.co) for v in bm.verts])
        dv = field(vco)
        bm.verts.ensure_lookup_table()
        dead = []
        dc = field(cents)
        for i, f in enumerate(bm.faces):
            if dc[i] < margin and all(dv[v.index] < margin * 0.5 for v in f.verts):
                dead.append(f)
        far = sum(1 for f in dead if abs(f.calc_center_median().x) > 0.2)
        print("[char] hide rule", name, margin, "dead", len(dead), "far-x", far)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(me)
        bm.free()
        log("hidden faces removed", name, len(dead))


def set_attr(obj, name, value, kind="INT", domain="POINT"):
    me = obj.data
    if name in me.attributes:
        me.attributes.remove(me.attributes[name])
    a = me.attributes.new(name, kind, domain)
    n = len(a.data)
    if kind == "INT":
        a.data.foreach_set("value", np.full(n, int(value), dtype=np.int32))
    else:
        a.data.foreach_set("value", np.full(n, float(value), dtype=np.float32))


def store_debug_parts(body, part_ids, names):
    """Debug-only (after export): per-vertex part index + part names, used by anim_audit.py."""
    me = body.data
    if "dbg_part" in me.attributes:
        me.attributes.remove(me.attributes["dbg_part"])
    a = me.attributes.new("dbg_part", "INT", "POINT")
    a.data.foreach_set("value", np.asarray(part_ids, dtype=np.int32))
    body["part_names"] = list(names)


def get_attr(obj, name):
    me = obj.data
    a = me.attributes[name]
    v = np.zeros(len(a.data), dtype=np.int32 if a.data_type == "INT" else np.float32)
    a.data.foreach_get("value", v)
    return v


FOLLOW_SRC = {}     # "verts", "names", "W": weights of the full (un-hidden) body surface, set by the builders


def follow_weights(v, k=4):
    """Copy weights from the nearest points of the full body surface (garments and accessories that
    lie on the body move exactly like the skin under them)."""
    from mathutils import kdtree
    src = FOLLOW_SRC
    if "kd" not in src:
        kd = kdtree.KDTree(len(src["verts"]))
        for i, p in enumerate(src["verts"]):
            kd.insert(p, i)
        kd.balance()
        src["kd"] = kd
    kd = src["kd"]
    W = np.zeros((len(v), len(src["names"])))
    for i, p in enumerate(v):
        hits = kd.find_n(p, k)
        ws = np.array([1.0 / (h[2] + 0.004) for h in hits])
        idx = [h[1] for h in hits]
        W[i] = (src["W"][idx] * ws[:, None]).sum(0) / ws.sum()
    return list(src["names"]), W


def skirt_weights(v, arm, names, W, kmax=0.8):
    """Skirts/robes below the hips: each half follows its own thigh (more towards the hem, the centre
    line shared by both), the rest stays on the hips. No shin influence (the hem never folds back)."""
    hip_z = arm.data.bones["thigh.L"].head_local.z
    hx = abs(arm.data.bones["thigh.L"].head_local.x)
    W = W / np.maximum(W.sum(1, keepdims=True), 1e-12)
    for n in ("hips", "thigh.L", "thigh.R"):
        if n not in names:
            names = names + [n]
            W = np.concatenate([W, np.zeros((len(v), 1))], 1)
    jh, jl, jr = names.index("hips"), names.index("thigh.L"), names.index("thigh.R")
    below = np.clip((hip_z + 0.01 - v[:, 2]) / 0.06, 0, 1)            # 0 above the hips -> 1 below
    depth = np.clip((hip_z - v[:, 2]) / 0.3, 0, 1)
    k = kmax * (0.35 + 0.65 * depth ** 0.7) * below
    side = 1 / (1 + np.exp(-v[:, 0] / (0.35 * hx)))                     # 1 on the left (+X), 0 right
    leg = np.zeros_like(W)
    leg[:, jl] = side * k
    leg[:, jr] = (1 - side) * k
    leg[:, jh] = 1 - k
    # long skirts/robes: below the knee part of each leg's share moves with the shin, so the hem goes
    # with the lower leg instead of letting the shin and foot swing back through it
    knee_z = arm.data.bones["shin.L"].head_local.z
    sh = np.clip((knee_z + 0.02 - v[:, 2]) / 0.3, 0, 1) * 0.45
    if np.any(sh > 0):
        for n in ("shin.L", "shin.R"):
            if n not in names:
                names = names + [n]
                W = np.concatenate([W, np.zeros((len(v), 1))], 1)
                leg = np.concatenate([leg, np.zeros((len(v), 1))], 1)
        jsl, jsr = names.index("shin.L"), names.index("shin.R")
        leg[:, jsl] = leg[:, jl] * sh
        leg[:, jsr] = leg[:, jr] * sh
        leg[:, jl] *= 1 - sh
        leg[:, jr] *= 1 - sh
    return names, W * (1 - below[:, None]) + leg * below[:, None]


def compute_weights(obj, arm, mode, bones, sigma=0.018, smooth_iters=6):
    v = C.verts_np(obj)
    if mode in ("rigid",) and bones and len(bones) == 1:
        names = [bones[0]]
        W = np.ones((len(v), 1))
        return names, W
    base = mode.split(":")[0]
    if base == "spider_body":
        # cephalothorax rigid on `body`, abdomen on `abdomen`, a short blend across the waist (the leg
        # roots are all on the cephalothorax, so the swaying abdomen never sweeps across them)
        ab = arm.data.bones["abdomen"]
        L = (ab.tail_local - ab.head_local).length
        y0 = ab.head_local.y + 0.12 * L
        t = np.clip((v[:, 1] - y0) / (0.22 * L), 0, 1)
        t = t * t * (3 - 2 * t)
        W = np.stack([1 - t, t], 1)
        return ["body", "abdomen"], W
    if base in ("follow", "skirt") and FOLLOW_SRC:
        names, W = follow_weights(v)
    else:
        names, W = C.envelope_weights(arm, v, bones=bones, sigma=sigma)
    if base == "skirt":
        kmax = float(mode.split(":")[1]) if ":" in mode else 0.8
        names, W = skirt_weights(v, arm, list(names), W, kmax)
    if mode != "rigid":
        edges = C.adjacency(obj)
        W = C.normalize_top(W, 6, 0.01)
        W = C.smooth_weights(W, edges, iters=smooth_iters if base != "follow" else 2, lam=0.5)
    W = C.normalize_top(W, 4, 0.03)
    return names, W


def merge_weights(obj, names, W):
    C.assign_weights(obj, names, W)


def flat_preview_materials(obj, specs):
    for slot in obj.material_slots:
        m = slot.material
        rn = m.name[2:] if m and m.name.startswith("R_") else None
        if rn and rn in specs:
            col = specs[rn].get("base", "#888888")
            m.use_nodes = True
            bs = m.node_tree.nodes.get("Principled BSDF")
            if bs:
                bs.inputs["Base Color"].default_value = (*C.srgb(col), 1)
                bs.inputs["Roughness"].default_value = specs[rn].get("rough", 0.6)
                bs.inputs["Metallic"].default_value = specs[rn].get("metal", 0.0)


def turnaround(cid, objs, tag, height=1.5, center_z=None, extra_views=True, dist=None, face_target=None):
    cam = R.setup(res=(520, 760))
    cz = center_z if center_z is not None else height * 0.5
    d = dist or height * 2.15
    paths = []
    for yaw in (0, 45, 90, 180):
        R.aim(cam, (0, 0, cz), yaw, 6, d, lens=50)
        paths.append(R.render(os.path.join(C.RENDER_OUT, f"_tmp_{cid}_{yaw}.png")))
    R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_{tag}_turn.png"), 4)
    if face_target is not None:
        cam = R.setup(res=(640, 640))
        paths = []
        for yaw in (0, 35, 90):
            R.aim(cam, face_target, yaw, 4, 0.75, lens=85)
            paths.append(R.render(os.path.join(C.RENDER_OUT, f"_tmp_{cid}_f{yaw}.png")))
        R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_{tag}_face.png"), 3)
