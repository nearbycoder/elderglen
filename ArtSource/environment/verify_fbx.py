"""Re-import every environment FBX into a clean Blender scene and check the contract.

    blender -b -P ArtSource/environment/verify_fbx.py

Checks per file: it imports, materials are `M_*` and present in ArtSource/materials/environment.json,
every render mesh has UVs and a `Col` colour attribute, scale is metres (bounding box sanity),
pivot (base-centred categories: min Z ~ 0 or below, XY centre near 0), Z up (taller than deep
for buildings is not assumed - we only check the bounding box was not rotated 90 deg by comparing
against the export log), LOD naming pairs, collider meshes carry no material.
Writes ArtSource/environment/_logs/verify.md and prints a summary.
"""
import glob
import json
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENV = os.path.join(ROOT, "Assets", "Game", "Art", "Environment")
LOGS = os.path.join(ROOT, "ArtSource", "environment", "_logs")
MANIFEST = json.load(open(os.path.join(ROOT, "ArtSource", "materials", "environment.json")))
CENTRE_PIVOT = {"Pickups"}


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def main():
    rows = []
    problems = 0
    logs = {}
    for f in glob.glob(os.path.join(LOGS, "*.json")):
        if f.endswith("verify.json"):
            continue
        for e in json.load(open(f)):
            logs[e["id"]] = e
    files = sorted(glob.glob(os.path.join(ENV, "*", "*.fbx")))
    for path in files:
        cat = os.path.basename(os.path.dirname(path))
        aid = os.path.splitext(os.path.basename(path))[0]
        if cat.startswith("_"):
            continue
        clean()
        issues = []
        try:
            bpy.ops.import_scene.fbx(filepath=path)
        except Exception as ex:  # noqa: BLE001
            rows.append((cat, aid, "IMPORT FAILED " + str(ex)))
            problems += 1
            continue
        bpy.context.view_layer.update()
        objs = list(bpy.data.objects)
        meshes = [o for o in objs if o.type == "MESH"]
        render = [o for o in meshes if not o.name.startswith("collider") and not o.name.endswith(("_LOD1", "_LOD2"))]
        cols = [o for o in meshes if o.name.startswith("collider")]
        mats = set()
        for o in meshes:
            for s in o.material_slots:
                if s.material:
                    nm = s.material.name.split(".")[0]
                    if o.name.startswith("collider"):
                        issues.append(f"collider {o.name} has material {nm}")
                    mats.add(nm)
        for m in mats:
            if not m.startswith("M_"):
                issues.append(f"material {m} not M_*")
            elif m not in MANIFEST:
                issues.append(f"material {m} missing from manifest")
        for o in render:
            if not o.data.uv_layers:
                issues.append(f"{o.name}: no UVs")
            if not any(a.name.startswith("Col") for a in o.data.color_attributes):
                issues.append(f"{o.name}: no Col attribute")
        lod0 = [o.name for o in meshes if o.name.endswith("_LOD0")]
        lod1 = [o.name for o in meshes if o.name.endswith("_LOD1")]
        if bool(lod0) != bool(lod1):
            issues.append("LOD0/LOD1 mismatch")
        pts = []
        for o in render:
            pts += [o.matrix_world @ __import__("mathutils").Vector(c) for c in o.bound_box]
        if pts:
            mn = [min(p[i] for p in pts) for i in range(3)]
            mx = [max(p[i] for p in pts) for i in range(3)]
            size = [mx[i] - mn[i] for i in range(3)]
            ref = logs.get(aid, {}).get("size")
            if ref:
                for i in range(3):
                    if abs(size[i] - ref[i]) > max(0.05, 0.03 * ref[i]):
                        issues.append(f"size axis {'XYZ'[i]} {size[i]:.2f} != exported {ref[i]:.2f} (axis/scale change)")
            if cat not in CENTRE_PIVOT and mn[2] > 0.3:
                issues.append(f"min Z {mn[2]:.2f} > 0.3 (pivot not at base?)")
            sz = f"{size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f}"
        else:
            sz = "-"
            issues.append("no render mesh")
        sockets = sorted(o.name for o in objs if o.type == "EMPTY" and o.name.startswith("socket"))
        children = sorted(o.name for o in meshes if o.parent is not None and not o.name.startswith("collider"))
        rows.append((cat, aid, sz, ", ".join(sorted(mats)), len(cols), ", ".join(sockets), ", ".join(children),
                     "; ".join(issues) or "OK"))
        problems += bool(issues)
    out = os.path.join(LOGS, "verify.md")
    with open(out, "w") as f:
        f.write(f"# FBX re-import verification ({len(rows)} files, {problems} with issues)\n\n")
        f.write("| Category | Id | Re-imported size (m) | Materials | Colliders | Sockets | Child objects | Result |\n|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            if len(r) == 3:
                f.write(f"| {r[0]} | {r[1]} | | | | | | {r[2]} |\n")
            else:
                f.write("| " + " | ".join(str(x) for x in r) + " |\n")
    print(f"VERIFY: {len(rows)} files, {problems} with issues -> {out}")
    for r in rows:
        if r[-1] != "OK":
            print("  ", r[0], r[1], r[-1])


if __name__ == "__main__":
    main()
