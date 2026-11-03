"""Small cascade formant (Klatt-style) voice synthesiser for wordless grunts and NPC babble.

    say("ha", f0=300, scale=1.2) -> mono array
    say([("h", .05), ("a", .18, 1.0, 0.8)], ...)   # explicit (phone, seconds[, f0 mult start, end])

Phones: vowels a e i o u I(ɪ) U(ʊ) ae uh(ʌ) @(schwa) aw; glides w y l r; nasals m n; fricatives h s f sh;
plosives p t k b d g (closure + burst + VOT); '_' silence.
The glottal source is a smoothed LF-like pulse with jitter, shimmer and pitch-synchronous
aspiration; formants move smoothly between phone targets.
"""
import numpy as np
from scipy import signal

from . import dsp
from .dsp import SR

# F1..F5 (Hz) and bandwidths for an adult male; scaled by `scale` for women/children.
V = {
    "a": (730, 1100, 2450, 3400, 4300), "e": (530, 1840, 2480, 3450, 4300), "i": (280, 2250, 2950, 3500, 4400),
    "o": (520, 840, 2420, 3350, 4300), "u": (320, 870, 2250, 3300, 4300), "I": (400, 1950, 2550, 3450, 4300),
    "U": (440, 1020, 2240, 3300, 4300), "ae": (660, 1720, 2410, 3400, 4300), "uh": (620, 1200, 2400, 3400, 4300),
    "@": (500, 1450, 2500, 3400, 4300), "aw": (580, 950, 2400, 3300, 4300),
    "w": (300, 700, 2200, 3300, 4300), "y": (280, 2200, 2950, 3500, 4400), "l": (360, 1100, 2700, 3400, 4300),
    "r": (420, 1300, 1650, 3200, 4300), "m": (280, 1000, 2200, 3300, 4300), "n": (280, 1500, 2500, 3400, 4300),
}
BW = (80, 100, 140, 220, 300)
VOWELS = {"a", "e", "i", "o", "u", "I", "U", "ae", "uh", "@", "aw"}
PLOSIVE = {"p": (False, 900), "t": (False, 3500), "k": (False, 1900), "b": (True, 900), "d": (True, 3000), "g": (True, 1700)}
FRIC = {"h": None, "s": (4500, 9000), "f": (1500, 7000), "sh": (2200, 5500)}

PHONES = sorted(list(V) + list(PLOSIVE) + list(FRIC) + ["_"], key=len, reverse=True)


def parse(text):
    """'hyah' -> ['h', 'y', 'a', 'h'] (greedy longest match)."""
    out, i = [], 0
    while i < len(text):
        for p in PHONES:
            if text.startswith(p, i):
                out.append(p)
                i += len(p)
                break
        else:
            i += 1
    return out


def default_dur(p):
    if p in VOWELS:
        return 0.13
    if p in PLOSIVE:
        return 0.05
    if p in ("h",):
        return 0.05
    if p in FRIC:
        return 0.08
    if p in ("m", "n", "l", "r", "w", "y"):
        return 0.06
    return 0.05


def glottal(f0, r, oq=0.6, shimmer=0.04, jitter=0.008):
    """LF-ish glottal flow derivative from a per-sample f0 track (Hz)."""
    n = len(f0)
    jit = 1 + jitter * dsp.lowpass(r.standard_normal(n), 40) * 6
    ph = np.cumsum(f0 * jit) / SR
    frac = ph % 1.0
    tp, tn = oq * 0.7, oq * 0.3   # Rosenberg pulse: opening phase, abrupt closing phase
    flow = np.where(frac < tp, 0.5 * (1 - np.cos(np.pi * frac / tp)),
                    np.where(frac < tp + tn, np.cos(np.pi * (frac - tp) / (2 * tn)), 0.0))
    cyc = np.floor(ph).astype(int)
    amp = 1 + shimmer * r.standard_normal(cyc.max() + 2)
    flow = flow * amp[cyc]
    d = np.diff(flow, prepend=0.0) * SR / np.maximum(f0, 50) / 6
    return d, frac


def klatt_cascade(x, F, B):
    """Time-varying cascade of 2-pole resonators. F, B: arrays (n, k) of formant freqs / bandwidths."""
    out = x.copy()
    blk = 64
    n = len(x)
    for k in range(F.shape[1]):
        y = np.zeros(n)
        zi = np.zeros(2)
        for i in range(0, n, blk):
            f = F[min(i + blk // 2, n - 1), k]
            bw = B[min(i + blk // 2, n - 1), k]
            if f >= SR * 0.45:
                y[i:i + blk] = out[i:i + blk]
                continue
            c = -np.exp(-2 * np.pi * bw / SR)
            b = 2 * np.exp(-np.pi * bw / SR) * np.cos(2 * np.pi * f / SR)
            a = 1 - b - c
            seg, zi = signal.lfilter([a], [1, -b, -c], out[i:i + blk], zi=zi)
            y[i:i + blk] = seg
        out = y
    return out


def say(phones, f0=220.0, scale=1.0, contour=None, breath=0.08, rough=0.0, vib=0.0, vib_rate=5.5, speed=1.0,
        seed=0, oq=0.6, tilt=4.0, gain=1.0):
    """Synthesise a syllable/utterance. phones: string or list of (phone, dur[, f0a, f0b]).
    contour: f(k in 0..1) -> f0 multiplier over the whole utterance. rough: vocal-fry/growl amount."""
    r = np.random.default_rng(seed)
    if isinstance(phones, str):
        phones = [(p, default_dur(p)) for p in parse(phones)]
    segs = []
    for item in phones:
        p, d = item[0], item[1] / speed
        fa = item[2] if len(item) > 2 else 1.0
        fb = item[3] if len(item) > 3 else fa
        segs.append((p, d, fa, fb))
    total = sum(d for _, d, _, _ in segs) + 0.06
    n = dsp.n_of(total)
    tt = np.arange(n) / SR
    # per-sample targets
    F = np.zeros((n, 5))
    voiced = np.zeros(n)
    asp = np.zeros(n)     # aspiration through the formants
    fric = np.zeros(n)    # frication (bypass)
    fric_band = np.zeros((n, 2))
    burst = np.zeros(n)
    f0mul = np.ones(n)
    nasal = np.zeros(n)
    i = 0
    vowel_targets = [V[p] for p, *_ in segs if p in V] or [V["@"]]
    next_vowel = []
    for k, (p, d, fa, fb) in enumerate(segs):
        later = [V[q] for q, *_ in segs[k + 1:] if q in VOWELS]
        earlier = [V[q] for q, *_ in segs[:k] if q in VOWELS]
        next_vowel.append(later[0] if later else (earlier[-1] if earlier else vowel_targets[0]))
    for k, (p, d, fa, fb) in enumerate(segs):
        m = dsp.n_of(d)
        sl = slice(i, i + m)
        f0mul[sl] = np.linspace(fa, fb, m)
        tgt = V.get(p, next_vowel[k])
        F[sl] = np.array(tgt) * scale
        if p in VOWELS or p in ("w", "y", "l", "r"):
            voiced[sl] = 1.0
        elif p in ("m", "n"):
            voiced[sl] = 0.55
            nasal[sl] = 1.0
        elif p == "h":
            asp[sl] = 1.0
        elif p in FRIC:
            fric[sl] = 1.0
            fric_band[sl] = FRIC[p]
            asp[sl] = 0.15
        elif p in PLOSIVE:
            vcd, loc = PLOSIVE[p]
            clo = int(m * 0.55)
            if vcd:
                voiced[i:i + clo] = 0.25  # voice bar
            bi = i + clo
            bl = dsp.n_of(0.012)
            burst[bi:bi + bl] = np.exp(-np.arange(min(bl, n - bi)) / (bl / 4))[:max(0, min(bl, n - bi))]
            fric_band[bi:i + m] = (loc * 0.6 * scale, min(loc * 2.2 * scale, 11000))
            if not vcd:
                asp[bi + bl // 2:i + m] = 0.8  # VOT aspiration
        i += m
    # smooth trajectories (coarticulation)
    sm = dsp.n_of(0.025)
    win = np.hanning(sm * 2 + 1)
    win /= win.sum()
    for k in range(5):
        F[:, k] = np.convolve(np.pad(F[:, k], sm, mode="edge"), win, "valid")
    voiced = np.convolve(np.pad(voiced, sm, mode="edge"), win, "valid")
    asp = np.convolve(np.pad(asp, sm // 2, mode="edge"), np.hanning(sm + 1) / np.hanning(sm + 1).sum(), "valid")[:n]
    fric = np.convolve(np.pad(fric, sm // 2, mode="edge"), np.hanning(sm + 1) / np.hanning(sm + 1).sum(), "valid")[:n]
    nasal = np.convolve(np.pad(nasal, sm, mode="edge"), win, "valid")
    # pitch
    k01 = tt / max(total, 1e-3)
    cont = np.array([contour(x) for x in k01[::64]]) if contour else None
    cmul = np.interp(np.arange(n), np.arange(0, n, 64)[:len(cont)], cont) if cont is not None else 1.0
    f0t = f0 * f0mul * cmul * (1 + vib * np.sin(2 * np.pi * vib_rate * tt))
    src, frac = glottal(f0t, r, oq=oq)
    src = src / (np.max(np.abs(src)) + 1e-9)
    if rough:
        # subharmonic growl / fry: amplitude-modulate every other cycle and add noise
        sub = 0.5 + 0.5 * np.sign(np.sin(np.pi * np.cumsum(f0t) / SR))
        src = src * (1 - rough * 0.6 * sub) + rough * 0.3 * dsp.bandpass(r.standard_normal(n), 100, 2500) * (frac < 0.5)
    nz = r.standard_normal(n)
    pulse_mod = 0.5 + 0.5 * (frac < 0.6)
    excit = src * voiced + nz * 0.05 * (asp + breath * voiced * pulse_mod)
    Bw = np.tile(np.array(BW, dtype=float), (n, 1)) * (1 + 0.5 * nasal[:, None])
    Fx = F.copy()
    Fx[:, 0] = F[:, 0] * (1 - 0.3 * nasal)
    y = klatt_cascade(excit, Fx, Bw)
    # frication bypass
    fb_lo = np.maximum(fric_band[:, 0], 200)
    fb_hi = np.maximum(fric_band[:, 1], fb_lo + 400)
    frn = np.zeros(n)
    if (fric > 0.01).any() or (burst > 0).any():
        lo = np.median(fb_lo[(fric > 0.01) | (burst > 0)]) if ((fric > 0.01) | (burst > 0)).any() else 2000
        hi = np.median(fb_hi[(fric > 0.01) | (burst > 0)]) if ((fric > 0.01) | (burst > 0)).any() else 6000
        frn = dsp.bandpass(nz, lo, min(hi, 15000)) * (fric * 0.35 + burst * 1.2)
    y = y / (np.max(np.abs(y)) + 1e-9) + frn
    y = y + dsp.bandpass(nz, 3500, 9000) * breath * 0.25 * voiced * pulse_mod  # breathy air above the formants
    if tilt:
        y = dsp.eq(y, ("highshelf", 2500, tilt))
    y = dsp.eq(y, ("hp", 70))
    return dsp.fade(y, 0.003, 0.02) * gain
