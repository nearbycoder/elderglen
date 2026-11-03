"""Tree impostors (LOD2): two orthographic bakes of the LOD0 mesh under flat white light (front =
looking +Y, side = looking +X), composed by Tools/textures/impostor_post.py into
T_Impostor_<Id>_{albedo,normal,mask}.png, then two crossed vertical cards (XZ and YZ planes) sized
EXACTLY like the framed region, so the LOD1 -> LOD2 switch keeps the tree's height and width.

    lod2 = bake_impostor(lod0_object, asset_id)   # returns the <Id>_LOD2 mesh object (material M_Impostor_<Id>)

Layout: tall trees get the two views side by side (512 x 1024 cells), wide crowns stacked (1024 x 512).
"""
import os
import subprocess

import bmesh
import bpy

import env_core as C

V = C.V
BAKE_DIR = os.path.join(C.RENDERS, "_impostor")
POST = os.path.join(C.ROOT, "Tools", "textures", "impostor_post.py")


def _bounds(ob):
    pts = [ob.matrix_world @ V(c) for c in ob.bound_box]
    mn = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def bake_impostor(ob, asset_id, N=1024, margin=0.03, samples=32):
    sc = bpy.context.scene
    cam = bpy.data.objects["PreviewCam"]
    mn, mx = _bounds(ob)
    wmax = max(mx.x - mn.x, mx.y - mn.y) * (1 + margin)
    hh = (mx.z - mn.z) * (1 + margin)
    layout = "cols" if hh >= wmax else "rows"
    cell_w, cell_h, aspect = (N // 2, N, 0.5) if layout == "cols" else (N, N // 2, 2.0)
    rw = max(wmax, hh * aspect)             # framed region (metres): same for both views
    rh = rw / aspect
    cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    z0 = mn.z - 0.01
    zc = z0 + rh / 2
    ee = sc.eevee
    saved = dict(res=(sc.render.resolution_x, sc.render.resolution_y), film=sc.render.film_transparent, world=sc.world,
                 vt=sc.view_settings.view_transform, look=sc.view_settings.look,
                 samples=getattr(ee, "taa_render_samples", None), cmode=sc.render.image_settings.color_mode,
                 fmt=sc.render.image_settings.file_format,
                 cam=(cam.data.type, cam.data.ortho_scale, cam.data.clip_start, cam.data.clip_end, cam.location.copy(),
                      cam.rotation_euler.copy()),
                 hidden=[(o, o.hide_render) for o in bpy.data.objects])
    paths = {}
    # pure albedo bake: no specular haze, fully rough, no screen-space occlusion (restored afterwards)
    tweaked = []
    for slot in ob.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        for key in ("Specular IOR Level", "Roughness"):
            if key in bsdf.inputs and not bsdf.inputs[key].is_linked:
                tweaked.append((bsdf, key, bsdf.inputs[key].default_value))
                bsdf.inputs[key].default_value = 0.0 if key == "Specular IOR Level" else 1.0
        rough_links = [l for l in m.node_tree.links if l.to_socket == bsdf.inputs["Roughness"]]
        for l in rough_links:
            tweaked.append((bsdf, "link_rough", l.from_socket))
            m.node_tree.links.remove(l)
            bsdf.inputs["Roughness"].default_value = 1.0
    rt = getattr(ee, "use_raytracing", None)
    try:
        if rt is not None:
            ee.use_raytracing = False
        for o in bpy.data.objects:
            if o.type in ("MESH", "LIGHT") and o is not ob:
                o.hide_render = True
        ob.hide_render = False
        world = bpy.data.worlds.get("ImpostorWorld") or bpy.data.worlds.new("ImpostorWorld")
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (1, 1, 1, 1)
        bg.inputs["Strength"].default_value = 1.0
        sc.world = world
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        if saved["samples"] is not None:
            ee.taa_render_samples = samples
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = max(rw, rh)
        cam.data.clip_start = 1.0
        cam.data.clip_end = 2000.0
        sc.render.resolution_x, sc.render.resolution_y = cell_w, cell_h
        os.makedirs(BAKE_DIR, exist_ok=True)
        for name, loc in (("front", V((cx, cy - 400.0, zc))), ("side", V((cx - 400.0, cy, zc)))):
            tgt = V((cx, cy, zc))
            cam.location = loc
            cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
            p = os.path.join(BAKE_DIR, f"{asset_id}_{name}.png")
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            paths[name] = p
    finally:
        if rt is not None:
            ee.use_raytracing = rt
        for bsdf, key, val in tweaked:
            if key == "link_rough":
                bsdf.id_data.links.new(val, bsdf.inputs["Roughness"])
            else:
                bsdf.inputs[key].default_value = val
        sc.render.resolution_x, sc.render.resolution_y = saved["res"]
        sc.render.film_transparent = saved["film"]
        sc.world = saved["world"]
        sc.view_settings.view_transform = saved["vt"]
        try:
            sc.view_settings.look = saved["look"]
        except TypeError:
            pass
        if saved["samples"] is not None:
            ee.taa_render_samples = saved["samples"]
        sc.render.image_settings.file_format = saved["fmt"]
        sc.render.image_settings.color_mode = saved["cmode"]
        cam.data.type, cam.data.ortho_scale, cam.data.clip_start, cam.data.clip_end, cam.location, cam.rotation_euler = saved["cam"]
        for o, h in saved["hidden"]:
            try:
                o.hide_render = h
            except ReferenceError:
                pass
    subprocess.run([C.VENV_PY, POST, asset_id, layout, paths["front"], paths["side"]], check=True)
    return _cards(asset_id, layout, cx, cy, z0, rw, rh)


def _cards(asset_id, layout, cx, cy, z0, rw, rh):
    """Two crossed vertical cards covering exactly the framed region; UVs pick each view's cell."""
    mat = f"M_Impostor_{asset_id}"
    b = C.Builder(f"{asset_id}_LOD2")
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    if layout == "cols":
        cells = [((0.0, 0.0), (0.5, 1.0)), ((0.5, 0.0), (1.0, 1.0))]
    else:
        cells = [((0.0, 0.5), (1.0, 1.0)), ((0.0, 0.0), (1.0, 0.5))]     # image row 0 (front) = the top half in UV space
    z1 = z0 + rh
    quads = [  # front card (XZ plane): image-right = +X
        [((cx - rw / 2, cy, z0), (0, 0)), ((cx + rw / 2, cy, z0), (1, 0)), ((cx + rw / 2, cy, z1), (1, 1)), ((cx - rw / 2, cy, z1), (0, 1))],
        # side card (YZ plane), baked from -X looking +X: image-right = -Y
        [((cx, cy + rw / 2, z0), (0, 0)), ((cx, cy - rw / 2, z0), (1, 0)), ((cx, cy - rw / 2, z1), (1, 1)), ((cx, cy + rw / 2, z1), (0, 1))]]
    for (u0, v0), (u1, v1) in [cells[0]] + [cells[1]]:
        pass
    for ((u0, v0), (u1, v1)), quad in zip(cells, quads):
        vs = [bm.verts.new(p) for p, _ in quad]
        f = bm.faces.new(vs)
        for loop, (_, (u, v)) in zip(f.loops, quad):
            loop[uvl].uv = (u0 + (u1 - u0) * u, v0 + (v1 - v0) * v)
    bm.normal_update()
    b.add(bm, mat, uv="keep", smooth=True, ao=False, tint=(1, 1, 1),
          normal_fn=lambda co: (co.x - cx, co.y - cy, rh * 0.9), normal_blend=0.85)
    return b.build(ao=False)
