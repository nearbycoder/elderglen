"""Elderglen sound effects, synthesised in Python (no samples).

    .venv/bin/python Tools/audio/gen_sfx.py [name ...]      # names without _N; no args = all

Writes Assets/Game/Audio/SFX/<name>.ogg (48 kHz, mono for world sounds, stereo for UI/jingly ones),
peak-normalised to about -3 dBFS. Names with _1.._n are variations the game picks at random.
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402
from lib.dsp import (SR, bandpass, env_exp, env_points, eq, fade, glide, highpass, lowpass, mix, n_of, noise,  # noqa: E402
                     resonator, sine, sweep_filter, t)
from lib.instruments import chime, sparkle  # noqa: E402
from lib.score import out_path  # noqa: E402
from lib.theory import hz, midi  # noqa: E402
from lib.voice import say  # noqa: E402

SFX = {}


def sfx(name, variants=1, peak=-3.0, room=0.0, stereo=False, loop=False):
    def deco(fn):
        SFX[name] = dict(fn=fn, variants=variants, peak=peak, room=room, stereo=stereo, loop=loop)
        return fn
    return deco


def R(v=0):
    return dsp.rng


# ----------------------------------------------------------------------------- building blocks

def whoosh(dur, f0, f1, f2=None, q=1.6, shape=((0, 0), (0.45, 1), (1, 0)), color="pink", air=0.25):
    """Noise through a band filter sweeping f0 -> f1 (-> f2), amplitude following `shape` (0..1 time)."""
    x = noise(dur, color)
    if f2 is None:
        cur = lambda k: f0 * (f1 / f0) ** k  # noqa: E731
    else:
        cur = lambda k: f0 * (f1 / f0) ** (k / 0.5) if k < 0.5 else f1 * (f2 / f1) ** ((k - 0.5) / 0.5)  # noqa: E731
    y = sweep_filter(x, 0, 0, "band", q=q, blocks=128, curve=cur)
    y = y / (np.max(np.abs(y)) + 1e-9)
    y += highpass(noise(dur), 5000) * air * 0.3
    env = env_points(dur, [(k * dur, v) for k, v in shape], curve=1.6)
    return y * env


def knock(freq, dur=0.25, decay=0.04, partials=((1, 1.0), (2.3, 0.5), (3.9, 0.25)), noise_amt=0.5, nlo=None, nhi=None):
    out = np.zeros(n_of(dur))
    for ratio, amp in partials:
        out += sine(freq * ratio * (1 + dsp.rng.uniform(-0.01, 0.01)), dur) * env_exp(dur, decay / ratio ** 0.5, 0.0005) * amp
    nb = bandpass(noise(dur), nlo or freq, nhi or min(freq * 8, 16000)) * env_exp(dur, 0.006, 0.0003)
    return out + nb * noise_amt * 3


def metal(freqs, dur, decays, amps=None, attack=0.0003, detune=0.003):
    out = np.zeros(n_of(dur))
    amps = amps or [1.0] * len(freqs)
    for f, d, a in zip(freqs, decays, amps):
        for dt in (-detune, detune):
            out += sine(f * (1 + dt + dsp.rng.uniform(-0.001, 0.001)), dur) * env_exp(dur, d, attack) * a * 0.5
    return out


def thump(f0=110, f1=45, dur=0.3, decay=0.08, click=0.3):
    x = sine(glide(f0, f1, dur, 18), dur) * env_exp(dur, decay, 0.001)
    x += lowpass(noise(dur), 2500) * env_exp(dur, 0.004, 0.0002) * click
    return x


def crackle(dur, rate=40, lo=1500, hi=9000, decay=0.003, amp=1.0, hot=0.0):
    """Random tiny pops (fire, sparks, debris)."""
    x = np.zeros(n_of(dur))
    nev = dsp.rng.poisson(rate * dur)
    for _ in range(nev):
        i = dsp.rng.integers(0, len(x))
        d = decay * dsp.rng.uniform(0.5, 2.0)
        m = n_of(d * 6)
        seg = bandpass(noise(d * 6), lo * dsp.rng.uniform(0.7, 1.3), hi) * env_exp(d * 6, d, 0.0001)
        seg *= dsp.rng.uniform(0.2, 1.0) ** (2 - hot)
        e = min(len(x), i + m)
        x[i:e] += seg[:e - i]
    return x * amp


def debris(dur, n=10, f_lo=1500, f_hi=6000, start=0.0, spread=0.25, decay=0.03):
    """Scattered little inharmonic tinkles (shards, pebbles, sparks)."""
    x = np.zeros(n_of(dur))
    for _ in range(n):
        off = start + abs(dsp.rng.normal(0, spread))
        if off >= dur - 0.05:
            continue
        f = dsp.rng.uniform(f_lo, f_hi)
        d = dsp.rng.uniform(0.6, 1.4) * decay
        piece = metal([f, f * 2.41, f * 3.77], 0.25, [d, d * 0.6, d * 0.4], [1, 0.4, 0.2]) * dsp.rng.uniform(0.2, 1.0)
        i = n_of(off)
        e = min(len(x), i + len(piece))
        x[i:e] += piece[:e - i]
    return x


def rustle(dur, density=60, lo=1500, hi=7000, grain=0.004):
    """Leaves/grass: dense crackle shaped by band-passed noise."""
    base = bandpass(noise(dur, "pink"), lo, hi) * 0.4
    return base + crackle(dur, density, lo, hi, grain, amp=1.4)


def creak(dur, f0=180, f1=260, rough=55, q=8):
    """Wood creak: stick-slip pulse train through body resonances."""
    tt = t(dur)
    rate = rough * (1 + 0.4 * np.sin(2 * np.pi * 1.7 * tt + dsp.rng.uniform(0, 6))) * dsp.rng.uniform(0.85, 1.15)
    ph = np.cumsum(rate) / SR
    pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(float) * dsp.rng.uniform(0.4, 1.0, len(tt))
    pulses = lowpass(pulses, 6000)
    fcurve = lambda k: f0 + (f1 - f0) * k  # noqa: E731
    y = sweep_filter(pulses, 0, 0, "band", q=q, curve=fcurve) * 6
    y += sweep_filter(pulses, 0, 0, "band", q=q, curve=lambda k: fcurve(k) * 2.7) * 3
    y += resonator(pulses, 900, 4) * 1.5
    return y


def tone(freq, dur, wave="sine", decay=None, attack=0.002, harm=()):
    if wave == "sine":
        x = sine(freq, dur)
    elif wave == "tri":
        x = dsp.additive(freq, dur, [(1 / k ** 2) * (1 if k % 4 == 1 else -1) if k % 2 else 0 for k in range(1, 20)])
    elif wave == "square":
        x = dsp.square(freq, dur, 12)
    else:
        x = dsp.additive(freq, dur, harm)
    if decay:
        x *= env_exp(dur, decay, attack)
    return x


def pluck(freq, dur=0.6, bright=0.6, damping=0.996):
    """Karplus-Strong plucked string."""
    from scipy import signal as ss
    n = n_of(dur)
    p = max(2, int(round(SR / freq)))
    exc = np.zeros(n)
    burst = dsp.rng.uniform(-1, 1, p)
    burst = lowpass(burst, 800 + 9000 * bright)
    exc[:p] = burst
    a = np.zeros(p + 2)
    a[0] = 1.0
    a[p] -= 0.5 * damping
    a[p + 1] -= 0.5 * damping
    return fade(ss.lfilter([1.0], a, exc), 0, min(0.12, dur / 3))


def notes_seq(fn, seq, gap):
    """seq of pitches (MIDI or names) played every `gap` s by fn(freq) -> array."""
    return mix(*[(i * gap, fn(hz(midi(p)))) for i, p in enumerate(seq)])


# ============================================================================= combat

@sfx("swing", 3)
def swing(v):
    d = [0.24, 0.27, 0.22][v]
    f = [(500, 2600, 900), (420, 2200, 750), (650, 3000, 1100)][v]
    w = whoosh(d, *f, q=2.2, shape=((0, 0), (0.38 + 0.05 * v, 1), (1, 0)))
    ring = metal([5200 + 300 * v, 7900], d, [0.05, 0.03], [0.05, 0.03])
    return w + ring


@sfx("swing_heavy")
def swing_heavy(_):
    d = 0.42
    w = whoosh(d, 280, 1500, 500, q=1.6, shape=((0, 0), (0.5, 1), (1, 0)))
    low = lowpass(noise(d, "pink"), 300) * env_points(d, [(0, 0), (0.22, 1), (d, 0)], 1.5) * 0.6
    ring = metal([4300, 6900], d, [0.08, 0.05], [0.06, 0.03])
    return w + low + ring


@sfx("spin_attack")
def spin_attack(_):
    d = 0.75
    tt = t(d)
    w = whoosh(d, 350, 2600, 700, q=1.8, shape=((0, 0), (0.15, 0.7), (0.35, 1.0), (0.6, 0.8), (1, 0)))
    w *= 0.75 + 0.25 * np.sin(2 * np.pi * 9 * tt)  # rotation flutter
    shimmer = sine(np.linspace(700, 2100, n_of(d))) * env_points(d, [(0, 0), (0.2, 0.15), (0.6, 0.12), (d, 0)])
    ring = metal([3100, 4650, 6200], d, [0.4, 0.3, 0.2], [0.12, 0.08, 0.06]) * env_points(d, [(0, 0), (0.1, 1), (d, 1)])
    return w + shimmer + ring


@sfx("sword_hit_flesh", 3)
def hit_flesh(v):
    d = 0.32
    th = thump(130 + 15 * v, 55, d, 0.07, 0.4)
    squelch = sweep_filter(noise(d), 1800, 500, "band", q=2.5) * env_exp(d, 0.035, 0.001) * 1.4
    slice_ = highpass(noise(d), 3500) * env_exp(d, 0.012, 0.0005) * 0.5
    return th * 1.0 + squelch * 0.6 + slice_


@sfx("sword_hit_wood", 3)
def hit_wood(v):
    d = 0.35
    k = knock(320 + 40 * v, d, 0.05, partials=((1, 1.0), (2.56, 0.6), (4.1, 0.35), (6.3, 0.15)), noise_amt=0.6, nlo=800, nhi=6000)
    crack = bandpass(noise(d), 1500, 7000) * env_exp(d, 0.008, 0.0002) * 0.8
    ring = metal([4700 + 200 * v, 7100], d, [0.08, 0.05], [0.07, 0.04])
    return k + crack + ring


@sfx("sword_hit_stone", 3)
def hit_stone(v):
    d = 0.9
    clang = metal([1180 + 60 * v, 1730, 2730 + 90 * v, 3420, 4410, 5550, 6080 + 70 * v, 8350],
                  d, [0.22, 0.2, 0.18, 0.15, 0.12, 0.1, 0.08, 0.06], [0.55, 0.45, 0.6, 0.4, 0.45, 0.3, 0.25, 0.15])
    crack = bandpass(noise(d), 1200, 9000) * env_exp(d, 0.006, 0.0002) * 1.6
    body = thump(220, 140, d, 0.03, 0.2) * 0.6
    sparks = crackle(d, 90, 5000, 14000, 0.0015, amp=0.5) * env_points(d, [(0, 0), (0.02, 1), (0.35, 0.3), (0.6, 0)])
    sparks += debris(d, 8, 6000, 11000, 0.02, 0.12, 0.02) * 0.3
    return clang * 0.6 + crack + body + sparks


@sfx("shield_block", 3)
def shield_block(v):
    d = 0.45
    wood = knock(150 + 20 * v, d, 0.07, partials=((1, 1.0), (2.2, 0.7), (3.4, 0.4), (5.1, 0.2)), noise_amt=0.8, nlo=300, nhi=4000)
    punch = thump(120, 60, d, 0.06, 0.5)
    scrape = bandpass(noise(d), 2500, 8000) * env_exp(d, 0.04, 0.001) * 0.35
    ring = metal([2900 + 150 * v, 4400], d, [0.15, 0.08], [0.15, 0.08])
    return wood + punch * 0.8 + scrape + ring


@sfx("shield_raise", 2)
def shield_raise(v):
    d = 0.22
    cloth = whoosh(d, 1200, 3200, q=1.2, shape=((0, 0), (0.3, 1), (1, 0)), air=0.1) * 0.6
    leather = creak(0.1, 400, 500, rough=120, q=5) * env_points(0.1, [(0, 0), (0.02, 1), (0.1, 0)]) * 0.15
    tap = knock(420 + 50 * v, 0.12, 0.02, noise_amt=0.3) * 0.5
    return mix(cloth, (0.0, leather), (0.13, tap))


@sfx("roll", 2)
def roll(v):
    d = 0.5
    body = lowpass(noise(d, "brown"), 500) * env_points(d, [(0, 0), (0.08, 1), (0.35, 0.8), (d, 0)]) * 1.5
    cloth = whoosh(d, 600, 1800, 700, q=1.0, shape=((0, 0), (0.3, 1), (1, 0)), air=0.05) * 0.45
    grit = rustle(d, 120, 2000, 8000) * env_points(d, [(0, 0), (0.1, 0.4), (0.4, 0.3), (d, 0)]) * 0.25
    land = thump(100, 50, 0.2, 0.05, 0.4) * 0.5
    return mix(body + cloth + grit, (0.36 + 0.02 * v, land))


@sfx("jump")
def jump(_):
    d = 0.22
    scuff = rustle(0.08, 300, 1500, 7000) * env_exp(0.08, 0.02) * 0.6
    cloth = whoosh(d, 800, 2600, q=1.2, shape=((0, 0), (0.25, 1), (1, 0)), air=0.05) * 0.6
    return mix(scuff, cloth)


@sfx("land", 2)
def land(v):
    d = 0.35
    th = thump(95 + 10 * v, 45, d, 0.07, 0.6)
    grit = rustle(0.15, 300, 1200, 6000) * env_exp(0.15, 0.04) * 0.5
    cloth = bandpass(noise(0.12), 600, 2500) * env_exp(0.12, 0.03) * 0.3
    return mix(th, grit, cloth)


# ----------------------------------------------------------------------------- footsteps

@sfx("step_grass", 4, peak=-6)
def step_grass(v):
    d = 0.22
    heel = rustle(0.12, 260, 1200, 7500) * env_exp(0.12, 0.028, 0.002)
    toe = rustle(0.1, 200, 1800, 8000) * env_exp(0.1, 0.02, 0.002) * 0.6
    soft = lowpass(noise(0.08), 400) * env_exp(0.08, 0.02) * 0.5
    return mix(heel, soft, (0.045 + 0.01 * v, toe), length=n_of(d))


@sfx("step_stone", 4, peak=-6)
def step_stone(v):
    d = 0.2
    heel = knock(380 + 30 * v, 0.15, 0.012, partials=((1, 0.6), (2.7, 0.3)), noise_amt=0.8, nlo=900, nhi=7000)
    grit = crackle(0.08, 120, 3000, 10000, 0.0012, amp=0.25)
    toe = knock(520 + 20 * v, 0.1, 0.008, partials=((1, 0.4),), noise_amt=0.5, nlo=1500, nhi=8000) * 0.45
    return mix(heel, grit, (0.04 + 0.008 * v, toe), length=n_of(d))


@sfx("step_wood", 4, peak=-6)
def step_wood(v):
    d = 0.26
    heel = knock(190 + 18 * v, 0.22, 0.045, partials=((1, 1.0), (2.1, 0.5), (3.3, 0.25)), noise_amt=0.5, nlo=300, nhi=4000)
    toe = knock(260 + 15 * v, 0.15, 0.03, partials=((1, 0.6), (2.4, 0.3)), noise_amt=0.4, nlo=500, nhi=5000) * 0.5
    cr = creak(0.12, 300 + 40 * v, 350, rough=90, q=6) * env_exp(0.12, 0.05) * (0.05 if v % 2 else 0.0)
    return mix(heel, (0.05 + 0.008 * v, toe), (0.06, cr), length=n_of(d))


# ----------------------------------------------------------------------------- hero voice (Wren, 15)

WREN = dict(f0=330, scale=1.2, breath=0.12, oq=0.62)


@sfx("hero_attack", 3)
def hero_attack(v):
    words = ["hyah", "hup", "hae"]
    durs = [[("h", 0.05), ("y", 0.03), ("a", 0.14, 1.12, 0.85)], [("h", 0.04), ("uh", 0.09, 1.1, 0.9), ("p", 0.04)],
            [("h", 0.05), ("ae", 0.16, 1.15, 0.82)]]
    x = say(durs[v], f0=WREN["f0"] * (1 + 0.04 * v), scale=WREN["scale"], breath=WREN["breath"], oq=0.5, seed=10 + v)
    return x


@sfx("hero_hurt", 3)
def hero_hurt(v):
    durs = [[("uh", 0.16, 1.2, 0.8), ("h", 0.05)], [("a", 0.14, 1.3, 0.9), ("h", 0.04)], [("@", 0.06, 0.9, 1.1), ("U", 0.12, 1.15, 0.75)]]
    x = say(durs[v], f0=WREN["f0"] * 1.05, scale=WREN["scale"], breath=0.22, oq=0.45, rough=0.15, seed=20 + v)
    return x


@sfx("hero_fall")
def hero_fall(_):
    d = 1.3
    x = say([("a", 1.0, 1.25, 0.8), ("h", 0.2)], f0=WREN["f0"], scale=WREN["scale"], breath=0.15, vib=0.012, seed=31,
            contour=lambda k: 1.0 - 0.15 * k)
    tt = np.arange(len(x)) / SR
    # falling away: lose highs and level
    x = sweep_filter(x, 9000, 1500, "low", blocks=64) * np.exp(-tt / 1.0)
    return x[:n_of(d)]


@sfx("low_health_beep", peak=-10)
def low_health(_):
    d = 0.42
    b1 = tone(1318.5, 0.14, "tri") * env_points(0.14, [(0, 0), (0.005, 1), (0.1, 0.8), (0.14, 0)])
    b2 = tone(1046.5, 0.18, "tri") * env_points(0.18, [(0, 0), (0.005, 1), (0.12, 0.7), (0.18, 0)])
    return mix(b1, (0.17, b2), length=n_of(d))


# ----------------------------------------------------------------------------- wildlife

@sfx("bird_chirp", 4, peak=-9)
def bird_chirp(v):
    """A songbird phrase: two to four quick whistled notes with upward or downward slides."""
    rng = dsp.rng
    n = [2, 3, 4, 3][v]
    base = [3300, 2900, 3800, 3100][v]
    parts = []
    tt = 0.0
    for i in range(n):
        d = rng.uniform(0.05, 0.11)
        f0 = base * rng.uniform(0.85, 1.15)
        f1 = f0 * rng.uniform(0.8, 1.35)
        tone_t = t(d)
        f = f0 * (f1 / f0) ** (tone_t / d)
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = np.sin(ph) + 0.25 * np.sin(2 * ph)
        y *= env_points(d, [(0, 0), (0.008, 1), (d * 0.7, 0.8), (d, 0)])
        parts.append((tt, y))
        tt += d + rng.uniform(0.03, 0.09)
    x = mix(*parts)
    return bandpass(x, 1500, 9000)


@sfx("bird_flap", 2, peak=-14)
def bird_flap(v):
    rng = dsp.rng
    parts = []
    tt = 0.0
    for i in range(4 + v):
        d = 0.07
        y = bandpass(noise(d, "pink"), 300, 2500) * env_points(d, [(0, 0), (0.01, 1), (0.04, 0.4), (d, 0)])
        parts.append((tt, y * rng.uniform(0.7, 1.0)))
        tt += 0.085 + v * 0.01
    return mix(*parts)


@sfx("fish_plop", 2, peak=-12)
def fish_plop(v):
    d = 0.35
    f = 420 - v * 60
    tone_t = t(0.12)
    fr = f * 0.5 ** (tone_t / 0.12) * 1.6
    ph = 2 * np.pi * np.cumsum(fr) / SR
    blip = np.sin(ph) * env_points(0.12, [(0, 0), (0.004, 1), (0.12, 0)])
    spray = bandpass(noise(d), 1200, 7000) * env_points(d, [(0, 0), (0.02, 0.8), (0.12, 0.3), (d, 0)])
    return mix(blip, (0.01, spray * 0.5))


@sfx("squirrel_chitter", 2, peak=-12)
def squirrel_chitter(v):
    rng = dsp.rng
    parts = []
    tt = 0.0
    for i in range(5 + v * 2):
        d = 0.04
        y = bandpass(noise(d, "white"), 2500, 6500) * env_points(d, [(0, 0), (0.004, 1), (d, 0)])
        y += np.sin(2 * np.pi * (2800 + i * 120) * t(d)) * env_exp(d, 0.012, 0.001) * 0.4
        parts.append((tt, y * rng.uniform(0.7, 1.0)))
        tt += 0.055
    return mix(*parts)


# ----------------------------------------------------------------------------- pickups

@sfx("glimmer_pickup", 2, stereo=True, room=0.25)
def glimmer(v):
    seq = [["E6", "B6"], ["F#6", "C#7"]][v]
    x = notes_seq(lambda f: chime(midi("A4") + 12 * np.log2(f / 440), 0.3, 110, decay=0.45, bright=1.2), seq, 0.06)
    sp = mix(*[(0.02 + i * 0.03, sparkle(midi("E7") + dsp.rng.integers(-3, 8), 0.2, 70)) for i in range(4)])
    return dsp.widen(mix(x, sp * 0.6), 0.5)


@sfx("glimmer_pickup_big", 1, stereo=True, room=0.3)
def glimmer_big(_):
    seq = ["E6", "G#6", "B6", "E7"]
    x = notes_seq(lambda f: chime(midi("A4") + 12 * np.log2(f / 440), 0.4, 115, decay=0.7, bright=1.2), seq, 0.065)
    sp = mix(*[(0.05 + i * 0.035, sparkle(midi("B6") + dsp.rng.integers(0, 14), 0.2, 70)) for i in range(10)])
    pad = sum(sine(hz(midi(p)), 1.2) for p in ("E6", "B6")) * env_points(1.2, [(0, 0), (0.25, 0.25), (1.2, 0)])
    return dsp.widen(mix(x, sp * 0.6, (0.1, pad * 0.4)), 0.6)


@sfx("heart_pickup", stereo=True, room=0.25)
def heart(_):
    def bloop(f):
        d = 0.5
        return sine(glide(f * 0.8, f, d, 40), d) * env_exp(d, 0.18, 0.004) + 0.3 * sine(f * 2, d) * env_exp(d, 0.08)
    x = mix(bloop(hz(midi("A5"))), (0.09, bloop(hz(midi("E6")))))
    return dsp.widen(x + mix((0.09, chime(midi("A6"), 0.3, 60, decay=0.5) * 0.4), length=len(x)), 0.4)


@sfx("key_pickup", stereo=True, room=0.25)
def key_pickup(_):
    jingle = mix(*[(i * 0.045 + dsp.rng.uniform(0, 0.01), metal([2800 + 400 * i, 6100 + 300 * i, 9100], 0.35, [0.12, 0.08, 0.05], [0.5, 0.3, 0.2])) for i in range(4)])
    ch = notes_seq(lambda f: chime(midi("A4") + 12 * np.log2(f / 440), 0.3, 100, decay=0.6), ["D6", "A6", "D7"], 0.08)
    return dsp.widen(mix(jingle * 0.5, (0.05, ch)), 0.4)


# ----------------------------------------------------------------------------- chests, doors, world

@sfx("chest_small_open", room=0.15)
def chest_small(_):
    latch = mix(knock(900, 0.08, 0.008, noise_amt=0.5), (0.02, metal([2400, 3900], 0.15, [0.04, 0.03], [0.4, 0.2])))
    cr = creak(0.45, 220, 300, rough=45, q=7) * env_points(0.45, [(0, 0), (0.05, 1), (0.35, 0.7), (0.45, 0)]) * 0.35
    lid = knock(170, 0.3, 0.06, noise_amt=0.6, nlo=200, nhi=3000)
    return mix(latch, (0.08, cr), (0.52, lid))


@sfx("chest_big_open", room=0.2)
def chest_big(_):
    clank = mix(metal([620, 1530, 2610], 0.5, [0.2, 0.12, 0.08], [1, 0.6, 0.3]) * 0.5, knock(240, 0.2, 0.03, noise_amt=0.6))
    cr = creak(1.1, 150, 240, rough=32, q=8) * env_points(1.1, [(0, 0), (0.1, 1), (0.8, 0.8), (1.1, 0)]) * 0.45
    hinge = creak(0.9, 600, 750, rough=60, q=14) * env_points(0.9, [(0, 0), (0.2, 0.6), (0.9, 0)]) * 0.12
    lid = mix(thump(110, 50, 0.4, 0.09, 0.4), knock(140, 0.35, 0.07, noise_amt=0.5, nlo=150, nhi=2500))
    return mix(clank, (0.15, cr), (0.25, hinge), (1.25, lid))


@sfx("door_slide", room=0.3)
def door_slide(_):
    d = 1.6
    grind = lowpass(noise(d, "brown"), 380) * 2.0 + bandpass(noise(d), 200, 1400) * 0.25
    tt = t(d)
    grind *= (1 + 0.3 * np.sin(2 * np.pi * 7 * tt) * dsp.rng.uniform(0.6, 1, len(tt)))
    grind *= env_points(d, [(0, 0), (0.1, 1), (1.3, 0.9), (1.45, 0), (d, 0)])
    pebbles = crackle(d, 35, 1500, 6000, 0.004, amp=0.4) * env_points(d, [(0, 0), (0.1, 1), (1.4, 1), (1.5, 0)])
    stop = thump(80, 40, 0.5, 0.12, 0.5)
    return mix(grind + pebbles, (1.38, stop))


@sfx("door_unlock", room=0.15)
def door_unlock(_):
    clicks = mix(*[(i * 0.055, knock(1800 + 200 * i, 0.04, 0.004, partials=((1, 0.3),), noise_amt=0.7, nlo=2000, nhi=9000)) for i in range(3)])
    clunk = mix(knock(260, 0.3, 0.05, noise_amt=0.6), metal([900, 2100], 0.3, [0.1, 0.06], [0.4, 0.2]))
    return mix(clicks * 0.6, (0.2, clunk))


@sfx("bars_open", room=0.25)
def bars_open(_):
    d = 1.1
    scrape = bandpass(noise(d), 600, 3500) * env_points(d, [(0, 0), (0.05, 1), (0.85, 0.7), (0.95, 0), (d, 0)]) * 0.4
    rattle = mix(*[(i * 0.11 + dsp.rng.uniform(0, 0.03), metal([430 + dsp.rng.uniform(-30, 30), 1120, 1870], 0.25, [0.06, 0.04, 0.03])) for i in range(8)])
    clank = metal([310, 760, 1290, 2050], 0.7, [0.3, 0.2, 0.12, 0.08], [1, 0.7, 0.4, 0.2])
    return mix(scrape, rattle * 0.5, (0.9, clank * 0.7), (0.9, thump(90, 50, 0.3, 0.06)))


@sfx("block_push_loop", peak=-4, loop=True)
def block_push(_):
    d = 2.0
    grind = lowpass(noise(d + 1, "brown"), 300) * 1.8 + bandpass(noise(d + 1), 250, 1800) * 0.3
    tt = t(d + 1)
    grind *= 1 + 0.35 * np.sin(2 * np.pi * 5.5 * tt) + 0.2 * np.sin(2 * np.pi * 13 * tt)
    pebbles = crackle(d + 1, 30, 1200, 5000, 0.004, amp=0.35)
    return dsp.crossfade_loop(grind + pebbles, 1.0)


@sfx("switch_press", room=0.15)
def switch_press(_):
    return mix(knock(200, 0.35, 0.05, partials=((1, 1.0), (2.6, 0.4)), noise_amt=0.7, nlo=300, nhi=5000), (0.0, thump(110, 55, 0.3, 0.05)),
               (0.05, knock(900, 0.1, 0.01, noise_amt=0.4) * 0.4))


@sfx("eye_switch_hit", stereo=True, room=0.3)
def eye_switch(_):
    tick = knock(1500, 0.1, 0.01, noise_amt=0.6) * 0.6
    ping = mix(chime(midi("C7"), 0.4, 110, decay=0.8), chime(midi("G7"), 0.4, 80, decay=0.6) * 0.5)
    sweep = sine(glide(1800, 3600, 0.6, 6), 0.6) * env_exp(0.6, 0.15) * 0.15
    return dsp.widen(mix(tick, (0.01, ping), (0.01, sweep)), 0.5)


@sfx("torch_ignite", room=0.1)
def torch_ignite(_):
    d = 1.0
    woof = lowpass(noise(d, "pink"), 900) * env_points(d, [(0, 0), (0.06, 1), (0.4, 0.3), (d, 0)], 1.5) * 1.3
    hiss = bandpass(noise(d), 2000, 8000) * env_points(d, [(0, 0), (0.05, 0.5), (0.5, 0.1), (d, 0)]) * 0.4
    pops = crackle(d, 50, 800, 6000, 0.003, amp=0.8) * env_points(d, [(0, 0), (0.1, 1), (d, 0.4)])
    return woof + hiss + pops


@sfx("torch_loop", peak=-8, loop=True)
def torch_loop(_):
    d = 4.0
    roar = lowpass(noise(d + 1, "pink"), 700) * (0.8 + 0.2 * dsp.lowpass(noise(d + 1), 3) * 8)
    hiss = bandpass(noise(d + 1), 2500, 7000) * 0.12
    pops = crackle(d + 1, 22, 700, 7000, 0.003, amp=1.2)
    return dsp.crossfade_loop(roar * 0.6 + hiss + pops, 1.0)


@sfx("pot_break", 2, room=0.15)
def pot_break(v):
    d = 0.8
    crack = bandpass(noise(d), 800, 7000) * env_exp(d, 0.02, 0.0003) * 1.2
    body = knock(480 + 60 * v, d, 0.03, partials=((1, 1.0), (2.3, 0.6), (3.6, 0.4)), noise_amt=0.5)
    shards = debris(d, 14, 1800, 7000, 0.03, 0.18, 0.04)
    return crack + body * 0.6 + shards * 0.8


@sfx("grass_cut", 3)
def grass_cut(v):
    d = 0.3
    w = whoosh(d, 1500, 4500, q=1.5, shape=((0, 0), (0.3, 1), (1, 0)), air=0.2) * 0.4
    tear = rustle(d, 400, 1800, 9000) * env_points(d, [(0, 0), (0.08 + 0.02 * v, 1), (d, 0)], 2)
    return w + tear


@sfx("bush_cut", 2)
def bush_cut(v):
    d = 0.6
    leaves = rustle(d, 500, 1200, 8000) * env_points(d, [(0, 0), (0.04, 1), (0.25, 0.4), (d, 0)], 1.5)
    twigs = mix(*[(0.02 + dsp.rng.uniform(0, 0.15), knock(dsp.rng.uniform(900, 1800), 0.06, 0.006, noise_amt=0.6) * 0.5) for _ in range(5)])
    return mix(leaves, twigs)


@sfx("water_splash", 2, room=0.1)
def splash(v):
    d = 1.0
    body = bandpass(noise(d), 300, 6000) * env_points(d, [(0, 0), (0.01, 1), (0.15, 0.4), (0.6, 0.05), (d, 0)], 1.6)
    plop = sine(np.linspace(250, 700, n_of(0.1))) * env_exp(0.1, 0.03) * 0.6
    bubbles = np.zeros(n_of(d))
    for _ in range(25):
        f = dsp.rng.uniform(500, 2200)
        bd = dsp.rng.uniform(0.02, 0.06)
        b = sine(np.linspace(f, f * 1.6, n_of(bd)), bd) * env_exp(bd, bd / 3)
        i = n_of(dsp.rng.uniform(0.05, 0.7))
        e = min(len(bubbles), i + len(b))
        bubbles[i:e] += b[:e - i] * dsp.rng.uniform(0.1, 0.4)
    return mix(body, plop, bubbles * 0.6)


# ----------------------------------------------------------------------------- seed sling

@sfx("sling_draw", peak=-7)
def sling_draw(_):
    d = 0.45
    stretch = creak(d, 300, 650, rough=140, q=5) * env_points(d, [(0, 0), (0.1, 0.6), (d, 1)]) * 0.4
    leather = bandpass(noise(d), 1200, 4000) * env_points(d, [(0, 0), (0.1, 0.4), (d, 0.15)]) * 0.2
    return stretch + leather


@sfx("seed_shot", 2)
def seed_shot(v):
    d = 0.3
    twang = sine(glide(520 + 40 * v, 140, d, 22), d) * env_exp(d, 0.06, 0.0005)
    twang += 0.3 * sine(glide(1040 + 80 * v, 280, d, 22), d) * env_exp(d, 0.04)
    snap = bandpass(noise(d), 1500, 8000) * env_exp(d, 0.006) * 0.8
    w = whoosh(0.18, 2500, 900, q=2, shape=((0, 0), (0.2, 1), (1, 0))) * 0.4
    return mix(twang + snap, (0.02, w))


@sfx("seed_hit", 2)
def seed_hit(v):
    return mix(knock(1100 + 150 * v, 0.15, 0.012, noise_amt=0.6, nlo=1500, nhi=9000), thump(180, 90, 0.12, 0.025, 0.3) * 0.6)


# ----------------------------------------------------------------------------- enemies

@sfx("enemy_hit", 3)
def enemy_hit(v):
    d = 0.3
    punch = thump(160 + 20 * v, 60, d, 0.05, 0.6)
    crunch = bandpass(noise(d), 700, 5000) * env_exp(d, 0.025, 0.0005) * 0.9
    squeak = sine(glide(900 + 100 * v, 500, 0.12, 20), 0.12) * env_exp(0.12, 0.04) * 0.2
    return mix(punch, crunch, squeak)


@sfx("enemy_die", 2, room=0.2)
def enemy_die(v):
    d = 0.9
    puff = sweep_filter(noise(d, "pink"), 3500, 300, "low") * env_points(d, [(0, 0), (0.015, 1), (0.25, 0.35), (d, 0)], 1.5) * 1.3
    pop = thump(240, 70, 0.25, 0.05, 0.6)
    poof = mix(*[(0.06 + i * 0.04, sparkle(midi("C7") + [0, 4, 7, 12][i] + v * 2, 0.2, 60)) for i in range(4)])
    return mix(pop, puff, poof * 0.8)


@sfx("snapvine_snap", 2)
def snapvine_snap(v):
    clack = knock(260 + 30 * v, 0.25, 0.03, partials=((1, 1), (2.3, 0.6), (3.7, 0.3)), noise_amt=1.0, nlo=500, nhi=6000)
    wet = sweep_filter(noise(0.25), 2500, 600, "band", q=3) * env_exp(0.25, 0.04) * 0.6
    rustle_ = rustle(0.3, 200, 1500, 6000) * env_exp(0.3, 0.08) * 0.3
    return mix(rustle_, (0.06, clack), (0.06, wet))


@sfx("podspitter_spit", 2)
def podspitter_spit(v):
    d = 0.3
    pop = sine(glide(380 + 40 * v, 180, d, 25), d) * env_exp(d, 0.04, 0.001)
    tube = resonator(noise(d), 700 + 50 * v, 6) * env_exp(d, 0.03) * 0.8
    air = bandpass(noise(d), 1500, 6000) * env_points(d, [(0, 0), (0.01, 1), (0.12, 0.2), (d, 0)]) * 0.3
    return pop + tube + air


@sfx("duskwing_flap", 2, peak=-5)
def duskwing_flap(v):
    d = 0.45
    flaps = mix(*[(i * 0.13 + dsp.rng.uniform(0, 0.01),
                   lowpass(noise(0.09, "pink"), 1200 + 200 * v) * env_points(0.09, [(0, 0), (0.02, 1), (0.09, 0)], 1.5)) for i in range(3)])
    return mix(flaps, length=n_of(d))


@sfx("duskwing_screech", 2, peak=-9, room=0.2)
def duskwing_screech(v):
    d = 0.5
    tt = t(d)
    f = 2600 + 400 * v + 900 * np.sin(np.pi * tt / d) - 600 * tt
    car = sine(f * (1 + 0.02 * np.sin(2 * np.pi * 60 * tt)), d)
    harsh = np.tanh(3 * car) + 0.4 * sine(f * 1.5, d)
    return (harsh * env_points(d, [(0, 0), (0.03, 1), (0.3, 0.7), (d, 0)]) + highpass(noise(d), 4000) * 0.15 * env_exp(d, 0.1))


@sfx("twigling_rattle", 2, room=0.15)
def twigling_rattle(v):
    d = 0.9
    clicks = mix(*[(abs(dsp.rng.normal(0.3, 0.2)), knock(dsp.rng.uniform(500, 1500), 0.06, 0.008,
                                                          partials=((1, 1), (2.7, 0.4)), noise_amt=0.4) * dsp.rng.uniform(0.3, 1))
                   for _ in range(28)], length=n_of(d))
    return clicks * env_points(d, [(0, 0.2), (0.15, 1), (0.6, 0.8), (d, 0)])


@sfx("barkknight_clank", 2, room=0.2)
def barkknight_clank(v):
    armour = knock(130 + 15 * v, 0.6, 0.09, partials=((1, 1), (1.9, 0.7), (3.1, 0.5), (4.6, 0.3)), noise_amt=0.8, nlo=200, nhi=3500)
    stone = knock(420, 0.4, 0.03, partials=((1, 0.6), (2.9, 0.4)), noise_amt=0.6) * 0.5
    th = thump(80, 40, 0.5, 0.1, 0.5)
    return mix(armour, th, (0.03, stone))


@sfx("boss_roar", room=0.35)
def boss_roar(_):
    d = 2.2
    x = say([("a", 1.6, 1.0, 0.8), ("uh", 0.5, 0.8, 0.6)], f0=70, scale=0.72, breath=0.5, rough=0.9, oq=0.7, seed=99,
            contour=lambda k: 1 + 0.25 * np.sin(np.pi * k), vib=0.03, vib_rate=11)
    x = x[:n_of(d)]
    x = np.concatenate([x, np.zeros(max(0, n_of(d) - len(x)))])
    rasp = bandpass(noise(d), 300, 3500) * env_points(d, [(0, 0), (0.2, 1), (1.6, 0.8), (d, 0)]) * 0.5
    rasp *= 1 + 0.6 * np.sign(np.sin(2 * np.pi * 34 * t(d)))
    chitter = mix(*[(dsp.rng.uniform(0.1, 1.9), knock(dsp.rng.uniform(2000, 4000), 0.05, 0.005, noise_amt=0.5) * 0.4) for _ in range(30)], length=n_of(d))
    sub = sine(glide(55, 40, d, 1), d) * env_points(d, [(0, 0), (0.3, 1), (1.8, 0.8), (d, 0)]) * 0.5
    y = np.tanh(1.6 * (x * 0.9 + rasp + sub)) + chitter
    return y * env_points(d, [(0, 0), (0.1, 1), (1.9, 0.9), (d, 0)])


@sfx("boss_hit", 2, room=0.2)
def boss_hit(v):
    d = 0.7
    impact = mix(thump(120, 40, d, 0.15, 0.8), bandpass(noise(d), 400, 5000) * env_exp(d, 0.04) * 1.0)
    shriek = say([("i", 0.35, 1.2, 0.8)], f0=420 + 40 * v, scale=1.3, breath=0.4, rough=0.6, seed=70 + v)
    shriek = np.tanh(2 * shriek)
    return mix(impact, (0.04, shriek * 0.5))


@sfx("boss_die", room=0.4)
def boss_die(_):
    d = 4.0
    wail = say([("a", 1.4, 1.4, 0.9), ("o", 1.2, 0.9, 0.5), ("u", 0.6, 0.5, 0.35)], f0=200, scale=0.85, breath=0.5, rough=0.7, seed=123, vib=0.04, vib_rate=7)
    wail = np.tanh(1.5 * wail)
    wail = np.concatenate([wail, np.zeros(max(0, n_of(d) - len(wail)))])[:n_of(d)]
    crumble = (lowpass(noise(d, "brown"), 400) * 2 + crackle(d, 50, 600, 5000, 0.006, amp=0.8)) * env_points(d, [(0, 0), (1.0, 0.2), (2.0, 1), (3.5, 0.5), (d, 0)])
    burst = mix((2.6, mix(thump(90, 35, 1.2, 0.35, 0.8), sweep_filter(noise(1.2, "pink"), 5000, 200, "low") * env_exp(1.2, 0.3))))
    return mix(wail * env_points(d, [(0, 0), (0.1, 1), (2.8, 0.6), (d, 0)]) * 0.7, crumble * 0.7, burst, length=n_of(d))


# ----------------------------------------------------------------------------- Fen (lantern-moth sprite)

def fen_tone(pitch, dur=0.35, vel=100):
    """Fen's voice: a glassy chime with a breathy 'flutter' onset and slight upward bend."""
    f = hz(pitch)
    x = chime(pitch, dur, vel, decay=0.45, bright=0.9)
    tt = np.arange(len(x)) / SR
    bend = sine(f * (0.97 + 0.03 * (1 - np.exp(-tt / 0.03))))
    x = x + bend * np.exp(-tt / 0.25) * np.clip(tt / 0.008, 0, 1) * 0.25
    flutter = bandpass(noise(len(x) / SR), 4000, 12000) * np.exp(-tt / 0.03) * 0.12
    return x * (1 + 0.15 * np.sin(2 * np.pi * 28 * tt)) + flutter


@sfx("fen_hey", peak=-5, stereo=True, room=0.3)
def fen_hey(_):
    return dsp.widen(mix(fen_tone(midi("E6")), (0.13, fen_tone(midi("A6"), 0.5))), 0.4)


@sfx("fen_listen", peak=-6, stereo=True, room=0.3)
def fen_listen(_):
    return dsp.widen(mix(fen_tone(midi("A6"), vel=85), (0.12, fen_tone(midi("C#7"), vel=80)), (0.24, fen_tone(midi("B6"), 0.6, 80))), 0.4)


@sfx("fen_watch_out", peak=-7, stereo=True, room=0.2)
def fen_watch_out(_):
    seq = ["D7", "G#6", "D7", "G#6"]
    return dsp.widen(mix(*[(i * 0.09, fen_tone(midi(p), 0.12, 110)) for i, p in enumerate(seq)]), 0.4)


# ----------------------------------------------------------------------------- UI

@sfx("ui_move", peak=-9, stereo=True)
def ui_move(_):
    x = pluck(hz(midi("E6")), 0.15, 0.4, 0.99) * env_exp(0.15, 0.04)
    return dsp.to_stereo(mix(x, knock(2400, 0.05, 0.004, partials=((1, 0.2),), noise_amt=0.2) * 0.3))


@sfx("ui_select", peak=-6, stereo=True, room=0.15)
def ui_select(_):
    a = pluck(hz(midi("A5")), 0.5, 0.6, 0.997)
    b = pluck(hz(midi("E6")), 0.5, 0.6, 0.997)
    c = chime(midi("A6"), 0.2, 60, decay=0.3) * 0.5
    return dsp.widen(mix(a, (0.05, b), (0.05, c)), 0.3)


@sfx("ui_back", peak=-7, stereo=True, room=0.1)
def ui_back(_):
    a = pluck(hz(midi("E5")), 0.4, 0.4, 0.995)
    b = pluck(hz(midi("B4")), 0.4, 0.4, 0.995)
    return dsp.to_stereo(mix(a, (0.06, b)))


@sfx("ui_open_menu", peak=-6, stereo=True, room=0.2)
def ui_open(_):
    w = whoosh(0.3, 700, 2800, q=1.4, shape=((0, 0), (0.7, 1), (1, 0)), air=0.1) * 0.35
    ch = notes_seq(lambda f: pluck(f, 0.6, 0.6, 0.997), ["D5", "A5", "D6"], 0.045)
    return dsp.widen(mix(w, (0.12, ch)), 0.4)


@sfx("ui_close_menu", peak=-6, stereo=True, room=0.2)
def ui_close(_):
    w = whoosh(0.28, 2600, 700, q=1.4, shape=((0, 0), (0.3, 1), (1, 0)), air=0.1) * 0.35
    ch = notes_seq(lambda f: pluck(f, 0.5, 0.5, 0.996), ["D6", "A5", "D5"], 0.045)
    return dsp.widen(mix(ch, (0.02, w)), 0.4)


@sfx("text_blip", peak=-12, stereo=True)
def text_blip(_):
    d = 0.05
    return dsp.to_stereo(tone(hz(midi("B5")), d, "tri") * env_points(d, [(0, 0), (0.003, 1), (0.02, 0.4), (d, 0)]))


@sfx("text_next", peak=-8, stereo=True, room=0.1)
def text_next(_):
    return dsp.to_stereo(mix(pluck(hz(midi("G6")), 0.25, 0.5, 0.993), (0.04, pluck(hz(midi("D7")), 0.25, 0.5, 0.993) * 0.6)))


@sfx("save", peak=-5, stereo=True, room=0.35)
def save_sfx(_):
    ch = notes_seq(lambda f: pluck(f, 1.4, 0.5, 0.998), ["G4", "D5", "G5", "B5", "D6", "G6"], 0.07)
    bell = mix((0.4, chime(midi("G6"), 0.6, 80, decay=1.0)), (0.4, chime(midi("D7"), 0.6, 60, decay=0.8) * 0.5))
    pad = sum(sine(hz(midi(p)), 1.6) for p in ("G4", "B4", "D5")) * env_points(1.6, [(0, 0), (0.3, 0.15), (1.6, 0)])
    return dsp.widen(mix(ch, bell, pad), 0.5)


# ============================================================================= output

def finish(spec, x):
    if spec["room"] > 0 and not spec["loop"]:
        x = dsp.reverb(x, wet=spec["room"], dur=0.9, predelay=0.008, damp_hi=0.5, bright=9000, key="room")
        x = dsp.trim_tail(x, -60, fadeout=0.05)
        if not spec["stereo"]:
            x = x.mean(axis=1)
    elif not spec["loop"]:
        x = dsp.trim_tail(x, -60, fadeout=0.02)
    x = x - np.mean(x, axis=0)  # DC
    if spec["loop"]:
        x = dsp.circular(lambda z: eq(z, ("hp", 25)), x)
    else:
        x = fade(eq(x, ("hp", 25)), 0.0015, 0.01)
    if spec["stereo"]:
        x = dsp.to_stereo(x)
    return dsp.normalize(x, dsp.undb(spec["peak"]))


def render(name):
    spec = SFX[name]
    n = spec["variants"]
    for v in range(n):
        dsp.seed(f"{name}{v}")
        x = finish(spec, spec["fn"](v))
        fname = f"{name}_{v + 1}" if n > 1 else name
        dsp.write_ogg(out_path("SFX", fname), x)


if __name__ == "__main__":
    t0 = time.time()
    names = sys.argv[1:] or list(SFX)
    for nm in names:
        render(nm)
    print(f"{len(names)} sfx groups in {time.time() - t0:.0f}s")
