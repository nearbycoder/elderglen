"""Diorama renders assembled from the EXPORTED FBX files (so they double as an integration test).

    blender -b -P ArtSource/environment/dioramas.py -- [village] [dungeon] [warden] [field]

Writes ArtSource/_renders/environment/_dioramas/*.png
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import env_core as C  # noqa: E402
import env_materials as EM  # noqa: E402

V = C.V
ENV = C.ENV_OUT
OUT = os.path.join(C.RENDERS, "_dioramas")
_cache = {}


def place(cat, aid, loc=(0, 0, 0), rot_z=0.0, scale=1.0, lod1=False):
    """Import an FBX (first time) and place a linked duplicate of its hierarchy."""
    key = (cat, aid)
    if key not in _cache:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ENV, cat, aid + ".fbx"))
        objs = [o for o in bpy.data.objects if o not in before]
        for o in objs:
            if o.type == "MESH":
                for s in o.material_slots:
                    if s.material:
                        nm = s.material.name.split(".")[0].replace("_imp_", "")   # shared materials were renamed already
                        if nm in EM.MATERIALS:
                            if not s.material.name.startswith("_imp"):
                                s.material.name = "_imp_" + nm
                            s.material = C.get_material(nm)
                if o.name.startswith("collider") or o.name.split(".")[0].endswith(("_LOD1", "_LOD2")):
                    o.hide_render = True
                    o.hide_viewport = True
        roots = [o for o in objs if o.parent is None]
        coll = bpy.data.collections.new(f"src_{aid}")
        for o in objs:
            for c in o.users_collection:
                c.objects.unlink(o)
            coll.objects.link(o)
        _cache[key] = (coll, roots)
    coll, roots = _cache[key]
    inst = bpy.data.objects.new(f"{aid}_inst", None)
    inst.instance_type = "COLLECTION"
    inst.instance_collection = coll
    bpy.context.scene.collection.objects.link(inst)
    inst.location = loc
    inst.rotation_euler = (0, 0, rot_z)
    inst.scale = (scale, scale, scale)
    return inst


def ground(size, mat, z=0.0, loc=(0, 0)):
    bm = C.bm_box((size, size, 0.05), center=(loc[0], loc[1], z - 0.025))
    C.box_uv(bm, EM.metres(mat), (0, 0))
    me = bpy.data.meshes.new("ground")
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for d in ca.data:
        d.color_srgb = (1, 1, 1, 1)
    me.materials.append(C.get_material(mat))
    ob = bpy.data.objects.new("ground", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def strip(points, width, mat, z=0.01):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    pts = [V(p) for p in points]
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        s = V((-d.y, d.x, 0))
        w = width * (0.85 + 0.15 * math.sin(i * 1.3))
        rows.append((bm.verts.new(p + s * w / 2 + V((0, 0, z))), bm.verts.new(p - s * w / 2 + V((0, 0, z)))))
    for i in range(len(rows) - 1):
        bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
    C.box_uv(bm, EM.metres(mat), (0, 0))
    me = bpy.data.meshes.new("strip")
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for d in ca.data:
        d.color_srgb = (1, 1, 1, 1)
    me.materials.append(C.get_material(mat))
    ob = bpy.data.objects.new("path", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def scene_base(res=(1600, 900), sun=(55, 0, 40), sun_e=3.5, sky=0.9, fog=0.0):
    _cache.clear()
    C.reset()
    C.setup_studio(ground=False, sun_angle=sun, sun_strength=sun_e, sky_strength=sky)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 96
    if fog > 0:
        # aerial haze: a bounded volume box (a world volume would swallow the sky and the sun)
        bm = C.bm_box((240, 240, 60), center=(0, 0, 29.9))
        me = bpy.data.meshes.new("haze")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("haze", me)
        sc.collection.objects.link(ob)
        m = bpy.data.materials.new("HazeMat")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.remove(nt.nodes["Principled BSDF"])
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Density"].default_value = fog
        vol.inputs["Color"].default_value = (0.8, 0.86, 0.9, 1)
        nt.links.new(vol.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
        me.materials.append(m)
    return sc


def camera(loc, target, fov=50):
    cam = bpy.data.objects["PreviewCam"]
    cam.data.angle = math.radians(fov)
    cam.data.clip_end = 600
    cam.location = loc
    cam.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()


def point_light(loc, energy, color=(1.0, 0.65, 0.3), radius=0.15):
    ld = bpy.data.lights.new("pl", "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    o = bpy.data.objects.new("pl", ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


# ============================================================================ village corner

def village():
    scene_base(sun=(58, 0, -35), sun_e=3.8, fog=0.006)
    rnd = random.Random(5)
    ground(140, "M_TerrainGrass")
    strip([(-30, -16, 0), (-14, -12, 0), (-4, -9, 0), (4, -6, 0), (12, -2, 0), (22, 4, 0), (30, 12, 0)], 3.0, "M_TerrainDirtPath", 0.012)
    strip([(-3, -9, 0), (-2.5, -4, 0), (-1.2, -1.0, 0)], 1.6, "M_TerrainCobble", 0.02)
    # homes
    place("Village", "House_Stump_A", (-1, 3, 0), math.radians(-10))
    place("Village", "House_Stilt_A", (12, 9, 0), math.radians(-35))
    place("Village", "Shop_Pell", (-13, 5, 0), math.radians(18))
    place("Village", "House_Ysolde", (6, 24, 0), math.radians(-15))
    place("Village", "House_Stump_B", (-24, 18, 0), math.radians(25))
    # giant trees walling the glade
    place("Trees", "Tree_Giant_A", (-38, 38, 0), 0.4)
    place("Trees", "Tree_Giant_B", (30, 40, 0), 2.1)
    place("Trees", "Tree_Giant_A", (48, 6, 0), 4.0)
    place("Trees", "Tree_Oak_B", (20, -6, 0), 1.0)
    place("Trees", "Tree_Oak_A", (-22, -2, 0), 2.0)
    place("Trees", "Tree_Birch_A", (5, 12, 0), 0.5)
    place("Trees", "Tree_Pine_B", (-32, 26, 0), 0.0)
    # props
    place("Village", "Well", (5.5, -3.0, 0), 0.3)
    place("Village", "LanternPost", (-4, -8.5, 0), math.radians(10))
    place("Village", "LanternPost", (7, -4.5, 0), math.radians(-30))
    place("Village", "Fence_2m", (-7.5, -11, 0), math.radians(20))
    place("Village", "Fence_2m", (-9.5, -11.7, 0), math.radians(20))
    place("Village", "Fence_Picket_2m", (10, 1, 0), math.radians(-60))
    place("Village", "Barrel", (-9.0, 0.6, 0))
    place("Village", "Crate", (-8.3, 1.4, 0), 0.4)
    place("Village", "Pot_A", (2.4, -1.0, 0))
    place("Village", "Pot_B", (2.9, -0.5, 0))
    place("Village", "Signpost", (-6.5, -12.5, 0), 0.5)
    place("Village", "Bench", (8.5, -5.5, 0), math.radians(-30))
    place("Village", "Woodpile", (-4.2, 6.2, 0), 0.6)
    place("Village", "TrainingDummy", (16, -1, 0), 0.4)
    place("Village", "Bunting_6m", (-6.5, -2, 4.0), 0.3)
    place("Rocks", "Boulder_A", (-16, -9, 0), 1.0)
    place("Rocks", "Rock_Medium_A", (14, -9, 0), 0.4)
    for k in range(70):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(3, 30)
        x, y = math.cos(a) * r, math.sin(a) * r - 2
        if abs(y - (-9 + x * 0.3)) < 2.2:  # keep the path clear-ish
            continue
        kind = rnd.random()
        if kind < 0.45:
            place("Foliage", rnd.choice(["Grass_A", "Grass_B", "Grass_C", "GrassPatch_A"]), (x, y, 0), rnd.uniform(0, 6))
        elif kind < 0.6:
            place("Foliage", rnd.choice(["Flowers_Daisy", "Flowers_Bluebell", "Flowers_Poppy", "Flowers_Lupin"]), (x, y, 0), rnd.uniform(0, 6))
        elif kind < 0.75:
            place("Foliage", rnd.choice(["Fern_A", "Fern_B"]), (x, y, 0), rnd.uniform(0, 6))
        elif kind < 0.88:
            place("Foliage", rnd.choice(["Bush_Cuttable_A", "Bush_Cuttable_B", "Bush_Large_A"]), (x, y, 0), rnd.uniform(0, 6))
        else:
            place("Foliage", rnd.choice(["Mushroom_Red", "Mushroom_Brown"]), (x, y, 0), rnd.uniform(0, 6))
    camera((-2, -26, 6.5), (1, 4, 3.0), 52)
    C.render(os.path.join(OUT, "village_corner.png"))
    camera((14, -14, 2.2), (-2, 6, 3.5), 60)
    C.render(os.path.join(OUT, "village_corner_low.png"))


# ============================================================================ dungeon room

def dungeon():
    scene_base(sun=(70, 0, 20), sun_e=0.0, sky=0.03, fog=0.012)
    sc = bpy.context.scene
    # 3 x 3 tiles: x, y in {-4, 0, 4}; room edges at +-6
    for i in (-4, 0, 4):
        for j in (-4, 0, 4):
            place("Dungeon", "Dng_Floor_Roots" if (i + j) % 8 == 0 else "Dng_Floor_Stone", (i, j, 0))
    # walls: inner face looks local -Y; rotate so it faces the room centre
    for x in (-4, 0, 4):
        place("Dungeon", "Dng_Wall_Door" if x == 0 else ("Dng_Wall_Roots" if x == 4 else "Dng_Wall_Plain"), (x, 6, 0), 0.0)
        pass  # south wall left open: cutaway for the camera
    for y in (-4, 0, 4):
        # local -Y (inner face) must point at the room centre: east wall rot -90, west wall rot +90
        place("Dungeon", "Dng_Wall_Vines" if y == 0 else "Dng_Wall_Plain", (6, y, 0), -math.pi / 2)
        place("Dungeon", "Dng_Wall_Cracked" if y == 0 else "Dng_Wall_Roots", (-6, y, 0), math.pi / 2)
    for x in (-6, 6):
        place("Dungeon", "Dng_Corner_Pillar", (x, 6, 0))
    place("Dungeon", "Dng_Door_Locked", (0, 6, 0), 0.0)
    place("Dungeon", "Dng_Chest_Big", (3.5, 3.8, 0), math.radians(200))
    place("Dungeon", "Dng_PushBlock", (-3, 2, 0), 0.0)
    place("Dungeon", "Dng_FloorSwitch", (-3, -2.5, 0))
    place("Dungeon", "Dng_Pot_A", (5.0, -5.0, 0))
    place("Dungeon", "Dng_Pot_B", (4.3, -5.3, 0))
    place("Dungeon", "Dng_Pot_A", (-5.0, 5.0, 0))
    place("Dungeon", "Dng_Brazier", (-2.0, 4.8, 0))
    place("Dungeon", "Dng_Brazier", (2.0, 4.8, 0))
    place("Dungeon", "Dng_HangingRoots_A", (1.5, -1.0, 6.0))
    place("Dungeon", "Dng_HangingRoots_B", (-2.5, 3.0, 6.0))
    place("Dungeon", "Dng_EyeSwitch", (5.95, 3.0, 3.2), -math.pi / 2)
    for (x, y, r) in ((-5.95, -2.0, math.pi / 2), (-5.95, 2.0, math.pi / 2), (5.95, -2.0, -math.pi / 2), (-2.0, 5.95, 0.0)):
        place("Dungeon", "Dng_Torch_Wall", (x, y, 2.2), r)
        out = Matrix.Rotation(r, 3, "Z") @ V((0, -1, 0))      # the torch's local -Y in world space
        point_light(V((x, y, 2.95)) + out * 0.4, 160)
    for x in (-2.0, 2.0):
        point_light((x, 4.8, 1.5), 260)
    point_light((3.5, 3.0, 1.4), 40, (1.0, 0.8, 0.4))
    place("Foliage", "Mushroom_Glow", (-5.2, -5.0, 0), 0.0)
    place("Foliage", "Mushroom_Glow", (5.1, 1.6, 0), 1.0)
    point_light((-5.0, -4.8, 0.6), 30, (0.3, 1.0, 0.85), 0.3)
    # cool fill from above (moonlight shaft through roots)
    ld = bpy.data.lights.new("shaft", "SPOT")
    ld.energy = 1500
    ld.color = (0.6, 0.75, 1.0)
    ld.spot_size = math.radians(30)
    o = bpy.data.objects.new("shaft", ld)
    sc.collection.objects.link(o)
    o.location = (1.0, -1.0, 14)
    point_light((0, -3, 5.0), 120, (0.55, 0.65, 0.9), 2.0)
    camera((-1.5, -11.5, 5.0), (0.3, 2.0, 1.8), 60)
    C.render(os.path.join(OUT, "dungeon_room.png"))


def dungeon_ceiling():
    """Ceiling tiles laid edge to edge over a closed 12 x 12 m room (walls on all sides, back to back
    with a neighbouring room's walls on the east line), seen from inside and from above."""
    scene_base(sun=(70, 0, 20), sun_e=0.0, sky=0.03, fog=0.01)
    for i in (-4, 0, 4):
        for j in (-4, 0, 4):
            place("Dungeon", "Dng_Floor_Stone", (i, j, 0))
            place("Dungeon", "Dng_Ceiling", (i, j, 6.0), (0.0 if (i + j) % 8 else math.pi / 2) * 0)
    for x in (-4, 0, 4):
        place("Dungeon", "Dng_Wall_Roots" if x == 4 else "Dng_Wall_Plain", (x, 6, 0), 0.0)
        place("Dungeon", "Dng_Wall_Plain_B" if x else "Dng_Wall_Door", (x, -6, 0), math.pi)
    for y in (-4, 0, 4):
        place("Dungeon", "Dng_Wall_Vines" if y == 0 else "Dng_Wall_Roots", (6, y, 0), -math.pi / 2)
        place("Dungeon", "Dng_Wall_Plain", (6, y, 0), math.pi / 2)        # neighbour room's wall, back to back
        place("Dungeon", "Dng_Wall_Cracked" if y == 0 else "Dng_Wall_Roots", (-6, y, 0), math.pi / 2)
    for x in (-6, 6):
        for y in (-6, 6):
            place("Dungeon", "Dng_Corner_Pillar", (x, y, 0))
    for (x, y, r) in ((-5.95, -2.0, math.pi / 2), (-5.95, 2.0, math.pi / 2), (5.95, -2.0, -math.pi / 2), (-2.0, 5.95, 0.0)):
        place("Dungeon", "Dng_Torch_Wall", (x, y, 2.2), r)
        out = Matrix.Rotation(r, 3, "Z") @ V((0, -1, 0))
        point_light(V((x, y, 2.95)) + out * 0.4, 220)
    point_light((0, 0, 3.0), 400, (0.7, 0.75, 0.9), 3.0)
    camera((-3.5, -4.5, 1.6), (1.5, 2.5, 5.6), 70)
    C.render(os.path.join(OUT, "dungeon_ceiling_inside.png"))
    for o in bpy.data.objects:
        if o.name.startswith("Dng_Ceiling"):
            o.hide_render = True
    sun = bpy.data.objects.get("PreviewSun")
    if sun:
        sun.data.energy = 3.0
    camera((-9, -12, 16), (1, 1, 5), 55)
    C.render(os.path.join(OUT, "dungeon_wall_tops.png"))


def warden():
    scene_base(sun=(50, 0, -40), sun_e=3.6, sky=0.9, fog=0.012)
    ground(160, "M_TerrainForestFloor")
    strip([(0, -40, 0), (0, -20, 0), (0, -9, 0)], 3.2, "M_TerrainCobble", 0.015)
    place("Warden", "Warden_Statue", (0, 0, 0))
    place("Warden", "Warden_Rubble_A", (-7, -9, 0), 0.8)
    place("Warden", "Warden_Rubble_B", (8, -6, 0), 2.0)
    rnd = random.Random(9)
    for k, (x, y) in enumerate(((-26, 14), (24, 18), (-34, -8), (32, -12), (0, 34))):
        place("Trees", "Tree_Giant_B" if k % 2 else "Tree_Giant_A", (x, y, 0), rnd.uniform(0, 6))
    for k in range(80):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(9, 30)
        x, y = math.cos(a) * r, math.sin(a) * r
        if abs(x) < 2.5 and y < 0:
            continue
        place("Foliage", rnd.choice(["Fern_A", "Fern_B", "Grass_A", "Grass_B", "Bush_Large_B", "Mushroom_Pale", "Flowers_Bluebell"]),
              (x, y, 0), rnd.uniform(0, 6))
    for k in range(6):
        a = rnd.uniform(0, math.tau)
        place("Rocks", rnd.choice(["Rock_Medium_A", "Rock_Medium_B", "Boulder_C"]), (math.cos(a) * 14, math.sin(a) * 14, 0), rnd.uniform(0, 6))
    camera((-15, -33, 3.5), (0, 0, 8.0), 46)
    C.render(os.path.join(OUT, "warden_grove.png"))


def field():
    scene_base(sun=(60, 0, -60), sun_e=4.0, sky=1.0, fog=0.004)
    ground(300, "M_TerrainFieldFlowers")
    # river channel under the bridge (riverbed strip, sunk)
    strip([(-3, -80, 0), (-2, -30, 0), (0, 0, 0), (2, 30, 0), (3, 80, 0)], 12.0, "M_TerrainRiverbedSand", -1.6)
    place("Field", "StoneBridge", (0, 0, 0), math.pi / 2)
    place("Field", "Ruin_Arch_A", (-18, 14, 0), 0.4)
    place("Field", "Ruin_Arch_B", (-26, 20, 0), 0.2)
    place("Field", "Ruin_Wall_A", (-22, 8, 0), 0.6)
    place("Field", "Pillar_Broken_A", (-14, 22, 0))
    place("Field", "Pillar_A", (-30, 12, 0))
    place("Field", "StandingStone_A", (20, 18, 0), 0.4)
    place("Field", "StandingStone_B", (24, 22, 0), 1.4)
    place("Field", "Waystone", (17, 24, 0), 3.0)
    place("Field", "Signpost_Field", (-9, -4, 0), 0.6)
    place("Trees", "Tree_Field_A", (30, -6, 0), 1.0)
    place("Rocks", "Cliff_C", (-10, 70, 0), 0.0)
    place("Rocks", "Cliff_B", (0, 70.5, 0), 0.05)
    place("Rocks", "Cliff_D", (10, 70, 0), -0.05)
    rnd = random.Random(3)
    for k in range(80):
        x, y = rnd.uniform(-45, 45), rnd.uniform(-15, 55)
        if abs(x) < 8:
            continue
        place("Foliage", rnd.choice(["Grass_A", "Grass_B", "Grass_C", "Grass_D", "Flowers_Daisy", "Flowers_Poppy"]), (x, y, 0), rnd.uniform(0, 6))
    for k in range(10):
        place("Foliage", "Reeds_A", (rnd.choice([-6.3, 6.3]) + rnd.uniform(-0.5, 0.5), rnd.uniform(-30, 30), -0.3), rnd.uniform(0, 6))
    camera((-14, -26, 6), (-4, 12, 2.5), 58)
    C.render(os.path.join(OUT, "greenreach_field.png"))


if __name__ == "__main__":
    a = C.args() or ["village", "dungeon", "dungeon_ceiling", "warden", "field"]
    for k in a:
        print("==>", k, flush=True)
        globals()[k]()
