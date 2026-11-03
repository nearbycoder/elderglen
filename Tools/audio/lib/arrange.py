"""Accompaniment generators driven by a chord chart (see theory.chart): voice-led pads, arpeggios,
bass lines and percussion patterns. They return lists of theory.Note."""
from .theory import Note, bass_note, chord_pcs, parse_chord, tones_in_range, voice


def pad(ch, lo=55, hi=76, n=4, vel=60, gate=1.0, omit5=False, split=None):
    """Sustained voice-led chords. split: re-strike every `split` beats."""
    out, prev = [], None
    for beat, dur, sym in ch:
        v = voice(sym, prev, lo, hi, n, omit5)
        segs = [(beat, dur)] if not split else [(beat + i * split, min(split, dur - i * split))
                                               for i in range(int(round(dur / split)))]
        for b, d in segs:
            for m in v:
                out.append(Note(b, d, m, vel, gate))
        prev = v
    return out


def arp(ch, pattern, lo=55, hi=84, vel=64, gate=1.6, step=0.5, accent=10):
    """Arpeggio over chord tones in [lo, hi]. pattern: list of tone indices (0 = lowest chord tone in
    range) played every `step` beats; None = rest. Accent on the first note of each chord."""
    out = []
    for beat, dur, sym in ch:
        tones = tones_in_range(chord_pcs(sym), lo, hi)
        k = 0
        b = beat
        while b < beat + dur - 1e-6:
            idx = pattern[k % len(pattern)]
            if idx is not None:
                m = tones[min(idx, len(tones) - 1)]
                out.append(Note(b, step, m, vel + (accent if k == 0 else 0), gate))
            k += 1
            b += step
    return out


def bass(ch, pattern=((0, 1.0, "R"),), lo=36, hi=50, vel=80, gate=0.9):
    """pattern: (offset_beats, dur, degree) per chord span, degree in R (bass/root), 5, 3, 8, 'n' (next
    chord's bass approached by step), or an int semitone offset from the root."""
    out, prev = [], None
    for i, (beat, dur, sym) in enumerate(ch):
        root, iv, b = parse_chord(sym)
        bn = bass_note(sym, lo, hi, prev)
        for off, d, deg in pattern:
            if off >= dur - 1e-6:
                continue
            if deg == "R":
                m = bn
            elif deg == "8":
                m = bn + 12 if bn + 12 <= hi + 7 else bn - 12
            elif deg == "5":
                m = bn + 7 if bn + 7 <= hi else bn - 5
                if b != root:
                    m = bass_note(sym, lo, hi, bn)  # inversions: stay on the bass note
            elif deg == "3":
                third = (root + iv[1]) % 12
                m = min((x for x in range(lo, hi + 6) if x % 12 == third), key=lambda x: abs(x - bn))
            elif deg == "n":
                nxt = ch[(i + 1) % len(ch)][2]
                nb = bass_note(nxt, lo, hi, bn)
                m = nb - 2 if nb > bn else nb + 2 if nb < bn else nb + 2
            else:
                m = bn + int(deg)
            out.append(Note(beat + off, min(d, dur - off), m, vel, gate))
        prev = bn
    return out


def repeat(notes, times, every):
    return [n.shifted(k * every) for k in range(times) for n in notes]


def drum_pattern(text, key, at=0.0, step=0.25, vel=80, bars=1, bar_beats=4):
    """'x...x..xx...x...' style grid: x=hit, X=accent, o=ghost, .=rest. One char per `step` beats."""
    from .score import PERC
    out = []
    k = PERC[key] if isinstance(key, str) else key
    for r in range(bars):
        for i, c in enumerate(text.replace(" ", "")):
            if c == ".":
                continue
            v = vel + (18 if c == "X" else 0) - (30 if c == "o" else 0)
            out.append(Note(at + r * bar_beats + i * step, step, k, max(1, min(127, v)), 1.0))
    return out
