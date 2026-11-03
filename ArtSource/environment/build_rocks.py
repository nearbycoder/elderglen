"""Rocks, boulders and modular cliffs -> Assets/Game/Art/Environment/Rocks/*.fbx

    blender -b -P ArtSource/environment/build_rocks.py -- [asset ids...]

Stylised chiselled stone: noisy shapes cut by random planes (flat facets read as hand-sculpted),
moss on upward-facing facets, AO baked into vertex colour. Cliffs are assembled from overlapping
chunks; modules are ~10 m wide (X), face -Y, pivot at the base centre of the front face line and
overlap ~0.6 m past their sides so neighbours blend. Boulders and cliffs have _LOD0/_LOD1.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import env_core as C  # noqa: E402

V = C.V
CAT = "Rocks"


def tint(rnd, amt=0.08):
    w = rnd.uniform(-amt, amt)
    return (1 + w, 1 + w * 0.6, 1 - w * 0.3)


def rock(asset_id, seed, size, scale=(1, 1, 1), moss=0.55, lods=False, facets=11, depth=0.2, note=""):
    rnd = random.Random(seed)
    objs = []
    for lod in ((0, 1) if lods else (None,)):
        name = asset_id if lod is None else f"{asset_id}_LOD{lod}"
        b = C.Builder(name)
        subd = 4 if (lod in (None, 0) and size > 0.8) else 3
        if lod == 1:
            subd = 3 if size > 2 else 2
        bm = C.bm_rock(size / 2, seed=seed, scale=scale, subd=subd, facets=facets, facet_depth=depth)
        b.add(bm, "M_Rock", smooth=38, moss=(moss + 0.08, 0.6 / max(size, 0.5), seed, "M_Moss", 0.3) if moss < 1 else None, tint=tint(rnd))
        objs.append(b.build(ao_dist=size * 0.4, ao_samples=16))
    col = C.collider_hull([objs[0]], shrink=0.03) if size > 0.6 else None
    if col is not None:
        objs.append(col)
    C.finish_asset(objs, CAT, asset_id, notes=note or f"rock ~{size:.1f} m", render_kw=dict(pitch=20),
                   figure=(size * 0.5 + 0.8, -size * 0.5 - 0.5) if size > 1.5 else None)


def cluster(asset_id, seed, n=5, spread=1.6):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    for k in range(n):
        s = rnd.uniform(0.4, 1.3) if k else 1.6
        a = rnd.random() * math.tau
        r = 0 if k == 0 else rnd.uniform(0.6, spread)
        bm = C.bm_rock(s / 2, seed=seed + k, scale=(rnd.uniform(0.9, 1.4), rnd.uniform(0.8, 1.2), rnd.uniform(0.5, 0.9)), subd=3)
        C.transform(bm, loc=(math.cos(a) * r, math.sin(a) * r, 0), rot=(0, 0, rnd.random() * 6.28))
        b.add(bm, "M_Rock", smooth=38, moss=(0.5, 0.5, seed + k), tint=tint(rnd))
    ob = b.build(ao_dist=0.8)
    col = C.collider_hull([ob], shrink=0.05)
    C.finish_asset([ob, col], CAT, asset_id, notes=f"rock cluster ~{spread * 2 + 1:.0f} m", render_kw=dict(pitch=25))


def slab(asset_id, seed, w=1.4, d=1.0, t=0.25):
    rnd = random.Random(seed)
    b = C.Builder(asset_id)
    bm = C.bm_rock(1.0, seed=seed, scale=(w / 2, d / 2, t), subd=3, facets=8, facet_depth=0.15, sink=0.05)
    b.add(bm, "M_Rock", smooth=38, moss=(0.85, 1.0, seed), tint=tint(rnd))
    ob = b.build(ao_dist=0.4)
    col = C.collider_hull([ob])
    C.finish_asset([ob, col], CAT, asset_id, notes=f"flat stepping stone {w}x{d} m, top ~{t * 0.9:.2f} m", render_kw=dict(pitch=35))


def cliff_surface(seed, width, height, depth, res=0.35, overlap=0.6):
    """Single closed cliff volume: front face along X facing -Y, faceted by strata layers and
    staggered columns (each cell a tilted plane -> chiselled ledges and cracks), rounded mossy top."""
    import bmesh
    from mathutils import noise
    rnd = random.Random(seed)
    # strata layers and staggered column cells, each with its own plane
    layers = []
    z = -0.6
    while z < height + 1:
        lh = rnd.uniform(1.8, 4.6)
        cols = []
        x = -width / 2 - overlap - rnd.uniform(0, 1.5)
        while x < width / 2 + overlap:
            cw = rnd.uniform(1.8, 4.5)
            cols.append((x, x + cw, rnd.uniform(-0.35, 0.35), rnd.uniform(-0.15, 0.15), rnd.uniform(-0.2, 0.12)))
            x += cw
        layers.append((z, z + lh, rnd.uniform(-0.4, 0.4), cols, rnd.uniform(-0.4, 0.4)))
        z += lh
    off = V((seed * 3.1, seed * 1.7, seed * 0.9))

    def face_disp(x, zz):
        # average a few taps: turns hard cell steps into chiselled bevels
        acc = 0.0
        taps = [(dx, dz) for dx in (-0.22, 0, 0.22) for dz in (-0.22, 0, 0.22)]
        for dx, dz in taps:
            acc += face_disp1(x + dx, zz + dz)
        d = acc / len(taps)
        d += noise.fractal(V((x * 0.12, zz * 0.12, 7.0)) + off, 0.5, 2.0, 2) * 0.9   # large bulges / bays
        return d

    def face_disp1(x, zz):
        for z0, z1, lo, cols, slant in layers:
            if z0 <= zz < z1:
                xs_ = x - slant * (zz - (z0 + z1) / 2)
                for x0, x1, a, bx, bz in cols:
                    if x0 <= xs_ < x1:
                        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
                        d = lo + a + bx * (x - cx) + bz * (zz - cz)
                        break
                else:
                    d = lo
                break
        else:
            d = 0.0
        d += noise.fractal(V((x * 0.35, zz * 0.35, 0)) + off, 0.5, 2.0, 3) * 0.5
        d += noise.noise(V((x * 1.6, zz * 1.6, 3.0)) + off) * 0.06
        return d  # positive = towards the viewer (-Y)

    # profile in (y, z): up the face, over a rounded top edge, back to the rear
    prof = []
    nz = max(4, int((height + 0.6) / res))
    for i in range(nz + 1):
        prof.append((0.0, -0.6 + (height + 0.6) * i / nz, "f"))
    for k, (yy, zz) in enumerate(((0.35, height + 0.22), (0.9, height + 0.4))):
        prof.append((yy, zz, "e"))
    nt = max(2, int((depth - 0.9) / (res * 1.6)))
    for i in range(1, nt + 1):
        prof.append((0.9 + (depth - 0.9) * i / nt, height + 0.4 - 0.15 * i / nt, "t"))
    nx = max(4, int((width + 2 * overlap) / res))
    xs = [-width / 2 - overlap + (width + 2 * overlap) * i / nx for i in range(nx + 1)]
    bm = bmesh.new()
    grid = []
    for (py, pz, kind) in prof:
        row = []
        for x in xs:
            if kind == "f":
                d = face_disp(x, pz)
                lean = pz * 0.06
                p = V((x, py - d + lean, pz))
            elif kind == "e":
                d = face_disp(x, height) * 0.7
                p = V((x, py - d * 0.6 + height * 0.06, pz + noise.noise(V((x * 0.5, 1, 2)) + off) * 0.25))
            else:
                p = V((x, py + height * 0.06, pz + noise.fractal(V((x * 0.3, py * 0.3, 5)) + off, 0.5, 2.0, 3) * 0.35))
            topn = noise.fractal(V((x * 0.22, 3.0, 1.0)) + off, 0.5, 2.0, 2) * 1.2
            if kind == "f":
                p.z += topn * max(0.0, (pz - (height - 3.0)) / 3.0)
            else:
                p.z += topn
            row.append(bm.verts.new(p))
        grid.append(row)
    for j in range(len(grid) - 1):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    # close: back wall + bottom
    back = [bm.verts.new(V((x, depth + height * 0.06, -0.6))) for x in xs]
    for i in range(nx):
        bm.faces.new((grid[-1][i], grid[-1][i + 1], back[i + 1], back[i]))
        bm.faces.new((back[i], back[i + 1], grid[0][i + 1], grid[0][i]))
    for side in (0, nx):
        ring = [grid[j][side] for j in range(len(grid))] + [back[side]]
        bm.faces.new(ring if side == nx else list(reversed(ring)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return bm


def cliff(asset_id, seed, width=10.0, height=12.0, depth=4.0, corner=False):
    """Cliff module. Front faces -Y; the top is mossy. A corner module adds a second wall on the
    +X side running back along +Y (outer 90 degree corner)."""
    rnd = random.Random(seed)
    objs = []
    for lod, res in ((0, 0.34), (1, 0.75)):
        b = C.Builder(f"{asset_id}_LOD{lod}")
        bm = cliff_surface(seed, width, height, depth, res)
        b.add(bm, "M_Rock", smooth=32, moss=(0.6, 0.18, seed, "M_Moss", 0.1), tint=tint(rnd, 0.04), uv_offset=(0, 0))
        if corner:
            bm2 = cliff_surface(seed + 7, width, height, depth, res)
            C.transform(bm2, loc=(width / 2, width / 2, 0), rot=(0, 0, math.pi / 2))
            b.add(bm2, "M_Rock", smooth=32, moss=(0.6, 0.18, seed + 7, "M_Moss", 0.1), tint=tint(rnd, 0.04), uv_offset=(0, 0))
        objs.append(b.build(ao_dist=2.5, ao_samples=14 if lod == 0 else 6))
    col = C.collider_decimate(objs[1], 0.5)
    C.finish_asset(objs + [col], CAT, asset_id,
                   notes=f"cliff module {width:.0f} m wide x {height:.0f} m tall x ~{depth:.0f} m deep, front faces -Y, overlaps 0.6 m each side"
                         + ("; outer corner: second face on the +X side runs back along +Y" if corner else "")
                         + f"; LOD0 {C.tri_count([objs[0]])} tris",
                   render_kw=dict(pitch=12, yaw=-25), figure=(width * 0.3, -2.5))


ASSETS = {
    "Rock_Small_A": lambda: rock("Rock_Small_A", 1, 0.45, (1.2, 1.0, 0.7)),
    "Rock_Small_B": lambda: rock("Rock_Small_B", 2, 0.6, (1.0, 0.9, 0.9)),
    "Rock_Small_C": lambda: rock("Rock_Small_C", 3, 0.35, (1.3, 0.8, 0.5), moss=1.0),
    "Rock_Medium_A": lambda: rock("Rock_Medium_A", 11, 1.2, (1.2, 1.0, 0.8)),
    "Rock_Medium_B": lambda: rock("Rock_Medium_B", 12, 1.5, (1.0, 1.1, 1.0)),
    "Rock_Medium_C": lambda: rock("Rock_Medium_C", 13, 1.0, (1.4, 0.8, 0.6)),
    "Boulder_A": lambda: rock("Boulder_A", 21, 3.0, (1.2, 1.0, 0.85), moss=0.45, lods=True),
    "Boulder_B": lambda: rock("Boulder_B", 22, 4.0, (1.0, 1.2, 0.75), moss=0.4, lods=True),
    "Boulder_C": lambda: rock("Boulder_C", 23, 2.5, (0.9, 0.9, 1.3), moss=0.5, lods=True, note="tall boulder ~3 m"),
    "Rock_Slab_A": lambda: slab("Rock_Slab_A", 31),
    "Rock_Slab_B": lambda: slab("Rock_Slab_B", 32, 1.1, 0.9, 0.22),
    "RockCluster_A": lambda: cluster("RockCluster_A", 41),
    "Cliff_A": lambda: cliff("Cliff_A", 51, 10, 8),
    "Cliff_B": lambda: cliff("Cliff_B", 52, 10, 12),
    "Cliff_C": lambda: cliff("Cliff_C", 53, 10, 16),
    "Cliff_D": lambda: cliff("Cliff_D", 54, 10, 20, 5),
    "Cliff_Corner_A": lambda: cliff("Cliff_Corner_A", 55, 10, 12, corner=True),
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=6, cell=260)


if __name__ == "__main__":
    main()
