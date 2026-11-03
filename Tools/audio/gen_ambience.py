"""Elderglen ambience beds: seamless stereo loops, synthesised.

    .venv/bin/python Tools/audio/gen_ambience.py [name ...]

Writes Assets/Game/Audio/Ambience/<name>.ogg. Everything is built circularly: events that run past
the loop end wrap to the start, noise beds are filtered circularly and reverb tails are folded back,
so the loops are sample-exact seamless without crossfades.
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402
from lib.dsp import SR, bandpass, env_points, highpass, lowpass, n_of, sine, t  # noqa: E402
from lib.instruments import chime  # noqa: E402
from lib.score import out_path  # noqa: E402
from lib.theory import midi  # noqa: E402

AMB = {}


def amb(name, length):
    def deco(fn):
        AMB[name] = (fn, length)
        return fn
    return deco


class Bed:
    """A circular stereo canvas of fixed length."""

    def __init__(self, length):
        self.L = n_of(length)
        self.length = length
        self.x = np.zeros((self.L, 2))
        self.verb = np.zeros((self.L, 2))

    def add(self, at, sig, pan=0.0, gain=1.0, send=0.0, dist=0.0):
        """Place a mono/stereo signal at `at` seconds (wraps). dist 0..1 darkens and sends to reverb."""
        if dist > 0:
            sig = lowpass(sig, 12000 * (1 - dist) + 1500 * dist)
            gain *= 1 - 0.6 * dist
            send = max(send, 0.2 + 0.6 * dist)
        s = dsp.pan(sig, pan) if sig.ndim == 1 else sig
        s = s * gain
        i = n_of(at) % self.L
        self._wrap_add(self.x, i, s * (1 - send * 0.5))
        if send:
            self._wrap_add(self.verb, i, s * send)

    def _wrap_add(self, buf, i, s):
        k = 0
        while k < len(s):
            j = (i + k) % self.L
            m = min(len(s) - k, self.L - j)
            buf[j:j + m] += s[k:k + m]
            k += m

    def bed(self, sig, gain=1.0):
        """Add a continuous stereo bed of exactly L samples (already circular)."""
        self.x += dsp.to_stereo(sig)[:self.L] * gain

    def render(self, **verb):
        if self.verb.any():
            wet = dsp.convolve(self.verb, dsp.make_ir(**verb)) * 0.5
            self.x += dsp.wrap_tail(np.concatenate([wet, np.zeros((max(0, self.L - len(wet)), 2))]), self.L)
        return self.x


def cnoise(L, color="pink", seed=0, lo=None, hi=None, stereo=True, decorrelate=True):
    """Circularly filtered noise bed (seamless)."""
    r = np.random.default_rng(seed)
    chans = []
    for c in range(2 if stereo else 1):
        n = r.standard_normal(L)
        if color == "pink":
            f = np.fft.rfftfreq(L, 1 / SR)
            spec = np.fft.rfft(n) / np.sqrt(np.maximum(f, 20))
            n = np.fft.irfft(spec, L)
        elif color == "brown":
            f = np.fft.rfftfreq(L, 1 / SR)
            spec = np.fft.rfft(n) / np.maximum(f, 15)
            n = np.fft.irfft(spec, L)
        if lo or hi:
            f = np.fft.rfftfreq(L, 1 / SR)
            spec = np.fft.rfft(n)
            g = np.ones_like(f)
            if lo:
                g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4)
            if hi:
                g *= 1 / np.sqrt(1 + (f / hi) ** 4)
            n = np.fft.irfft(spec * g, L)
        chans.append(n / (np.std(n) + 1e-9))
        if not decorrelate:
            chans.append(chans[0])
            break
    return np.stack(chans, axis=-1) if stereo else chans[0]


def lfo(L, rate_hz, seed=0, smooth=True):
    """Smooth periodic random modulation 0..1, exactly periodic over L (sum of harmonics of 1/L)."""
    r = np.random.default_rng(seed)
    tt = np.arange(L) / L
    base = max(1, int(round(rate_hz * L / SR)))
    x = np.zeros(L)
    for k in range(1, 6):
        x += r.uniform(0.3, 1.0) / k * np.sin(2 * np.pi * base * k * tt + r.uniform(0, 6.28))
    x -= x.min()
    return x / (x.max() + 1e-9)


# ----------------------------------------------------------------------------- creatures

def chirp(f0, f1, dur, harm=0.15, shape=(0.15, 0.6)):
    tt = t(dur)
    f = f0 * (f1 / f0) ** (tt / dur)
    x = sine(f) + harm * sine(f * 2)
    a, b = shape
    return x * env_points(dur, [(0, 0), (dur * a, 1), (dur * b, 0.8), (dur, 0)])


def bird_warbler(r):
    """Fast descending trill phrase."""
    n = r.integers(6, 12)
    base = r.uniform(3800, 5200)
    out = []
    for i in range(n):
        f = base * (1 - 0.025 * i)
        out.append((i * r.uniform(0.045, 0.06), chirp(f * 1.15, f * 0.85, 0.04, 0.1)))
    return dsp.mix(*out)


def bird_whistler(r):
    """Two/three-note clear whistle (tee-yoo, tee-tee-yoo)."""
    f = r.uniform(2400, 3400)
    notes = [(0, chirp(f, f * 1.08, 0.18, 0.05, (0.2, 0.7))), (0.24, chirp(f * 1.25, f * 0.92, 0.32, 0.05, (0.1, 0.6)))]
    if r.random() < 0.5:
        notes.insert(0, (-0.22, chirp(f, f * 1.05, 0.15, 0.05)))
        notes = [(o + 0.22, s) for o, s in notes]
    return dsp.mix(*notes)


def bird_chatter(r):
    """Irregular short chips."""
    out = []
    tcur = 0.0
    for _ in range(r.integers(3, 7)):
        f = r.uniform(3000, 6000)
        out.append((tcur, chirp(f, f * r.uniform(0.7, 1.3), r.uniform(0.02, 0.05), 0.2)))
        tcur += r.uniform(0.07, 0.2)
    return dsp.mix(*out)


def bird_song(r):
    """Melodic varied phrase (thrush-like): several motifs of 2-4 sweeps."""
    out = []
    tcur = 0.0
    for _ in range(r.integers(2, 4)):
        f = r.uniform(1800, 3200)
        for k in range(r.integers(2, 5)):
            d = r.uniform(0.06, 0.14)
            f1 = f * r.uniform(0.75, 1.4)
            out.append((tcur, chirp(f, f1, d, 0.25)))
            f = f1
            tcur += d + r.uniform(0.01, 0.04)
        tcur += r.uniform(0.15, 0.35)
    return dsp.mix(*out)


def lark(r, dur):
    """Skylark: long continuous high twittering."""
    out = []
    tcur = 0.0
    while tcur < dur:
        f = r.uniform(3200, 6500)
        d = r.uniform(0.02, 0.07)
        out.append((tcur, chirp(f, f * r.uniform(0.8, 1.25), d, 0.2) * r.uniform(0.4, 1)))
        tcur += d + r.uniform(0.005, 0.05)
    return dsp.mix(*out)


def bubbles(L, rate, f_lo, f_hi, seed, amp=0.3):
    """Circular canvas of water bubbles (rising-pitch decaying sines)."""
    r = np.random.default_rng(seed)
    buf = np.zeros(L)
    nev = int(rate * L / SR)
    for _ in range(nev):
        f0 = np.exp(r.uniform(np.log(f_lo), np.log(f_hi)))
        d = min(0.08, 3.0 / f0 * r.uniform(3, 10))
        tt = t(d)
        sig = np.sin(2 * np.pi * np.cumsum(f0 * (1 + r.uniform(1, 4) * tt / d * 0.3)) / SR) * np.exp(-tt / (d / 4)) * r.uniform(0.1, 1) ** 2
        i = r.integers(0, L)
        k = np.arange(len(sig))
        buf[(i + k) % L] += sig
    return buf * amp


def cricket(r, L, f, rate, pulses, amp, phase=0.0):
    """A cricket: chirps of n pulses at carrier f, repeated `rate` times per second (circular)."""
    buf = np.zeros(L)
    period = 1.0 / rate
    nper = int(L / SR / period)
    period = L / SR / nper  # make it divide the loop exactly
    pd = 0.018
    pulse = np.sin(2 * np.pi * f * t(pd)) * np.sin(np.pi * np.arange(n_of(pd)) / n_of(pd)) ** 2
    for k in range(nper):
        if r.random() < 0.08:
            continue  # occasional skipped chirp
        base = phase + k * period
        for p in range(pulses):
            i = n_of(base + p * pd * 1.6) % L
            idx = (i + np.arange(len(pulse))) % L
            buf[idx] += pulse * (0.7 + 0.3 * r.random())
    return buf * amp


def owl(r):
    d = 1.6
    out = []
    f = r.uniform(360, 420)
    for o, dd in ((0, 0.28), (0.5, 0.18), (0.75, 0.45)):
        tt = t(dd)
        s = (sine(f * (1 + 0.04 * np.sin(np.pi * tt / dd))) + 0.12 * sine(f * 2, dd)) * np.sin(np.pi * tt / dd) ** 1.5
        s += bandpass(r.standard_normal(len(tt)), 300, 1200) * 0.05 * np.sin(np.pi * tt / dd)
        out.append((o, s))
    return dsp.mix(*out, length=n_of(d))


def drip(r):
    d = 0.35
    f0 = r.uniform(900, 2200)
    tt = t(d)
    s = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.4 * tt / 0.05)) / SR) * np.exp(-tt / 0.03)
    plink = sine(f0 * 1.9, d) * np.exp(-tt / 0.06) * 0.3
    tick = bandpass(r.standard_normal(len(tt)), 2000, 9000) * np.exp(-tt / 0.002) * 0.4
    return s + plink + tick


def creak_far(r):
    import gen_sfx as G
    dsp.seed(int(r.integers(1 << 30)))
    d = r.uniform(0.8, 1.6)
    c = G.creak(d, r.uniform(120, 200), r.uniform(150, 260), rough=r.uniform(25, 45), q=8)
    return c * env_points(d, [(0, 0), (0.2 * d, 1), (0.7 * d, 0.8), (d, 0)])


# ----------------------------------------------------------------------------- beds

@amb("amb_forest_day", 60)
def forest_day(b):
    L = b.L
    r = np.random.default_rng(11)
    leaves = cnoise(L, "pink", 1, lo=900, hi=7000) * (0.25 + 0.75 * lfo(L, 0.08, 2))[:, None]
    b.bed(leaves, 0.018)
    hum = cnoise(L, "brown", 3, hi=250)
    b.bed(hum, 0.02)
    brook = bubbles(L, 160, 500, 2500, 4, 0.03)
    brook_n = cnoise(L, "pink", 5, lo=400, hi=3000)
    b.bed(dsp.pan(brook, -0.6) + brook_n * np.array([0.006, 0.003]), 1.0)
    kinds = [bird_warbler, bird_whistler, bird_chatter, bird_song]
    tcur = 0.5
    while tcur < b.length:
        k = kinds[r.integers(0, len(kinds))]
        b.add(tcur, k(r) * 0.14, pan=r.uniform(-0.9, 0.9), dist=r.uniform(0.1, 0.8))
        tcur += r.uniform(1.0, 3.5)
    # one bird that repeats its whistle (a resident), answered further away
    for k in range(6):
        at = 4 + k * 9.5 + r.uniform(0, 1)
        dsp.seed(100 + k)
        call = bird_whistler(np.random.default_rng(77)) * 0.14
        b.add(at, call, pan=0.45, dist=0.25)
        b.add(at + 1.6, call * 0.7, pan=-0.6, dist=0.75)
    return b.render(dur=2.2, predelay=0.03, damp_hi=0.4, bright=6000, key="forest")


@amb("amb_field_day", 50)
def field_day(b):
    L = b.L
    r = np.random.default_rng(21)
    gust = 0.2 + 0.8 * lfo(L, 0.06, 22) ** 1.5
    wind = cnoise(L, "pink", 23, lo=120, hi=1400) * gust[:, None]
    whistle = cnoise(L, "white", 24)
    whistle = np.stack([dsp.circular(lambda z: dsp.resonator(z, 520 + 40 * c, 18), whistle[:, c]) for c in range(2)], axis=-1)
    b.bed(wind, 0.03)
    b.bed(whistle * (gust ** 2)[:, None], 0.004)
    grass = cnoise(L, "pink", 25, lo=2000, hi=9000) * (gust ** 1.5)[:, None]
    b.bed(grass, 0.006)
    for k in range(4):
        start = r.uniform(0, b.length)
        b.add(start, lark(r, r.uniform(6, 12)) * 0.08, pan=r.uniform(-0.8, 0.8), dist=r.uniform(0.3, 0.7))
    tcur = 2.0
    while tcur < b.length:
        b.add(tcur, bird_chatter(r) * 0.08, pan=r.uniform(-1, 1), dist=r.uniform(0.4, 0.9))
        tcur += r.uniform(3, 7)
    return b.render(dur=1.6, predelay=0.02, damp_hi=0.4, bright=7000, key="field")


@amb("amb_field_night", 50)
def field_night(b):
    L = b.L
    r = np.random.default_rng(31)
    gust = 0.25 + 0.75 * lfo(L, 0.04, 32) ** 2
    b.bed(cnoise(L, "pink", 33, lo=100, hi=900) * gust[:, None], 0.02)
    crickets = [(4300, 2.6, 3, 0.02, -0.5), (4650, 3.1, 4, 0.016, 0.6), (4050, 2.2, 3, 0.012, 0.15), (4950, 3.6, 2, 0.008, -0.85),
                (4450, 2.9, 3, 0.007, 0.9)]
    for i, (f, rate, p, a, pan) in enumerate(crickets):
        c = cricket(r, L, f, rate, p, a, phase=r.uniform(0, 0.3))
        c = dsp.circular(lambda z: lowpass(z, 9000 - 900 * i), c, pre=n_of(0.5))
        b.bed(dsp.pan(c, pan), 1.0)
        b.verb += dsp.pan(c, pan) * 0.3
    # a distant chorus of crickets (dense) as a bed
    far = sum(cricket(r, L, r.uniform(3800, 5200), r.uniform(2, 4), 3, 0.004, r.uniform(0, 0.4)) for _ in range(10))
    far = dsp.circular(lambda z: lowpass(z, 5000), far, pre=n_of(0.5))
    b.bed(dsp.circular(lambda z: dsp.widen(z, 0.7), far, pre=n_of(0.1)), 0.8)
    for at in (7.0, 31.0):
        b.add(at, owl(r) * 0.18, pan=r.uniform(-0.7, 0.7), dist=0.55)
    return b.render(dur=2.4, predelay=0.03, damp_hi=0.35, bright=5000, key="night")


@amb("amb_dungeon", 60)
def dungeon(b):
    L = b.L
    r = np.random.default_rng(41)
    tt = np.arange(L) / SR
    # snap drone frequencies to whole cycles over the loop for an exact seam
    f1 = round(41.0 * b.length) / b.length
    f2 = round(61.5 * b.length) / b.length
    drone = (np.sin(2 * np.pi * f1 * tt) * (0.6 + 0.4 * lfo(L, 0.05, 42)) + 0.5 * np.sin(2 * np.pi * f2 * tt + 1) * (0.5 + 0.5 * lfo(L, 0.07, 43)))
    b.bed(drone, 0.03)
    air = cnoise(L, "brown", 44, lo=30, hi=400) * (0.5 + 0.5 * lfo(L, 0.03, 45))[:, None]
    b.bed(air, 0.05)
    tcur = 0.3
    while tcur < b.length:
        b.add(tcur, drip(r) * 0.25, pan=r.uniform(-0.9, 0.9), send=0.6, dist=r.uniform(0.0, 0.7))
        tcur += r.uniform(0.6, 3.0)
    for at in (9.0, 27.0, 46.0):
        b.add(at + r.uniform(0, 3), creak_far(r) * 0.25, pan=r.uniform(-0.8, 0.8), dist=0.75)
    for at in (18.0, 52.0):
        d = 3.0
        rumble = lowpass(r.standard_normal(n_of(d)), 120) * env_points(d, [(0, 0), (1, 1), (2, 0.6), (d, 0)]) * 4
        b.add(at, rumble * 0.25, pan=r.uniform(-0.4, 0.4), send=0.4)
    return b.render(dur=4.5, predelay=0.05, damp_hi=0.3, bright=4500, key="dungeon")


@amb("amb_brook", 40)
def brook(b):
    L = b.L
    for c, pan in enumerate((-0.5, 0.5)):
        bub = bubbles(L, 900, 400, 3500, 51 + c, 0.04) + bubbles(L, 200, 150, 500, 61 + c, 0.04)
        b.bed(dsp.pan(bub, pan), 1.0)
    rush = cnoise(L, "pink", 53, lo=300, hi=5000) * (0.7 + 0.3 * lfo(L, 0.2, 54))[:, None]
    b.bed(rush, 0.03)
    b.bed(cnoise(L, "brown", 55, hi=300), 0.03)
    splash = cnoise(L, "white", 56, lo=2500, hi=10000) * (lfo(L, 1.3, 57) ** 4)[:, None]
    b.bed(splash, 0.01)
    return b.render(dur=1.2, predelay=0.01, damp_hi=0.5, bright=8000, key="brook")


@amb("amb_wind_grove", 60)
def wind_grove(b):
    L = b.L
    r = np.random.default_rng(71)
    gust = 0.3 + 0.7 * lfo(L, 0.05, 72) ** 1.5
    b.bed(cnoise(L, "pink", 73, lo=150, hi=2000) * gust[:, None], 0.022)
    # breathy resonant "singing" of the wind through the Warden's antlers (slow formant drift)
    nz = cnoise(L, "white", 74)
    sung = np.zeros((L, 2))
    for f, q, g in ((330, 25, 1.0), (494, 30, 0.7), (659, 35, 0.5)):  # E4 B4 E5
        for c in range(2):
            sung[:, c] += dsp.circular(lambda z: dsp.resonator(z, f * (1 + 0.003 * c), q), nz[:, c]) * g
    b.bed(sung * (gust ** 2.5)[:, None], 0.02)
    leaves = cnoise(L, "pink", 75, lo=1500, hi=8000) * (gust ** 2)[:, None]
    b.bed(leaves, 0.006)
    # wind chimes on the pipe's pentatonic (G A B D E), clustered when gusts peak
    scale = ["G5", "A5", "B5", "D6", "E6", "G6", "A6", "B6", "D7"]
    tcur = 0.2
    while tcur < b.length:
        g = gust[n_of(tcur) % L]
        if r.random() < g:
            n = r.integers(1, 4)
            for k in range(n):
                p = midi(scale[r.integers(0, len(scale))])
                b.add(tcur + k * r.uniform(0.05, 0.2), chime(p, 0.2, 60 + 50 * g, decay=1.8, bright=0.8) * 0.18,
                      pan=r.uniform(-0.6, 0.6), send=0.5)
        tcur += r.uniform(0.4, 2.0)
    return b.render(dur=3.5, predelay=0.04, damp_hi=0.4, bright=7000, key="grove")


# ----------------------------------------------------------------------------- output

def render(name):
    fn, length = AMB[name]
    b = Bed(length)
    x = fn(b)
    x = dsp.circular(lambda z: dsp.eq(z, ("hp", 30)), x, pre=n_of(2))
    x = dsp.to_lufs(x, -24.0)  # beds sit well under music and SFX
    x = dsp.circular(lambda z: dsp.limiter(z, -3.0), x, pre=n_of(1))
    dsp.write_ogg(out_path("Ambience", name), x)
    print(f"{name}: {len(x) / SR:.1f}s LUFS {dsp.lufs(x):.1f} TP {dsp.true_peak_db(x):.1f}")


if __name__ == "__main__":
    t0 = time.time()
    for n in sys.argv[1:] or list(AMB):
        render(n)
    print(f"done in {time.time() - t0:.0f}s")
