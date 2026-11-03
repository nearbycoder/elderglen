"""Elderglen audio DSP toolkit (48 kHz): oscillators, envelopes, filters, EQ, stereo convolution
reverb, bus compressor, look-ahead limiter, loudness, seamless-loop helpers and OGG output.

Everything is deterministic (seeded) so rebuilding the audio gives identical files.
Signals are float64 numpy arrays, mono shape (n,) or stereo shape (n, 2).
"""
import math
import os
import subprocess
import tempfile
import zlib

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
rng = np.random.default_rng(2026)


def seed(n):
    global rng
    rng = np.random.default_rng(zlib.crc32(str(n).encode()))
    return rng


def n_of(dur):
    return int(round(dur * SR))


def t(dur):
    return np.arange(n_of(dur)) / SR


def silence(dur, stereo=False):
    return np.zeros((n_of(dur), 2)) if stereo else np.zeros(n_of(dur))


# ----------------------------------------------------------------------------- oscillators

def phase_of(freq, dur=None):
    """Phase in cycles from a scalar or per-sample frequency array."""
    if np.isscalar(freq):
        return freq * t(dur)
    return np.cumsum(freq) / SR


def sine(freq, dur=None, phase=0.0):
    return np.sin(2 * np.pi * phase_of(freq, dur) + phase)


def additive(freq, dur, amps, inharm=0.0):
    """Sum of harmonics k=1.. with amplitudes amps[k-1] (freq scalar or array)."""
    ph = phase_of(freq, dur)
    f0 = freq if np.isscalar(freq) else float(np.max(freq))
    out = np.zeros(len(ph))
    for k, a in enumerate(amps, start=1):
        if a == 0 or k * f0 > SR * 0.45:
            continue
        out += a * np.sin(2 * np.pi * k * ph * math.sqrt(1 + inharm * k * k))
    return out


def saw(freq, dur=None, harmonics=60):
    return additive(freq, dur, [(-1) ** (k + 1) / k for k in range(1, harmonics + 1)]) * (2 / np.pi)


def square(freq, dur=None, harmonics=40):
    return additive(freq, dur, [(1 / k if k % 2 else 0) for k in range(1, harmonics + 1)]) * (4 / np.pi)


def noise(dur, color="white", r=None):
    r = r or rng
    n = r.standard_normal(n_of(dur))
    if color == "pink":
        b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
        a = [1, -2.494956002, 2.017265875, -0.522189400]
        n = signal.lfilter(b, a, n) * 3.5
    elif color == "brown":
        n = signal.lfilter([1.0], [1.0, -0.995], n) * 0.08
    return n


# ----------------------------------------------------------------------------- envelopes

def env_exp(dur, decay, attack=0.002):
    tt = t(dur)
    e = np.exp(-tt / max(decay, 1e-5))
    if attack > 0:
        e *= np.clip(tt / attack, 0, 1)
    return e


def env_points(dur, pts, curve=1.0):
    """Piecewise-linear envelope through [(time, level), ...]; curve>1 bends towards exponential."""
    xs, ys = zip(*pts)
    e = np.interp(t(dur), xs, ys)
    return e ** curve if curve != 1.0 else e


def env_adsr(dur, a=0.01, d=0.1, s=0.7, r=0.2):
    hold = max(0.0, dur - a - d - r)
    return env_points(dur, [(0, 0), (a, 1), (a + d, s), (a + d + hold, s), (dur, 0)])


def fade(x, fin=0.002, fout=0.01):
    x = x.copy()
    ni, no = min(n_of(fin), len(x) // 2), min(n_of(fout), len(x) // 2)
    if ni > 0:
        x[:ni] = (x[:ni].T * np.linspace(0, 1, ni) ** 2).T
    if no > 0:
        x[-no:] = (x[-no:].T * np.linspace(1, 0, no) ** 2).T
    return x


def glide(f0, f1, dur, curve=6.0):
    """Exponential pitch glide from f0 towards f1."""
    return f1 + (f0 - f1) * np.exp(-t(dur) * curve)


# ----------------------------------------------------------------------------- filters

def _sos(kind, f, order=2):
    nyq = SR / 2
    if kind == "band":
        lo, hi = f
        return signal.butter(order, [max(lo, 10) / nyq, min(hi, nyq * 0.98) / nyq], "band", output="sos")
    return signal.butter(order, min(max(f, 10), nyq * 0.98) / nyq, kind, output="sos")


def _apply(sos, x):
    return signal.sosfilt(sos, x, axis=0)


def lowpass(x, f, order=2):
    return _apply(_sos("low", f, order), x)


def highpass(x, f, order=2):
    return _apply(_sos("high", f, order), x)


def bandpass(x, lo, hi, order=2):
    return _apply(_sos("band", (lo, hi), order), x)


def biquad(kind, f, gain_db=0.0, q=0.707):
    """RBJ cookbook biquads: peak, lowshelf, highshelf, res (constant 0 dB peak bandpass)."""
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f / SR
    cw, sw = np.cos(w0), np.sin(w0)
    alpha = sw / (2 * q)
    if kind == "peak":
        b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    elif kind == "lowshelf":
        sa = 2 * np.sqrt(A) * alpha
        b = [A * ((A + 1) - (A - 1) * cw + sa), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - sa)]
        a = [(A + 1) + (A - 1) * cw + sa, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - sa]
    elif kind == "highshelf":
        sa = 2 * np.sqrt(A) * alpha
        b = [A * ((A + 1) + (A - 1) * cw + sa), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sa)]
        a = [(A + 1) - (A - 1) * cw + sa, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sa]
    elif kind == "res":
        b = [alpha, 0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    else:
        raise ValueError(kind)
    return np.array(b) / a[0], np.array(a) / a[0]


def eq(x, *bands):
    """eq(x, ("peak", 300, -2, 1.0), ("highshelf", 8000, 2), ("hp", 40), ("lp", 12000))"""
    for band in bands:
        kind = band[0]
        if kind == "hp":
            x = highpass(x, band[1], band[2] if len(band) > 2 else 2)
        elif kind == "lp":
            x = lowpass(x, band[1], band[2] if len(band) > 2 else 2)
        else:
            b, a = biquad(kind, band[1], band[2] if len(band) > 2 else 0.0, band[3] if len(band) > 3 else 0.707)
            x = signal.lfilter(b, a, x, axis=0)
    return x


def resonator(x, freq, q=10.0):
    b, a = biquad("res", freq, 0, q)
    return signal.lfilter(b, a, x, axis=0)


def sweep_filter(x, f0, f1, kind="band", q=2.0, blocks=96, curve=None):
    """Time-varying filter whose centre/cutoff moves from f0 to f1 (exp), or follows curve(k)->Hz."""
    out = np.zeros_like(x)
    n = len(x)
    bs = max(1, n // blocks)
    zi = None
    for i in range(0, n, bs):
        k = i / max(1, n - 1)
        f = curve(k) if curve else f0 * (f1 / f0) ** k
        if kind == "band":
            b, a = biquad("res", f, 0, q)
        else:
            b, a = signal.butter(2, min(max(f, 20), SR * 0.45) / (SR / 2), kind)
        if zi is None:
            zi = np.zeros(max(len(a), len(b)) - 1) if x.ndim == 1 else np.zeros((max(len(a), len(b)) - 1, 2))
        seg, zi = signal.lfilter(b, a, x[i:i + bs], axis=0, zi=zi)
        out[i:i + bs] = seg
    return out


# ----------------------------------------------------------------------------- stereo

def to_stereo(x):
    if x.ndim == 2 and x.shape[1] == 1:
        x = x[:, 0]
    return np.stack([x, x], axis=-1) if x.ndim == 1 else x


def pan(x, p=0.0):
    """Constant-power pan of a mono (or stereo, balance) signal, p in [-1, 1]."""
    l, r = math.cos((p + 1) * math.pi / 4), math.sin((p + 1) * math.pi / 4)
    if x.ndim == 1:
        return np.stack([x * l, x * r], axis=-1)
    return np.stack([x[:, 0] * l * math.sqrt(2), x[:, 1] * r * math.sqrt(2)], axis=-1)


def widen(x, amount=0.5, ms=9.0):
    """Haas + decorrelation widening for a mono source."""
    d = n_of(ms / 1000)
    l = x
    r = np.concatenate([np.zeros(d), x])[:len(x)]
    s = np.stack([l, r], axis=-1)
    m = to_stereo(x)
    return m * (1 - amount) + s * amount


def mix(*parts, length=None):
    """Sum signals; parts are arrays or (offset_seconds, array). Mono is upmixed if any is stereo."""
    items = [p if isinstance(p, tuple) else (0.0, p) for p in parts]
    st = any(np.ndim(s) == 2 for _, s in items)
    n = length or max(n_of(o) + len(s) for o, s in items)
    out = np.zeros((n, 2)) if st else np.zeros(n)
    for o, s in items:
        i = n_of(o)
        if st and np.ndim(s) == 1:
            s = to_stereo(s)
        e = min(n, i + len(s))
        if e > i:
            out[i:e] += s[:e - i]
    return out


def normalize(x, peak=0.9):
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 0 else x


def db(x):
    return 20 * np.log10(max(x, 1e-12))


def undb(d):
    return 10 ** (d / 20)


# ----------------------------------------------------------------------------- reverb

_ir_cache = {}


def make_ir(dur=2.4, predelay=0.02, damp_hi=0.45, bright=7000, density=1.0, key="hall", early=12, width=1.0):
    """Stereo synthetic IR: sparse early reflections + dense decorrelated tail whose high band decays
    faster (damp_hi = high-band decay time as a fraction of the low band's)."""
    ck = (dur, predelay, damp_hi, bright, density, key, early, width)
    if ck in _ir_cache:
        return _ir_cache[ck]
    r = np.random.default_rng(zlib.crc32(key.encode()))
    n = n_of(dur)
    tt = np.arange(n) / SR
    t60 = dur
    chans = []
    for c in range(2):
        nz = r.standard_normal(n)
        lo = lowpass(nz, 1200)
        hi = nz - lo
        tail = lo * np.exp(-6.9 * tt / t60) + hi * np.exp(-6.9 * tt / (t60 * damp_hi))
        tail = lowpass(tail, bright)
        tail *= np.clip(tt / 0.03, 0, 1) ** 1.5  # soft onset of the diffuse tail
        tail *= 0.25 * density
        er = np.zeros(n)
        for _ in range(early):
            d = r.uniform(0.004, 0.07)
            i = n_of(d)
            if i < n:
                er[i] += r.uniform(0.15, 0.5) * (1 if r.random() < 0.5 else -1) * (1 - d * 6)
        er = lowpass(er, bright * 0.8)
        chans.append(er + tail)
    ir = np.stack(chans, axis=-1)
    if width < 1.0:
        m = ir.mean(axis=1, keepdims=True)
        ir = m + (ir - m) * width
    pd = n_of(predelay)
    ir = np.concatenate([np.zeros((pd, 2)), ir])
    ir /= np.sqrt(np.sum(ir ** 2) / 2) + 1e-9  # unit energy
    _ir_cache[ck] = ir
    return ir


def convolve(x, ir):
    """Stereo (or mono->stereo) convolution, full length (len(x)+len(ir)-1)."""
    x = to_stereo(x)
    return np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], axis=-1)


def reverb(x, wet=0.25, keep_tail=True, **irkw):
    """Dry/wet convolution reverb. Returns len(x)+tail samples if keep_tail, else len(x)."""
    ir = make_ir(**irkw)
    w = convolve(x, ir) * 0.5
    dry = np.zeros_like(w)
    dry[:len(x)] = to_stereo(x)
    out = dry * (1 - wet * 0.3) + w * wet
    if not keep_tail:
        out = out[:len(x)]
    return out


def trim_tail(x, thresh_db=-70, pad=0.03, fadeout=0.08):
    env = np.max(np.abs(to_stereo(x)), axis=1)
    thr = np.max(env) * undb(thresh_db)
    idx = np.nonzero(env > thr)[0]
    end = min(len(x), (idx[-1] if len(idx) else len(x)) + n_of(pad))
    x = x[:end]
    return fade(x, 0, min(fadeout, len(x) / SR / 3))


def delay(x, time, feedback=0.35, mix_=0.3, repeats=6, lp=5000, pingpong=True):
    x = to_stereo(x)
    d = n_of(time)
    out = np.zeros((len(x) + d * repeats, 2))
    out[:len(x)] += x
    g = mix_
    y = x
    for k in range(1, repeats + 1):
        y = lowpass(y, lp)
        tap = y[:, ::-1] if (pingpong and k % 2) else y
        out[k * d:k * d + len(x)] += tap * g
        g *= feedback
    return out


# ----------------------------------------------------------------------------- dynamics

def envelope_follower(x, attack=0.01, release=0.15, rms=True):
    m = np.max(np.abs(to_stereo(x)), axis=1) if not rms else np.sqrt(np.mean(to_stereo(x) ** 2, axis=1))
    # one-pole smoothing with separate attack/release (vectorised approximation: two passes)
    a_a = math.exp(-1 / (attack * SR))
    a_r = math.exp(-1 / (release * SR))
    env = signal.lfilter([1 - a_r], [1, -a_r], m)
    env = np.maximum(env, signal.lfilter([1 - a_a], [1, -a_a], m))
    return env


def compress(x, thresh_db=-18, ratio=2.0, attack=0.02, release=0.25, makeup_db=0.0, knee_db=6.0):
    env = envelope_follower(x, attack, release, rms=True) * math.sqrt(2)
    lvl = 20 * np.log10(env + 1e-9)
    over = lvl - thresh_db
    gr = np.where(over <= -knee_db / 2, 0.0,
                  np.where(over >= knee_db / 2, over * (1 - 1 / ratio),
                           (1 - 1 / ratio) * (over + knee_db / 2) ** 2 / (2 * knee_db)))
    g = undb(-gr + makeup_db)
    g = signal.lfilter([1 - math.exp(-1 / (0.005 * SR))], [1, -math.exp(-1 / (0.005 * SR))], g, zi=[g[0] * math.exp(-1 / (0.005 * SR))])[0]
    return (to_stereo(x).T * g).T if x.ndim == 2 else x * g


def limiter(x, ceiling_db=-1.0, lookahead=0.005, release=0.08):
    """Look-ahead brickwall-ish limiter on true-ish peaks (4x oversampled peak detection)."""
    xs = to_stereo(x)
    ceil = undb(ceiling_db)
    up = signal.resample_poly(np.max(np.abs(xs), axis=1), 4, 1)
    pk = np.maximum(np.max(np.abs(xs), axis=1), up.reshape(-1, 4).max(axis=1)[:len(xs)] if len(up) >= 4 * len(xs) else np.max(np.abs(xs), axis=1))
    need = np.minimum(1.0, ceil / (pk + 1e-12))
    la = max(1, n_of(lookahead))
    # minimum over the look-ahead window (so gain is already down when the peak arrives)
    from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(need, size=2 * la + 1, mode="nearest")
    g = np.concatenate([g[la:], np.full(la, g[-1])])  # shift: window covers the future
    g = minimum_filter1d(g, size=la, mode="nearest")
    # smooth release (attack is instant thanks to the look-ahead min)
    a_r = math.exp(-1 / (release * SR))
    out_g = np.empty_like(g)
    cur = 1.0
    # vectorised peak-hold release using a reverse trick is fiddly; do it in chunks with numba-free loop
    gl = g.tolist()
    og = [0.0] * len(gl)
    for i, v in enumerate(gl):
        cur = v if v < cur else v + (cur - v) * a_r
        og[i] = cur
    out_g[:] = og
    # attack smoothing over the look-ahead window
    k = np.hanning(la * 2 + 1)
    k /= k.sum()
    out_g = np.minimum(out_g, np.convolve(np.pad(out_g, la, mode="edge"), k, mode="valid"))
    y = (xs.T * out_g).T
    y = np.clip(y, -ceil, ceil)
    return y if x.ndim == 2 else y[:, 0]


# ----------------------------------------------------------------------------- loudness

def lufs(x):
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    xs = to_stereo(x)
    if len(xs) < SR * 0.5:
        xs = np.concatenate([xs, np.zeros((n_of(0.5) - len(xs) + 1, 2))])
    return meter.integrated_loudness(xs)


def to_lufs(x, target=-16.0):
    cur = lufs(x)
    if not np.isfinite(cur):
        return x
    return x * undb(target - cur)


def true_peak_db(x):
    xs = to_stereo(x)
    up = signal.resample_poly(xs, 4, 1, axis=0)
    return db(np.max(np.abs(up)))


# ----------------------------------------------------------------------------- loops

def wrap_tail(x, loop_len):
    """Fold everything after loop_len back onto the start (exact for linear rendering: the loop
    then contains the release/reverb tail of its own ending, so it is seamless)."""
    out = x[:loop_len].copy()
    tail = x[loop_len:]
    i = 0
    while i < len(tail):
        seg = tail[i:i + loop_len]
        out[:len(seg)] += seg
        i += loop_len
    return out


def circular(fn, x, pre=None, post=None):
    """Run a stateful (or look-ahead) process fn on a loop so its state at the start equals its state at
    the end: process [x[-pre:], x, x[:post]] and keep the middle len(x) samples."""
    pre = len(x) if pre is None else min(pre, len(x))
    post = min(pre if post is None else post, len(x), SR)
    y = fn(np.concatenate([x[-pre:], x, x[:post]]))
    return y[pre:pre + len(x)]


def crossfade_loop(x, xf=1.0):
    """Make a loop seamless by crossfading the end into the start (equal-power); for noise beds."""
    n = n_of(xf)
    body = x[:-n] if True else x
    head = x[:n]
    tail = x[-n:]
    k = np.linspace(0, 1, n)
    if x.ndim == 2:
        k = k[:, None]
    blend = tail * np.cos(k * np.pi / 2) + head * np.sin(k * np.pi / 2)
    out = body.copy()
    out[:n] = blend
    return out


def loop_seam_jump(x):
    """Size of the step across the loop seam relative to typical sample-to-sample steps."""
    xs = to_stereo(x)
    seam = np.max(np.abs(xs[0] - xs[-1]))
    typical = np.percentile(np.abs(np.diff(xs, axis=0)), 99.5)
    return seam, typical


# ----------------------------------------------------------------------------- output

def write_wav(path, x):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sf.write(path, np.nan_to_num(x).astype(np.float32), SR, subtype="FLOAT")


def write_ogg(path, x, quality=6):
    """Encode with ffmpeg libvorbis at 48 kHz (contract 3.6)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    x = np.clip(np.nan_to_num(x), -1.0, 1.0)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        sf.write(tmp.name, x.astype(np.float32), SR, subtype="FLOAT")
        name = tmp.name
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", name, "-ar", str(SR), "-c:a", "libvorbis",
                        "-q:a", str(quality), path], check=True)
    finally:
        os.unlink(name)
