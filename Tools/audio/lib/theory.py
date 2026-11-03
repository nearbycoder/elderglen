"""Note names, chord symbols, voice-leading and a compact melody notation.

Melody notation (``mel``): whitespace-separated tokens, durations in beats.

    "D5:1.5 E5:.5 F#5:.5> E5:1/2 D5:1 | B5:2~ B5:1 r:1"

* ``NAME:DUR`` note, ``r:DUR`` rest, ``D4+F#4+A4:2`` chord; DUR is a float or a fraction (``1/3``).
* suffixes: ``>`` accent, ``^`` strong accent, ``v`` soft, ``'`` staccato, ``_`` legato (overlap),
  ``~`` tie into the next token (same pitch, durations add).
* ``@pp @p @mp @mf @f @ff`` set the dynamic (velocity) for following notes; ``@85`` sets it directly.
* ``|`` is a bar line: when ``bar`` is given the bar lengths are checked (catches typos).
"""
from dataclasses import dataclass, replace
from fractions import Fraction

NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DYN = {"ppp": 30, "pp": 42, "p": 56, "mp": 68, "mf": 80, "f": 94, "ff": 108, "fff": 120}


def midi(name):
    """'A4' -> 69, 'Bb3' -> 58, 'F#5' -> 78. Integers pass through."""
    if isinstance(name, int):
        return name
    s = name.strip()
    letter = s[0].upper()
    i = 1
    acc = 0
    while i < len(s) and s[i] in "#b":
        acc += 1 if s[i] == "#" else -1
        i += 1
    octave = int(s[i:])
    return 12 * (octave + 1) + NOTE[letter] + acc


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


@dataclass
class Note:
    beat: float
    dur: float          # notated length in beats
    pitch: int
    vel: int
    gate: float = 0.92  # sounding fraction of dur

    def shifted(self, beats=0.0, semis=0, vel=0, gate=None):
        return replace(self, beat=self.beat + beats, pitch=self.pitch + semis, vel=max(1, min(127, self.vel + vel)),
                       gate=self.gate if gate is None else gate)


def _dur(s):
    return float(Fraction(s)) if "/" in s else float(s)


def mel(text, at=0.0, bar=None, vel=80, gate=0.92, transpose=0):
    notes = []
    beat = at
    bar_start = at
    cur_vel = vel
    tie = None
    for tok in text.split():
        if tok == "|":
            if bar is not None and abs((beat - bar_start) - bar) > 1e-6:
                raise ValueError(f"bar of {beat - bar_start} beats (expected {bar}) before beat {beat}: ...{text[:60]}")
            bar_start = beat
            continue
        if tok.startswith("@"):
            v = tok[1:]
            cur_vel = DYN[v] if v in DYN else int(v)
            continue
        name, d = tok.split(":")
        mods = ""
        while d and d[-1] in ">^v'_~":
            mods = d[-1] + mods
            d = d[:-1]
        dur = _dur(d)
        if name == "r":
            beat += dur
            tie = None
            continue
        v = cur_vel + (12 if ">" in mods else 0) + (22 if "^" in mods else 0) - (14 if "v" in mods else 0)
        g = gate
        if "'" in mods:
            g = 0.45
        if "_" in mods:
            g = 1.04
        pitches = [midi(p) + transpose for p in name.split("+")]
        if tie is not None and all(p in [n.pitch for n in tie] for p in pitches):
            for n in tie:
                n.dur += dur
                n.gate = g
        else:
            tie = None
            group = []
            for p in pitches:
                n = Note(beat, dur, p, max(1, min(127, v)), g)
                notes.append(n)
                group.append(n)
            tie = group
        if "~" in mods:
            for n in tie:
                n.gate = 1.0
        else:
            tie = None
        beat += dur
    if bar is not None and beat > bar_start and abs((beat - bar_start) - bar) > 1e-6:
        raise ValueError(f"last bar has {beat - bar_start} beats (expected {bar}): ...{text[-60:]}")
    return notes


def length(notes):
    return max((n.beat + n.dur for n in notes), default=0.0)


def shift(notes, beats=0.0, semis=0, vel=0):
    return [n.shifted(beats, semis, vel) for n in notes]


# ----------------------------------------------------------------------------- chords

QUAL = {
    "": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10),
    "sus4": (0, 5, 7), "sus2": (0, 2, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "add9": (0, 4, 7, 14),
    "madd9": (0, 3, 7, 14), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "9": (0, 4, 7, 10, 14),
    "m9": (0, 3, 7, 10, 14), "maj9": (0, 4, 7, 11, 14), "7sus4": (0, 5, 7, 10), "m7b5": (0, 3, 6, 10),
    "dim7": (0, 3, 6, 9), "5": (0, 7), "mmaj7": (0, 3, 7, 11), "7b9": (0, 4, 7, 10, 13),
}


def parse_chord(sym):
    """'F#m7/C#' -> (root_pc, intervals, bass_pc)."""
    bass = None
    if "/" in sym:
        sym, b = sym.split("/")
        bass = (NOTE[b[0].upper()] + sum(1 if c == "#" else -1 for c in b[1:])) % 12
    root = NOTE[sym[0].upper()]
    i = 1
    while i < len(sym) and sym[i] in "#b":
        root += 1 if sym[i] == "#" else -1
        i += 1
    q = sym[i:]
    if q not in QUAL:
        raise ValueError(f"unknown chord quality {q!r} in {sym}")
    root %= 12
    return root, QUAL[q], root if bass is None else bass


def chord_pcs(sym):
    root, iv, _ = parse_chord(sym)
    return [(root + x) % 12 for x in iv]


def tones_in_range(pcs, lo, hi):
    return [m for m in range(lo, hi + 1) if m % 12 in pcs]


def voice(sym, prev=None, lo=55, hi=74, n=4, omit5=False):
    """Pick an n-note voicing of the chord between lo and hi that moves least from prev and covers
    the chord's characteristic tones (third/seventh before fifth/root doubling)."""
    import itertools
    root, iv, _ = parse_chord(sym)
    pcs = [(root + x) % 12 for x in iv]
    must = [(root + x) % 12 for x in iv if x % 12 not in (0, 7)] or [root]
    if omit5 and len(pcs) > 3:
        pcs = [p for p in pcs if (p - root) % 12 != 7]
    cand = tones_in_range(pcs, lo, hi)
    best, best_cost = None, 1e9
    for combo in itertools.combinations(cand, n):
        got = {m % 12 for m in combo}
        if not all(p in got for p in must):
            continue
        if root not in got and len(pcs) <= 4:
            continue
        spread = combo[-1] - combo[0]
        gaps = [b - a for a, b in zip(combo, combo[1:])]
        if min(gaps) < 2 and n > 2:  # avoid semitone clusters in pads
            if min(gaps) < 1:
                continue
        cost = 0.0
        if prev:
            cost += sum(abs(a - b) for a, b in zip(sorted(prev), combo))
        else:
            cost += abs((combo[0] + combo[-1]) / 2 - (lo + hi) / 2)
        cost += 0.15 * max(0, spread - 14) + 0.5 * sum(1 for g in gaps if g < 3)
        if cost < best_cost:
            best, best_cost = list(combo), cost
    if best is None:
        best = cand[:n]
    return best


def bass_note(sym, lo=36, hi=52, prev=None):
    _, _, b = parse_chord(sym)
    cands = [m for m in range(lo, hi + 1) if m % 12 == b]
    if prev is None:
        return cands[len(cands) // 2] if len(cands) > 1 else cands[0]
    return min(cands, key=lambda m: abs(m - prev))


def chart(text, beats_per_bar=4):
    """'D | Bm | G A | D/F# G' -> [(beat, dur, sym)] (chords split a bar evenly; '.' repeats)."""
    out = []
    beat = 0.0
    prev = None
    for bar in text.split("|"):
        syms = bar.split()
        if not syms:
            continue
        d = beats_per_bar / len(syms)
        for s in syms:
            s = prev if s == "." else s
            out.append((beat, d, s))
            prev = s
            beat += d
    return out
