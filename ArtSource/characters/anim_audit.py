"""Clip interpenetration audit: opens a character's debug .blend, optionally re-bakes its actions from
the current clip code, attaches the props it carries and, for every frame of every action, finds the
triangles that newly intersect (compared with the rest pose):

  * body x body between different parts (sleeve through torso, skirt through thigh, hair through hand)
    or between bones of the same part that are not neighbours in the hierarchy (forearm through chest);
  * body x prop (sword through the head, shield through the torso, sheath through the mantle).

    blender -b ArtSource/_renders/characters/Wren_debug.blend -P ArtSource/characters/anim_audit.py -- Wren
        [--rebuild] [--clips a,b] [--step 2] [--shots] [--json out.json] [--min 3]

`--shots` renders the worst frame of each clip that has problems (props attached) into
_renders/characters/audit_<Id>.png. The report is printed as `AUDIT ...` lines.
"""
import importlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import char_core as C  # noqa: E402

# which props each character carries, as (instance, prop id, socket, clips or None = all, ignored parts, ignored bones)
HAND_R = ({"handR"}, {"hand.R", "fingers.R", "thumb.R"})
HAND_L = ({"handL"}, {"hand.L", "fingers.L", "thumb.L"})
DRAWN = {"idle_alert", "strafe_left", "strafe_right", "sidehop_left", "sidehop_right", "backflip", "slash_1", "slash_2", "slash_3",
         "thrust", "jump_attack", "spin_charge", "spin_attack", "shield_hold", "shield_walk", "shield_hit", "roll", "run", "jump",
         "fall", "land", "hurt", "knockback", "walk", "walk_back"}
SHEATHED = None   # all clips


def prop_config(cid, actions):
    names = set(actions)
    if cid == "Wren":
        drawn = names & DRAWN
        return [
            ("sword_hand", "Wayblade", "socket_weapon", drawn | {"draw", "sheathe"}, *HAND_R),
            ("shield_hand", "BarkShield", "socket_shield", drawn - {"run", "walk", "walk_back", "roll", "jump", "fall", "land",
                                                                    "hurt", "knockback", "backflip"},
             {"handL", "bracer"}, {"hand.L", "fingers.L", "thumb.L"}),
            ("sheath", "Sheath", "socket_sheath", None, set(), set()),
            ("sword_sheathed", "Wayblade", "socket_sheath", names - {"draw", "sheathe"} - (drawn - {"run", "walk", "roll", "jump", "fall", "land", "hurt", "knockback", "walk_back"}), set(), set()),
            ("shield_back", "BarkShield", "socket_back", names - (drawn - {"run", "walk", "roll", "jump", "fall", "land", "hurt", "knockback", "walk_back"}), set(), set()),
        ]
    if cid == "Ysolde":
        return [("staff", "YsoldeStaff", "socket_weapon", None, {"handR", "handL"}, {"hand.R", "fingers.R", "thumb.R", "hand.L", "fingers.L", "thumb.L"})]
    if cid == "Bram":
        return [("axe", "BramAxe", "socket_weapon", None, {"handR"}, {"hand.R", "fingers.R", "thumb.R"}),
                ]
    if cid == "Kit":
        return [("sword_back", "PracticeSword", "socket_back", names - {"swing_practice"}, set(), set()),
                ("sword_hand", "PracticeSword", "socket_weapon", {"swing_practice"}, *HAND_R)]
    if cid == "Tamsin":
        return [("pipe", "ReedPipe", "socket_weapon", {"play_pipe"}, {"handR", "handL"}, {"hand.R", "fingers.R", "thumb.R", "hand.L", "fingers.L", "thumb.L"})]
    return []


RANGE = 0.08

# parts whose mutual overlaps are never interesting (eyes inside lids, mouth bag inside the head...)
QUIET = {"eye0", "eye1", "mouthbag"}


def load_prop(pid):
    path = os.path.join(C.PROP_OUT, f"{pid}.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    vs, ts = [], []
    off = 0
    for o in meshes:
        dg = bpy.context.evaluated_depsgraph_get()
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        co = np.array([o.matrix_world @ v.co for v in me.vertices])
        tri = np.array([t.vertices[:] for t in me.loop_triangles])
        vs.append(co)
        ts.append(tri + off)
        off += len(co)
    for o in new:
        bpy.data.objects.remove(o)
    v = np.concatenate(vs)
    # prop space -> socket space (see humanoid_build.attach_preview_props): Rx(-90)
    R = np.array(Matrix.Rotation(-math.pi / 2, 3, "X"))
    return v @ R.T, np.concatenate(ts)


def prop_clearance(co, tris, keep, pw, ptt, labels=None):
    """Robust prop-vs-body clearance in metres: if any prop triangle crosses a kept body triangle, the
    negative depth (deepest crossing-triangle vertex, measured to the nearest body surface, <= 6 cm);
    otherwise the smallest distance from the prop's vertices to the body. Returns (value, label)."""
    kt = tris[keep]
    bt = BVHTree.FromPolygons([tuple(x) for x in co], kt.tolist(), all_triangles=True)
    pt = BVHTree.FromPolygons([tuple(x) for x in pw], ptt.tolist(), all_triangles=True)
    pairs = bt.overlap(pt)
    if pairs:
        deep, lab = 0.0, None
        for vi in np.unique(ptt[np.array([b for _, b in pairs])].ravel()):
            v = Vector(pw[vi])
            loc, nrm, idx, dist = bt.find_nearest(v, 0.06)
            if loc is not None and (loc - v).dot(nrm) > 0 and dist > deep:
                deep, lab = dist, labels[kt[idx][0]] if labels is not None else None
        if lab is None and labels is not None:
            lab = labels[kt[pairs[0][0]][0]]
        return -max(deep, 0.001), lab
    dmin, lab = 9.0, None
    for p in pw[:: max(1, len(pw) // 800)]:
        loc, nrm, idx, dist = bt.find_nearest(Vector(p), 0.5)
        if loc is not None and dist < dmin:
            dmin, lab = dist, labels[kt[idx][0]] if labels is not None else None
    return dmin, lab


def rebuild_actions(cid, arm, only=None):
    """Re-bake actions from the current clip code (only the named ones when `only` is given)."""
    mod = importlib.import_module({"Wren": "wren"}.get(cid, cid.lower()))
    import rig_humanoid as RH
    if getattr(mod, "KIND", "") == "creature":
        clips = mod.clips({})
    else:
        import anim_humanoid as A
        import humanoid as Hm
        clips = A.clips_for(mod, Hm.Body(mod.P))
    for c in clips:
        if only and c.name not in only:
            continue
        old = bpy.data.actions.get(c.name)
        if old:
            bpy.data.actions.remove(old)
        a = RH.bake_clip(arm, c)
        a.use_fake_user = True


def dominant_bones(body, arm):
    names = [g.name for g in body.vertex_groups]
    n = len(body.data.vertices)
    W = np.zeros((n, len(names)))
    for v in body.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return np.array(names)[W.argmax(1)]


def bone_dist(arm, a, b):
    """Hierarchy distance between two bones (0 same, 1 parent/child, 2 siblings or grandparent)."""
    if a == b:
        return 0
    def chain(n):
        out = []
        bb = arm.data.bones.get(n)
        while bb:
            out.append(bb.name)
            bb = bb.parent
        return out
    ca, cb = chain(a), chain(b)
    for i, x in enumerate(ca):
        if x in cb:
            return i + cb.index(x)
    return 99


def main():
    args = C.args_after_dashes()
    cid = args[0]
    step = int(args[args.index("--step") + 1]) if "--step" in args else 1
    minc = int(args[args.index("--min") + 1]) if "--min" in args else 3
    dmin = int(args[args.index("--mm") + 1]) if "--mm" in args else 6       # report contacts deeper than this
    top = int(args[args.index("--top") + 1]) if "--top" in args else 8
    arm = bpy.data.objects["Armature"]
    body = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm and "part_names" in o]
    if not body:
        body = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    body = body[0]
    for o in list(bpy.data.objects):
        if o.name.startswith("_pp_"):
            bpy.data.objects.remove(o)
    if "--rebuild-all" in args:
        rebuild_actions(cid, arm, None)
    elif "--rebuild" in args:
        rebuild_actions(cid, arm, args[args.index("--clips") + 1].split(",") if "--clips" in args else None)
    if "--save" in args:
        bpy.ops.wm.save_mainfile()
    if "--no-audit" in args:
        return
    acts = sorted([a for a in bpy.data.actions if not a.name.startswith("_")], key=lambda a: a.name)
    if "--clips" in args:
        only = args[args.index("--clips") + 1].split(",")
        acts = [a for a in acts if a.name in only]
    me = body.data
    part_names = list(body.get("part_names", []))
    if "dbg_part" in me.attributes:
        pv = np.zeros(len(me.vertices), dtype=np.int32)
        me.attributes["dbg_part"].data.foreach_get("value", pv)
    else:
        pv = np.zeros(len(me.vertices), dtype=np.int32)
        part_names = ["body"]
    dom = dominant_bones(body, arm)
    me.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in me.loop_triangles])
    tpart = np.array(part_names)[pv[tris[:, 0]]]
    tbone = dom[tris[:, 0]]
    # props
    cfg = prop_config(cid, [a.name for a in acts])
    props = {}
    for inst, pid, sock, clips, ign_parts, ign_bones in cfg:
        if sock not in arm.pose.bones:
            print("AUDIT missing socket", sock)
            continue
        if not os.path.exists(os.path.join(C.PROP_OUT, f"{pid}.fbx")):
            continue
        pvv, ptt = load_prop(pid)
        ignore = np.array([(p in ign_parts) or (b in ign_bones) for p, b in zip(tpart, tbone)])
        props[inst] = (pvv, ptt, sock, clips, ignore)
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()

    def eval_verts():
        dg.update()
        ev = body.evaluated_get(dg)
        m = ev.to_mesh()
        co = np.zeros(len(m.vertices) * 3)
        m.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        co = co.reshape(-1, 3)
        mw = np.array(body.matrix_world)
        return co @ mw[:3, :3].T + mw[:3, 3]

    def overlaps(co):
        t = BVHTree.FromPolygons([tuple(x) for x in co], tris.tolist(), all_triangles=True, epsilon=0.0)
        return t, t.overlap(t)

    arm.animation_data.action = None
    arm.data.pose_position = "REST"
    sc.frame_set(0)
    co0 = eval_verts()
    _, rest_pairs = overlaps(co0)
    rest = set((min(a, b), max(a, b)) for a, b in rest_pairs)
    rest_groups = {}
    for a, b in rest:
        k = tuple(sorted((tpart[a], tpart[b])))
        rest_groups[k] = rest_groups.get(k, 0) + 1
    arm.data.pose_position = "POSE"
    global RANGE
    ext = co0.max(0) - co0.min(0)
    RANGE = 0.08 * max(1.0, float(max(ext)) / 2.0)
    rest_trees, rest_cache = {}, {}

    def rest_inside(vi, key, sel):
        ck = (int(vi), key)
        if ck not in rest_cache:
            if key not in rest_trees:
                rest_trees[key] = BVHTree.FromPolygons([tuple(x) for x in co0], tris[sel].tolist(), all_triangles=True)
            v = Vector(co0[vi])
            loc, nrm, _, _ = rest_trees[key].find_nearest(v, RANGE)
            rest_cache[ck] = loc is not None and (loc - v).dot(nrm) > 0.001
        return rest_cache[ck]
    print("AUDIT", cid, "tris", len(tris), "rest overlaps", len(rest), "props", list(props))
    report = {}
    worst = []
    for act in acts:
        arm.animation_data.action = act
        try:
            arm.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
        L = int(act.frame_range[1])
        clip_rep = {}
        for f in range(0, L + 1, step):
            sc.frame_set(f)
            co = eval_verts()
            tree, pairs = overlaps(co)
            groups = {}
            for a, b in pairs:
                a, b = (a, b) if a < b else (b, a)
                if (a, b) in rest:
                    continue
                pa, pb = tpart[a], tpart[b]
                if pa in QUIET or pb in QUIET:
                    continue
                if pa == pb and bone_dist(arm, tbone[a], tbone[b]) <= 2:
                    continue
                if (pa, tbone[a]) > (pb, tbone[b]):
                    a, b = b, a
                k = f"{tpart[a]}:{tbone[a]} x {tpart[b]}:{tbone[b]}"
                groups.setdefault(k, ([], []))
                groups[k][0].append(a)
                groups[k][1].append(b)
            sub = {}

            def part_tree(key, sel):
                if key not in sub:
                    tt = tris[sel]
                    sub[key] = BVHTree.FromPolygons([tuple(x) for x in co], tt.tolist(), all_triangles=True)
                return sub[key]

            def depth(tri_ids, tree_b, bkey, sel_b):
                vs = np.unique(tris[np.array(tri_ids)].ravel())
                dmax = 0.0
                for vi in vs:
                    if rest_inside(vi, bkey, sel_b):
                        continue           # already under that layer at rest (hidden lining, garment hem)
                    v = Vector(co[vi])
                    loc, nrm, _, dist = tree_b.find_nearest(v, RANGE)
                    if loc is None:
                        continue
                    d = (loc - v).dot(nrm)
                    if d > dmax:
                        dmax = d
                return dmax
            for k, (ta, tb) in groups.items():
                if len(ta) < minc:
                    continue
                pa, ba = k.split(" x ")[0].split(":")
                pb, bb = k.split(" x ")[1].split(":")
                ka, kb = (pa, ba) if pa == pb else (pa, None), (pb, bb) if pa == pb else (pb, None)
                sel_a = (tpart == pa) & (tbone == ba) if pa == pb else (tpart == pa)
                sel_b = (tpart == pb) & (tbone == bb) if pa == pb else (tpart == pb)
                d = max(depth(ta, part_tree(kb, sel_b), kb, sel_b), depth(tb, part_tree(ka, sel_a), ka, sel_a))
                d_mm = int(round(d * 1000))
                if d_mm > clip_rep.get(k, (0, 0, 0))[0]:
                    clip_rep[k] = (d_mm, f, len(ta), co[tris[np.array(ta)].ravel()].mean(0).tolist())
            for inst, (pvv, ptt, sock, clips, ignore) in props.items():
                if clips is not None and act.name not in clips:
                    continue
                M = np.array(arm.matrix_world @ arm.pose.bones[sock].matrix)
                pw = pvv @ M[:3, :3].T + M[:3, 3]
                pt = BVHTree.FromPolygons([tuple(x) for x in pw], ptt.tolist(), all_triangles=True)
                hit = {}
                for a, b in tree.overlap(pt):
                    if ignore[a]:
                        continue
                    hit.setdefault(tpart[a], ([], []))
                    hit[tpart[a]][0].append(a)
                    hit[tpart[a]][1].append(b)
                for part, (ta, tb) in hit.items():
                    if len(ta) < minc:
                        continue
                    # depth of body verts inside the prop, and of prop verts inside that body part
                    d1 = 0.0
                    for vi in np.unique(tris[np.array(ta)].ravel()):
                        loc, nrm, _, _ = pt.find_nearest(Vector(co[vi]), RANGE)
                        if loc is not None:
                            d1 = max(d1, (loc - Vector(co[vi])).dot(nrm))
                    tb_ = part_tree((part, None), (tpart == part) & ~ignore)
                    d2 = 0.0
                    for vi in np.unique(ptt[np.array(tb)].ravel()):
                        loc, nrm, _, _ = tb_.find_nearest(Vector(pw[vi]), RANGE)
                        if loc is not None:
                            d2 = max(d2, (loc - Vector(pw[vi])).dot(nrm))
                    k = f"PROP {inst} x {part}"
                    d_mm = int(round(max(d1, d2) * 1000))
                    if d_mm > clip_rep.get(k, (0, 0, 0))[0]:
                        clip_rep[k] = (d_mm, f, len(ta), co[tris[np.array(ta)].ravel()].mean(0).tolist())
        clip_rep = {k: v for k, v in clip_rep.items() if v[0] >= dmin}
        report[act.name] = clip_rep
        tot = sum(v[0] for v in clip_rep.values())
        print(f"AUDIT clip {act.name:14s} score {tot:5d}", flush=True)
        for k, (n, f, c, _) in sorted(clip_rep.items(), key=lambda kv: -kv[1][0])[:top]:
            print(f"AUDIT     {n:3d}mm @f{f:<3d} ({c:3d} tris) {k}")
        nshot = int(args[args.index("--pershot") + 1]) if "--pershot" in args else 1
        for k, v in sorted(clip_rep.items(), key=lambda kv: -kv[1][0])[:nshot]:
            worst.append((act.name, v[1], v[0], k, v[3]))
    total = sum(sum(v[0] for v in r.values()) for r in report.values())
    print("AUDIT TOTAL", cid, total)
    if "--json" in args:
        with open(args[args.index("--json") + 1], "w") as fp:
            json.dump(report, fp, indent=1)
    if "--shots" in args and worst:
        shots(cid, arm, body, worst, props)
    if "--sheet" in args:
        sheet(cid, arm, acts, props, args[args.index("--sheet") + 1])


PID = {"sword_hand": "Wayblade", "shield_hand": "BarkShield", "sheath": "Sheath", "sword_sheathed": "Wayblade",
       "shield_back": "BarkShield", "staff": "YsoldeStaff", "axe": "BramAxe", "sword_back": "PracticeSword", "pipe": "ReedPipe"}


def attach_for(arm, props, name):
    from humanoid_build import attach_preview_props

    class M:
        PREVIEW_PROPS = {}
    for i, (_, _, sock, clips, _) in props.items():
        if clips is None or name in clips:
            M.PREVIEW_PROPS[sock + "#" + i] = PID[i]
    for o in list(bpy.data.objects):
        if o.name.startswith("_pp_"):
            bpy.data.objects.remove(o)
    attach_preview_props(arm, M)


def sheet(cid, arm, acts, props, tag, per=6, out_name=None):
    """Contact sheet (one row per clip, `per` frames, the props that clip carries), camera at 35 deg."""
    import char_render as R
    sc = bpy.context.scene
    rows = []
    mod = importlib.import_module({"Wren": "wren"}.get(cid, cid.lower()))
    camdef = getattr(mod, "CAM", None) if getattr(mod, "KIND", "") == "creature" else None
    for act in acts:
        attach_for(arm, props, act.name)
        arm.animation_data.action = act
        try:
            arm.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
        cam = R.setup(res=(260, 330), scale=max(1.0, camdef[1] / 3.0) if camdef else 1.0)
        if camdef and getattr(mod, "NO_GROUND", False):
            bpy.data.objects["_prev_ground"].hide_render = True
        L = int(act.frame_range[1])
        pbs = arm.pose.bones
        for i in range(per):
            f = round(i * L / (per - 1))
            sc.frame_set(f)
            pts = [pbs[n].head for n in ("head", "foot.L", "foot.R", "hand.L", "hand.R", "hips")] if "head" in pbs else [b.head for b in pbs]
            zs = [p.z for p in pts]
            cz = (max(zs) + min(zs)) * 0.5
            span = max(max(zs) - min(zs), 0.9)
            ys = sum(p.y for p in pts) / len(pts)
            if camdef:
                R.aim(cam, (0, 0, camdef[0]), float(os.environ.get("SHEET_YAW", "35")), 12, camdef[1], 50)
            else:
                R.aim(cam, (0, ys, cz), float(os.environ.get("SHEET_YAW", "35")), 8, span * 1.7 + 0.5, 50)
            rows.append(R.render(os.path.join(C.RENDER_OUT, f"_sh_{cid}_{act.name}_{i}.png")))
    R.sheet(rows, os.path.join(C.RENDER_OUT, out_name or f"{cid}_clips_{tag}.png"), per)


def shots(cid, arm, body, worst, props):
    import char_render as R
    from humanoid_build import attach_preview_props
    sc = bpy.context.scene
    sheet = []
    for name, f, n, k, pos in sorted(worst, key=lambda w: -w[2])[:int(os.environ.get("AUDIT_SHOTS", "24"))]:
        act = bpy.data.actions[name]
        inst = [i for i, (_, _, _, clips, _) in props.items() if clips is None or name in clips]

        class M:
            PREVIEW_PROPS = {}
        for i in inst:
            pid = {"sword_hand": "Wayblade", "shield_hand": "BarkShield", "sheath": "Sheath", "sword_sheathed": "Wayblade",
                   "shield_back": "BarkShield", "staff": "YsoldeStaff", "axe": "BramAxe", "sword_back": "PracticeSword", "pipe": "ReedPipe"}[i]
            M.PREVIEW_PROPS[props[i][2] + ("#" + i if props[i][2] in M.PREVIEW_PROPS else "")] = pid
        for o in list(bpy.data.objects):
            if o.name.startswith("_pp_"):
                bpy.data.objects.remove(o)
        attach_preview_props(arm, M)
        arm.animation_data.action = act
        try:
            arm.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
        sc.frame_set(f)
        cam = R.setup(res=(320, 320))
        pbs = arm.pose.bones
        c = arm.matrix_world @ ((pbs["hips"].head + pbs["chest"].head) * 0.5) if "hips" in pbs else Vector((0, 0, 0.6))
        P = Vector(pos)
        d = P - c
        d.z = 0
        yaw0 = math.degrees(math.atan2(d.x, -d.y)) if d.length > 0.03 else 30.0
        for yaw in (yaw0 + 25, yaw0 - 40):
            R.aim(cam, tuple(P), yaw, 10, float(os.environ.get("SHOT_DIST", "1.5")), 50)
            sheet.append(R.render(os.path.join(C.RENDER_OUT, f"_au_{cid}_{name}_{len(sheet)}.png")))
        print("AUDIT shot", name, f, n, k)
    R.sheet(sheet, os.path.join(C.RENDER_OUT, f"audit_{cid}.png"), 8)


if __name__ == "__main__":
    main()
