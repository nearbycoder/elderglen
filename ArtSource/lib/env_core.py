"""Core Blender helpers for the Elderglen environment kit (Blender 4.5, run headless).

Modelling happens directly in Blender space: 1 unit = 1 m, Z up, the asset's front faces -Y,
pivot at the base centre (DESIGN.md 3.2).  A `Builder` collects bmesh parts, each with one
material from env_materials, generates UVs in real-world metres, and builds one mesh object with a
`Col` colour attribute:
  * lit / cutout / emissive parts: ray-traced ambient occlusion x per-part tint
  * foliage parts: wind data (R = sway weight 0 root..1 tip, G = random phase, B = leaf flutter)
Exports follow the contract FBX settings exactly (static: bake_anim=False).
"""
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import env_materials as EM  # noqa: E402

ROOT = EM.ROOT
ENV_OUT = os.path.join(ROOT, "Assets", "Game", "Art", "Environment")
RENDERS = os.path.join(ROOT, "ArtSource", "_renders", "environment")
VENV_PY = os.path.join(ROOT, ".venv", "bin", "python")


def V(*a):
    return Vector(a[0]) if len(a) == 1 else Vector(a)


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# ============================================================================ scene / materials

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.objects, bpy.data.images):
        for b in list(coll):
            coll.remove(b)


def clear_objects(keep=("PreviewCam", "PreviewSun", "PreviewFill", "PreviewGround")):
    for o in list(bpy.data.objects):
        if o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip("#")
    return tuple(_srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def _img(path, colour=True):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None
    im = bpy.data.images.load(full, check_existing=True)
    if not colour:
        im.colorspace_settings.name = "Non-Color"
    return im


def get_material(name):
    """Blender material mirroring the manifest entry (for previews). Named exactly as the manifest."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    s = EM.spec(name)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    tint = hex_lin(s["color"])
    col_attr = nodes.new("ShaderNodeVertexColor")
    col_attr.layer_name = "Col"
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = (*tint, 1)
    alb = _img(s.get("albedo", ""), True) if s.get("albedo") else None
    if alb:
        t = nodes.new("ShaderNodeTexImage")
        t.image = alb
        links.new(t.outputs["Color"], mix.inputs[6])
        if s["shader"] in ("foliage", "cutout"):
            gt = nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = max(0.01, s["alphaClip"])
            links.new(t.outputs["Alpha"], gt.inputs[0])
            links.new(gt.outputs[0], bsdf.inputs["Alpha"])
    else:
        mix.inputs[6].default_value = (1, 1, 1, 1)
    # vertex colour multiplies albedo for lit/cutout (foliage carries wind data instead)
    if s["shader"] in ("lit", "cutout", "character"):
        mix2 = nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.blend_type = "MULTIPLY"
        mix2.inputs["Factor"].default_value = 1.0
        links.new(mix.outputs[2], mix2.inputs[6])
        links.new(col_attr.outputs["Color"], mix2.inputs[7])
        links.new(mix2.outputs[2], bsdf.inputs["Base Color"])
    else:
        links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    rough = 1 - s["smoothness"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = s["metallic"]
    mask = _img(s.get("mask", ""), False) if s.get("mask") else None
    if mask:
        mt = nodes.new("ShaderNodeTexImage")
        mt.image = mask
        # roughness = 1 - A * smoothness
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = s["smoothness"] / 0.3 if s["smoothness"] > 0 else 0
        links.new(mt.outputs["Alpha"], mul.inputs[0])
        inv = nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        inv.use_clamp = True
        links.new(mul.outputs[0], inv.inputs[1])
        links.new(inv.outputs[0], bsdf.inputs["Roughness"])
        if s["metallic"] > 0:
            sep = nodes.new("ShaderNodeSeparateColor")
            links.new(mt.outputs["Color"], sep.inputs[0])
            links.new(sep.outputs[0], bsdf.inputs["Metallic"])
    nrm = _img(s.get("normal", ""), False) if s.get("normal") else None
    if nrm:
        nt_ = nodes.new("ShaderNodeTexImage")
        nt_.image = nrm
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        links.new(nt_.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if s["emissionStrength"] > 0:
        bsdf.inputs["Emission Color"].default_value = (*hex_lin(s["emission"]), 1)
        bsdf.inputs["Emission Strength"].default_value = s["emissionStrength"] * 1.2
    if s["shader"] == "foliage":
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
        bsdf.inputs["Transmission Weight"].default_value = 0.0
    m.use_backface_culling = not s["doubleSided"]
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "DITHERED"
    return m


# ============================================================================ bmesh primitives
# All return a fresh bmesh. UVs are assigned later by Builder.add (box mapping in metres) unless
# the primitive sets them itself (uv="keep").

def bm_box(size, center=(0, 0, 0), bevel=0.0, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=V(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=V(center), verts=bm.verts)
    if bevel > 0:
        b = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    return bm


def bm_cyl(r, h, segs=16, center=(0, 0, 0), r2=None, caps=True, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    if bevel > 0 and caps:
        bm.normal_update()
        rim = [e for e in bm.edges if len(e.link_faces) == 2 and
               (abs(e.link_faces[0].normal.z) > 0.9) != (abs(e.link_faces[1].normal.z) > 0.9)]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, offset_type="OFFSET", segments=2, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, vec=V(center) + V(0, 0, h / 2), verts=bm.verts)
    return bm


def bm_sphere(r, center=(0, 0, 0), scale=(1, 1, 1), subd=3):
    """Icosphere (Blender 4.x: subd 1 = icosahedron, 2 = 42 verts, 3 = 162, 4 = 642)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subd, radius=r)
    bm.transform(Matrix.Translation(V(center)) @ Matrix.Diagonal(V(*scale, 1)))
    return bm


def bm_uvsphere(r, center=(0, 0, 0), scale=(1, 1, 1), segs=16, rings=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    bm.transform(Matrix.Translation(V(center)) @ Matrix.Diagonal(V(*scale, 1)))
    return bm


def smooth_path(points, radii=None, sub=4):
    """Catmull-Rom resample of a polyline (and optional per-point radii): no kinks in roots/limbs."""
    pts = [V(p) for p in points]
    n = len(pts)
    if n < 3:
        return (pts, list(radii)) if radii is not None else pts
    out, rout = [], []
    for i in range(n - 1):
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(n - 1, i + 2)]
        for k in range(sub):
            t = k / sub
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
            if radii is not None:
                rout.append(radii[i] + (radii[i + 1] - radii[i]) * t)
    out.append(pts[-1].copy())
    if radii is not None:
        rout.append(radii[-1])
        return out, rout
    return out


def frames(points, up_ref=None):
    """Rotation-minimising frames along a polyline -> list of (tangent, normal, binormal)."""
    pts = [V(p) for p in points]
    n = len(pts)
    tans = []
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        tans.append(t.normalized())
    ref = V(up_ref) if up_ref is not None else (V(0, 0, 1) if abs(tans[0].z) < 0.9 else V(1, 0, 0))
    nrm = (ref - tans[0] * ref.dot(tans[0])).normalized()
    out = []
    for i in range(n):
        if i > 0:
            q = tans[i - 1].rotation_difference(tans[i])
            nrm = (q @ nrm)
            nrm = (nrm - tans[i] * nrm.dot(tans[i])).normalized()
        out.append((tans[i], nrm, tans[i].cross(nrm)))
    return out


def bm_tube(points, radii, segs=10, cap_start=True, cap_end=True, uv_metres=1.0, rough=0.0, seed=0,
            flat=1.0, twist=0.0, tip_point=False, flat_axis="n", flutes=None, up_ref=None, uv_swap=False):
    """Tube along a polyline with per-point radius. UVs: u around (circumference in metres),
    v along (length in metres), divided by uv_metres. `rough` displaces rings with noise
    (fraction of radius) for organic bark/roots. tip_point closes the end into a point."""
    pts = [V(p) for p in points]
    if not hasattr(radii, "__len__"):
        radii = [radii] * len(pts)
    fr = frames(pts, up_ref)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rings = []
    seed_off = V((seed * 13.17, seed * 7.31, seed * 3.77))
    for i, (p, (t, nrm, bn)) in enumerate(zip(pts, fr)):
        ring = []
        r = radii[i]
        for k in range(segs):
            a = 2 * math.pi * k / segs + twist * i
            if flat_axis == "n":
                d = nrm * math.cos(a) * flat + bn * math.sin(a)
            else:
                d = nrm * math.cos(a) + bn * math.sin(a) * flat
            rr = r
            if flutes:
                fc, fa = flutes[0], flutes[1]
                rr = r * (1 + fa * (abs(math.sin(a * fc / 2 + p.z * 0.15 + seed)) ** 0.6 - 0.5))
            if rough > 0:
                q = p + d * r
                rr = rr * (1 + rough * noise.noise(q * (1.6 / max(0.05, r)) + seed_off))
            ring.append(bm.verts.new(p + d * rr))
        rings.append(ring)
    # cumulative length for v
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    reps = max(1, round(2 * math.pi * (sum(radii) / len(radii)) / uv_metres))  # integer -> no seam
    for i in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            u0 = k / segs * reps
            u1 = (k + 1) / segs * reps
            v0, v1 = L[i] / uv_metres, L[i + 1] / uv_metres
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uvl].uv = (uv[1], uv[0]) if uv_swap else uv
    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        _planar_cap_uv(f, uvl, uv_metres)
    if cap_end:
        if tip_point:
            tip = bm.verts.new(pts[-1] + fr[-1][0] * radii[-1] * 1.5)
            for k in range(segs):
                f = bm.faces.new((rings[-1][k], rings[-1][(k + 1) % segs], tip))
                for loop in f.loops:
                    loop[uvl].uv = (k / segs, L[-1] / uv_metres)
        else:
            f = bm.faces.new(rings[-1])
            _planar_cap_uv(f, uvl, uv_metres)
    bm.normal_update()
    return bm


def _planar_cap_uv(f, uvl, metres):
    n = f.normal if f.normal.length > 0 else V(0, 0, 1)
    c = f.calc_center_median()
    t = (f.verts[0].co - c).normalized() if (f.verts[0].co - c).length > 0 else V(1, 0, 0)
    b = n.cross(t)
    for loop in f.loops:
        d = loop.vert.co - c
        loop[uvl].uv = (d.dot(t) / max(metres, 1e-3), d.dot(b) / max(metres, 1e-3))


def bm_lathe(profile, segs=24, uv_metres=1.0, close_bottom=True, close_top=True, phase=0.0):
    """Revolve [(radius, z), ...] (bottom to top) around Z. UVs: u around in metres, v along profile."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((max(r, 1e-4) * math.cos(2 * math.pi * k / segs + phase),
                                    max(r, 1e-4) * math.sin(2 * math.pi * k / segs + phase), z)) for k in range(segs)])
    L = [0.0]
    for i in range(1, len(profile)):
        L.append(L[-1] + math.hypot(profile[i][0] - profile[i - 1][0], profile[i][1] - profile[i - 1][1]))
    rmax = max(r for r, _ in profile)
    reps = max(1, round(2 * math.pi * rmax / uv_metres))
    for i in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            u0, u1 = k / segs * reps, (k + 1) / segs * reps
            v0, v1 = L[i] / uv_metres, L[i + 1] / uv_metres
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uvl].uv = uv
    if close_bottom and profile[0][0] > 1e-3:
        f = bm.faces.new(list(reversed(rings[0])))
        _planar_cap_uv(f, uvl, uv_metres)
    if close_top and profile[-1][0] > 1e-3:
        f = bm.faces.new(rings[-1])
        _planar_cap_uv(f, uvl, uv_metres)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    return bm


def bm_extrude(outline, z0, z1, bevel=0.0):
    """Prism from a 2D outline [(x, y)...] (CCW) between z0 and z1."""
    bm = bmesh.new()
    bot = [bm.verts.new((x, y, z0)) for x, y in outline]
    top = [bm.verts.new((x, y, z1)) for x, y in outline]
    n = len(outline)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    big = [f for f in bm.faces if len(f.verts) > 4]
    if big:
        bmesh.ops.triangulate(bm, faces=big, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    if bevel > 0:
        bm.normal_update()
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.6]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=2, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
    return bm


def bm_hull(points, bevel=0.0):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(V(p))
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = [g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)]
    if junk:
        bmesh.ops.delete(bm, geom=list(set(junk)), context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET", segments=1,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    return bm


def bm_rock(radius=1.0, seed=0, scale=(1, 1, 1), subd=4, facets=10, facet_depth=0.18, roughness=0.18,
            flat_bottom=True, sink=0.15):
    """Stylised chiselled rock: noisy icosphere cut by random planes (flat facets) -> reads as
    hand-sculpted stone. Pivot at the base centre."""
    rnd = random.Random(seed)
    bm = bm_sphere(1.0, subd=subd)
    off = V((rnd.uniform(-50, 50), rnd.uniform(-50, 50), rnd.uniform(-50, 50)))
    for v in bm.verts:
        d = v.co.normalized()
        n = noise.fractal(d * 1.3 + off, 0.55, 2.2, 4)
        v.co = d * (1 + n * roughness)
    planes = []
    for _ in range(facets):
        nrm = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.8))).normalized()
        planes.append((nrm, 1 - facet_depth * rnd.uniform(0.4, 1.0)))
    for v in bm.verts:
        p = v.co
        for nrm, dist in planes:
            h = p.dot(nrm)
            if h > dist:
                p = p - nrm * (h - dist) * 0.92
        v.co = p
    for v in bm.verts:
        v.co = V((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) * radius
    if flat_bottom:
        zmin = min(v.co.z for v in bm.verts)
        cut = zmin + (max(v.co.z for v in bm.verts) - zmin) * sink
        for v in bm.verts:
            if v.co.z < cut:
                v.co.z = cut - (cut - v.co.z) * 0.15
        zmin = min(v.co.z for v in bm.verts)
        bmesh.ops.translate(bm, vec=V(0, 0, -zmin - (cut - zmin) * 0.6), verts=bm.verts)
    bm.normal_update()
    return bm


def bm_card(center, w, h, rect, normal=(0, -1, 0), up=(0, 0, 1), pivot="bottom", bend=0.0, segs_v=1):
    """Alpha card with atlas UV rect (u0, v0, u1, v1). pivot 'bottom' puts center at the bottom
    edge midpoint. bend curls the top backwards along -normal (m at the top)."""
    nrm = V(normal).normalized()
    upv = (V(up) - nrm * V(up).dot(nrm)).normalized()
    right = upv.cross(nrm).normalized()  # so that (right, up) faces along normal
    c = V(center)
    base = c if pivot == "bottom" else c - upv * h / 2
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rows = []
    for j in range(segs_v + 1):
        t = j / segs_v
        off = -nrm * bend * t * t
        rows.append([bm.verts.new(base + right * (-w / 2) + upv * h * t + off),
                     bm.verts.new(base + right * (w / 2) + upv * h * t + off)])
    u0, v0, u1, v1 = rect
    for j in range(segs_v):
        f = bm.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
        ta, tb = j / segs_v, (j + 1) / segs_v
        for loop, uv in zip(f.loops, ((u0, v0 + (v1 - v0) * ta), (u1, v0 + (v1 - v0) * ta),
                                      (u1, v0 + (v1 - v0) * tb), (u0, v0 + (v1 - v0) * tb))):
            loop[uvl].uv = uv
    bm.normal_update()
    return bm


# ---------------------------------------------------------------------------- deformers

def displace(bm, fn):
    for v in bm.verts:
        v.co = fn(v.co.copy())
    return bm


def noise_displace(bm, amount, scale=1.0, seed=0, along_normal=True, octaves=3):
    off = V((seed * 17.1, seed * 3.3, seed * 9.7))
    bm.normal_update()
    for v in bm.verts:
        n = noise.fractal(v.co * scale + off, 0.6, 2.0, octaves)
        if along_normal:
            v.co += v.normal * n * amount
        else:
            v.co += noise.noise_vector(v.co * scale + off) * amount
    return bm


def transform(bm, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    from mathutils import Euler
    m = Matrix.Translation(V(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal(V(*scale, 1))
    bm.transform(m)
    return bm


def split_faces(bm, pred):
    """Return (rest, selected) bmeshes, splitting faces by pred(face)."""
    a = bm.copy()
    b = bm.copy()
    bm.free()
    a.faces.ensure_lookup_table()
    b.faces.ensure_lookup_table()
    sel = [f.index for f in a.faces if pred(f)]
    ss = set(sel)
    bmesh.ops.delete(a, geom=[a.faces[i] for i in sel], context="FACES")
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.index not in ss], context="FACES")
    return a, b


def planar_uv_disc(bm, center, radius, normal):
    """Map faces onto a 0..1 disc (end grain): centre -> (0.5, 0.5), radius -> 0.47."""
    uvl = bm.loops.layers.uv.verify()
    n = V(normal).normalized()
    t = n.orthogonal().normalized()
    b2 = n.cross(t)
    c = V(center)
    for f in bm.faces:
        for loop in f.loops:
            d = loop.vert.co - c
            loop[uvl].uv = (0.5 + d.dot(t) / radius * 0.47, 0.5 + d.dot(b2) / radius * 0.47)
    return bm


def boolean(bm, cutters, op="DIFFERENCE", solver="EXACT"):
    """Boolean `bm` with a list of cutter bmeshes; returns a new bmesh (cutter faces keep their
    own UVs, so box-UV them first). Consumes the inputs."""
    sc = bpy.context.scene
    me = bpy.data.meshes.new("_bool")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("_bool", me)
    sc.collection.objects.link(ob)
    tmp = []
    for i, cb in enumerate(cutters):
        cme = bpy.data.meshes.new(f"_cut{i}")
        cb.to_mesh(cme)
        cb.free()
        co = bpy.data.objects.new(f"_cut{i}", cme)
        sc.collection.objects.link(co)
        co.hide_render = True
        mod = ob.modifiers.new(f"b{i}", "BOOLEAN")
        mod.operation = op
        mod.solver = solver
        mod.object = co
        tmp.append(co)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    out = bmesh.new()
    out.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    for co in tmp:
        m = co.data
        bpy.data.objects.remove(co, do_unlink=True)
        bpy.data.meshes.remove(m)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    out.normal_update()
    return out


def subdivide(bm, cuts=1):
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    return bm


# ============================================================================ Builder

def box_uv(bm, metres, offset=(0.0, 0.0)):
    uvl = bm.loops.layers.uv.verify()
    bm.normal_update()
    s = 1.0 / max(metres, 1e-4)
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in f.loops:
            p = loop.vert.co
            if ax == 0:
                u, v = (p.y if n.x > 0 else -p.y), p.z
            elif ax == 1:
                u, v = (-p.x if n.y > 0 else p.x), p.z
            else:
                u, v = p.x, (p.y if n.z > 0 else -p.y)
            loop[uvl].uv = (u * s + offset[0], v * s + offset[1])


class Builder:
    """Collects parts into one mesh object.

    add(bm, material, uv='box'|'keep', tint=(r,g,b) or None, wind=None|fn(co)->(r,g,b),
        smooth=True|False|angle_deg)
    """

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.verify()
        self.mats = []
        self.l_tint = self.bm.verts.layers.float_vector.new("tint")
        self.l_wind = self.bm.verts.layers.float_vector.new("wind")
        self.l_mode = self.bm.verts.layers.int.new("cmode")  # 0 AO*tint, 1 wind data, 2 tint only
        self.l_cn = self.bm.verts.layers.float_vector.new("cnor")   # custom normal (0 = keep)
        self.l_sharp = self.bm.edges.layers.int.new("sharp")

    def add(self, part, material, uv="box", tint=None, wind=None, smooth=40.0, ao=True, uv_offset=None,
            moss=None, normal_center=None, normal_blend=0.75, normal_fn=None, moss_exclude=None, max_edge=1.2, moss_fn=None):
        """moss=(threshold, noise_scale, seed[, material]) puts upward-facing faces (normal.z +
        noise > threshold) on the moss material (default M_Moss)."""
        EM.spec(material)  # validate
        if ao and wind is None and max_edge and EM.spec(material)["shader"] in ("lit", "cutout"):
            for _ in range(3):   # give big flat faces enough vertices for per-corner AO
                long_e = list({e for f in part.faces if f.calc_area() > max_edge * max_edge * 0.6
                               for e in f.edges if e.calc_length() > max_edge})
                if not long_e:
                    break
                bmesh.ops.subdivide_edges(part, edges=long_e, cuts=1, use_grid_fill=True)
        if uv == "box":
            off = uv_offset if uv_offset is not None else (random.random(), random.random())
            box_uv(part, EM.metres(material) or 1.0, off)
        if material not in self.mats:
            self.mats.append(material)
        mi = self.mats.index(material)
        part.normal_update()
        moss_mi = None
        if moss:
            mm = moss[3] if len(moss) > 3 else "M_Moss"
            if mm not in self.mats:
                self.mats.append(mm)
            moss_mi = self.mats.index(mm)
            thr, nsc, mseed = moss[0], moss[1], moss[2]
            mamp = moss[4] if len(moss) > 4 else 0.45
            moff = V((mseed * 7.7, mseed * 1.3, mseed * 4.1))
        # sharp edges by angle (or all smooth / all flat)
        for f in part.faces:
            f.material_index = mi
            f.smooth = smooth is not False
            if moss_mi is not None:
                c = f.calc_center_median()
                if moss_exclude is not None and moss_exclude(c):
                    continue
                if moss_fn is not None:
                    if moss_fn(c):
                        f.material_index = moss_mi
                    continue
                if f.normal.z + noise.fractal(c * nsc + moff, 0.5, 2.0, 3) * mamp > thr:
                    f.material_index = moss_mi
        sharp_l = part.edges.layers.int.get("sharp") or part.edges.layers.int.new("sharp")
        for e in part.edges:
            if smooth is False or smooth is True:
                e[sharp_l] = 0
            else:
                e[sharp_l] = 1 if (len(e.link_faces) != 2 or e.calc_face_angle(0) > math.radians(smooth)) else 0
        tl = part.verts.layers.float_vector.get("tint") or part.verts.layers.float_vector.new("tint")
        wl = part.verts.layers.float_vector.get("wind") or part.verts.layers.float_vector.new("wind")
        ml = part.verts.layers.int.get("cmode") or part.verts.layers.int.new("cmode")
        tv = V(tint) if (tint is not None and not callable(tint)) else V((1, 1, 1))
        cl = part.verts.layers.float_vector.get("cnor") or part.verts.layers.float_vector.new("cnor")
        if normal_center is not None or normal_fn is not None:
            for v in part.verts:
                if normal_fn is not None:
                    n = V(normal_fn(v.co.copy()))
                else:
                    n = (v.co - V(normal_center))
                    n = n.normalized() if n.length > 1e-4 else V((0, 0, 1))
                fn = v.link_faces[0].normal if v.link_faces else n
                if fn.dot(n) < 0:      # back-facing side of a double-sided card: mirror
                    pass
                v[cl] = (n * normal_blend + fn * (1 - normal_blend)).normalized()
        for v in part.verts:
            v[tl] = V(tint(v.co)) if callable(tint) else tv
            if wind is not None:
                v[wl] = V(wind(v.co))
                v[ml] = 1
            else:
                v[ml] = 0 if ao else 2
        me = bpy.data.meshes.new("_tmp")
        part.to_mesh(me)
        part.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        return self

    def merge(self, other_bm, material, **kw):
        return self.add(other_bm, material, **kw)

    def build(self, ao=True, ao_dist=1.0, ao_samples=20, ao_strength=1.0, ground=True, occluders=(),
              collection=None):
        bm = self.bm
        big = [f for f in bm.faces if len(f.verts) > 4]
        if big:
            bmesh.ops.triangulate(bm, faces=big, quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.normal_update()
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(get_material(m))
        # sharp edges
        if "sharp" in me.attributes:
            sharp_src = [d.value for d in me.attributes["sharp"].data]
            if "sharp_edge" not in me.attributes:
                me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
            se = me.attributes["sharp_edge"].data
            for i, v in enumerate(sharp_src):
                se[i].value = bool(v)
        ob = bpy.data.objects.new(self.name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
        bake_colors(ob, ao=ao, dist=ao_dist, samples=ao_samples, strength=ao_strength, ground=ground,
                    occluders=occluders)
        if "cnor" in me.attributes:
            cn = me.attributes["cnor"].data
            if any(cn[i].vector.length > 0.5 for i in range(len(me.vertices))):
                loops = [V(c.vector) for c in me.corner_normals]
                for li, loop in enumerate(me.loops):
                    n = cn[loop.vertex_index].vector
                    if n.length > 0.5:
                        loops[li] = V(n)
                me.normals_split_custom_set(loops)
        for a in ("tint", "wind", "cmode", "sharp", "cnor"):
            if a in me.attributes:
                me.attributes.remove(me.attributes[a])
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        return ob


def bake_colors(ob, ao=True, dist=1.0, samples=20, strength=1.0, ground=True, occluders=()):
    """Write the `Col` corner colour attribute: AO*tint for lit corners, wind data for foliage.
    AO is ray-traced per corner around the face normal (cached per vertex + normal), so hard-edged
    kit pieces get clean contact shadows."""
    me = ob.data
    n = len(me.vertices)
    tint = me.attributes["tint"].data if "tint" in me.attributes else None
    wind = me.attributes["wind"].data if "wind" in me.attributes else None
    mode = me.attributes["cmode"].data if "cmode" in me.attributes else None
    corner_ao = {}
    if ao and n:
        bm = bmesh.new()
        bm.from_mesh(me)
        if mode is not None:
            ml = bm.verts.layers.int.get("cmode")
            drop = [f for f in bm.faces if any(v[ml] == 1 for v in f.verts)]
            if drop:
                bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")
        for o in occluders:
            tmp = bmesh.new()
            tmp.from_mesh(o.data)
            tmp.transform(o.matrix_world)
            me2 = bpy.data.meshes.new("_occ")
            tmp.to_mesh(me2)
            bm.from_mesh(me2)
            bpy.data.meshes.remove(me2)
            tmp.free()
        tree = BVHTree.FromBMesh(bm)
        bm.free()
        rnd = random.Random(7)
        dirs = []
        for i in range(samples):
            u1 = (i + rnd.random()) / samples
            u2 = rnd.random()
            r = math.sqrt(u1)
            th = 2 * math.pi * u2
            dirs.append(V((r * math.cos(th), r * math.sin(th), math.sqrt(max(0, 1 - u1)))))
        cache = {}
        verts = me.vertices
        for poly in me.polygons:
            fn = poly.normal
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                if mode is not None and mode[vi].value != 0:
                    continue
                vn = verts[vi].normal
                nrm = (fn * 0.7 + vn * 0.3)
                nrm = nrm.normalized() if nrm.length > 1e-4 else fn
                key = (vi, round(nrm.x, 1), round(nrm.y, 1), round(nrm.z, 1))
                if key in cache:
                    corner_ao[li] = cache[key]
                    continue
                rot = V((0, 0, 1)).rotation_difference(nrm)
                # nudge the origin towards the face centre so rays don't start inside neighbours
                org = verts[vi].co + nrm * 0.006 + (poly.center - verts[vi].co) * 0.02
                hit = 0.0
                for d in dirs:
                    dd = rot @ d
                    loc, _, _, dd_ = tree.ray_cast(org, dd, dist)
                    if loc is not None:
                        hit += 1 - (dd_ / dist) * 0.5
                    elif ground and dd.z < -1e-3:
                        tg = -org.z / dd.z
                        if 0 < tg < dist:
                            hit += 1 - (tg / dist) * 0.5
                a = 1 - (hit / samples) * strength
                val = max(0.28, min(1.0, a)) ** 1.15
                cache[key] = val
                corner_ao[li] = val
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            m = mode[vi].value if mode is not None else 0
            if m == 1:
                w = wind[vi].vector
                ca.data[li].color_srgb = (w[0], w[1], w[2], 1.0)
            else:
                t = tint[vi].vector if tint is not None else (1, 1, 1)
                o = corner_ao.get(li, 1.0) if m == 0 else 1.0
                ca.data[li].color_srgb = (min(1, t[0] * o), min(1, t[1] * o), min(1, t[2] * o), 1.0)
    me.color_attributes.active_color = ca
    me.color_attributes.render_color_index = me.color_attributes.find("Col")


# ============================================================================ wind helpers

def wind_grass(height, phase, flutter=0.3):
    """Wind for a small plant: 0 at the ground, 1 at `height`."""
    def fn(co):
        return (max(0.0, min(1.0, co.z / max(height, 1e-3))) ** 1.2, phase, flutter)
    return fn


def wind_tree(trunk_base, crown_height, radius, phase, flutter=0.8):
    """Wind for leaf cards on a tree: weight grows with height and distance from the trunk axis."""
    def fn(co):
        h = max(0.0, min(1.0, (co.z - trunk_base) / max(crown_height, 1e-3)))
        r = min(1.0, math.hypot(co.x, co.y) / max(radius, 1e-3))
        return (min(1.0, 0.25 + 0.45 * h + 0.35 * r), phase, flutter)
    return fn


# ============================================================================ objects

def socket(name, loc, parent=None, rot=(0, 0, 0)):
    from mathutils import Euler
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.empty_display_size = 0.15
    e.matrix_basis = Matrix.Translation(V(loc)) @ Euler(rot).to_matrix().to_4x4()
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    return e


def collider_from_bm(bm, name="collider"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


def collider_hull(objs_or_points, name="collider", shrink=0.0):
    pts = []
    for o in objs_or_points:
        if isinstance(o, bpy.types.Object):
            pts += [o.matrix_world @ v.co for v in o.data.vertices]
        else:
            pts.append(V(o))
    bm = bm_hull(pts)
    if shrink:
        c = sum((v.co for v in bm.verts), V((0, 0, 0))) / len(bm.verts)
        for v in bm.verts:
            v.co = c + (v.co - c) * (1 - shrink)
    return collider_from_bm(bm, name)


def collider_box(size, center, name="collider", rot=(0, 0, 0)):
    bm = bm_box(size, center)
    if any(rot):
        from mathutils import Euler
        c = V(center)
        bm.transform(Matrix.Translation(c) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Translation(-c))
    return collider_from_bm(bm, name)


def collider_decimate(ob, ratio=0.1, name="collider"):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    c.data.name = name
    bpy.context.scene.collection.objects.link(c)
    c.data.materials.clear()
    for a in list(c.data.color_attributes):
        c.data.color_attributes.remove(a)
    mod = c.modifiers.new("dec", "DECIMATE")
    mod.ratio = ratio
    _apply_modifiers(c)
    c.display_type = "WIRE"
    c.hide_render = True
    return c


def _apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)


def decimated_copy(ob, ratio, name):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name
    bpy.context.scene.collection.objects.link(c)
    mod = c.modifiers.new("dec", "DECIMATE")
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    _apply_modifiers(c)
    c.data.name = name
    return c


def tri_count(objs):
    t = 0
    for o in objs:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            t += len(o.data.loop_triangles)
    return t


# ============================================================================ export

def export_fbx(objs, category, asset_id):
    """Export `objs` (and their children) with the contract settings to
    Assets/Game/Art/Environment/<category>/<asset_id>.fbx. Returns the path."""
    path = os.path.join(ENV_OUT, category, asset_id + ".fbx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    sel = []
    for o in objs:
        sel.append(o)
        sel += list(o.children_recursive)
    for o in sel:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = sel[0]
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True,
        apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
        apply_unit_scale=True, bake_space_transform=False,
        object_types={"ARMATURE", "MESH", "EMPTY"}, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
        primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL",
        bake_anim=False, path_mode="STRIP", use_custom_props=False)
    return path


# ============================================================================ preview rendering

def _engine():
    items = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    return "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in items else "BLENDER_EEVEE"


def setup_studio(ground=True, sun_angle=(52, 0, 35), sky=(0.55, 0.68, 0.85), sky_strength=0.9,
                 sun_strength=3.2, ground_color="#5b6b3a", res=768):
    sc = bpy.context.scene
    sc.render.engine = _engine()
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 48), ("use_shadows", True), ("use_raytracing", True),
                      ("shadow_ray_count", 2), ("use_gtao", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    w = bpy.data.worlds.get("PreviewWorld") or bpy.data.worlds.new("PreviewWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background")
    for n in list(nt.nodes):
        if n.type not in ("BACKGROUND", "OUTPUT_WORLD"):
            nt.nodes.remove(n)
    sky_n = nt.nodes.new("ShaderNodeTexSky")
    try:
        sky_n.sky_type = "NISHITA"
        sky_n.sun_elevation = math.radians(90 - sun_angle[0])
        sky_n.sun_rotation = math.radians(sun_angle[2] + 90)
        sky_n.sun_disc = False
        sky_n.air_density = 1.0
        sky_n.dust_density = 0.4
        sky_n.altitude = 300
    except Exception:
        pass
    nt.links.new(sky_n.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22 * sky_strength
    if not bpy.data.objects.get("PreviewSun"):
        ld = bpy.data.lights.new("PreviewSun", "SUN")
        ld.energy = sun_strength
        ld.color = (1.0, 0.93, 0.82)
        ld.angle = math.radians(2.5)
        so = bpy.data.objects.new("PreviewSun", ld)
        sc.collection.objects.link(so)
        so.rotation_euler = [math.radians(a) for a in sun_angle]
    if ground and not bpy.data.objects.get("PreviewGround"):
        bm = bm_box((400, 400, 0.02), (0, 0, -0.012))
        box_uv(bm, 3.0)
        me = bpy.data.meshes.new("PreviewGround")
        bm.to_mesh(me)
        bm.free()
        g = bpy.data.objects.new("PreviewGround", me)
        sc.collection.objects.link(g)
        gm = bpy.data.materials.get("PreviewGroundMat") or bpy.data.materials.new("PreviewGroundMat")
        gm.use_nodes = True
        b = gm.node_tree.nodes.get("Principled BSDF")
        im = _img("Assets/Game/Art/Textures/terrain/T_TerrainGrass_albedo.png")
        if im:
            t = gm.node_tree.nodes.new("ShaderNodeTexImage")
            t.image = im
            mapn = gm.node_tree.nodes.new("ShaderNodeMapping")
            tcn = gm.node_tree.nodes.new("ShaderNodeTexCoord")
            gm.node_tree.links.new(tcn.outputs["Object"], mapn.inputs["Vector"])
            mapn.inputs["Scale"].default_value = (1 / 3, 1 / 3, 1 / 3)
            gm.node_tree.links.new(mapn.outputs["Vector"], t.inputs["Vector"])
            gm.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = (*hex_lin(ground_color), 1)
        b.inputs["Roughness"].default_value = 0.9
        me.materials.append(gm)
    if not bpy.data.objects.get("PreviewCam"):
        cd = bpy.data.cameras.new("PreviewCam")
        cam = bpy.data.objects.new("PreviewCam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam


def frame_camera(objs, yaw=-35.0, pitch=18.0, fov=32.0, margin=1.12, target=None, dist=None):
    """Point the preview camera at the bounding sphere of `objs` from the front (-Y) quarter."""
    pts = []
    for o in objs:
        if o.type == "MESH" and not o.name.startswith("collider") and not o.name.endswith("_LOD2"):   # impostor cards are hidden
            pts += [o.matrix_world @ V(c) for c in o.bound_box]
    if not pts:
        pts = [V((0, 0, 0))]
    mn = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (mn + mx) / 2 if target is None else V(target)
    ext = mx - mn
    r = max(ext.x, ext.y, ext.z) * 0.5 * 1.15 + (ext.length - max(ext)) * 0.12
    cam = bpy.data.objects["PreviewCam"]
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = max(0.01, r * 0.01)
    cam.data.clip_end = max(500, r * 50)
    d = dist if dist is not None else r / math.tan(math.radians(fov) / 2) * margin
    yr, pr = math.radians(yaw), math.radians(pitch)
    eye = c + V((math.sin(yr) * math.cos(pr), -math.cos(yr) * math.cos(pr), math.sin(pr))) * d
    cam.location = eye
    cam.rotation_euler = (c - eye).to_track_quat("-Z", "Y").to_euler()
    return cam


def render(path, res=None):
    sc = bpy.context.scene
    if res:
        sc.render.resolution_x = sc.render.resolution_y = res
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc.render.filepath = path
    for o in bpy.data.objects:
        if o.name.startswith("collider"):
            o.hide_render = True
    bpy.ops.render.render(write_still=True)
    return path


def preview(objs, category, asset_id, ground=True, **kw):
    frame_camera(objs, **kw)
    g = bpy.data.objects.get("PreviewGround")
    if g is not None:
        g.hide_render = not ground
    out = render(os.path.join(RENDERS, category, asset_id + ".png"))
    if g is not None:
        g.hide_render = False
    return out


def contact_sheet(category, names=None, cell=300, cols=6, out=None):
    folder = os.path.join(RENDERS, category)
    files = sorted(f for f in os.listdir(folder) if f.endswith(".png") and not f.startswith("_"))
    if names:
        files = [n + ".png" for n in names if os.path.exists(os.path.join(folder, n + ".png"))]
    out = out or os.path.join(folder, f"_sheet_{category}.png")
    subprocess.run([VENV_PY, os.path.join(ROOT, "Tools", "textures", "contact.py"), out, str(cell), str(cols)]
                   + [os.path.join(folder, f) for f in files], check=False)
    return out


# ============================================================================ asset registry log

LOG = []


def record(category, asset_id, objs, notes=""):
    """Remember an exported asset (for the progress doc): size, tris, objects."""
    pts = []
    for o in objs:
        for oo in [o] + list(o.children_recursive):
            if oo.type == "MESH" and not oo.name.startswith("collider") and not oo.name.endswith(("_LOD1", "_LOD2")):
                pts += [oo.matrix_world @ V(c) for c in oo.bound_box]
    if pts:
        mn = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        size = mx - mn
    else:
        size = V((0, 0, 0))
    names = []
    for o in objs:
        names += [o.name] + [c.name for c in o.children_recursive]
    lod0 = [o for o in bpy.data.objects if o.name in names and o.type == "MESH" and not o.name.startswith("collider")
            and not o.name.endswith(("_LOD1", "_LOD2"))]
    LOG.append(dict(category=category, id=asset_id, size=[round(size.x, 2), round(size.y, 2), round(size.z, 2)],
                    tris=tri_count(lod0), objects=sorted(names), notes=notes))


def write_log(category):
    import json
    path = os.path.join(ROOT, "ArtSource", "environment", "_logs", f"{category}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = {}
    if os.path.exists(path):
        with open(path) as f:
            old = {e["id"]: e for e in json.load(f)}
    for e in LOG:
        if e["category"] == category:
            old[e["id"]] = e
    with open(path, "w") as f:
        json.dump(sorted(old.values(), key=lambda e: e["id"]), f, indent=1)
    return path


def scale_figure(loc):
    """1.5 m grey capsule (Wren's height) for scale in previews; never exported."""
    bm = bm_tube([V(loc) + V((0, 0, 0.25)), V(loc) + V((0, 0, 1.25))], [0.22, 0.22], segs=12, cap_start=False, cap_end=False)
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.22,
                              matrix=Matrix.Translation(V(loc) + V((0, 0, 1.28))))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=0.22,
                              matrix=Matrix.Translation(V(loc) + V((0, 0, 0.23))))
    me = bpy.data.meshes.new("ScaleFigure")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("ScaleFigure", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.get("ScaleFigureMat") or bpy.data.materials.new("ScaleFigureMat")
    m.use_nodes = True
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.75, 0.3, 0.12, 1)
    me.materials.append(m)
    return ob


def finish_asset(objs, category, asset_id, notes="", render_kw=None, do_render=True, figure=None):
    """Export + record + preview + clear (standard tail of every asset). figure=(x, y) adds a
    1.5 m scale capsule to the preview."""
    export_fbx(objs, category, asset_id)
    record(category, asset_id, objs, notes)
    if do_render:
        for o in bpy.data.objects:
            if o.name.endswith(("_LOD1", "_LOD2")):
                o.hide_render = True
        if figure is not None:
            scale_figure((figure[0], figure[1], 0))
        preview(objs, category, asset_id, **(render_kw or {}))
    clear_objects()
