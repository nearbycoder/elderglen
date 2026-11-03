"""Core Blender helpers for Elderglen characters: field -> mesh with material regions, decimation,
joining, armature building, envelope skin weights, shape keys, FBX export.

Conventions (DESIGN.md 3.2/3.3): Blender space, 1 unit = 1 m, Z up, the character faces -Y, left
side of the character is +X (`.L`). Feet on Z = 0.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import char_sdf as S  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CHAR_OUT = os.path.join(REPO, "Assets", "Game", "Art", "Characters")
PROP_OUT = os.path.join(CHAR_OUT, "Props")
TEX_OUT = os.path.join(REPO, "Assets", "Game", "Art", "Textures", "characters")
RENDER_OUT = os.path.join(REPO, "ArtSource", "_renders", "characters")
MANIFEST = os.path.join(REPO, "ArtSource", "materials", "characters.json")


def args_after_dashes():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def activate(obj):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


# ----------------------------------------------------------------------------- materials (preview)

def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def flat_material(name, hexstr, rough=0.6, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*srgb(hexstr), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*srgb(hexstr), 1)
    return m


# ----------------------------------------------------------------------------- meshing

KEEP_HIGH = False   # keep a copy of each part before decimation (for normal-map baking)


class Part:
    """A mesh part: a field, its sampling box, region fields (name, field) checked in order (first
    hit wins, the part's own `region` otherwise), and skinning hints."""

    def __init__(self, name, field, bmin, bmax, region, step=0.003, regions=(), tris=None,
                 bones=None, weight_mode="env", smooth=0, sym=None):
        self.name, self.field, self.bmin, self.bmax = name, field, bmin, bmax
        self.region, self.step, self.regions, self.tris = region, step, list(regions), tris
        self.bones = bones            # restrict skinning to these bones (None = all deform bones)
        self.weight_mode = weight_mode
        self.smooth = smooth
        self.sym = sym


def mesh_object(name, verts, faces, region_names, face_region, materials):
    """Create a mesh object; `materials` is the ordered list of region names (material slots)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts).tolist(), [], np.asarray(faces).tolist())
    me.update()
    for rn in materials:
        me.materials.append(bpy.data.materials.get("R_" + rn) or bpy.data.materials.new("R_" + rn))
    idx = np.array([materials.index(region_names[i]) for i in face_region], dtype=np.int32)
    me.polygons.foreach_set("material_index", idx)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    obj = bpy.data.objects.new(name, me)
    link(obj)
    return obj


def clean_regions(faces, fr, iters=3):
    """Majority filter on face regions: a face whose region none of its edge neighbours share takes
    the neighbours' most common region (removes the one-face specks along region borders)."""
    faces = np.asarray(faces)
    n, k = faces.shape
    e = np.stack([faces, np.roll(faces, -1, axis=1)], -1).reshape(-1, 2)
    e = np.sort(e, 1)
    fid = np.repeat(np.arange(n), k)
    key = e[:, 0].astype(np.int64) * (faces.max() + 1) + e[:, 1]
    order = np.argsort(key)
    ks, fs = key[order], fid[order]
    same = ks[1:] == ks[:-1]
    a, b = fs[:-1][same], fs[1:][same]
    nb = [[] for _ in range(n)]
    for x, y in zip(a.tolist(), b.tolist()):
        nb[x].append(y)
        nb[y].append(x)
    fr = fr.copy()
    for _ in range(iters):
        changed = 0
        new = fr.copy()
        for i in range(n):
            if not nb[i]:
                continue
            rs = fr[nb[i]]
            if not np.any(rs == fr[i]):
                vals, cnt = np.unique(rs, return_counts=True)
                if cnt.max() >= 2:
                    new[i] = vals[cnt.argmax()]
                    changed += 1
        fr = new
        if not changed:
            break
    return fr


def build_part(part, materials):
    v, q = S.polygonise(part.field, part.bmin, part.bmax, step=part.step)
    names = [part.region] + [r[0] for r in part.regions]
    cents = v[q].mean(axis=1)
    fr = np.zeros(len(q), dtype=np.int32)
    for i in range(len(part.regions) - 1, -1, -1):
        fr[part.regions[i][1](cents) < 0] = i + 1
    for n in names:
        if n not in materials:
            materials.append(n)
    if len(part.regions):
        fr = clean_regions(q, fr)
    obj = mesh_object(part.name, v, q, names, fr, materials)
    if part.smooth:
        m = obj.modifiers.new("smooth", "SMOOTH")
        m.factor, m.iterations = 0.5, part.smooth
        apply_modifiers(obj)
    if KEEP_HIGH:
        hi = obj.copy()
        hi.data = obj.data.copy()
        hi.name = part.name + "_hi"
        link(hi)
        obj["hi"] = hi.name
    if part.tris:
        sym = part.sym
        if sym is None:   # symmetric if the mesh mirrors onto itself in X
            vv = verts_np(obj)
            sym = abs(vv[:, 0].min() + vv[:, 0].max()) < part.step * 3 and abs(vv[:, 0].mean()) < part.step
        decimate(obj, part.tris, symmetric=False)
    fix_normals(obj)
    vv = verts_np(obj)
    print("[char] part", part.name, len(obj.data.polygons), "z", round(float(vv[:, 2].min()), 3), round(float(vv[:, 2].max()), 3))
    obj["weight_mode"] = part.weight_mode
    if part.bones:
        obj["bones"] = ",".join(part.bones)
    return obj


def fix_normals(obj):
    """Make face winding consistent and outward (decimation can flip a few faces; Unity culls
    back faces, so flipped faces would show as holes)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def apply_modifiers(obj):
    activate(obj)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def decimate(obj, target_tris, symmetric=True, keep_borders=True):
    """Collapse-decimate to about target_tris, keeping material borders crisp."""
    cur = tri_count(obj)
    if cur <= target_tris:
        return
    me = obj.data
    if keep_borders and len(me.materials) > 1:
        mi = np.zeros(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", mi)
        vmin = np.full(len(me.vertices), 1 << 30)
        vmax = np.full(len(me.vertices), -1)
        for p, m in zip(me.polygons, mi):
            for vi in p.vertices:
                if m < vmin[vi]:
                    vmin[vi] = m
                if m > vmax[vi]:
                    vmax[vi] = m
        free = np.nonzero(vmin == vmax)[0]
        border = np.nonzero(vmin != vmax)[0]
        vg = obj.vertex_groups.new(name="_free")
        vg.add(free.tolist(), 1.0, "REPLACE")
        vg.add(border.tolist(), 0.15, "REPLACE")
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = target_tris / cur
    mod.use_symmetry = symmetric
    mod.symmetry_axis = "X"
    if keep_borders and len(me.materials) > 1:
        mod.vertex_group = "_free"
        mod.vertex_group_factor = 1.0
    apply_modifiers(obj)
    vg = obj.vertex_groups.get("_free")
    if vg:
        obj.vertex_groups.remove(vg)


def join(objs, name):
    activate(objs[0])
    for o in objs[1:]:
        o.select_set(True)
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    return o


def verts_np(obj):
    me = obj.data
    v = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def set_verts(obj, v):
    obj.data.vertices.foreach_set("co", np.asarray(v, dtype=np.float64).ravel())
    obj.data.update()


def poly_mesh(name, verts, faces, region, materials, smooth=True):
    """Explicit (non-SDF) mesh part in one region."""
    if region not in materials:
        materials.append(region)
    obj = mesh_object(name, verts, faces, [region], [0] * len(faces), materials)
    for p in obj.data.polygons:
        p.use_smooth = smooth
    return obj


def bm_to_object(name, bm, region, materials, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if region not in materials:
        materials.append(region)
    for rn in materials:
        me.materials.append(bpy.data.materials.get("R_" + rn) or bpy.data.materials.new("R_" + rn))
    idx = materials.index(region)
    for p in me.polygons:
        p.material_index = idx
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, me)
    link(obj)
    return obj


def uv_sphere(name, center, radius, region, materials, seg=24, rings=16, scale=(1, 1, 1), rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=radius)
    m = Matrix.Diagonal((*scale, 1))
    if rot is not None:
        m = Matrix(S.rot_matrix(*rot).tolist()).to_4x4() @ m
    bm.transform(Matrix.Translation(Vector(center)) @ m)
    return bm_to_object(name, bm, region, materials)


def unify_materials(objs, materials):
    """After joining, make every object's material slots follow `materials` order."""
    for o in objs:
        me = o.data
        old = [m.name[2:] if m else None for m in me.materials]
        mi = np.zeros(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("material_index", mi)
        remap = np.array([materials.index(n) for n in old], dtype=np.int32)
        me.materials.clear()
        for rn in materials:
            me.materials.append(bpy.data.materials.get("R_" + rn) or bpy.data.materials.new("R_" + rn))
        me.polygons.foreach_set("material_index", remap[mi])
        me.update()


# ----------------------------------------------------------------------------- armature

class BoneSpec:
    def __init__(self, name, head, tail, parent=None, z=(0, -1, 0), deform=True, env=None):
        self.name, self.head, self.tail, self.parent = name, Vector(head), Vector(tail), parent
        self.z = Vector(z)
        self.deform = deform
        self.env = env            # (radius_head, radius_tail) envelope for skin weights


def mirror_name(n):
    if n.endswith(".L"):
        return n[:-2] + ".R"
    if n.endswith(".R"):
        return n[:-2] + ".L"
    return n


def mirror_specs(specs):
    """Add .R copies of every .L bone, mirrored in X (rolls mirrored so poses flip as (x,-y,-z))."""
    out = list(specs)
    for b in specs:
        if b.name.endswith(".L"):
            mv = lambda v: Vector((-v.x, v.y, v.z))
            out.append(BoneSpec(mirror_name(b.name), mv(b.head), mv(b.tail),
                                mirror_name(b.parent) if b.parent else None, mv(b.z), b.deform, b.env))
    return out


def build_armature(specs, name="Armature"):
    arm = bpy.data.armatures.new(name)
    arm.display_type = "OCTAHEDRAL"
    obj = bpy.data.objects.new(name, arm)
    link(obj)
    activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for b in specs:
        e = arm.edit_bones.new(b.name)
        e.head, e.tail = b.head, b.tail
        e.use_deform = b.deform
        eb[b.name] = e
    for b in specs:
        e = eb[b.name]
        if b.parent:
            e.parent = eb[b.parent]
            e.use_connect = False
        y = (b.tail - b.head).normalized()
        z = b.z - y * b.z.dot(y)
        if z.length < 1e-6:
            z = Vector((0, -1, 0)) - y * y.y * -1
        e.align_roll(z.normalized())
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.pose_position = "POSE"
    obj["bone_env"] = {b.name: list(b.env) for b in specs if b.env}
    return obj


# ----------------------------------------------------------------------------- skin weights

def _seg_dist(p, a, b, ra, rb):
    ba = b - a
    l2 = max(float(ba @ ba), 1e-12)
    t = np.clip(((p - a) @ ba) / l2, 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ba, axis=1) - (ra + (rb - ra) * t)


def adjacency(obj):
    me = obj.data
    e = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def smooth_weights(W, edges, iters=4, lam=0.5, nverts=None):
    n = W.shape[0]
    deg = np.zeros(n)
    np.add.at(deg, edges[:, 0], 1)
    np.add.at(deg, edges[:, 1], 1)
    deg = np.maximum(deg, 1)
    for _ in range(iters):
        acc = np.zeros_like(W)
        np.add.at(acc, edges[:, 0], W[edges[:, 1]])
        np.add.at(acc, edges[:, 1], W[edges[:, 0]])
        W = W * (1 - lam) + lam * acc / deg[:, None]
    return W


def envelope_weights(arm, verts, bones=None, sigma=0.018, max_inf=4, min_w=0.04):
    """Soft-min ownership of each vertex by the deform bones' envelope capsules.
    Returns (bone names, W (V, B))."""
    env = arm["bone_env"]
    names = [b.name for b in arm.data.bones if b.use_deform and b.name in env and (bones is None or b.name in bones)]
    D = np.zeros((len(verts), len(names)))
    for j, n in enumerate(names):
        bb = arm.data.bones[n]
        a = np.array(bb.head_local)
        b = np.array(bb.tail_local)
        ra, rb = env[n][:2]
        D[:, j] = _seg_dist(verts, a, b, ra, rb)
    dmin = D.min(1, keepdims=True)
    W = np.exp(-(D - dmin) / sigma)
    return names, W


def normalize_top(W, max_inf=4, min_w=0.04):
    W = W / np.maximum(W.sum(1, keepdims=True), 1e-12)
    if W.shape[1] > max_inf:
        kth = np.partition(W, -max_inf, axis=1)[:, -max_inf][:, None]
        W = np.where(W >= kth, W, 0)
    W = np.where(W >= min_w, W, 0)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


def assign_weights(obj, names, W):
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    for j, n in enumerate(names):
        vg = obj.vertex_groups.new(name=n)
        nz = np.nonzero(W[:, j] > 0)[0]
        for w in np.unique(np.round(W[nz, j], 3)):
            ids = nz[np.round(W[nz, j], 3) == w]
            vg.add(ids.tolist(), float(w), "REPLACE")


def bind(obj, arm):
    obj.parent = arm
    m = obj.modifiers.new("Armature", "ARMATURE")
    m.object = arm
    m.use_vertex_groups = True


# ----------------------------------------------------------------------------- shape keys

def add_shape_key(obj, name, delta):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    k = obj.shape_key_add(name=name, from_mix=False)
    base = verts_np(obj)
    k.data.foreach_set("co", (base + delta).ravel())
    return k


# ----------------------------------------------------------------------------- export

def ensure_white_col(obj):
    me = obj.data
    if "Col" not in me.color_attributes:
        a = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        cols = np.ones(len(me.loops) * 4, dtype=np.float32)
        a.data.foreach_set("color", cols)


def export_fbx(path, objs, anim=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
        apply_unit_scale=True, bake_space_transform=False,
        object_types={"ARMATURE", "MESH", "EMPTY"}, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
        primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL",
        bake_anim=anim, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
        path_mode="STRIP", use_custom_props=False)
    print("EXPORTED", path)


def apply_transforms(obj):
    activate(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
