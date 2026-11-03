"""NPC 'speech babble': wordless syllables played while dialogue text types out.

    .venv/bin/python Tools/audio/gen_voice.py [npc ...]

Writes Assets/Game/Audio/Voice/voice_<npc>_<1..8>.ogg (mono 48 kHz, peak -3 dBFS, ~0.1-0.3 s each).
Each character has its own pitch, vocal-tract size, tempo, breathiness and inflection habits, built
with the formant synthesiser in lib/voice.py. Syllables are nonsense (no real words).
"""
import os
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402
from lib.score import out_path  # noqa: E402
from lib.voice import say  # noqa: E402

# id: (f0 Hz, formant scale, speed, breath, rough, vibrato, syllables, inflections (start, end f0 mult))
NPCS = {
    # village elder: low-ish old woman, slow, breathy, slight tremble
    "ysolde": dict(f0=185, scale=1.08, speed=0.8, breath=0.22, rough=0.05, vib=0.025, vib_rate=6.0,
                   syl=["ha", "mo", "ne", "wol", "ye", "su", "lae", "om"],
                   inf=[(1.05, 0.95), (1.0, 0.92), (1.08, 1.0), (0.98, 0.9), (1.1, 0.98), (1.0, 0.95), (1.04, 0.9), (0.95, 0.88)]),
    # best friend, 14: bright, quick, lots of upward lilts
    "tamsin": dict(f0=290, scale=1.24, speed=1.25, breath=0.12, rough=0.0, vib=0.0, vib_rate=5.5,
                   syl=["ti", "pa", "mi", "la", "yu", "ne", "bi", "lo"],
                   inf=[(1.0, 1.15), (1.1, 1.0), (0.95, 1.2), (1.05, 0.95), (1.0, 1.25), (1.1, 1.05), (0.98, 1.12), (1.15, 0.95)]),
    # shopkeeper: stout, round vowels, jolly bounce
    "pell": dict(f0=118, scale=0.94, speed=1.0, breath=0.08, rough=0.08, vib=0.0, vib_rate=5.0,
                 syl=["bo", "dum", "ho", "ba", "mo", "do", "hum", "go"],
                 inf=[(1.15, 0.95), (1.0, 1.1), (1.25, 0.9), (1.05, 1.05), (1.1, 0.92), (0.95, 1.12), (1.2, 1.0), (1.0, 0.88)]),
    # cocky boy, 13: clipped, fast, falling 'whatever' contours
    "kit": dict(f0=255, scale=1.18, speed=1.35, breath=0.1, rough=0.05, vib=0.0, vib_rate=5.5,
                syl=["heh", "ya", "tsa", "pff", "ko", "di", "nah", "ke"],
                inf=[(1.1, 0.9), (1.2, 0.95), (1.0, 0.9), (1.0, 0.85), (1.15, 1.0), (0.95, 1.15), (1.2, 0.85), (1.05, 0.95)]),
    # woodcutter: big, slow, gravelly
    "bram": dict(f0=88, scale=0.86, speed=0.8, breath=0.12, rough=0.45, vib=0.0, vib_rate=5.0,
                 syl=["hrum", "bo", "ga", "dun", "ho", "ba", "grum", "do"],
                 inf=[(1.0, 0.92), (1.1, 0.95), (1.05, 1.0), (1.0, 0.88), (1.15, 0.95), (1.0, 1.05), (0.95, 0.9), (1.08, 0.92)]),
    # young mother: warm, mid, gentle
    "lia": dict(f0=215, scale=1.13, speed=1.05, breath=0.14, rough=0.0, vib=0.01, vib_rate=5.5,
                syl=["la", "me", "so", "na", "wi", "lu", "ma", "ye"],
                inf=[(1.05, 1.0), (1.0, 1.1), (1.1, 0.95), (0.98, 1.05), (1.05, 1.12), (1.1, 0.96), (1.0, 0.94), (1.08, 1.02)]),
}


def syllable(npc, k):
    c = NPCS[npc]
    a, b = c["inf"][k]
    x = say(c["syl"][k], f0=c["f0"] * (1 + 0.03 * ((k * 37) % 7 - 3) / 3), scale=c["scale"], speed=c["speed"], breath=c["breath"],
            rough=c["rough"], vib=c["vib"], vib_rate=c["vib_rate"], seed=zlib.crc32(f"{npc}{k}".encode()),
            contour=lambda u: a + (b - a) * u)
    x = dsp.reverb(x, wet=0.06, dur=0.22, predelay=0.004, damp_hi=0.5, bright=9000, key="voicebooth")[:, 0]
    x = dsp.trim_tail(x, -42, fadeout=0.03)
    x = dsp.eq(x, ("hp", 80), ("peak", 3000, 2.0, 1.0))
    x = dsp.fade(x, 0.002, 0.015)
    return dsp.normalize(x, dsp.undb(-3))


if __name__ == "__main__":
    for npc in sys.argv[1:] or list(NPCS):
        lens = []
        for k in range(8):
            x = syllable(npc, k)
            dsp.write_ogg(out_path("Voice", f"voice_{npc}_{k + 1}"), x)
            lens.append(len(x) / dsp.SR)
        print(f"voice_{npc}: {', '.join(f'{v:.2f}' for v in lens)} s")
