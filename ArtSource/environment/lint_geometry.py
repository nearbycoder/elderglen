"""Geometry lint for the exported environment FBX (polish-pass QA).

    blender -b -P ArtSource/environment/lint_geometry.py -- [Category|AssetId ...]

Per render mesh, splits the mesh into connected parts (every generator part is its own island) and
reports:
  * inverted   closed parts whose signed volume is negative (normals point inwards)
  * floating   solid parts that touch nothing: no other part within 3 cm and not reaching the ground
  * zfight     coplanar, same-facing faces of different parts within 1.5 mm of each other
  * bounds     dungeon walls / arches / pillars: x outside +-2.0 m or top above 6.0 m
Foliage / cutout cards are ignored for floating and z-fighting (they are meant to be loose).
Writes ArtSource/environment/_logs/lint.md.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

LOGS = os.path.join(C.ROOT, "ArtSource", "environment", "_logs")
LOOSE_OK = {"foliage", "cutout"}
WALLS = ("Dng_Wall", "Dng_Arch", "Dng_Corner", "Dng_Pillar")
FLOAT_OK = ("Pickups",)          # pickups float by design


def islands(bm):
    seen = set()
    out = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        out.append(comp)
    return out


def lint_object(ob, cat, aid):
    issues = []
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(ob.matrix_world)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    mats = [s.material.name.split(".")[0] if s.material else "" for s in ob.material_slots]

    def shader(f):
        m = mats[f.material_index] if f.material_index < len(mats) else ""
        m = m.replace("_imp_", "")
        return EM.MATERIALS[m][0]["shader"] if m in EM.MATERIALS else "lit"

    comps = islands(bm)
    solid = [c for c in comps if shader(c[0]) not in LOOSE_OK]
    part_of = {}
    for i, c in enumerate(comps):
        for f in c:
            part_of[f.index] = i
    # inverted closed parts
    inv = 0
    for c in solid:
        closed = all(len(e.link_faces) == 2 for f in c for e in f.edges)
        if not closed or len(c) < 4:
            continue
        vol = 0.0
        for f in c:
            vs = [v.co for v in f.verts]
            for k in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[k].cross(vs[k + 1])) / 6
        if vol < -1e-6:
            inv += 1
            ctr = sum((v.co for f in c for v in f.verts), Vector()) / sum(len(f.verts) for f in c)
            if inv <= 3:
                issues.append(f"inverted part ({len(c)} faces) near ({ctr.x:.2f}, {ctr.y:.2f}, {ctr.z:.2f})")
    if inv > 3:
        issues.append(f"... {inv} inverted parts in total")
    # floating + z-fight: BVH over all solid faces, tagged by part
    solid_faces = [f for c in solid for f in c]
    if solid_faces and cat not in FLOAT_OK and len(solid) > 1:
        verts = [v.co.copy() for v in bm.verts]
        polys = [[v.index for v in f.verts] for f in solid_faces]
        tree = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
        idx_part = [part_of[f.index] for f in solid_faces]
        fl = 0
        for ci, c in enumerate(solid):
            pid = part_of[c[0].index]
            vs = {v for f in c for v in f.verts}
            if min(v.co.z for v in vs) < 0.03:
                continue
            touching = False
            for v in list(vs)[:: max(1, len(vs) // 60)]:
                for (loc, nrm, fi, dist) in tree.find_nearest_range(v.co, 0.03):
                    if idx_part[fi] != pid:
                        touching = True
                        break
                if touching:
                    break
            if not touching:
                # slower exact pass over all verts and face centres
                for q in [v.co for v in vs] + [f.calc_center_median() for f in c]:
                    if any(idx_part[fi] != pid for (_, _, fi, _) in tree.find_nearest_range(q, 0.03)):
                        touching = True
                        break
            if not touching:
                # parts that pass THROUGH another part (stubs, pegs) intersect it
                ptree = BVHTree.FromPolygons(verts, [[v.index for v in f.verts] for f in c], epsilon=0.0)
                touching = any(idx_part[j] != pid for (_, j) in ptree.overlap(tree))
            if not touching:
                fl += 1
                ctr = sum((v.co for v in vs), Vector()) / len(vs)
                if fl <= 4:
                    issues.append(f"floating part ({len(c)} faces) near ({ctr.x:.2f}, {ctr.y:.2f}, {ctr.z:.2f})")
        if fl > 4:
            issues.append(f"... {fl} floating parts in total")
        zf = 0
        zpos = None
        for k, f in enumerate(solid_faces):
            if f.calc_area() < 0.01:
                continue
            c = f.calc_center_median()
            for (loc, nrm, fi, dist) in tree.find_nearest_range(c, 0.0015):
                if idx_part[fi] != idx_part[k] and nrm.dot(f.normal) > 0.995:
                    zf += 1
                    zpos = c
                    break
        if zf:
            issues.append(f"z-fight: {zf} faces coplanar with another part (e.g. ({zpos.x:.2f}, {zpos.y:.2f}, {zpos.z:.2f}))")
    if aid.startswith(WALLS):
        xs = [v.co.x for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        if aid.startswith("Dng_Wall") or aid.startswith("Dng_Arch"):
            if min(xs) < -2.0005 or max(xs) > 2.0005:
                issues.append(f"x extent {min(xs):.3f}..{max(xs):.3f} (must stay within +-2.0)")
        if aid != "Dng_Wall_Low" and max(zs) > 6.0005:
            issues.append(f"top {max(zs):.3f} > 6.0")
        if aid != "Dng_Wall_Low" and not aid.startswith("Dng_Pillar"):
            top = [f for f in bm.faces if f.normal.z > 0.99 and all(abs(v.co.z - 6.0) < 1e-3 for v in f.verts)]
            area = sum(f.calc_area() for f in top)
            issues.append(f"(info) flat cap area at z=6.0: {area:.2f} m2")
    bm.free()
    return issues


def main():
    a = C.args()
    files = sorted(glob.glob(os.path.join(C.ENV_OUT, "*", "*.fbx")))
    if a:
        files = [f for f in files if os.path.basename(os.path.dirname(f)) in a or os.path.splitext(os.path.basename(f))[0] in a]
    rows = []
    for path in files:
        cat = os.path.basename(os.path.dirname(path))
        aid = os.path.splitext(os.path.basename(path))[0]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=path)
        res = []
        for ob in bpy.data.objects:
            if ob.type != "MESH" or ob.name.startswith("collider") or ob.name.split(".")[0].endswith(("_LOD1", "_LOD2")):
                continue
            for i in lint_object(ob, cat, aid):
                res.append(f"{ob.name}: {i}")
        rows.append((cat, aid, res))
        print("LINT", aid, "; ".join(res) or "OK", flush=True)
    out = os.path.join(LOGS, "lint.md" if not a else "lint_partial.md")
    with open(out, "w") as f:
        bad = sum(1 for r in rows if any("(info)" not in x for x in r[2]))
        f.write(f"# Geometry lint ({len(rows)} files, {bad} with findings)\n\n| Category | Id | Findings |\n|---|---|---|\n")
        for cat, aid, res in rows:
            f.write(f"| {cat} | {aid} | {'<br>'.join(res) or 'OK'} |\n")
    print("LINT ->", out)


if __name__ == "__main__":
    main()
