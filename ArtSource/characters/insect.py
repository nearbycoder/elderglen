"""Shared helpers for the winged insects (butterflies, dragonfly): flat wing cards with hand-made
UVs into a painted atlas region (the body is baked into the remaining strip), 2D painting utilities
for the wing patterns, and the fixed-UV plumbing for the creature pipeline.

Wing card: a quad grid in the XY plane hinged at x = 0 (the body line), spanning +X for the left
wing; the right wing is the mirror. Its UVs map wing coordinates (X along the span, Y along the
chord, leading edge at -Y) to a rectangle `rect` = (u0, v0, u1, v1) of the atlas: u grows along
the span, v grows from the trailing edge (v0) to the leading edge (v1).
"""
import math

import bmesh
import bpy
import numpy as np

import char_core as C
import pipeline as PL

V3 = lambda *a: np.array(a, float)


def wing_card(name, side, span, y0, y1, rect, materials, region="wing", nx=4, ny=3, x0=0.0, droop=0.0, sweep=0.0, z0=0.0):
    """Quad-grid wing in the XY plane. `side` +1 (left, +X) or -1. y0/y1: chord extent (y0 is the
    leading edge, more negative). `droop`: z drop at the tip. `sweep`: y shift of the tip."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x = side * (x0 + u * (span - x0))
            y = y0 + v * (y1 - y0) + sweep * u
            z = z0 - droop * u * u
            uu = rect[0] + u * (rect[2] - rect[0])
            vv = rect[3] - v * (rect[3] - rect[1])
            row.append((bm.verts.new((x, y, z)), (uu, vv)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            vs = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            if side > 0:
                vs = vs[::-1]
            f = bm.faces.new([a[0] for a in vs])
            for l, (_, uv) in zip(f.loops, vs):
                l[uvl].uv = uv
    o = C.bm_to_object(name, bm, region, materials)
    PL.set_attr(o, "uvfixed", 1)
    return o


# ----------------------------------------------------------------------------- 2D painting

def rect_coords(size, rect):
    """Texel-centre grids (X in [0,1] along u, Y in [0,1] along v, top = leading edge) for a rect."""
    u0, v0, u1, v1 = rect
    # paint two texels beyond the rectangle so bilinear filtering at the card edge never picks up
    # the opaque baked texels outside it
    c0, c1 = max(int(u0 * size) - 2, 0), min(int(math.ceil(u1 * size)) + 2, size)
    r0, r1 = max(int(v0 * size) - 2, 0), min(int(math.ceil(v1 * size)) + 2, size)
    rows = np.arange(r0, r1)
    cols = np.arange(c0, c1)
    V, U = np.meshgrid((rows + 0.5) / size, (cols + 0.5) / size, indexing="ij")
    X = (U - u0) / (u1 - u0)                 # 0 at the hinge, 1 at the tip
    Y = 1.0 - (V - v0) / (v1 - v0)           # 0 at the leading edge, 1 at the trailing edge
    return (slice(r0, r1), slice(c0, c1)), X, Y


def soft(d, w):
    """Smooth step from a signed distance (negative inside): 1 inside, 0 outside, width w."""
    return np.clip(0.5 - d / w, 0, 1)


def ellipse_d(X, Y, cx, cy, rx, ry, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    dx, dy = X - cx, Y - cy
    x = (dx * c + dy * s) / rx
    y = (-dx * s + dy * c) / ry
    r = np.sqrt(x * x + y * y)
    return (r - 1.0) * min(rx, ry)


def col(c):
    """Colour spec -> linear RGB array: '#rrggbb' (sRGB) or an (r, g, b) tuple / array (linear)."""
    if isinstance(c, str):
        return np.array(C.srgb(c))
    return np.asarray(c, float)


def lerp_col(a, b, t):
    a, b = col(a), col(b)
    t = np.asarray(t, float)[..., None]
    return a * (1 - t) + b * t


def hexcol(h):
    return col(h)


def paint_into(alb, mask, sl, rgb, alpha, smooth=0.3, ao=0.97):
    alb[sl][..., :3] = rgb
    alb[sl][..., 3] = alpha
    if mask is not None:
        mask[sl][..., 0] = 0.0
        mask[sl][..., 1] = ao
        mask[sl][..., 2] = 0.0
        mask[sl][..., 3] = smooth
    return alb, mask


def veins(X, Y, origin, n, spread, width, curve=0.0, seed=0):
    """Dark vein lines fanning from `origin` (wing coords): returns a 0..1 coverage field."""
    rng = np.random.default_rng(seed)
    acc = np.zeros_like(X)
    ox, oy = origin
    dx, dy = X - ox, Y - oy
    ang = np.arctan2(dy, dx)
    rad = np.sqrt(dx * dx + dy * dy)
    for i in range(n):
        a0 = spread[0] + (spread[1] - spread[0]) * (i + 0.5) / n + rng.uniform(-0.03, 0.03)
        a = a0 + curve * rad
        d = np.abs(np.sin(ang - a)) * rad
        acc = np.maximum(acc, soft(d - width, width * 0.8))
    return acc


def smooth_poly(pts, per=6):
    """Catmull-Rom resampling of a closed polygon (list of (x, y)) -> (N, 2) array."""
    P = np.asarray(pts, float)
    n = len(P)
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        for k in range(per):
            t = k / per
            a = 2 * p1
            b = p2 - p0
            c = 2 * p0 - 5 * p1 + 4 * p2 - p3
            d = -p0 + 3 * p1 - 3 * p2 + p3
            out.append(0.5 * (a + b * t + c * t * t + d * t ** 3))
    return np.array(out)


def poly_d(X, Y, pts, per=6):
    """Signed distance (negative inside) from a smooth closed outline in wing coords."""
    import char_sdf as S
    P = smooth_poly(pts, per)
    f = S.poly2d(P)
    q = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    return f(q).reshape(X.shape)
