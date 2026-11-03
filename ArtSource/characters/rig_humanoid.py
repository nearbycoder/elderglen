"""Animation runtime for humanoids: pose DSL, interpolation, analytic two-bone IK, action baking,
preview contact sheets. The clip *content* lives in anim_humanoid.py.

Pose dict: {bone: (x, y, z) local Euler degrees on top of the rest pose, ...,
            "hips_loc": (x, y, z) metres in world axes}.
Keys ending in ".L" are mirrored to ".R" as (x, -y, -z) unless ".R" is given explicitly.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

import char_core as C
import char_render as R

FPS = 30
CENTER = ("hips", "spine", "chest", "neck", "head")
ARM = None      # the armature being baked (clip callbacks may read posed bones, e.g. a prop socket)


def mirror_val(v):
    return (v[0], -v[1], -v[2])


def sym(d):
    """Mirror .L keys to .R unless .R is given. A key ending in ".L!" sets the left side only."""
    d = {k: v for k, v in d.items()}
    only = [k for k in d if k.endswith(".L!")]
    for k in only:
        d[k[:-1]] = d.pop(k)
    out = dict(d)
    skip = set(k[:-1] for k in only)
    for k, v in d.items():
        if k.endswith(".L") and k not in skip:
            r = k[:-2] + ".R"
            if r not in d:
                out[r] = mirror_val(v)
    return out


def flip(d):
    """Mirror a whole pose left<->right."""
    out = {}
    for k, v in d.items():
        if k == "hips_loc":
            out[k] = (-v[0], v[1], v[2])
        elif k.endswith(".L"):
            out[k[:-2] + ".R"] = mirror_val(v)
        elif k.endswith(".R"):
            out[k[:-2] + ".L"] = mirror_val(v)
        elif isinstance(v, tuple) and len(v) == 3:
            out[k] = mirror_val(v)
        else:
            out[k] = v
    return out


def merge(*ds):
    out = {}
    for d in ds:
        out.update(sym(d))
    return out


def add(a, b, w=1.0):
    """Additive layer: a + w*b per channel."""
    out = dict(a)
    for k, v in sym(b).items():
        base = out.get(k, (0, 0, 0))
        out[k] = tuple(base[i] + w * v[i] for i in range(3))
    return out


def lerp_pose(a, b, t):
    keys = set(a) | set(b)
    out = {}
    for k in keys:
        va, vb = a.get(k, (0, 0, 0)), b.get(k, (0, 0, 0))
        out[k] = tuple(va[i] + (vb[i] - va[i]) * t for i in range(3))
    return out


# ----------------------------------------------------------------------------- interpolation

def pchip(xs, ys, x):
    """Monotone cubic (Fritsch-Carlson): no overshoot, flat holds stay flat."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    n = len(xs)
    if n == 1:
        return float(ys[0])
    x = min(max(x, xs[0]), xs[-1])
    h = np.diff(xs)
    dl = np.diff(ys) / h
    m = np.zeros(n)
    m[0], m[-1] = dl[0], dl[-1]
    for i in range(1, n - 1):
        if dl[i - 1] * dl[i] <= 0:
            m[i] = 0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    i = min(np.searchsorted(xs, x, side="right") - 1, n - 2)
    t = (x - xs[i]) / h[i]
    h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return float(h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1])


def cyclic_pchip(xs, ys, x, period):
    """Loop-aware: pad the keys with wrapped copies so tangents are continuous across the seam."""
    xs = list(xs)
    ys = list(ys)
    if xs[-1] == period:
        xs, ys = xs[:-1], ys[:-1]
    ex = [xs[-2] - period, xs[-1] - period] + xs + [xs[0] + period, xs[1] + period] if len(xs) > 1 else xs
    ey = [ys[-2], ys[-1]] + ys + [ys[0], ys[1]] if len(ys) > 1 else ys
    return pchip(ex, ey, x)


class Clip:
    """keys: list of (frame, pose). `fn(f, pose)` may post-process each sampled pose (procedural
    layers). `feet(f)` -> {"L": (ankle_pos, pitch_deg), "R": ...} world IK targets.
    `hands(f)` -> {"L": pos or (pos, pole), ...}."""

    def __init__(self, name, length, keys, loop=False, fn=None, feet=None, hands=None, base=None, ik=None, grab=None):
        self.name, self.length, self.loop = name, length, loop
        self.keys = sorted(keys, key=lambda k: k[0])
        self.fn, self.feet, self.hands, self.ik = fn, feet, hands, ik
        self.grab = grab      # f -> (side, socket bone, weight): the hand's socket_weapon meets that socket
        self.base = base or {}

    def sample(self, f):
        poses = [(fr, merge(self.base, p)) for fr, p in self.keys]
        chans = set()
        for _, p in poses:
            chans |= set(p.keys())
        out = {}
        for c in chans:
            xs = [fr for fr, _ in poses]
            vals = [p.get(c, merge(self.base).get(c, (0, 0, 0))) for _, p in poses]
            res = []
            for i in range(3):
                ys = [v[i] for v in vals]
                if self.loop:
                    res.append(cyclic_pchip(xs, ys, f, self.length))
                else:
                    res.append(pchip(xs, ys, f))
            out[c] = tuple(res)
        if self.fn:
            out = self.fn(f, out)
        return out


# ----------------------------------------------------------------------------- applying poses

def rest_info(arm):
    info = {}
    for b in arm.data.bones:
        info[b.name] = b.matrix_local.copy()
    return info


def apply_pose(arm, pose):
    pbs = arm.pose.bones
    for pb in pbs:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for k, v in pose.items():
        if k == "hips_loc":
            # world (x, y, z) -> hips local (X=+X, Y=+Z, Z=-Y)
            pbs["hips"].location = (v[0], v[2], -v[1])
            continue
        if k.endswith("@loc"):
            bn = k[:-4]
            if bn in pbs:
                rot = arm.data.bones[bn].matrix_local.to_3x3().inverted()
                pbs[bn].location = rot @ Vector(v)
            continue
        if k in pbs:
            e = Euler([math.radians(a) for a in v], "XYZ")
            pbs[k].rotation_quaternion = e.to_quaternion()


def two_bone_ik(arm, upper, lower, target, pole, end=None, end_matrix=None):
    """Place `upper`/`lower` so the lower bone's tail reaches `target` (armature space), bending
    towards `pole` (a direction). Keeps the bones' hinge = their local X."""
    pbs = arm.pose.bones
    bu, bl = pbs[upper], pbs[lower]
    L1 = (arm.data.bones[upper].tail_local - arm.data.bones[upper].head_local).length
    L2 = (arm.data.bones[lower].tail_local - arm.data.bones[lower].head_local).length
    Hp = bu.head.copy()
    T = Vector(target)
    d = T - Hp
    dist = min(max(d.length, abs(L1 - L2) + 1e-4), (L1 + L2) * 0.9995)
    dn = d.normalized()
    pv = Vector(pole)
    pv = (pv - dn * pv.dot(dn))
    if pv.length < 1e-6:
        pv = Vector((0, -1, 0)) - dn * dn.y * -1
    pv.normalize()
    a = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist)
    a = max(-1, min(1, a))
    ang = math.acos(a)
    K = Hp + (dn * math.cos(ang) + pv * math.sin(ang)) * L1
    T2 = Hp + dn * dist
    hinge = dn.cross(pv).normalized()   # for legs: pole forward, d down -> hinge -X (matches rest)
    return K, T2, hinge


def set_bone_frame(arm, name, head, y_axis, x_axis):
    pb = arm.pose.bones[name]
    y = Vector(y_axis).normalized()
    x = Vector(x_axis)
    x = (x - y * x.dot(y)).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = head
    pb.matrix = m


def solve_leg(arm, side, ankle, pitch=0.0, pole=(0, -1, 0), toe=None):
    th, sh, ft = f"thigh.{side}", f"shin.{side}", f"foot.{side}"
    K, T, _ = two_bone_ik(arm, th, sh, ankle, pole)
    Hp = arm.pose.bones[th].head.copy()
    # hinge: perpendicular to the leg plane, oriented like the rest X (-X world)
    hinge = (K - Hp).cross(T - K)
    if hinge.length < 1e-6:
        hinge = Vector((-1, 0, 0))
    hinge.normalize()
    if hinge.x > 0:
        hinge = -hinge
    set_bone_frame(arm, th, Hp, K - Hp, hinge)
    bpy.context.view_layer.update()
    set_bone_frame(arm, sh, K, T - K, hinge)
    bpy.context.view_layer.update()
    # foot: rest orientation rotated by pitch about the world -X axis (toes up = +pitch)
    rest = arm.data.bones[ft].matrix_local.to_3x3()
    rot = Matrix.Rotation(math.radians(pitch), 3, Vector((-1, 0, 0)))
    m = (rot @ rest).to_4x4()
    m.translation = T
    arm.pose.bones[ft].matrix = m
    bpy.context.view_layer.update()


def solve_chain(arm, upper, lower, target, pole, end=None, end_matrix=None):
    """Generic two-bone IK for creature legs: keeps each bone's hinge on the side of its current
    (FK) local X axis. `end_matrix` (3x3, armature space) optionally orients the end bone."""
    pbs = arm.pose.bones
    xu = pbs[upper].matrix.to_3x3().col[0].copy()
    K, T, _ = two_bone_ik(arm, upper, lower, target, pole)
    Hp = pbs[upper].head.copy()
    hinge = (K - Hp).cross(T - K)
    if hinge.length < 1e-7:
        hinge = xu
    hinge.normalize()
    if hinge.dot(xu) < 0:
        hinge = -hinge
    set_bone_frame(arm, upper, Hp, K - Hp, hinge)
    bpy.context.view_layer.update()
    set_bone_frame(arm, lower, K, T - K, hinge)
    bpy.context.view_layer.update()
    if end and end_matrix is not None:
        m = end_matrix.to_4x4()
        m.translation = T
        pbs[end].matrix = m
        bpy.context.view_layer.update()


def grab_socket(arm, side, target, w, pole=None):
    """Move the hand so that its weapon socket coincides with `target` (e.g. the sword's hilt in
    socket_sheath): arm IK to the matching wrist position, then the hand's world rotation; `w` blends
    from the FK pose (0) to the full grab (1)."""
    pbs = arm.pose.bones
    hand = pbs[f"hand.{side}"]
    sock = "socket_weapon" if side == "R" else "socket_shield"
    # rest relation hand -> socket (constant)
    rel = arm.data.bones[hand.name].matrix_local.inverted() @ arm.data.bones[sock].matrix_local
    want_hand = pbs[target].matrix @ rel.inverted()
    fk_hand = hand.matrix.copy()
    q = fk_hand.to_quaternion().slerp(want_hand.to_quaternion(), w)
    wrist = fk_hand.translation.lerp(want_hand.translation, w)
    sx = 1 if side == "L" else -1
    solve_arm(arm, side, wrist, pole or (sx * 0.6, -0.4, -0.6))
    bpy.context.view_layer.update()
    m = q.to_matrix().to_4x4()
    m.translation = pbs[f"hand.{side}"].matrix.translation
    pbs[f"hand.{side}"].matrix = m
    bpy.context.view_layer.update()


def solve_arm(arm, side, wrist, pole=None):
    ua, fa = f"upper_arm.{side}", f"forearm.{side}"
    sx = 1 if side == "L" else -1
    pole = pole or (sx * 0.4, 0.8, -0.4)
    hand_local = arm.pose.bones[f"hand.{side}"].rotation_quaternion.copy()
    K, T, _ = two_bone_ik(arm, ua, fa, wrist, pole)
    S = arm.pose.bones[ua].head.copy()
    # forearm bends towards its local Z: Z of the upper arm points to the wrist side
    y1 = (K - S).normalized()
    z1 = (T - S) - y1 * (T - S).dot(y1)
    if z1.length < 1e-6:
        z1 = Vector((0, -1, 0))
    z1.normalize()
    x1 = y1.cross(z1)
    set_bone_frame(arm, ua, S, y1, x1)
    bpy.context.view_layer.update()
    y2 = (T - K).normalized()
    set_bone_frame(arm, fa, K, y2, x1)
    bpy.context.view_layer.update()
    arm.pose.bones[f"hand.{side}"].rotation_quaternion = hand_local


# ----------------------------------------------------------------------------- baking actions

def bake_clip(arm, clip):
    global ARM
    ARM = arm
    act = bpy.data.actions.new(clip.name)
    act.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    pbs = arm.pose.bones
    prev = {}
    names = [pb.name for pb in pbs]
    for f in range(clip.length + 1):
        ff = f if not (clip.loop and f == clip.length) else 0
        pose = clip.sample(ff)
        apply_pose(arm, pose)
        bpy.context.view_layer.update()
        if clip.feet:
            ft = clip.feet(ff, pose)
            for side, tgt in ft.items():
                if tgt is None:
                    continue
                pos, pitch = tgt[0], tgt[1]
                pole = tgt[2] if len(tgt) > 2 else (0, -1, 0.1)
                solve_leg(arm, side, pos, pitch, pole)
        if clip.hands:
            hd = clip.hands(ff, pose)
            for side, tgt in hd.items():
                if tgt is None:
                    continue
                if isinstance(tgt, tuple) and len(tgt) == 2 and hasattr(tgt[0], "__len__"):
                    solve_arm(arm, side, tgt[0], tgt[1])
                else:
                    solve_arm(arm, side, tgt)
        if clip.grab:
            g = clip.grab(ff)
            if g and g[2] > 1e-3:
                grab_socket(arm, *g)
        if clip.ik:
            for spec in clip.ik(ff, pose):
                solve_chain(arm, *spec)
        for n in names:
            pb = pbs[n]
            q = pb.rotation_quaternion.copy()
            if n in prev and q.dot(prev[n]) < 0:
                q.negate()
                pb.rotation_quaternion = q
            prev[n] = q.copy()
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)
            if n in ("hips",) or n in getattr(clip, "loc_bones", ()) or any(k == n + "@loc" for k in pose):
                pb.keyframe_insert("location", frame=f, group=n)
    act.frame_range = (0, clip.length)
    try:
        act.use_frame_range = True
        act.use_cyclic = clip.loop
    except Exception:
        pass
    # linear interpolation between the per-frame keys
    fcs = []
    try:
        fcs = list(act.fcurves)
    except Exception:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcs += list(bag.fcurves)
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    return act


def build_actions(arm, mod, body, clips=None):
    import anim_humanoid as A
    clips = clips or A.clips_for(mod, body)
    acts = []
    for c in clips:
        acts.append(bake_clip(arm, c))
    arm.animation_data.action = acts[0] if acts else None
    print("[char] actions", len(acts), [a.name for a in acts])
    return acts


# ----------------------------------------------------------------------------- previews

def preview(cid, arm, body, b, mod, props=None, clips=("idle",), frames=None):
    """Turnaround in rest/idle, face close-up with shape keys, and contact sheets of each action."""
    cam = R.setup(res=(420, 600))
    H = b.P["H"]
    acts = {a.name: a for a in bpy.data.actions if not a.name.startswith("_")}
    sc = bpy.context.scene
    paths = []
    if arm.animation_data:
        arm.animation_data.action = acts.get("idle")
    sc.frame_set(0)
    for yaw in (0, 40, 90, 180):
        R.aim(cam, (0, 0, H * 0.52), yaw, 6, H * 2.3, 50)
        paths.append(R.render(os.path.join(C.RENDER_OUT, f"_t_{cid}_{yaw}.png")))
    R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_turn.png"), 4)
    # face + shape keys
    cam = R.setup(res=(420, 420))
    face = tuple(b.HC + np.array((0, 0, -0.015)))
    kb = body.data.shape_keys.key_blocks if body.data.shape_keys else {}
    paths = []
    arm.data.pose_position = "REST"
    for key in (None, "blink", "mouth_open", "smile"):
        for k in kb:
            k.value = 0.0
        if key:
            kb[key].value = 1.0
        R.aim(cam, face, 20, 4, 0.72, 85)
        paths.append(R.render(os.path.join(C.RENDER_OUT, f"_f_{cid}_{key}.png")))
    for k in kb:
        k.value = 0.0
    arm.data.pose_position = "POSE"
    R.sheet(paths, os.path.join(C.RENDER_OUT, f"{cid}_face.png"), 4)


def contact_sheets(cid, arm, b, names=None, per=6, yaw=35, res=(300, 380), tag="anim"):
    """One row per action, `per` evenly spaced frames, camera framed on the pose."""
    cam = R.setup(res=res)
    H = b.P["H"]
    sc = bpy.context.scene
    acts = [a for a in bpy.data.actions if not a.name.startswith("_")]
    if names:
        acts = [a for a in acts if a.name in names]
    rows = []
    pbs = arm.pose.bones
    for a in acts:
        arm.animation_data.action = a
        L = int(a.frame_range[1])
        for i in range(per):
            f = round(i * L / (per - 1)) if per > 1 else 0
            sc.frame_set(f)
            pts = [pbs[n].head for n in ("head", "foot.L", "foot.R", "hand.L", "hand.R", "hips")]
            zs = [p.z for p in pts] + [pbs["head"].tail.z]
            ys = [p.y for p in pts]
            cz = (max(zs) + min(zs)) * 0.5
            span = max(max(zs) - min(zs), 0.9)
            R.aim(cam, (0, sum(ys) / len(ys), cz), yaw, 8, span * 1.9 + 0.6, 50)
            rows.append(R.render(os.path.join(C.RENDER_OUT, f"_a_{cid}_{a.name}_{i}.png")))
    out = os.path.join(C.RENDER_OUT, f"{cid}_{tag}.png")
    R.sheet(rows, out, per)
    return out
