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


def get_attr(obj, name):
    me = obj.data
    a = me.attributes[name]
    v = np.zeros(len(a.data), dtype=np.int32 if a.data_type == "INT" else np.float32)
    a.data.foreach_get("value", v)
    return v


def compute_weights(obj, arm, mode, bones, sigma=0.018, smooth_iters=6):
    v = C.verts_np(obj)
    if mode in ("rigid",) and bones and len(bones) == 1:
        names = [bones[0]]
        W = np.ones((len(v), 1))
        return names, W
    names, W = C.envelope_weights(arm, v, bones=bones, sigma=sigma)
    if mode == "skirt":
        # skirt: hips own most of it; thighs push the lower part (fading in below the hip joints)
        hip_z = arm.data.bones["thigh.L"].head_local.z
        jh = names.index("hips")
        tl = [names.index(n) for n in names if n.startswith("thigh") or n.startswith("shin")]
        k = np.clip((hip_z + 0.02 - v[:, 2]) / 0.22, 0, 1) * 0.5
        W = W / W.sum(1, keepdims=True)
        removed = np.zeros(len(v))
        for j in tl:
            removed += W[:, j] * (1 - k)
            W[:, j] *= k
        W[:, jh] += removed
    elif mode == "rigid":
        # several bones but no blending inside a single piece: nearest owner at the piece centroid
        pass
    if mode != "rigid":
        edges = C.adjacency(obj)
        W = C.normalize_top(W, 6, 0.01)
        W = C.smooth_weights(W, edges, iters=smooth_iters, lam=0.5)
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
