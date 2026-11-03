"""Python-synthesised instruments used alongside the soundfont: the Reed Pipe (breathy wooden vessel
flute), glassy chimes, sparkle bells, soft synth pads. Each returns a mono float array for
(pitch: MIDI, seconds: sounding length, vel: 1..127)."""
import numpy as np

from . import dsp
from .dsp import SR
from .theory import hz


def reed_pipe(pitch, seconds, vel=90, release=0.22, breath=0.06, vibrato=True, seed=None):
    """Wooden vessel flute: nearly sinusoidal tone with weak 2nd/3rd harmonics, a pitch scoop and a
    tongued chiff on the attack, breath noise following the tone, delayed vibrato, wooden body
    resonance."""
    r = np.random.default_rng(seed if seed is not None else int(pitch * 7919 + seconds * 1000))
    f = hz(pitch)
    dur = seconds + release + 0.05
    n = dsp.n_of(dur)
    tt = np.arange(n) / SR
    v = vel / 127.0
    # pitch: scoop up 35 cents over 70 ms, delayed vibrato 5.2 Hz +-0.45 %, tiny drift
    scoop = 2 ** (-0.35 / 12 * np.exp(-tt / 0.035))
    vib_amt = 0.0045 * np.clip((tt - 0.28) / 0.35, 0, 1) if vibrato else 0 * tt
    vib = 1 + vib_amt * np.sin(2 * np.pi * 5.2 * tt + r.uniform(0, 6))
    drift = 1 + 0.0012 * dsp.lowpass(r.standard_normal(n), 3) * 30
    freq = f * scoop * vib * drift
    ph = np.cumsum(freq) / SR
    tone = (np.sin(2 * np.pi * ph) + 0.09 * np.sin(2 * np.pi * 2 * ph + 0.4) + 0.045 * np.sin(2 * np.pi * 3 * ph + 1.1)
            + 0.012 * np.sin(2 * np.pi * 4 * ph))
    # amplitude: soft-tongued attack, slight swell, release
    att = 0.035
    env = np.clip(tt / att, 0, 1) ** 1.5
    env *= 0.92 + 0.08 * np.clip((tt - att) / 0.4, 0, 1)
    env *= 1 + 0.035 * vib_amt / 0.0045 * np.sin(2 * np.pi * 5.2 * tt + 1.3) if vibrato else 1
    rel = np.where(tt < seconds, 1.0, np.exp(-(tt - seconds) / (release / 3.5)))
    env = env * rel
    # breath: noise band-passed around the fundamental and an airy high band, following the envelope
    nz = r.standard_normal(n)
    air_lo = dsp.resonator(nz, f, 6) * 0.9
    air_hi = dsp.bandpass(nz, 2500, 9000) * 0.25
    breath_sig = (air_lo + air_hi) * breath * (0.6 + 0.6 * (1 - v))
    # chiff: short noisy burst + a pitched transient one octave up
    chiff = dsp.bandpass(r.standard_normal(n), f * 1.5, min(f * 8, 16000)) * np.exp(-tt / 0.012) * 0.5
    chiff += np.sin(2 * np.pi * 2 * ph) * np.exp(-tt / 0.02) * 0.18
    thump = dsp.lowpass(r.standard_normal(n), 400) * np.exp(-tt / 0.008) * 0.3
    x = tone * env * (0.55 + 0.45 * v) + breath_sig * np.maximum(env, np.exp(-tt / 0.05)) + (chiff + thump) * v * np.clip(tt / 0.002, 0, 1)
    # wooden body: gentle resonances, soften the top
    x = x + dsp.resonator(x, 1150, 2.5) * 0.25 + dsp.resonator(x, 2900, 3) * 0.08
    x = dsp.eq(x, ("hp", 180), ("lp", 9000))
    return dsp.fade(x, 0.0005, 0.03) * 0.5


def chime(pitch, seconds, vel=90, decay=1.6, bright=1.0):
    """Glassy tuned chime (inharmonic partials of a free bar), for magic and pickups."""
    f = hz(pitch)
    dur = max(seconds, 0.2) + decay * 4.0
    tt = dsp.t(dur)
    parts = [(1.0, 1.0, 1.0), (2.756, 0.45 * bright, 0.45), (5.404, 0.22 * bright, 0.22), (8.933, 0.1 * bright, 0.12)]
    x = np.zeros(len(tt))
    for ratio, amp, dk in parts:
        if f * ratio < SR * 0.45:
            x += amp * np.sin(2 * np.pi * f * ratio * tt) * np.exp(-tt / (decay * dk))
    x += np.sin(2 * np.pi * f * 2.0 * tt) * np.exp(-tt / (decay * 0.3)) * 0.15
    strike = dsp.highpass(np.random.default_rng(int(round(pitch * 100))).standard_normal(len(tt)), 3000) * np.exp(-tt / 0.002) * 0.15
    return dsp.fade((x + strike) * np.clip(tt / 0.001, 0, 1) * (vel / 127) * 0.4, 0, decay)


def sparkle(pitch, seconds, vel=80):
    """Tiny bright bell with shimmering detune (glimmer sparkle layer)."""
    f = hz(pitch)
    dur = 1.4
    tt = dsp.t(dur)
    x = (np.sin(2 * np.pi * f * tt) + 0.6 * np.sin(2 * np.pi * f * 1.0035 * tt)
         + 0.3 * np.sin(2 * np.pi * f * 3.01 * tt) * np.exp(-tt / 0.08))
    return dsp.fade(x * np.exp(-tt / 0.28) * np.clip(tt / 0.0015, 0, 1) * (vel / 127) * 0.3, 0, 0.3)


def soft_pad(pitch, seconds, vel=70):
    """Warm detuned saw pad through a lowpass (mist under the choir)."""
    f = hz(pitch)
    dur = seconds + 1.2
    tt = dsp.t(dur)
    x = np.zeros(len(tt))
    for d in (-0.006, 0.0, 0.0055):
        x += dsp.saw(f * (1 + d), dur, harmonics=24)
    x = dsp.lowpass(x, min(2400, f * 6), 2)
    env = np.clip(tt / 0.8, 0, 1) * np.where(tt < seconds, 1, np.exp(-(tt - seconds) / 0.35))
    return x * env * (vel / 127) * 0.12
