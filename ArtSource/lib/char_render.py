"""Preview renders (EEVEE) for characters: turnarounds, face close-ups, animation contact sheets."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import char_core as C


def setup(res=(640, 800), bg=(0.16, 0.17, 0.18), scale=1.0):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    try:
        sc.eevee.use_gtao = True
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bgn = w.node_tree.nodes.get("Background")
    nt = w.node_tree
    if not nt.nodes.get("_grad"):
        # simple sky/ground gradient so metals have something to reflect
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.name = "_grad"
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs[2], rp.inputs[0])
        rp.color_ramp.elements[0].position = 0.45
        rp.color_ramp.elements[0].color = (0.12, 0.11, 0.1, 1)
        rp.color_ramp.elements[1].position = 0.62
        rp.color_ramp.elements[1].color = (0.55, 0.62, 0.72, 1)
        nt.links.new(rp.outputs[0], bgn.inputs[0])
    bgn.inputs[1].default_value = 0.55
    for o in [o for o in bpy.data.objects if o.name.startswith("_prev_")]:
        bpy.data.objects.remove(o)

    def light(name, energy, pos, color, size):
        ld = bpy.data.lights.new("_prev_" + name, "AREA")
        ld.energy, ld.color, ld.size = energy, color, size
        lo = bpy.data.objects.new("_prev_" + name, ld)
        C.link(lo)
        lo.location = Vector(pos) * scale
        ld.energy = energy * scale * scale
        ld.size = size * scale
        lo.rotation_euler = (Vector((0, 0, 0.9 * scale)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    light("key", 260, (-2.2, -2.8, 3.0), (1.0, 0.92, 0.82), 2.0)
    light("fill", 90, (2.6, -2.0, 1.4), (0.75, 0.85, 1.0), 3.0)
    light("rim", 220, (0.8, 3.0, 2.6), (1.0, 0.95, 0.85), 1.5)
    # ground
    if not bpy.data.objects.get("_prev_ground"):
        me = bpy.data.meshes.new("_prev_ground")
        s = 6
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new("_prev_ground", me)
        C.link(g)
        m = C.flat_material("_prev_groundmat", "#3a3d3a", 0.9)
        me.materials.append(m)
    cam = bpy.data.objects.get("_prev_cam")
    if not cam:
        cd = bpy.data.cameras.new("_prev_cam")
        cam = bpy.data.objects.new("_prev_cam", cd)
        C.link(cam)
    sc.camera = cam
    return cam


def aim(cam, target, yaw, pitch, dist, lens=50):
    """yaw 0 = camera in front of the character (on -Y looking +Y), 90 = from the character's left."""
    t = Vector(target)
    y, p = math.radians(yaw), math.radians(pitch)
    pos = t + Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))) * dist
    cam.location = pos
    cam.rotation_euler = (t - pos).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.01


def render(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def load_np(path):
    img = bpy.data.images.load(path)
    a = np.zeros(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    out = a.reshape(img.size[1], img.size[0], 4)
    bpy.data.images.remove(img)
    return out


def sheet(paths, out, cols):
    imgs = [load_np(p) for p in paths]
    h, w = imgs[0].shape[:2]
    rows = (len(imgs) + cols - 1) // cols
    canvas = np.ones((rows * h, cols * w, 4), dtype=np.float32) * 0.1
    canvas[..., 3] = 1
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        # image pixel rows go bottom-up in Blender
        rr = rows - 1 - r
        canvas[rr * h:(rr + 1) * h, c * w:(c + 1) * w] = im
    img = bpy.data.images.new("_sheet", cols * w, rows * h, alpha=True)
    img.pixels.foreach_set(canvas.ravel())
    img.filepath_raw = out
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass
    print("SHEET", out)
    return out
