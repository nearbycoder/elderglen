"""Signed-distance-field modelling for Elderglen characters (Blender space: Z up, facing -Y, metres).

Shapes are numpy functions of an (N, 3) array of points returning signed distances (negative
inside). Combine them with smooth unions / subtractions, then `polygonise()` turns the field into a
quad mesh with numpy-only *surface nets* (narrow-band sampled, vertices projected onto the surface),
so it runs inside Blender's own Python (no scikit-image needed).
"""
import math

import numpy as np


def _v(p):
    return np.asarray(p, dtype=np.float64)


def rot_matrix(x=0.0, y=0.0, z=0.0):
    """Blender XYZ Euler (degrees) -> 3x3 matrix (R = Rz @ Ry @ Rx)."""
    rx, ry, rz = (math.radians(a) for a in (x, y, z))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
    my = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    mz = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
    return mz @ my @ mx


# ----------------------------------------------------------------------------- primitives

def sphere(c, r):
    c = _v(c)
    return lambda p: np.linalg.norm(p - c, axis=1) - r


def ellipsoid(c, radii, rot=None):
    c, r = _v(c), _v(radii)
    inv = None if rot is None else rot_matrix(*rot).T

    def f(p):
        q = p - c
        if inv is not None:
            q = q @ inv.T
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
    return f


def capsule(a, b, ra, rb=None):
    """Round cone from a (radius ra) to b (radius rb)."""
    a, b = _v(a), _v(b)
    rb = ra if rb is None else rb
    ba = b - a
    l2 = max(float(ba @ ba), 1e-12)

    def f(p):
        t = np.clip(((p - a) @ ba) / l2, 0.0, 1.0)
        return np.linalg.norm(p - a - t[:, None] * ba, axis=1) - (ra + (rb - ra) * t)
    return f


def flat_capsule(a, b, ra, rb, flat, up=(0, 0, 1)):
    """Capsule squashed along `up` by `flat` (<1 flattens): straps, fingers, braids."""
    a, b = _v(a), _v(b)
    ax = b - a
    ax = ax / max(np.linalg.norm(ax), 1e-9)
    u = _v(up) - ax * (ax @ _v(up))
    u /= max(np.linalg.norm(u), 1e-9)
    base = capsule(a, b, ra, rb)

    def f(p):
        q = p - a
        h = q @ u
        q2 = p + u[None, :] * (h * (1.0 / flat - 1.0))[:, None]
        return base(q2) * flat
    return f


def chain(points, radii, k=0.0):
    """Smoothly joined round cones through a polyline (limbs, clumps, braids, straps)."""
    parts = [capsule(points[i], points[i + 1], radii[i], radii[i + 1]) for i in range(len(points) - 1)]
    return union(*parts, k=k)


def bezier_pts(p0, p1, p2, p3=None, n=8):
    p0, p1, p2 = _v(p0), _v(p1), _v(p2)
    t = np.linspace(0, 1, n)[:, None]
    if p3 is None:
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    p3 = _v(p3)
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def tube(points, radii, k=0.0):
    """Like chain() but points/radii may be numpy arrays (from bezier_pts)."""
    return chain([_v(p) for p in points], [float(r) for r in radii], k=k)


def rbox(c, half, r=0.0, rot=None):
    c, h = _v(c), _v(half)
    inv = None if rot is None else rot_matrix(*rot).T

    def f(p):
        q = p - c
        if inv is not None:
            q = q @ inv.T
        q = np.abs(q) - (h - r)
        return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(axis=1), 0.0) - r
    return f


def torus(c, R, r, axis=(0, 0, 1), scale=(1, 1)):
    """Torus around `axis`; `scale` stretches the ring (x, y in the ring plane)."""
    c, ax = _v(c), _v(axis) / np.linalg.norm(axis)
    t1 = np.cross(ax, (1, 0, 0) if abs(ax[0]) < 0.9 else (0, 1, 0))
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(ax, t1)
    sx, sy = scale

    def f(p):
        q = p - c
        h = q @ ax
        x, y = (q @ t1) / sx, (q @ t2) / sy
        rr = np.sqrt(x * x + y * y) - R
        return np.sqrt(rr * rr + h * h) - r
    return f


def halfspace(point, normal):
    """Negative on the side opposite the normal (keeps everything 'behind' the plane)."""
    p0, n = _v(point), _v(normal) / np.linalg.norm(normal)
    return lambda p: (p - p0) @ n


def cone_z(c, r0, r1, h):
    """Capped (rounded-ish) cone along +Z from c (radius r0) to c+h (radius r1)."""
    c = _v(c)

    def f(p):
        q = p - c
        z = q[:, 2]
        rad = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        t = np.clip(z / h, 0, 1)
        side = (rad - (r0 + (r1 - r0) * t)) / math.sqrt(1 + ((r1 - r0) / h) ** 2)
        caps = np.maximum(-z, z - h)
        return np.maximum(side, caps)
    return f


# ----------------------------------------------------------------------------- operators

def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def union(*fs, k=0.0):
    fs = [f for f in fs if f is not None]

    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smin(d, g(p), k)
        return d
    return f


def subtract(f, *gs, k=0.0):
    def h(p):
        d = f(p)
        for g in gs:
            d = -smin(-d, g(p), k)
        return d
    return h


def intersect(*fs, k=0.0):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = -smin(-d, -g(p), k)
        return d
    return f


def shell(f, thickness):
    return lambda p: np.abs(f(p)) - thickness


def offset(f, amount):
    return lambda p: f(p) - amount


def displace(f, fn):
    return lambda p: f(p) + fn(p)


def warp(f, fn):
    return lambda p: f(fn(p))


def mirror_x(f):
    """Evaluate with |x| so a shape built on +X appears on both sides."""
    def g(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        return f(q)
    return g


def noise(seed=0, octaves=7, scale=60.0):
    """Smooth pseudo-noise in about [-1, 1]: a sum of randomly oriented sine waves."""
    rng = np.random.default_rng(seed)
    dirs = rng.normal(size=(octaves, 3))
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    freqs = scale * (1.0 + rng.random(octaves) * 1.5)
    phases = rng.random(octaves) * 6.283

    def n(p):
        acc = np.zeros(len(p))
        for d, fr, ph in zip(dirs, freqs, phases):
            acc += np.sin((p @ d) * fr + ph)
        return acc / math.sqrt(octaves)
    return n


def bounded(f, bmin, bmax, pad=0.006):
    """Skip evaluating `f` outside an AABB grown by `pad`. Outside, return max(box distance, pad):
    a lower bound of the true distance that never drops below `pad`, so smooth unions (k < pad) of
    many bounded parts cannot create phantom surfaces where their boxes meet."""
    lo, hi = _v(bmin) - pad, _v(bmax) + pad

    def g(p):
        q = np.maximum(lo - p, p - hi)
        dbox = np.linalg.norm(np.maximum(q, 0), axis=1)
        out = dbox > 0
        res = np.empty(len(p))
        inside = ~out
        if inside.any():
            res[inside] = f(p[inside])
        res[out] = dbox[out] + pad
        return res
    return g


def bounded_caps(points, radii, k=0.0, pad=0.0):
    pts = np.asarray(points, float)
    r = float(np.max(radii)) + k + pad
    return bounded(chain([_v(p) for p in pts], [float(x) for x in radii], k=k), pts.min(0) - r, pts.max(0) + r)


# ----------------------------------------------------------------------------- polygonise

def _sample_band(f, bmin, n, step, coarse=4):
    """Sample f on a fine grid, but only exactly inside a narrow band found on a coarse grid."""
    nc = (n - 1) // coarse + 2
    cs = step * coarse
    gx, gy, gz = (bmin[i] + np.arange(nc[i]) * cs for i in range(3))
    P = np.stack(np.meshgrid(gx, gy, gz, indexing="ij"), -1).reshape(-1, 3)
    dc = np.empty(len(P))
    for s in range(0, len(P), 400000):
        dc[s:s + 400000] = f(P[s:s + 400000])
    dc = dc.reshape(nc)
    band = np.abs(dc) < cs * 1.9
    # dilate one coarse cell so every fine cell near the surface gets exact samples
    b2 = band.copy()
    for ax in range(3):
        b2 |= np.roll(band, 1, ax) | np.roll(band, -1, ax)
    # fine grid: start from the (nearest) coarse value, refine in the band
    ix, iy, iz = (np.minimum((np.arange(n[i]) + coarse // 2) // coarse, nc[i] - 1) for i in range(3))
    vol = dc[np.ix_(ix, iy, iz)].astype(np.float32)
    mask = b2[np.ix_(ix, iy, iz)]
    idx = np.nonzero(mask)
    pts = np.stack([bmin[0] + idx[0] * step, bmin[1] + idx[1] * step, bmin[2] + idx[2] * step], 1)
    vals = np.empty(len(pts))
    for s in range(0, len(pts), 400000):
        vals[s:s + 400000] = f(pts[s:s + 400000])
    vol[idx] = vals
    return vol


def polygonise(f, bmin, bmax, step=0.003, project=2, coarse=4):
    """Surface nets. Returns (verts (V,3), quads (F,4)) with outward (CCW) winding."""
    bmin = _v(bmin) - step * 3
    bmax = _v(bmax) + step * 3
    n = np.maximum(np.ceil((bmax - bmin) / step).astype(int) + 1, 4)
    vol = _sample_band(f, bmin, n, step, coarse)
    if vol.min() >= 0 or vol.max() <= 0:
        raise ValueError("polygonise: surface does not cross the sampling box")
    inside = vol < 0
    nx, ny, nz = n
    cshape = (nx - 1, ny - 1, nz - 1)
    acc = np.zeros(cshape + (3,))
    cnt = np.zeros(cshape)
    # edges along each axis: crossing points accumulate into the 4 cells that share the edge
    for ax in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, -1)
        sl1[ax] = slice(1, None)
        a, b = vol[tuple(sl0)], vol[tuple(sl1)]
        cross = (a < 0) != (b < 0)
        ei = np.nonzero(cross)
        if not len(ei[0]):
            continue
        va, vb = a[ei], b[ei]
        t = va / (va - vb)
        pos = np.stack(ei, 1).astype(np.float64)
        pos[:, ax] += t
        others = [o for o in range(3) if o != ax]
        for d1 in (0, 1):
            for d2 in (0, 1):
                c = [ei[0].copy(), ei[1].copy(), ei[2].copy()]
                c[others[0]] = c[others[0]] - d1
                c[others[1]] = c[others[1]] - d2
                ok = (c[others[0]] >= 0) & (c[others[1]] >= 0) & (c[others[0]] < cshape[others[0]]) & (c[others[1]] < cshape[others[1]]) & (c[ax] < cshape[ax])
                flat = np.ravel_multi_index((c[0][ok], c[1][ok], c[2][ok]), cshape)
                np.add.at(cnt.reshape(-1), flat, 1)
                for k in range(3):
                    np.add.at(acc[..., k].reshape(-1), flat, pos[ok, k])
    active = cnt > 0
    vid = -np.ones(cshape, dtype=np.int64)
    vid[active] = np.arange(active.sum())
    verts = acc[active] / cnt[active][:, None] * step + bmin
    quads = []
    for ax in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, -1)
        sl1[ax] = slice(1, None)
        a = inside[tuple(sl0)]
        b = inside[tuple(sl1)]
        cross = a != b
        o1, o2 = [o for o in range(3) if o != ax]
        ei = np.nonzero(cross)
        e = np.stack(ei, 1)
        ok = (e[:, o1] >= 1) & (e[:, o2] >= 1) & (e[:, ax] < cshape[ax]) & (e[:, o1] < cshape[o1]) & (e[:, o2] < cshape[o2])
        e = e[ok]
        flip = a[tuple(e.T)]   # inside at the low end -> normal points +ax
        def cell(d1, d2):
            c = e.copy()
            c[:, o1] -= d1
            c[:, o2] -= d2
            return vid[tuple(c.T)]
        c00, c10, c11, c01 = cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)
        q = np.stack([c00, c10, c11, c01], 1)
        # orientation: (o1, o2, ax) right-handed cycle?
        rh = (o1, o2, ax) in ((0, 1, 2), (1, 2, 0), (2, 0, 1))
        rev = flip != rh
        q[rev] = q[rev][:, ::-1]
        quads.append(q)
    quads = np.concatenate(quads)
    quads = quads[(quads >= 0).all(1)]
    # project vertices onto the zero set (Newton steps along the numerical gradient)
    h = step * 0.5
    for _ in range(project):
        d = f(verts)
        g = np.stack([(f(verts + np.array(o)) - f(verts - np.array(o))) / (2 * h)
                      for o in ((h, 0, 0), (0, h, 0), (0, 0, h))], 1)
        gn = np.maximum((g * g).sum(1), 1e-12)
        delta = (d / gn)[:, None] * g
        # never move further than a cell (thin features)
        lim = np.linalg.norm(delta, axis=1)
        delta *= np.minimum(1.0, step * 0.8 / np.maximum(lim, 1e-12))[:, None]
        verts = verts - delta
    return verts, quads


def poly2d(pts):
    """Signed distance (XY plane) to a closed 2D polygon (negative inside)."""
    P = np.asarray(pts, float)

    def f(p):
        x, y = p[:, 0], p[:, 1]
        d = np.full(len(p), np.inf)
        s = np.ones(len(p))
        n = len(P)
        for i in range(n):
            a, b = P[i], P[(i + 1) % n]
            e = b - a
            wx, wy = x - a[0], y - a[1]
            t = np.clip((wx * e[0] + wy * e[1]) / (e @ e), 0, 1)
            dx, dy = wx - e[0] * t, wy - e[1] * t
            d = np.minimum(d, dx * dx + dy * dy)
            c1 = y >= a[1]
            c2 = y < b[1]
            c3 = e[0] * wy > e[1] * wx
            flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
            s = np.where(flip, -s, s)
        return s * np.sqrt(d)
    return f


def slab2d(pts, z_fn, thick):
    """Thin plate: 2D polygon outline extruded around a height surface z_fn(x, y)."""
    pf = poly2d(pts)

    def f(p):
        d2 = pf(p)
        dz = np.abs(p[:, 2] - z_fn(p[:, 0], p[:, 1])) - thick
        return np.maximum(d2, dz)
    return f
