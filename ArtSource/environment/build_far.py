"""Far horizon silhouettes -> Assets/Game/Art/Environment/Far/*.fbx

    blender -b -P ArtSource/environment/build_far.py -- [asset ids...]

Huge low-poly mountains and a long ridge for the horizon beyond the playable area (seen at 600-1200 m
through fog): flat-shaded, <= 3k tris each, pivot = base centre at z=0, bases extend 20 m below 0 so
they can sink into terrain. One material `M_FarMountain` (lit, pale rock detail tiled at 40 m); the
colour (blue-grey rock, warmer scree on the mid slopes, snow on the peaks and the north = +Y faces) is
baked into vertex colour. No colliders.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import bmesh  # noqa: E402
from mathutils import noise  # noqa: E402

import env_core as C  # noqa: E402

V = C.V
CAT = "Far"
ROCK, SCREE, SNOW, BASE = V((0.46, 0.5, 0.57)), V((0.6, 0.57, 0.5)), V((0.97, 0.98, 1.0)), V((0.36, 0.4, 0.47))


def sstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def smax(a, b, k):
    """Polynomial smooth max, only where both profiles are positive (a plain max elsewhere, so the
    foot of the mountain stays at exactly 0 instead of picking up a k/4 bump)."""
    if a <= 0.0 or b <= 0.0:
        return max(a, b)
    h = max(k - abs(a - b), 0.0) / k
    return max(a, b) + h * h * k * 0.25


def colour_for(co, n, H, seed):
    """Rock / scree / snow by height, slope and aspect (+Y = north); darker and bluer towards the base."""
    z = co.z
    slope = 1 - max(0.0, n.z)
    nz = noise.noise(V((co.x * 0.03, co.y * 0.03, seed)))
    snow = sstep(H * 0.55 - 18, H * 0.55 + 12, z + nz * 16) * (1 - sstep(0.5, 0.82, slope))
    north = max(0.0, n.y)
    snow = max(snow, sstep(H * 0.36, H * 0.55, z + nz * 10) * north * (1 - sstep(0.55, 0.85, slope)))
    scree = (1 - snow) * sstep(0.22, 0.45, slope) * (1 - sstep(0.72, 0.92, slope)) * sstep(4, 35, z)
    col = ROCK.lerp(SCREE, scree)
    col = col.lerp(SNOW, snow)
    col = col.lerp(BASE, 1 - sstep(-16, 1, z))        # only the buried skirt goes dark
    v = 1 + 0.06 * noise.noise(V((co.x * 0.11, co.y * 0.11, seed + 3)))
    return (col.x * v, col.y * v, col.z * v)


def _finish(bm, asset_id, H, seed, notes):
    bm.normal_update()
    cols = {}
    for v in bm.verts:
        cols[(round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3))] = colour_for(v.co, v.normal, H, seed)
    b = C.Builder(asset_id)
    b.add(bm, "M_FarMountain", smooth=False, ao=False, tint=lambda co: cols[(round(co.x, 3), round(co.y, 3), round(co.z, 3))])
    ob = b.build(ao=False)
    C.finish_asset([ob], CAT, asset_id, notes=notes, render_kw=dict(pitch=5, fov=30, ground=False))


def mountain(asset_id, seed, W=400.0, H=170.0, peaks=None, rings=22, segs=60, base_z=-20.0):
    """Radial heightfield: smooth-max of a few conical peaks (x, y fraction of the half-width, height
    fraction, radius fraction, sharpness) with two octaves of ridged noise that grow with height (craggy
    tops, smooth foot), the outer 14 % of the footprint sinking to base_z (the visible mountain at
    z=0 is ~0.9 W wide)."""
    R = W / 2
    peaks = peaks or [(0, 0, 1.0, 1.0, 1.9)]

    def zfn(x, y, u):
        z = 0.0
        for px, py, hf, rf, sh in peaks:
            d = math.hypot(x - px * R, y - py * R) / (R * rf)
            z = smax(z, H * hf * max(0.0, 1 - d) ** sh, H * 0.1)
        hz = min(1.0, max(0.0, z) / 40.0)
        r1 = 1 - abs(noise.noise(V((x * 0.015, y * 0.015, seed * 0.7))))
        r2 = 1 - abs(noise.noise(V((x * 0.045, y * 0.045, seed * 0.7 + 9))))
        f = noise.fractal(V((x * 0.02, y * 0.02, seed)), 0.5, 2.0, 3)
        z = z + (r1 - 0.5) * 24.0 * hz + (r2 - 0.5) * 7.0 * hz + f * 5.0 * hz
        return z - (base_z * -1) * sstep(0.86, 1.0, u) ** 1.2

    bm = bmesh.new()
    rows = [[bm.verts.new((0, 0, zfn(0, 0, 0)))]]
    for j in range(1, rings + 1):
        u = (j / rings) ** 0.9
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            wob = 1 + 0.08 * noise.noise(V((math.cos(a) * 1.6, math.sin(a) * 1.6, seed * 0.3))) * u
            rr = R * u * wob
            x, y = math.cos(a) * rr, math.sin(a) * rr
            row.append(bm.verts.new((x, y, zfn(x, y, u))))
        rows.append(row)
    for k in range(segs):
        bm.faces.new((rows[0][0], rows[1][k], rows[1][(k + 1) % segs]))
    for j in range(1, rings):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm.faces.new((rows[j][k], rows[j + 1][k], rows[j + 1][k2], rows[j][k2]))
    zmax = max(v.co.z for v in bm.verts)
    _finish(bm, asset_id, H, seed,
            f"far mountain: footprint {W:.0f} m (~{W * 0.9:.0f} m wide at z=0), peak {zmax:.0f} m, flat-shaded {rings * segs * 2 - segs} tris; "
            f"the outer skirt sinks to z={base_z:.0f} (bury it in terrain); vertex colour = rock / scree / snow (snow on the peaks and "
            "the +Y = north faces); no collider")


def ridge(asset_id, seed, L=700.0, Wd=260.0, H=90.0, nx=72, ny=14, base_z=-20.0):
    """Long ridge along X: a crest of several bumps, falling off across Y, the edges sinking to base_z."""
    rnd = random.Random(seed)
    bumps = [(rnd.uniform(-0.4, 0.4), rnd.uniform(0.55, 1.0), rnd.uniform(0.1, 0.22)) for _ in range(7)]

    def crest(x):
        u = x / L
        z = 0.0
        for cx, hf, wf in bumps:
            z = smax(z, H * hf * math.exp(-((u - cx) / wf) ** 2 * 2.0), H * 0.1)
        return z * (1 - sstep(0.38, 0.5, abs(u)))

    def zfn(x, y):
        v = abs(y) / (Wd / 2)
        c = crest(x + 18 * noise.noise(V((y * 0.02, 0, seed))))
        prof = max(0.0, 1 - v) ** 1.25
        r1 = 1 - abs(noise.noise(V((x * 0.012, y * 0.012, seed * 0.7))))
        z = c * prof * (0.8 + 0.3 * r1) + noise.fractal(V((x * 0.02, y * 0.02, seed)), 0.5, 2.0, 3) * 7 * min(1.0, c * prof / 25)
        edge = max(sstep(0.8, 1.0, v), sstep(0.44, 0.5, abs(x / L)))
        return z * (1 - edge) + base_z * edge

    bm = bmesh.new()
    rows = []
    for j in range(ny + 1):
        y = -Wd / 2 + Wd * j / ny
        row = []
        for i in range(nx + 1):
            x = -L / 2 + L * i / nx
            xx = x + 6 * noise.noise(V((x * 0.03, y * 0.03, seed + 1)))
            yy = y + 8 * noise.noise(V((x * 0.025, y * 0.025, seed + 2)))
            row.append(bm.verts.new((xx, yy, zfn(xx, yy))))
        rows.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    zmax = max(v.co.z for v in bm.verts)
    _finish(bm, asset_id, H, seed,
            f"far ridge ~{L:.0f} m along X, {Wd:.0f} m across, crest up to {zmax:.0f} m, flat-shaded {nx * ny * 2} tris; edges at z={base_z:.0f} "
            "(sink into terrain); vertex colour = rock / scree / snow; no collider")


ASSETS = {
    "Far_Mountain_A": lambda: mountain("Far_Mountain_A", 401, 400, 200, [(0.02, -0.05, 1.0, 0.98, 1.25), (-0.4, 0.2, 0.45, 0.5, 1.2)]),
    "Far_Mountain_B": lambda: mountain("Far_Mountain_B", 402, 400, 155, [(-0.24, 0.0, 0.95, 0.8, 1.2), (0.32, 0.1, 0.82, 0.7, 1.15),
                                                                          (0.05, -0.34, 0.5, 0.5, 1.2)]),
    "Far_Mountain_C": lambda: mountain("Far_Mountain_C", 403, 400, 175, [(0.08, 0.1, 1.0, 1.0, 1.4), (-0.36, -0.25, 0.45, 0.45, 1.2),
                                                                          (0.44, -0.2, 0.4, 0.4, 1.2)]),
    "Far_Ridge_A": lambda: ridge("Far_Ridge_A", 404),
}


def main():
    want = C.args() or list(ASSETS)
    C.reset()
    C.setup_studio()
    for k in want:
        print("==>", k, flush=True)
        ASSETS[k]()
    C.write_log(CAT)
    C.contact_sheet(CAT, cols=4, cell=300)


if __name__ == "__main__":
    main()
