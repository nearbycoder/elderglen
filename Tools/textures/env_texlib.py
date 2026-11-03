"""Shared helpers for Elderglen environment texture generators (numpy / scipy / PIL).

Everything here is *seamless*: noise is built in the frequency domain (FFT) or on periodic
lattices, Voronoi uses a periodic KD-tree, and painted strokes are drawn with wrap-around, so
every map tiles perfectly.

Conventions (DESIGN.md 3.4):
  T_<Name>_albedo.png  sRGB RGB (RGBA when the material is alpha clipped)
  T_<Name>_normal.png  tangent space, OpenGL convention (green = +Y up), as Unity expects
  T_<Name>_mask.png    RGBA: R metallic, G ambient occlusion, B height (bonus, for terrain
                       height blending), A smoothness
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "Assets", "Game", "Art", "Textures")


# ----------------------------------------------------------------------------- noise

def fft_noise(n, f_lo=1.0, f_hi=None, beta=1.0, seed=0, aniso=(1.0, 1.0)):
    """Seamless band-limited noise, normalised to 0..1. f_lo/f_hi in cycles per tile;
    amplitude ~ f^-beta (beta 1 = pink / fBm-like, 0 = white within the band).
    `aniso` stretches the spectrum (e.g. (1, 4) gives streaks along x)."""
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((n, n))
    fy = np.fft.fftfreq(n)[:, None] * n * aniso[1]
    fx = np.fft.fftfreq(n)[None, :] * n * aniso[0]
    f = np.sqrt(fx * fx + fy * fy)
    f_hi = f_hi or n / 2
    filt = np.where((f >= f_lo) & (f <= f_hi), 1.0, 0.0) * np.power(np.maximum(f, 1e-6), -beta)
    # soft band edges to avoid ringing
    filt *= np.clip((f - f_lo * 0.7) / max(1e-6, f_lo * 0.3), 0, 1) if f_lo > 0 else 1
    out = np.real(np.fft.ifft2(np.fft.fft2(w) * filt))
    return norm01(out).astype(np.float32)


def fbm(n, base=4, octaves=6, persistence=0.5, seed=0):
    """Classic fBm built from FFT bands (octave k covers base*2^k .. base*2^(k+1))."""
    out = np.zeros((n, n), np.float32)
    amp, tot = 1.0, 0.0
    for k in range(octaves):
        lo = base * 2 ** k
        if lo >= n / 2:
            break
        out += (fft_noise(n, lo, lo * 2, 0.0, seed + 31 * k) - 0.5) * amp
        tot += amp
        amp *= persistence
    return norm01(out)


def ridged(n, base=4, octaves=5, seed=0):
    out = np.zeros((n, n), np.float32)
    amp = 1.0
    for k in range(octaves):
        lo = base * 2 ** k
        if lo >= n / 2:
            break
        b = fft_noise(n, lo, lo * 2, 0.0, seed + 17 * k)
        out += (1 - np.abs(b - 0.5) * 2) ** 2 * amp
        amp *= 0.5
    return norm01(out)


def norm01(a):
    a = np.asarray(a, np.float32)
    lo, hi = float(a.min()), float(a.max())
    return (a - lo) / max(1e-6, hi - lo)


def contrast(a, c=1.0, mid=0.5):
    return np.clip((a - mid) * c + mid, 0, 1)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def warp(a, dx, dy):
    """Sample `a` at (y+dy, x+dx) with wrap-around (domain warping)."""
    n0, n1 = a.shape[:2]
    yy, xx = np.mgrid[0:n0, 0:n1].astype(np.float32)
    coords = [yy + dy, xx + dx]
    if a.ndim == 2:
        return ndimage.map_coordinates(a, coords, order=1, mode="grid-wrap").astype(np.float32)
    return np.stack([ndimage.map_coordinates(a[..., c], coords, order=1, mode="grid-wrap")
                     for c in range(a.shape[2])], -1).astype(np.float32)


def blur(a, sigma):
    if sigma <= 0:
        return a
    if a.ndim == 3:
        return ndimage.gaussian_filter(a, (sigma, sigma, 0), mode="wrap")
    return ndimage.gaussian_filter(a, sigma, mode="wrap")


def resize_wrap(a, n):
    """Upsample a tileable array to n x n keeping it tileable (bicubic in a padded frame)."""
    m = a.shape[0]
    pad = 4
    p = np.pad(a, ((pad, pad), (pad, pad)) + (((0, 0),) if a.ndim == 3 else ()), mode="wrap")
    z = n / m
    out = ndimage.zoom(p, (z, z) + ((1,) if a.ndim == 3 else ()), order=3, mode="grid-wrap")
    o = int(round(pad * z))
    return out[o:o + n, o:o + n].astype(np.float32)


# ----------------------------------------------------------------------------- voronoi

def voronoi(n, points, dx=None, dy=None):
    """Periodic Voronoi. points: (k,2) array in pixel units [0,n). Optional per-pixel domain warp
    (dx, dy arrays, pixels; must themselves tile). Returns F1, F2 distances (pixels) and the index
    of the nearest point."""
    tree = cKDTree(points % n, boxsize=n)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    if dx is not None:
        xx = xx + dx
        yy = yy + dy
    q = np.stack([xx.ravel() + 0.5, yy.ravel() + 0.5], -1) % n
    d, idx = tree.query(q, k=2)
    f1 = d[:, 0].reshape(n, n).astype(np.float32)
    f2 = d[:, 1].reshape(n, n).astype(np.float32)
    i1 = idx[:, 0].reshape(n, n)
    return f1, f2, i1


def jittered_grid(cells_x, cells_y, n, jitter=0.8, seed=0, offset_rows=False):
    rng = np.random.default_rng(seed)
    pts = []
    for j in range(cells_y):
        for i in range(cells_x):
            ox = 0.5 * (j % 2) if offset_rows else 0.0
            x = (i + 0.5 + ox + (rng.random() - 0.5) * jitter) * n / cells_x
            y = (j + 0.5 + (rng.random() - 0.5) * jitter) * n / cells_y
            pts.append((x, y))
    return np.array(pts, np.float32)


def poisson_points(n, radius, seed=0, k=20):
    """Periodic Poisson-disc sampling (Bridson) in [0,n)^2."""
    rng = np.random.default_rng(seed)
    cell = radius / math.sqrt(2)
    gw = int(math.ceil(n / cell))
    grid = -np.ones((gw, gw), int)
    pts = []
    first = rng.random(2) * n
    pts.append(first)
    grid[int(first[1] / cell) % gw, int(first[0] / cell) % gw] = 0
    active = [0]
    while active:
        ai = active[rng.integers(len(active))]
        base = pts[ai]
        found = False
        for _ in range(k):
            a = rng.random() * 2 * math.pi
            r = radius * (1 + rng.random())
            p = (base + (math.cos(a) * r, math.sin(a) * r)) % n
            gx, gy = int(p[0] / cell) % gw, int(p[1] / cell) % gw
            ok = True
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    j = grid[(gy + dy) % gw, (gx + dx) % gw]
                    if j >= 0:
                        d = np.abs(pts[j] - p)
                        d = np.minimum(d, n - d)
                        if d[0] * d[0] + d[1] * d[1] < radius * radius:
                            ok = False
                            break
                if not ok:
                    break
            if ok:
                pts.append(p)
                grid[gy, gx] = len(pts) - 1
                active.append(len(pts) - 1)
                found = True
                break
        if not found:
            active.remove(ai)
    return np.array(pts, np.float32)


# ----------------------------------------------------------------------------- painting

class Canvas:
    """Wrap-around painter. Draws polygons/ellipses into an RGB albedo layer, an L height layer
    and an optional L mask layer, with the same geometry. Shapes near an edge are drawn up to 4
    times shifted by +-n so the result tiles. Draw order = paint order (sort by height first for
    z-correct layering). Supersampled by `ss` and downsampled at the end."""

    def __init__(self, n, ss=2, base_rgb=(0, 0, 0), base_h=0.0, layers=("rgb", "h"), wrap=True):
        self.n, self.ss = n, ss
        self.wrap = wrap
        N = n * ss
        self.N = N
        self.img = {}
        self.draw = {}
        if "rgb" in layers:
            self.img["rgb"] = Image.new("RGB", (N, N), tuple(int(c * 255) for c in base_rgb))
        for name in layers:
            if name != "rgb":
                self.img[name] = Image.new("L", (N, N), int(base_h * 255) if name == "h" else 0)
        for k, im in self.img.items():
            self.draw[k] = ImageDraw.Draw(im)

    def set_base(self, name, arr):
        """Initialise a layer from a float array (n x n [x3]) in 0..1."""
        N = self.N
        if arr.ndim == 3:
            im = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)
        else:
            im = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)
        self.img[name] = im
        self.draw[name] = ImageDraw.Draw(im)

    def _shifts(self, xs, ys):
        N = self.N
        if not self.wrap:
            return [(0, 0)]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        sx = [0] + ([N] if x0 < 0 else []) + ([-N] if x1 >= N else [])
        sy = [0] + ([N] if y0 < 0 else []) + ([-N] if y1 >= N else [])
        return [(a, b) for a in sx for b in sy]

    def poly(self, pts, values):
        """pts in tile pixel units (n scale). values: dict layer -> fill (rgb tuple 0..1 or float)."""
        s = self.ss
        P = [(x * s, y * s) for x, y in pts]
        xs, ys = [p[0] for p in P], [p[1] for p in P]
        for dx, dy in self._shifts(xs, ys):
            Q = [(x + dx, y + dy) for x, y in P]
            for k, v in values.items():
                self.draw[k].polygon(Q, fill=_fill(v))

    def ellipse(self, cx, cy, rx, ry, values):
        s = self.ss
        box = [(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s]
        for dx, dy in self._shifts([box[0], box[2]], [box[1], box[3]]):
            b = [box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy]
            for k, v in values.items():
                self.draw[k].ellipse(b, fill=_fill(v))

    def line(self, pts, width, values):
        s = self.ss
        P = [(x * s, y * s) for x, y in pts]
        xs, ys = [p[0] for p in P], [p[1] for p in P]
        for dx, dy in self._shifts(xs, ys):
            Q = [(x + dx, y + dy) for x, y in P]
            for k, v in values.items():
                self.draw[k].line(Q, fill=_fill(v), width=max(1, int(width * s)), joint="curve")

    def get(self, name):
        im = self.img[name]
        if self.ss > 1:
            im = im.resize((self.n, self.n), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255.0
        return a


def _fill(v):
    if isinstance(v, (tuple, list, np.ndarray)):
        return tuple(int(np.clip(c, 0, 1) * 255) for c in v)
    return int(np.clip(v, 0, 1) * 255)


def leaf_outline(cx, cy, length, width, angle, tip=0.9, steps=8, curve=0.0):
    """Pointed leaf polygon (base at (cx,cy), pointing along angle)."""
    ca, sa = math.cos(angle), math.sin(angle)
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(math.pi * t ** tip) * 0.5
        bend = curve * length * (t * t)
        x = t * length
        left.append((x, w + bend))
        right.append((x, -w + bend))
    pts = left + right[::-1]
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def blade_outline(cx, cy, length, width, angle, bend=0.0, steps=5):
    """Tapered grass blade from base (cx,cy)."""
    ca, sa = math.cos(angle), math.sin(angle)
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        w = width * (1 - t) ** 0.8 * 0.5
        off = bend * length * t * t
        left.append((t * length, w + off))
        right.append((t * length, -w + off))
    pts = left + right[::-1]
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


# ----------------------------------------------------------------------------- colour

def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def lerp(a, b, t):
    t = np.asarray(t, np.float32)
    if t.ndim == 2:
        t = t[..., None]
    return a + (b - a) * t


def ramp(t, stops):
    """Colour ramp: stops = [(pos, '#hex'), ...]; t is an array 0..1 -> (.., 3)."""
    t = np.clip(np.asarray(t, np.float32), 0, 1)
    pos = np.array([p for p, _ in stops], np.float32)
    cols = np.stack([hexrgb(c) for _, c in stops])
    out = np.zeros(t.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, pos, cols[:, c])
    return out


def hsv_jitter(rgb, rng, h=0.03, s=0.1, v=0.1):
    """Random per-stroke colour variation for a single rgb triple."""
    import colorsys
    hh, ss, vv = colorsys.rgb_to_hsv(*[float(x) for x in rgb])
    hh = (hh + (rng.random() - 0.5) * 2 * h) % 1
    ss = float(np.clip(ss * (1 + (rng.random() - 0.5) * 2 * s), 0, 1))
    vv = float(np.clip(vv * (1 + (rng.random() - 0.5) * 2 * v), 0, 1))
    return np.array(colorsys.hsv_to_rgb(hh, ss, vv), np.float32)


# ----------------------------------------------------------------------------- PBR outputs

def normal_from_height(h, strength=4.0):
    """OpenGL tangent-space normal (green up) from a 0..1 height map (wrap-around)."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    # image rows grow downwards; OpenGL +Y (green) is up the image
    nx, ny, nz = -dx * strength, dy * strength, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / l, ny / l, nz / l], -1) * 0.5 + 0.5


def ao_from_height(h, radius=6, strength=1.0):
    """Cheap cavity AO: how far each pixel sits below its blurred neighbourhood."""
    acc = np.zeros_like(h)
    for r, w in ((radius * 0.5, 0.5), (radius, 0.3), (radius * 2, 0.2)):
        acc += np.clip(blur(h, r) - h, 0, 1) * w
    ao = 1 - np.clip(acc * 4 * strength, 0, 1)
    return np.clip(ao, 0, 1)


def to_u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def save_set(domain, name, albedo, height=None, normal_strength=4.0, ao=None, smooth=None,
             metal=None, alpha=None, normal=None, size=None):
    """Write T_<name>_{albedo,normal,mask}.png into Assets/Game/Art/Textures/<domain>/."""
    folder = os.path.join(TEX, domain)
    os.makedirs(folder, exist_ok=True)
    n = albedo.shape[0]
    if alpha is not None:
        rgba = np.concatenate([albedo, alpha[..., None]], -1)
        Image.fromarray(to_u8(rgba), "RGBA").save(os.path.join(folder, f"T_{name}_albedo.png"))
    else:
        Image.fromarray(to_u8(albedo), "RGB").save(os.path.join(folder, f"T_{name}_albedo.png"))
    if normal is None and height is not None:
        normal = normal_from_height(height, normal_strength)
    if normal is not None:
        Image.fromarray(to_u8(normal), "RGB").save(os.path.join(folder, f"T_{name}_normal.png"))
    if ao is None:
        ao = ao_from_height(height) if height is not None else np.ones((n, n), np.float32)
    if smooth is None:
        smooth = np.full((n, n), 0.2, np.float32)
    elif np.isscalar(smooth):
        smooth = np.full((n, n), smooth, np.float32)
    if metal is None:
        metal = np.zeros((n, n), np.float32)
    hh = height if height is not None else np.full((n, n), 0.5, np.float32)
    mask = np.stack([metal, ao, hh, smooth], -1)
    Image.fromarray(to_u8(mask), "RGBA").save(os.path.join(folder, f"T_{name}_mask.png"))
    return folder


def save_png(path, arr, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(to_u8(arr), mode).save(path)


def tile_preview(path, albedo, reps=3, size=768):
    """3x3 tiled preview for checking seams/repetition."""
    t = np.tile(albedo[..., :3], (reps, reps, 1))
    im = Image.fromarray(to_u8(t)).resize((size, size), Image.LANCZOS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path)


def edt_wrap(mask):
    """Euclidean distance (pixels) from each True pixel to the nearest False pixel, wrap-around."""
    n0, n1 = mask.shape
    big = np.tile(mask, (3, 3))
    d = ndimage.distance_transform_edt(big)
    return d[n0:2 * n0, n1:2 * n1].astype(np.float32)


def rounded_cells(f1, f2, gap, round_px):
    """Voronoi cells shrunk by `gap` with corners rounded by `round_px` -> (mask bool, inner distance)."""
    m = (f2 - f1) > gap
    if round_px > 0:
        soft = blur(m.astype(np.float32), round_px)
        m = soft > 0.5
    return m, edt_wrap(m)


def dilate_rgb(rgb, alpha, thresh=0.5):
    """Bleed opaque colours into transparent texels (prevents dark fringes on alpha-clipped mips)."""
    mask = alpha > thresh
    if mask.all() or not mask.any():
        return rgb
    _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_indices=True)
    out = rgb[iy, ix]
    return np.where(mask[..., None], rgb, out)
