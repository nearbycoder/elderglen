"""UV unwrap + Cycles bake for Elderglen characters.

Every region (material slot `R_<region>` on the build mesh) gets a procedural node material from a
small spec (colours, noise variation, pattern, roughness, metal). A per-corner colour attribute
`tint` painted in numpy (blush, freckles, hem darkening, gradients) multiplies the base colour.
Bakes: base colour (DIFFUSE/COLOR), AO (large + small radius, multiplied into the albedo), roughness
and metal -> mask (R metallic, G AO, A smoothness). Then the build materials are replaced by one
`M_<Id>` material using the baked textures, and the manifest entry is written.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np

import char_core as C


# ----------------------------------------------------------------------------- node helpers

class NB:
    def __init__(self, mat):
        self.m = mat
        self.nt = mat.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self.x = -1200

    def node(self, kind, **inputs):
        nd = self.n.new(kind)
        nd.location = (self.x, len(self.n) * -40)
        self.x += 60
        for k, v in inputs.items():
            if hasattr(nd, k) and not isinstance(v, (int, float, tuple)) or k in ("blend_type", "data_type", "operation", "noise_dimensions", "wave_type", "bands_direction", "rings_direction", "feature", "distance", "attribute_name", "attribute_type", "noise_type", "voronoi_dimensions", "wave_profile", "interpolation", "color_mapping"):
                setattr(nd, k, v)
            else:
                nd.inputs[k].default_value = v
        return nd

    def link(self, a, b):
        self.l.new(a, b)

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = blend
        m.clamp_result = True
        self._set(m.inputs[0], fac)
        self._set(m.inputs[6], a)
        self._set(m.inputs[7], b)
        return m.outputs[2]

    def math(self, op, a, b=0.0, clamp=False):
        m = self.n.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        self._set(m.inputs[0], a)
        self._set(m.inputs[1], b)
        return m.outputs[0]

    def _set(self, sock, val):
        if hasattr(val, "links") or hasattr(val, "is_output"):
            self.l.new(val, sock)
        elif isinstance(val, str):
            sock.default_value = (*C.srgb(val), 1.0)
        else:
            sock.default_value = val

    def coord(self, scale=(1, 1, 1)):
        tc = self.n.new("ShaderNodeTexCoord")
        mp = self.n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        self.l.new(tc.outputs["Object"], mp.inputs["Vector"])
        return mp.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.55, vec=None, distortion=0.0):
        nd = self.n.new("ShaderNodeTexNoise")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        nd.inputs["Distortion"].default_value = distortion
        if vec is not None:
            self.l.new(vec, nd.inputs["Vector"])
        return nd.outputs["Fac"]

    def ramp(self, fac, stops):
        r = self.n.new("ShaderNodeValToRGB")
        cr = r.color_ramp
        while len(cr.elements) > len(stops):
            cr.elements.remove(cr.elements[-1])
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position = pos
            el.color = (*C.srgb(col), 1) if isinstance(col, str) else (col, col, col, 1)
        self._set(r.inputs[0], fac)
        return r.outputs[0]

    def attr(self, name, out="Color"):
        a = self.n.new("ShaderNodeAttribute")
        a.attribute_name = name
        a.attribute_type = "GEOMETRY"
        return a.outputs[out]


def region_material(name, spec):
    """Build the procedural material for one region."""
    m = bpy.data.materials.get("R_" + name) or bpy.data.materials.new("R_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    base = spec.get("base", "#888888")
    col = base
    sc = spec.get("scale", 1.0)
    vec = nb.coord((1, 1, 1))
    pat = spec.get("pattern")
    if "var" in spec:
        n1 = nb.noise(spec.get("noise", 18.0) * sc, 4.0, 0.6, vec)
        n1 = nb.ramp(n1, [(0.3, 0.0), (0.7, 1.0)])
        col = nb.mix(nb.math("MULTIPLY", n1, spec.get("var_amt", 0.5)), col, spec["var"])
    if pat == "weave":
        # fine cross-hatched weave + slub noise
        w1 = nb.n.new("ShaderNodeTexWave")
        w1.wave_type = "BANDS"
        w1.bands_direction = "X"
        w1.inputs["Scale"].default_value = spec.get("pscale", 260.0)
        w1.inputs["Distortion"].default_value = 2.0
        nb.link(vec, w1.inputs["Vector"])
        w2 = nb.n.new("ShaderNodeTexWave")
        w2.wave_type = "BANDS"
        w2.bands_direction = "Z"
        w2.inputs["Scale"].default_value = spec.get("pscale", 260.0)
        w2.inputs["Distortion"].default_value = 2.0
        nb.link(vec, w2.inputs["Vector"])
        wv = nb.math("MULTIPLY", nb.math("ADD", w1.outputs["Fac"], w2.outputs["Fac"]), 0.5)
        col = nb.mix(nb.math("MULTIPLY", wv, spec.get("pamt", 0.12)), col, "#000000", "MULTIPLY")
        slub = nb.noise(120.0 * sc, 2.0, 0.5, nb.coord((1, 1, 6)))
        col = nb.mix(nb.math("MULTIPLY", nb.ramp(slub, [(0.45, 0.0), (0.75, 1.0)]), 0.1), col, "#ffffff", "OVERLAY")
    elif pat == "leather":
        vo = nb.n.new("ShaderNodeTexVoronoi")
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = spec.get("pscale", 180.0)
        nb.link(vec, vo.inputs["Vector"])
        cr = nb.ramp(vo.outputs["Distance"], [(0.0, 0.0), (0.08, 1.0)])
        col = nb.mix(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, cr), spec.get("pamt", 0.25)), col, "#000000", "MIX")
        scuff = nb.noise(9.0 * sc, 5.0, 0.7, vec)
        col = nb.mix(nb.math("MULTIPLY", nb.ramp(scuff, [(0.55, 0.0), (0.8, 1.0)]), 0.35), col, spec.get("scuff", "#c8a07a"), "SOFT_LIGHT")
    elif pat == "hair":
        st = nb.noise(spec.get("pscale", 60.0), 6.0, 0.6, nb.coord(spec.get("pvec", (40, 40, 3))))
        col = nb.mix(nb.ramp(st, [(0.3, 0.0), (0.7, 1.0)]), spec.get("dark", base), spec.get("light", base))
        if "var" in spec:
            # broad patches of the variation colour on top of the strands (fur markings, plumage)
            n3 = nb.noise(spec.get("noise", 12.0) * sc, 3.0, 0.5, vec)
            col = nb.mix(nb.math("MULTIPLY", nb.ramp(n3, [(0.35, 0.0), (0.65, 1.0)]), spec.get("var_amt", 0.4)), col, spec["var"])
    elif pat == "spots":
        # dapples: soft round spots (voronoi F1), optionally a second smaller set in another colour
        for key, scale_key, col_key, amt_key, size_key in (("spots", "pscale", "spot", "pamt", "spot_size"), ("spots2", "pscale2", "spot2", "pamt2", "spot_size2")):
            if col_key not in spec:
                continue
            vo = nb.n.new("ShaderNodeTexVoronoi")
            vo.feature = "F1"
            vo.inputs["Scale"].default_value = spec.get(scale_key, 40.0)
            vo.inputs["Randomness"].default_value = 1.0
            nb.link(vec, vo.inputs["Vector"])
            r = spec.get(size_key, 0.22)
            sp = nb.ramp(vo.outputs["Distance"], [(r * 0.75, 1.0), (r * 1.25, 0.0)])
            # thin the spots out with a noise gate so they are not everywhere
            gate = nb.ramp(nb.noise(spec.get("gate_scale", 6.0), 2.0, 0.5, vec), [(spec.get("gate", 0.45), 0.0), (spec.get("gate", 0.45) + 0.08, 1.0)])
            col = nb.mix(nb.math("MULTIPLY", nb.math("MULTIPLY", sp, gate), spec.get(amt_key, 0.8)), col, spec[col_key])
    elif pat == "metal":
        sc2 = nb.noise(40.0, 6.0, 0.7, vec)
        col = nb.mix(nb.math("MULTIPLY", nb.ramp(sc2, [(0.4, 0.0), (0.75, 1.0)]), 0.6), col, spec.get("var", "#5a4020"))
    elif pat == "bark":
        w = nb.n.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = "X"
        w.inputs["Scale"].default_value = spec.get("pscale", 30.0)
        w.inputs["Distortion"].default_value = 8.0
        w.inputs["Detail"].default_value = 6.0
        nb.link(nb.coord((1, 1, 0.12)), w.inputs["Vector"])
        col = nb.mix(nb.math("MULTIPLY", w.outputs["Fac"], spec.get("pamt", 0.55)), col, spec.get("dark", "#2a1a10"))
    elif pat == "skin":
        n2 = nb.noise(70.0, 3.0, 0.5, vec)
        col = nb.mix(nb.math("MULTIPLY", n2, 0.06), col, "#b05040", "MIX")
    elif pat == "wood":
        w = nb.n.new("ShaderNodeTexWave")
        w.wave_type = "RINGS"
        w.inputs["Scale"].default_value = spec.get("pscale", 6.0)
        w.inputs["Distortion"].default_value = 6.0
        w.inputs["Detail"].default_value = 4.0
        nb.link(nb.coord(spec.get("pvec", (1, 1, 0.08))), w.inputs["Vector"])
        col = nb.mix(nb.math("MULTIPLY", w.outputs["Fac"], spec.get("pamt", 0.4)), col, spec.get("dark", "#3a2414"))
    elif pat == "stripes":
        w = nb.n.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = spec.get("pdir", "Z")
        w.wave_profile = "SAW"
        w.inputs["Scale"].default_value = spec.get("pscale", 40.0)
        w.inputs["Distortion"].default_value = spec.get("pdistort", 0.0)
        nb.link(vec, w.inputs["Vector"])
        stp = nb.math("GREATER_THAN", w.outputs["Fac"], spec.get("pcut", 0.5))
        col = nb.mix(nb.math("MULTIPLY", stp, spec.get("pamt", 1.0)), col, spec.get("stripe", "#ffffff"))
    elif pat == "plaid":
        acc = None
        for d_, sc_ in (("X", spec.get("pscale", 30.0)), ("Z", spec.get("pscale", 30.0))):
            w = nb.n.new("ShaderNodeTexWave")
            w.wave_type = "BANDS"
            w.bands_direction = d_
            w.wave_profile = "SAW"
            w.inputs["Scale"].default_value = sc_
            nb.link(vec, w.inputs["Vector"])
            band_ = nb.math("GREATER_THAN", w.outputs["Fac"], 0.62)
            acc = band_ if acc is None else nb.math("ADD", acc, band_)
        col = nb.mix(nb.math("MULTIPLY", acc, 0.5), col, spec.get("stripe", "#202020"))
    elif pat == "eye":
        uv = nb.attr("eye_uv", "Vector")
        sep = nb.n.new("ShaderNodeSeparateXYZ")
        nb.link(uv, sep.inputs[0])
        ox, oy = spec.get("look", (0.0, 0.0))
        dx = nb.math("SUBTRACT", sep.outputs[0], ox)
        dy = nb.math("SUBTRACT", sep.outputs[1], oy)
        r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dy, dy)))
        ang = nb.math("ARCTAN2", dy, dx)
        ir = spec.get("iris_r", 0.62)
        pr = spec.get("pupil_r", 0.27)
        rn = nb.math("DIVIDE", r, ir)
        streak = nb.n.new("ShaderNodeTexNoise")
        streak.noise_dimensions = "2D"
        streak.inputs["Scale"].default_value = 6.0
        comb = nb.n.new("ShaderNodeCombineXYZ")
        nb.link(nb.math("MULTIPLY", ang, 3.0), comb.inputs[0])
        nb.link(nb.math("MULTIPLY", rn, 0.6), comb.inputs[1])
        nb.link(comb.outputs[0], streak.inputs["Vector"])
        iris = nb.ramp(rn, [(0.0, spec.get("iris_in", "#c8a040")), (0.45, spec.get("iris_mid", "#6a8a3a")),
                            (0.86, spec.get("iris_out", "#3a5a2a")), (1.0, "#1a2414")])
        iris = nb.mix(nb.math("MULTIPLY", streak.outputs["Fac"], 0.45), iris, "#000000", "OVERLAY")
        scl = nb.ramp(r, [(0.0, "#f4efe8"), (0.75, "#ede6dc"), (1.0, "#d8b8b0")])
        col_e = nb.mix(nb.math("GREATER_THAN", rn, 1.0), iris, scl)
        # soft iris edge
        col_e = nb.mix(nb.math("MULTIPLY", nb.ramp(rn, [(0.95, 0.0), (1.04, 1.0)]), 1.0), iris, scl)
        pup = nb.ramp(nb.math("DIVIDE", r, pr), [(0.85, 1.0), (1.0, 0.0)])
        col_e = nb.mix(pup, col_e, "#0a0806")
        # catchlights
        for (cx, cy, cr_, s) in spec.get("catch", [(-0.22, 0.26, 0.13, 1.0), (0.2, -0.18, 0.06, 0.8)]):
            ddx = nb.math("SUBTRACT", sep.outputs[0], cx + ox)
            ddy = nb.math("SUBTRACT", sep.outputs[1], cy + oy)
            rr = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", ddx, ddx), nb.math("MULTIPLY", ddy, ddy)))
            cm = nb.ramp(nb.math("DIVIDE", rr, cr_), [(0.7, s), (1.0, 0.0)])
            col_e = nb.mix(cm, col_e, "#ffffff")
        col = col_e
    # tint attribute (painted in numpy)
    tint = nb.attr("tint")
    col = nb.mix(1.0, col, tint, "MULTIPLY")
    if isinstance(col, str):
        bsdf.inputs["Base Color"].default_value = (*C.srgb(col), 1)
    else:
        nt.links.new(col, bsdf.inputs["Base Color"])
    rough = spec.get("rough", 0.7)
    if "rough_var" in spec:
        rn_ = nb.noise(30.0, 3.0, 0.5, vec)
        nt.links.new(nb.math("ADD", nb.math("MULTIPLY", rn_, spec["rough_var"]), rough - spec["rough_var"] * 0.5), bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    if spec.get("emit"):
        bsdf.inputs["Emission Color"].default_value = (*C.srgb(spec["emit"]), 1)
        bsdf.inputs["Emission Strength"].default_value = spec.get("emit_strength", 1.0)
    m["metal"] = spec.get("metal", 0.0)
    return m


def setup_region_materials(obj, specs):
    for slot in obj.material_slots:
        if slot.material and slot.material.name.startswith("R_"):
            rn = slot.material.name[2:]
            spec = specs.get(rn)
            if spec is None:
                print("WARNING: no material spec for region", rn)
                spec = {"base": "#ff00ff"}
            slot.material = region_material(rn, spec)


# ----------------------------------------------------------------------------- tint painting

def set_tint(obj, vert_rgb):
    """vert_rgb: (V, 3) linear-ish multipliers (1 = no change), written per corner."""
    me = obj.data
    if "tint" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["tint"])
    a = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
    li = np.zeros(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", li)
    cols = np.ones((len(me.loops), 4), dtype=np.float32)
    cols[:, :3] = np.asarray(vert_rgb)[li]
    a.data.foreach_set("color", cols.ravel())


# ----------------------------------------------------------------------------- UVs

def face_groups(obj, attr="uvgroup"):
    me = obj.data
    if attr not in me.attributes:
        return np.zeros(len(me.polygons), dtype=np.int32)
    a = me.attributes[attr]
    vals = np.zeros(len(a.data), dtype=np.int32)
    a.data.foreach_get("value", vals)
    if a.domain == "POINT":
        pv = np.array([p.vertices[0] for p in me.polygons])
        return vals[pv]
    return vals


def unwrap(obj, density=None, margin=0.003, angle=80.0, size=2048, margin_px=4, split_regions=False, free_rect=None):
    """Smart-project each uv group separately, rescale each group's islands to its texel density
    weight, then pack everything into one atlas with a fixed `margin_px` gap at the atlas size
    (FRACTION margins: the default scaled margins wasted half the atlas).
    Faces with a non-zero `uvfixed` attribute keep the UVs they already have (hand-made UVs, e.g.
    painted wing cards); the other faces are then packed into `free_rect` (u0, v0, u1, v1)."""
    density = density or {}
    groups = face_groups(obj)
    fixed = face_groups(obj, "uvfixed") > 0
    C.activate(obj)
    me = obj.data
    if not fixed.any():
        for uv in list(me.uv_layers):
            me.uv_layers.remove(uv)
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for uv in list(me.uv_layers):
        if uv.name != "UVMap":
            me.uv_layers.remove(uv)
    uvl = me.uv_layers["UVMap"]
    me.uv_layers.active = uvl
    uvl.active_render = True
    # project each (uv group, region) separately: a region border is always a UV seam, so a pocket of
    # another region (the mouth slit inside the lips) can never fold over its neighbours in UV space,
    # and no colour bleeds across region borders at lower mips
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    proj = groups.astype(np.int64) * 1000 + (mi if split_regions else 0)
    for g in np.unique(proj[~fixed]):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        sel = (proj == g) & ~fixed
        me.polygons.foreach_set("select", sel)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    # rescale per group to a common density times the group's weight
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    a3 = np.array([f.calc_area() for f in bm.faces])
    def uv_area(f):
        pts = [l[uvl].uv for l in f.loops]
        s = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            s += x1 * y2 - x2 * y1
        return abs(s) * 0.5
    a2 = np.array([uv_area(f) for f in bm.faces])
    for g in np.unique(groups[~fixed]):
        sel = (groups == g) & ~fixed
        ratio = math.sqrt(a3[sel].sum() / max(a2[sel].sum(), 1e-12))
        s = ratio * density.get(int(g), 1.0)
        for i in np.nonzero(sel)[0]:
            for l in bm.faces[int(i)].loops:
                l[uvl].uv = l[uvl].uv * s
    bm.to_mesh(me)
    bm.free()
    _pack_free(me, fixed, size, margin_px, free_rect)


def _pack_free(me, fixed, size, margin_px, free_rect=None):
    """Pack the islands of the non-fixed faces into the unit square (or into `free_rect`)."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    me.polygons.foreach_set("select", ~fixed)
    rect = free_rect or (0.0, 0.0, 1.0, 1.0)
    span = min(rect[2] - rect[0], rect[3] - rect[1])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    # ACTIVE_UDIM: always pack into the unit square (CLOSEST_UDIM would pick the tile nearest to the
    # projected islands, which can be tile 1002 for off-centre parts)
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", margin=margin_px / float(size) / span, margin_method="FRACTION",
                            scale=True, shape_method="CONCAVE", udim_source="ACTIVE_UDIM")
    bpy.ops.object.mode_set(mode="OBJECT")
    if free_rect is not None:
        uvl = me.uv_layers.active.data
        uv = np.zeros(len(uvl) * 2)
        uvl.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        li = np.zeros(len(me.loops), dtype=np.int64)
        fl = np.zeros(len(me.polygons), dtype=np.int64)
        me.polygons.foreach_get("loop_start", fl)
        cnt = np.zeros(len(me.polygons), dtype=np.int64)
        me.polygons.foreach_get("loop_total", cnt)
        free_loops = np.concatenate([np.arange(a, a + n) for a, n, fx in zip(fl, cnt, fixed) if not fx]) if (~fixed).any() else np.zeros(0, int)
        uv[free_loops, 0] = rect[0] + uv[free_loops, 0] * (rect[2] - rect[0])
        uv[free_loops, 1] = rect[1] + uv[free_loops, 1] * (rect[3] - rect[1])
        uvl.foreach_set("uv", uv.ravel())
        me.update()


def seam_unwrap(obj, polylines, density=None, size=1024, margin_px=3, method="ANGLE_BASED", seam_frac=0.85):
    """Hand-placed seams for tube-built characters (twig skeletons, bramble spiders): every vertex is
    assigned to the nearest polyline (a limb, strand, rib or body axis) and given an angle around
    it. Edges that cross the angle wrap, that join two different polylines, or that lie on a region
    border are seams, so each tube flattens to one strip and each body to one pelt. Islands are then
    unwrapped (angle based), set to a uniform texel density and packed.
    `polylines`: list of (N, 3) arrays, or (array, ref) with `ref` the direction where the angle is
    zero (the seam sits opposite to it)."""
    from mathutils import kdtree
    density = density or {}
    groups = face_groups(obj)
    C.activate(obj)
    me = obj.data
    for uv in list(me.uv_layers):
        me.uv_layers.remove(uv)
    uvl = me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uvl
    uvl.active_render = True
    # dense samples of every polyline, with a smooth frame (u, v) perpendicular to the tangent
    P, ID, U, V = [], [], [], []
    for k, pl in enumerate(polylines):
        ref = None
        if isinstance(pl, tuple):
            pl, ref = pl
        pts = np.asarray(pl, float)
        if len(pts) < 2:
            pts = np.vstack([pts, pts + (0, 0, 1e-3)])
        seg = np.diff(pts, axis=0)
        L = np.linalg.norm(seg, axis=1)
        n = np.maximum((L / 0.002).astype(int), 1)
        tan_all = seg / np.maximum(L, 1e-9)[:, None]
        mean_t = tan_all.mean(0)
        if ref is None:
            ref = np.eye(3)[np.argmin(np.abs(mean_t))]
        ref = np.asarray(ref, float)
        u_prev = None
        for i in range(len(seg)):
            t = tan_all[i]
            u = ref - t * (ref @ t)
            if np.linalg.norm(u) < 1e-6:
                u = u_prev if u_prev is not None else np.cross(t, (1, 0, 0))
            u = u / np.linalg.norm(u)
            if u_prev is not None and u @ u_prev < 0:
                u = -u
            u_prev = u
            v = np.cross(t, u)
            ts = np.linspace(0, 1, n[i], endpoint=False)[:, None]
            P.append(pts[i] + seg[i] * ts)
            ID.append(np.full(n[i], k))
            U.append(np.repeat(u[None], n[i], 0))
            V.append(np.repeat(v[None], n[i], 0))
    P, ID, U, V = np.concatenate(P), np.concatenate(ID), np.concatenate(U), np.concatenate(V)
    kd = kdtree.KDTree(len(P))
    for i, p in enumerate(P):
        kd.insert(p, i)
    kd.balance()
    verts = C.verts_np(obj)
    vid = np.zeros(len(verts), dtype=np.int64)
    ang = np.zeros(len(verts))
    for i, p in enumerate(verts):
        _, j, _ = kd.find(p)
        vid[i] = ID[j]
        d = p - P[j]
        ang[i] = math.atan2(float(d @ V[j]), float(d @ U[j]))
    # seams
    e = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    da = np.abs(ang[e[:, 0]] - ang[e[:, 1]])
    seam = (vid[e[:, 0]] != vid[e[:, 1]]) | (da > math.pi * seam_frac)
    # region borders: edges whose faces have different materials
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    emat = {}
    for f in me.polygons:
        for ek in f.edge_keys:
            emat.setdefault(ek, set()).add(int(mi[f.index]) * 1000 + int(groups[f.index]))
    ekeys = [tuple(sorted(x)) for x in e.tolist()]
    border = np.array([len(emat.get(k, ())) > 1 for k in ekeys])
    seam |= border
    me.edges.foreach_set("use_seam", seam.astype(bool))
    print("[char] seam_unwrap: polylines", len(polylines), "seam edges", int(seam.sum()), "of", len(seam),
          "(wrap", int((da > math.pi * seam_frac).sum()), "junction", int((vid[e[:, 0]] != vid[e[:, 1]]).sum()), "border", int(border.sum()), ")")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method=method, margin=0.001)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    # per uv group density weights
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl_b = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    for g in np.unique(groups):
        s = density.get(int(g), 1.0)
        if s == 1.0:
            continue
        for i in np.nonzero(groups == g)[0]:
            for l in bm.faces[int(i)].loops:
                l[uvl_b].uv = l[uvl_b].uv * s
    bm.to_mesh(me)
    bm.free()
    _pack_free(me, np.zeros(len(me.polygons), bool), size, margin_px)


# ----------------------------------------------------------------------------- baking

def _cycles(samples=1):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 12
    sc.render.bake.margin_type = "EXTEND"
    sc.render.threads_mode = "AUTO"


def _target(obj, img):
    for slot in obj.material_slots:
        m = slot.material
        nt = m.node_tree
        n = nt.nodes.get("_bake") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "_bake"
        n.image = img
        nt.nodes.active = n
        n.select = True


def _np_img(img):
    a = np.zeros(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def bake(obj, kind, size, samples=1, pass_filter=None, ao_dist=None, others_hidden=True):
    _cycles(samples)
    img = bpy.data.images.new(f"_bake_{kind}_{len(bpy.data.images)}", size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    _target(obj, img)
    C.activate(obj)
    if ao_dist is not None:
        bpy.context.scene.world = bpy.context.scene.world or bpy.data.worlds.new("w")
        bpy.context.scene.world.light_settings.distance = ao_dist
    kw = {}
    if pass_filter:
        kw["pass_filter"] = pass_filter
    bpy.ops.object.bake(type=kind, use_clear=True, margin=12, **kw)
    return _np_img(img)


def _swap_emit(obj, which):
    """Temporarily route a scalar (roughness or metal) into emission for EMIT baking."""
    saved = []
    for slot in obj.material_slots:
        m = slot.material
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "_em"
        if which == "base":
            src = bsdf.inputs["Base Color"]
            if src.links:
                nt.links.new(src.links[0].from_socket, em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = src.default_value
        elif which == "metal":
            v = m.get("metal", 0.0)
            em.inputs["Color"].default_value = (v, v, v, 1)
        else:
            src = bsdf.inputs["Roughness"]
            if src.links:
                nt.links.new(src.links[0].from_socket, em.inputs["Color"])
            else:
                v = src.default_value
                em.inputs["Color"].default_value = (v, v, v, 1)
        old = out.inputs[0].links[0].from_socket
        nt.links.new(em.outputs[0], out.inputs[0])
        saved.append((nt, old, out, em))
    return saved


def _restore(saved):
    for nt, old, out, em in saved:
        nt.links.new(old, out.inputs[0])
        nt.nodes.remove(em)


def save_png(arr, path, srgb=True):
    """arr: (H, W, 4) float linear (srgb=True converts to sRGB)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    a = np.clip(arr, 0, 1).astype(np.float32)
    if srgb:
        rgb = a[..., :3]
        a[..., :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(rgb, 1 / 2.4) - 0.055)
    h, w = a.shape[:2]
    img = bpy.data.images.new("_save", w, h, alpha=True)
    img.pixels.foreach_set(a.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print("SAVED", path)


def face_uv_mask(obj, face_sel, size, dilate=6):
    """(size, size) bool image: texels covered by the UVs of the selected polygons (+ a few px)."""
    me = obj.data
    me.calc_loop_triangles()
    uvl = me.uv_layers.active.data
    uv = np.zeros(len(uvl) * 2)
    uvl.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * size
    img = np.zeros((size, size), bool)
    for t in me.loop_triangles:
        if not face_sel[t.polygon_index]:
            continue
        P = uv[list(t.loops)]
        x0, y0 = np.floor(P.min(0)).astype(int) - 1
        x1, y1 = np.ceil(P.max(0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        (ax, ay), (bx, by), (cx, cy) = P
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        l1 = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / den
        l2 = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / den
        inside = (l1 >= -0.02) & (l2 >= -0.02) & (1 - l1 - l2 >= -0.02)
        img[y0:y1 + 1, x0:x1 + 1] |= inside
    for _ in range(dilate):
        g = img.copy()
        g[1:] |= img[:-1]
        g[:-1] |= img[1:]
        g[:, 1:] |= img[:, :-1]
        g[:, :-1] |= img[:, 1:]
        img = g
    return img


def bake_character(obj, cid, size=2048, ao=(0.25, 0.03), ao_mix=(0.55, 0.45), with_mask=True, lift_faces=None, lift_ao=0.93, post=None):
    """Bake albedo/mask for `obj` (procedural region materials already set), write textures.
    `lift_faces` (bool per polygon): faces whose baked AO is lifted to at least `lift_ao` (eyelids:
    baked open they sit in the eye socket shadow, which would make the closed lids look dirty)."""
    s = _swap_emit(obj, "base")
    col = bake(obj, "EMIT", size, 1)
    _restore(s)
    ao1 = bake(obj, "AO", size, 48, ao_dist=ao[0])
    ao2 = bake(obj, "AO", size, 24, ao_dist=ao[1])
    aot = (1 - ao_mix[0] * (1 - ao1[..., 0])) * (1 - ao_mix[1] * (1 - ao2[..., 0]))
    aot = np.maximum(aot, 0.45)   # crevices never go black (they read as holes in game)
    if lift_faces is not None and np.any(lift_faces):
        lm = face_uv_mask(obj, lift_faces, size)
        aot = np.where(lm, np.maximum(aot, lift_ao), aot)
        ao1[..., 0] = np.where(lm, np.maximum(ao1[..., 0], lift_ao), ao1[..., 0])
    alb = col.copy()
    alb[..., :3] *= aot[..., None]
    alb[..., 3] = 1.0
    mask = None
    if with_mask:
        s = _swap_emit(obj, "rough")
        rough = bake(obj, "EMIT", size, 1)
        _restore(s)
        s = _swap_emit(obj, "metal")
        metal = bake(obj, "EMIT", size, 1)
        _restore(s)
        mask = np.zeros_like(alb)
        mask[..., 0] = metal[..., 0]
        mask[..., 1] = ao1[..., 0]
        mask[..., 2] = 0.0
        mask[..., 3] = 1.0 - rough[..., 0]
    if post is not None:
        # module hook: paint into the baked images (wing patterns with alpha, decals). Images are
        # (size, size, 4) float, linear, bottom row first (Blender order).
        alb, mask = post(obj, alb, mask)
    albedo_path = os.path.join(C.TEX_OUT, f"T_{cid}_albedo.png")
    save_png(alb, albedo_path, srgb=True)
    mask_path = None
    if mask is not None:
        mask_path = os.path.join(C.TEX_OUT, f"T_{cid}_mask.png")
        save_png(mask, mask_path, srgb=False)
    return albedo_path, mask_path


def final_material(obj, cid, albedo_path, mask_path=None, normal_path=None, name=None):
    """Replace region materials by one M_<cid> material that shows the baked textures."""
    name = name or f"M_{cid}"
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = bpy.data.images.load(albedo_path, check_existing=True)
    nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.65
    if mask_path:
        tm = nt.nodes.new("ShaderNodeTexImage")
        tm.image = bpy.data.images.load(mask_path, check_existing=True)
        tm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tm.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[0], bsdf.inputs["Metallic"])
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        nt.links.new(tm.outputs["Alpha"], inv.inputs[1])
        nt.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    if normal_path:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(normal_path, check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    me = obj.data
    me.materials.clear()
    me.materials.append(m)
    for p in me.polygons:
        p.material_index = 0
    return m


# ----------------------------------------------------------------------------- manifest

def rel(path):
    return os.path.relpath(path, C.REPO).replace(os.sep, "/")


def manifest_set(name, entry):
    path = C.MANIFEST
    data = {}
    if os.path.exists(path):
        with open(path) as f:
            data = json.load(f)
    data[name] = entry
    data = dict(sorted(data.items()))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def manifest_entry(albedo, mask=None, normal=None, shader="character", smoothness=0.3, metallic=0.0,
                   emission="#000000", emission_strength=0.0, double_sided=False, alpha_clip=0.0, color="#ffffff"):
    e = {"shader": shader, "color": color, "albedo": rel(albedo)}
    if normal:
        e["normal"] = rel(normal)
    if mask:
        e["mask"] = rel(mask)
    e.update({"smoothness": smoothness, "metallic": metallic, "emission": emission,
              "emissionStrength": emission_strength, "doubleSided": double_sided,
              "alphaClip": alpha_clip, "tiling": [1, 1]})
    return e


def high_object(low_parts, name="_HIGH"):
    """Join the kept pre-decimation copies (or the low part itself when none) into one object."""
    his = []
    for o in low_parts:
        hn = o.get("hi")
        h = bpy.data.objects.get(hn) if hn else None
        if h is None:
            h = o.copy()
            h.data = o.data.copy()
            C.link(h)
        his.append(h)
    for h in his:
        h.modifiers.clear()
        for vg in list(h.vertex_groups):
            h.vertex_groups.remove(vg)
    hi = C.join(his, name)
    hi.hide_render = True      # never let it occlude the AO / colour bakes
    return hi


def bake_normal(low, high, cid, size, cage=0.006, dist=0.02, strength=0.8):
    _cycles(1)
    img = bpy.data.images.new(f"_bake_N_{cid}", size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    _target(low, img)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    sc = bpy.context.scene
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = cage
    sc.render.bake.max_ray_distance = dist
    high.hide_render = False
    bpy.ops.object.bake(type="NORMAL", use_clear=True, margin=12, use_selected_to_active=True, cage_extrusion=cage,
                        max_ray_distance=dist, normal_space="TANGENT")
    high.hide_render = True
    sc.render.bake.use_selected_to_active = False
    a = _np_img(img)
    n = a[..., :3] * 2 - 1
    bad = (n[..., 2] < 0.35) | ~np.isfinite(n).all(-1)
    n[bad] = (0, 0, 1)
    flat = np.array((0.0, 0.0, 1.0))
    n = n * strength + flat * (1 - strength)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    a[..., :3] = n * 0.5 + 0.5
    a[..., 3] = 1.0
    print("[char] normal map: replaced", int(bad.sum()), "invalid texels")
    path = os.path.join(C.TEX_OUT, f"T_{cid}_normal.png")
    save_png(a, path, srgb=False)
    return path
