"""3D-rendered UI art -> Assets/Game/Art/UI/

    blender -b -P ArtSource/environment/build_ui_renders.py -- [icons] [logo]

  Items/UI_Item_{Sword,Shield,Sling,Pipe,EmberBranch,Seeds,Map,Compass,BossKey,SmallKey,HeartContainer,HeartPiece}.png
      256^2 transparent, rendered from the real FBX (character props from Assets/Game/Art/Characters/Props
      with their manifest materials; pickups from Environment/Pickups), then outlined + shadowed in PIL.
  Logo/UI_Logo_Elderglen.png  2048 wide transparent title logo: gold lettering "ELDERGLEN" with
      "The Verdant Oath", leaf flourishes.
"""
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

V = C.V
ROOT = C.ROOT
UI = os.path.join(ROOT, "Assets", "Game", "Art", "UI")
TMP = os.path.join(C.RENDERS, "_ui_tmp")
PROPS = os.path.join(ROOT, "Assets", "Game", "Art", "Characters", "Props")
PICK = os.path.join(ROOT, "Assets", "Game", "Art", "Environment", "Pickups")

# extend the registry with the character manifest so get_material can build those too
try:
    with open(os.path.join(ROOT, "ArtSource", "materials", "characters.json")) as f:
        for k, v in json.load(f).items():
            EM.MATERIALS.setdefault(k, (v, {"metres": 0}))
except OSError:
    pass


def setup_icon_scene(res=512):
    C.reset()
    sc = bpy.context.scene
    sc.render.engine = C._engine()
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 64
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.58, 0.62, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (0, -10, 0)
    cam.rotation_euler = (math.pi / 2, 0, 0)

    def light(name, energy, loc, color, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        o = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (V((0, 0, 0)) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    light("key", 600, (-3, -4, 4), (1.0, 0.92, 0.8), 3)
    light("fill", 180, (4, -3, 0), (0.75, 0.85, 1.0), 4)
    light("rim", 500, (2, 4, 3), (1.0, 0.95, 0.85), 2)
    return cam


def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before]
    for o in objs:
        if o.type != "MESH":
            continue
        if not o.data.color_attributes:
            ca = o.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
            for d in ca.data:
                d.color_srgb = (1, 1, 1, 1)
        for slot in o.material_slots:
            if slot.material is None:
                continue
            nm = slot.material.name.split(".")[0]
            if nm in EM.MATERIALS:
                old = slot.material
                if not old.name.startswith("_imp"):
                    old.name = "_imp_" + nm
                slot.material = C.get_material(nm)
    return objs


def render_item(name, path, rot, out, margin=1.12):
    setup_icon_scene()
    objs = import_fbx(path)
    meshes = [o for o in objs if o.type == "MESH" and not o.name.startswith("collider") and not o.name.endswith("_LOD1")]
    for o in objs:
        if o.type == "MESH" and o not in meshes:
            o.hide_render = True
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    tops = [o for o in objs if o.parent is None]
    for o in tops:
        o.parent = root
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ V(c) for o in meshes for c in o.bound_box]
    c = sum(pts, V((0, 0, 0))) / len(pts)
    root.matrix_world = Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Translation(-c)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    xs = [p.x for p in pts]
    zs = [p.z for p in pts]
    cam = bpy.data.objects["cam"]
    cam.location = ((max(xs) + min(xs)) / 2, -10, (max(zs) + min(zs)) / 2)
    cam.data.ortho_scale = max(max(xs) - min(xs), max(zs) - min(zs)) * margin
    os.makedirs(TMP, exist_ok=True)
    tmp = os.path.join(TMP, name + ".png")
    C.render(tmp)
    return tmp


ITEMS = [
    # (name, fbx, rotation degrees XYZ applied to the model before an orthographic -Y view)
    ("Sword", os.path.join(PROPS, "Wayblade.fbx"), (0, -45, 0)),
    ("Shield", os.path.join(PROPS, "BarkShield.fbx"), (0, 0, 0)),
    ("Sling", os.path.join(PROPS, "SeedSling.fbx"), (0, -30, 0)),
    ("Pipe", os.path.join(PROPS, "ReedPipe.fbx"), (0, -45, 0)),
    ("EmberBranch", os.path.join(PROPS, "EmberBranch.fbx"), (0, -40, 0)),
    ("Seeds", os.path.join(PICK, "SeedBag.fbx"), (-10, 0, 0)),
    ("Map", os.path.join(PICK, "MapScroll.fbx"), (15, -20, 0)),
    ("Compass", os.path.join(PICK, "Compass.fbx"), (0, 0, 0)),
    ("BossKey", os.path.join(PICK, "BossKey.fbx"), (0, -30, 0)),
    ("SmallKey", os.path.join(PICK, "SmallKey.fbx"), (0, -35, 0)),
    ("HeartContainer", os.path.join(PICK, "HeartContainer.fbx"), (0, 0, 0)),
    ("HeartPiece", os.path.join(PICK, "HeartPiece.fbx"), (0, 0, 0)),
]

POST = r'''
import sys
from PIL import Image, ImageFilter, ImageChops
src, dst, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
im = Image.open(src).convert("RGBA")
a = im.getchannel("A")
# dark outline + soft drop shadow for HUD readability
k = max(3, im.width // 90)
outline = a.filter(ImageFilter.MaxFilter(k * 2 + 1))
ol = Image.new("RGBA", im.size, (24, 16, 10, 255)); ol.putalpha(outline)
sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
sm = outline.filter(ImageFilter.GaussianBlur(k * 1.5)).point(lambda v: int(v * 0.5))
sh.putalpha(ImageChops.offset(sm, k, k * 2))
out = Image.alpha_composite(Image.alpha_composite(sh, ol), im)
out = out.resize((size, size), Image.LANCZOS)
out.save(dst)
'''


def post(src, dst, size):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    script = os.path.join(TMP, "_post.py")
    with open(script, "w") as f:
        f.write(POST)
    subprocess.run([C.VENV_PY, script, src, dst, str(size)], check=True)


def icons():
    for name, path, rot in ITEMS:
        if not os.path.exists(path):
            print("missing", path)
            continue
        tmp = render_item(name, path, rot, None)
        post(tmp, os.path.join(UI, "Items", f"UI_Item_{name}.png"), 256)
        print("icon", name, flush=True)


# ============================================================================ logo

def text_obj(body, font_path, size, extrude, bevel, offset=0.0, name="txt"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 3
    cu.offset = offset
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_character = 1.04
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler = (math.pi / 2, 0, 0)     # face -Y (towards the camera)
    return ob


def gold_mat(name="LogoGold", base=(1.0, 0.6, 0.16), rough=0.2):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    return m


def flat_mat(name, col, rough=0.6, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*col, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def leaf_mesh(name, base, direction, L, w, thick=0.02):
    d = V(direction).normalized()
    side = d.cross(V((0, -1, 0))).normalized()
    bm = bmesh.new()
    prof = []
    for i in range(17):
        t = i / 16
        prof.append((t, math.sin(math.pi * t ** 0.85) * w / 2))
    outline = [V(base) + d * (t * L) + side * ww for t, ww in prof] + [V(base) + d * (t * L) - side * ww for t, ww in reversed(prof[1:-1])]
    vs = [bm.verts.new(p) for p in outline]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    bmesh.ops.translate(bm, vec=(0, thick, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    # midrib: raise centre line slightly towards the camera
    for v in bm.verts:
        rel = v.co - V(base)
        sd = abs(rel.dot(side))
        v.co.y -= (w / 2 - min(sd, w / 2)) * 0.25
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def smooth_path(pts, sub=6):
    """Catmull-Rom resample so vines curl smoothly."""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


def vine(name, pts, r):
    pts = smooth_path([V(p) for p in pts])
    bm = C.bm_tube(pts, [r * (1 - 0.7 * i / (len(pts) - 1)) for i in range(len(pts))], segs=8, tip_point=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def logo():
    C.reset()
    sc = bpy.context.scene
    sc.render.engine = C._engine()
    sc.render.resolution_x = 2048
    sc.render.resolution_y = 900
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - High Contrast"
    except TypeError:
        pass
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 96
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    # studio environment with a warm top and dark bottom: gold reflects a gradient
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].color = (0.05, 0.04, 0.03, 1)
    rmp.color_ramp.elements[0].position = 0.35
    rmp.color_ramp.elements[1].color = (2.2, 1.7, 1.1, 1)
    rmp.color_ramp.elements[1].position = 0.75
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -1
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], rmp.inputs["Fac"])
    nt.links.new(rmp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = 1.0
    fonts = os.path.join(ROOT, "Assets", "Game", "Art", "Fonts")
    gold = gold_mat()
    gold_light = gold_mat("LogoGoldLight", (1.0, 0.86, 0.52), 0.3)
    green = flat_mat("LogoGreen", (0.03, 0.09, 0.04), 0.5)
    leafm = gold_mat("LogoLeaf", (0.75, 0.9, 0.35), 0.3)
    title = text_obj("ELDERGLEN", os.path.join(fonts, "CinzelDecorative-Black.ttf"), 1.0, 0.06, 0.018, name="title")
    title.data.materials.append(gold)
    back = text_obj("ELDERGLEN", os.path.join(fonts, "CinzelDecorative-Black.ttf"), 1.0, 0.02, 0.0, offset=0.045, name="title_back")
    back.data.materials.append(green)
    back.location.y = 0.12
    sub = text_obj("The Verdant Oath", os.path.join(fonts, "CinzelDecorative-Bold.ttf"), 0.36, 0.03, 0.006, name="sub")
    sub.data.materials.append(gold_light)
    sub.location.z = -0.86
    bpy.context.view_layer.update()
    # measure the title width
    dg = bpy.context.evaluated_depsgraph_get()
    tm = title.evaluated_get(dg).to_mesh()
    xs = [(title.matrix_world @ v.co).x for v in tm.vertices]
    half = max(abs(min(xs)), max(xs))
    title.evaluated_get(dg).to_mesh_clear()
    # rule lines either side of the subtitle + leafy vine flourishes
    for s in (-1, 1):
        x0 = s * 2.05
        x1 = s * (half * 0.92)
        r = vine(f"rule{s}", [V((x0, -0.05, -0.86)), V(((x0 + x1) / 2, -0.05, -0.83)), V((x1, -0.05, -0.86))], 0.022)
        r.data.materials.append(gold)
        # vine curling from the outer letters
        pts = [V((s * (half + 0.05), -0.04, -0.25)), V((s * (half + 0.35), -0.04, 0.0)), V((s * (half + 0.45), -0.04, 0.4)),
               V((s * (half + 0.25), -0.04, 0.65)), V((s * (half + 0.05), -0.04, 0.55))]
        vn = vine(f"vine{s}", pts, 0.035)
        vn.data.materials.append(gold)
        for i, (t, ang, L) in enumerate(((1, 0.3, 0.32), (2, -0.5, 0.36), (2, 0.9, 0.28), (3, 0.2, 0.26), (1, -0.9, 0.3))):
            p = pts[t]
            dirv = V((s * math.cos(ang), 0, math.sin(ang) + 0.3))
            lf = leaf_mesh(f"leaf{s}{i}", p, dirv, L, L * 0.45)
            lf.data.materials.append(leafm if i % 2 else gold)
        # small leaves flanking the subtitle rules
        lf = leaf_mesh(f"rl{s}", V((x1, -0.05, -0.86)), V((s, 0, 0.25)), 0.28, 0.12)
        lf.data.materials.append(leafm)
    # a single gold leaf crest above the centre
    for k, ang in enumerate((90, 60, 120)):
        a = math.radians(ang)
        lf = leaf_mesh(f"crest{k}", V((0, -0.05, 0.55)), V((math.cos(a), 0, math.sin(a))), 0.42 if k == 0 else 0.3, 0.16)
        lf.data.materials.append(gold if k == 0 else leafm)
    # lights
    for name, e, loc, col in (("k", 900, (-4, -6, 5), (1, 0.9, 0.75)), ("f", 300, (5, -5, -1), (0.8, 0.9, 1)), ("r", 700, (0, 4, 3), (1, 1, 1))):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = e
        ld.color = col
        ld.size = 6
        o = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (V((0, 0, 0)) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = (half + 0.75) * 2
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (0, -10, -0.05)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    tmp = os.path.join(TMP, "logo.png")
    os.makedirs(TMP, exist_ok=True)
    C.render(tmp)
    # drop shadow + crop to content, keep 2048 wide
    script = os.path.join(TMP, "_logo_post.py")
    with open(script, "w") as f:
        f.write(r'''
import sys
from PIL import Image, ImageFilter, ImageChops
im = Image.open(sys.argv[1]).convert("RGBA")
a = im.getchannel("A")
sh = Image.new("RGBA", im.size, (8, 14, 6, 0))
sm = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.6))
sh.putalpha(ImageChops.offset(sm, 6, 10))
out = Image.alpha_composite(sh, im)
bb = out.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
pad = 24
top, bot = max(0, bb[1] - pad), min(out.height, bb[3] + pad)
out = out.crop((0, top, out.width, bot))
out.save(sys.argv[2])
''')
    dst = os.path.join(UI, "Logo", "UI_Logo_Elderglen.png")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run([C.VENV_PY, script, tmp, dst], check=True)
    print("logo", dst)


if __name__ == "__main__":
    a = C.args() or ["icons", "logo"]
    if "icons" in a:
        icons()
    if "logo" in a:
        logo()
