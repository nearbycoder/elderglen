"""Elderglen score: looping area themes. Rendered with FluidSynth (MuseScore_General) + Python mix.

    .venv/bin/python Tools/audio/gen_music.py [track ...]      # no args = all tracks

Writes Assets/Game/Audio/Music/<track>.ogg (48 kHz stereo Vorbis q6, seamless loops).
All melodies are original. Keys: title/greenreach D major, mossbrook F major (6/8), night D dorian,
warden_grove E minor (3/4, built on the Warden's Lullaby), rootdeep C minor, miniboss A minor,
boss D minor, shop Bb major.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402
from lib.arrange import arp, bass, drum_pattern, pad, repeat  # noqa: E402
from lib.score import Song, out_path  # noqa: E402
from lib.instruments import soft_pad  # noqa: E402
from lib.theory import Note, chart, mel, shift  # noqa: E402

TRACKS = {}


def track(fn):
    TRACKS[fn.__name__] = fn
    return fn


def seq(song, sections):
    """Lay (beats, text) melody sections end to end with bar checking."""
    out, at = [], 0.0
    for beats, text in sections:
        if text:
            out += mel(text, at=at, bar=song.bpb)
        at += beats
    return out


def at(ch, offset):
    return [(b + offset, d, c) for b, d, c in ch]


def charts(bpb, *pieces):
    """charts(4, (0, "D | G"), (32, "Bm | A")) -> one chord list with offsets in beats."""
    out = []
    for off, text in pieces:
        out += at(chart(text, bpb), off)
    return out


def within(notes, *spans):
    """Keep notes whose start lies in any [b0, b1) span."""
    return [n for n in notes if any(b0 <= n.beat < b1 for b0, b1 in spans)]


def string_choir(song, ch, spans, lo=55, hi=79, vel=64, gain=0.0, slow=True, bass_lo=36, bass_hi=50,
                 basses=True, send=0.42, split=None):
    """Voice-led 4-part strings: celli / violas / 2nd violins / 1st violins + basses on the bass note."""
    from lib.theory import bass_note, voice
    sfx = "_slow" if slow else ""
    names = [("celli", -0.3), ("violas", -0.12), ("violins2", 0.12), ("violins", 0.3)]
    parts = [song.part(f"str_{n}", n + sfx, pan=p, send=send, gain_db=gain - 3, late_ms=15, human_ms=6)
             for n, p in names]
    bpart = song.part("str_basses", "basses" + sfx, pan=-0.05, send=send * 0.7, gain_db=gain - 2, late_ms=10) if basses else None
    prev = None
    pb = None
    for beat, dur, sym in ch:
        if not any(b0 <= beat < b1 for b0, b1 in spans):
            continue
        v = voice(sym, prev, lo, hi, 4)
        prev = v
        segs = [(beat, dur)] if not split else [(beat + i * split, split) for i in range(int(round(dur / split)))]
        for b, d in segs:
            for part, m in zip(parts, v):
                part.notes.append(Note(b, d, m, vel, 1.0))
            if bpart is not None:
                pb = bass_note(sym, bass_lo, bass_hi, pb)
                bpart.notes.append(Note(b, d, pb, vel, 1.0))
    return parts + ([bpart] if bpart else [])


def gallop(ch, spans, lo, hi, vel=70, n=2):
    """Strings gallop (8th + two 16ths per beat) on the top n chord tones of each voicing."""
    from lib.theory import voice
    out, prev = [], None
    for beat, dur, sym in ch:
        if not any(b0 <= beat < b1 for b0, b1 in spans):
            continue
        v = voice(sym, prev, lo, hi, 3)
        prev = v
        b = beat
        while b < beat + dur - 1e-6:
            for off, d, acc in ((0, 0.5, 10), (0.5, 0.25, 0), (0.75, 0.25, -6)):
                for m in v[-n:]:
                    out.append(Note(b + off, d, m, vel + acc, 0.55))
            b += 1
    return out


# =============================================================================================
# MOSSBROOK — village. F major, 6/8 lilt (beat = eighth note, 192 eighths/min), 48 bars = 90 s.
# Form: intro 4 | A 8 (flute) | A' 8 (flute + clarinet counter, harp) | B 8 (D minor, fiddle) |
#       A'' 8 (strings melody + flute descant) | C 8 (Bb, clarinet, gentle) | turnaround 4
# =============================================================================================

MOSS_A_CH = "F | C/E | Dm | Bb | F/C | C | Bb C | F"
MOSS_A = ("@mf C5:2 F5:1 A5:2 G5:1 | G5:2 E5:1 C5:3 | D5:1 E5:1 F5:1 A5:2 F5:1 | G5:2 F5:1 D5:3 | "
          "C5:2 F5:1 A5:2 C6:1 | Bb5:2 A5:1 G5:3 | D5:2 F5:1 E5:2 C5:1 | F5:3 A4:2 Bb4:1")
MOSS_A_END = ("@mf C5:2 F5:1 A5:2 G5:1 | G5:2 E5:1 C5:3 | D5:1 E5:1 F5:1 A5:2 F5:1 | G5:2 F5:1 D5:3 | "
              "C5:2 F5:1 A5:2 C6:1 | Bb5:2 A5:1 G5:3 | D5:2 F5:1 E5:2 G5:1 | F5:3 r:3")
MOSS_COUNTER = ("@mp A4:3 C5:3 | Bb4:3 G4:1 A4:1 Bb4:1 | A4:3 F4:3 | D4:3 F4:2 G4:1 | "
                "A4:3 F4:3 | E4:3 G4:1 A4:1 Bb4:1 | Bb4:3 G4:3 | A4:3 r:3")
MOSS_B_CH = "Dm | Am | Bb | F | Gm | Dm | Bb C | C7"
MOSS_B = ("@mf A5:3 G5:2 F5:1 | E5:3 C5:2 E5:1 | F5:2 G5:1 F5:2 D5:1 | C5:3 A4:2 C5:1 | "
          "D5:2 Bb4:1 D5:2 G5:1 | F5:3 D5:2 A4:1 | Bb4:2 D5:1 C5:2 E5:1 | G5:2 E5:1 C5:3")
MOSS_C_CH = "Bb | F/A | Eb | Bb/D | Gm | Eb | Csus4 | C7"
MOSS_C = ("@mp F5:3 D5:2 Bb4:1 | C5:3 A4:3 | Bb4:2 C5:1 Eb5:2 G5:1 | F5:3 D5:3 | "
          "G5:2 F5:1 D5:2 Bb4:1 | C5:2 Eb5:1 G5:3 | F5:3 G5:2 F5:1 | E5:3 r:3")
MOSS_DESCANT = ("@mp F6:6 | E6:3 G6:3 | D6:3 F6:3 | D6:3 F6:3 | A6:6 | G6:3 E6:3 | F6:3 G6:3 | F6:3 r:3")


@track
def mossbrook():
    s = Song("mossbrook", bpm=192, beats_per_bar=6)
    B = 6
    intro_ch = chart("F | Bb/F | F | C7", 6)
    full = (intro_ch + [(b + 4 * B, d, c) for b, d, c in chart(MOSS_A_CH, 6)]
            + [(b + 12 * B, d, c) for b, d, c in chart(MOSS_A_CH, 6)]
            + [(b + 20 * B, d, c) for b, d, c in chart(MOSS_B_CH, 6)]
            + [(b + 28 * B, d, c) for b, d, c in chart(MOSS_A_CH, 6)]
            + [(b + 36 * B, d, c) for b, d, c in chart(MOSS_C_CH, 6)]
            + [(b + 44 * B, d, c) for b, d, c in chart("F | Dm | Gm7 | C7", 6)])
    total = 48 * B

    flute = s.part("flute", "flute", pan=0.12, send=0.32, gain_db=-1.0, human_ms=9)
    flute.add(mel(MOSS_A, 4 * B, B))
    flute.add(mel(MOSS_A_END, 12 * B, B))
    flute.add(mel(MOSS_DESCANT, 28 * B, B, vel=-8), vel=-14)
    clar = s.part("clarinet", "clarinet", pan=-0.28, send=0.3, gain_db=-2.5)
    clar.add(mel(MOSS_COUNTER, 12 * B, B))
    clar.add(mel(MOSS_C, 36 * B, B))
    fiddle = s.part("fiddle", "violin", pan=0.25, send=0.34, gain_db=-1.5, human_ms=12)
    fiddle.add(mel(MOSS_B, 20 * B, B))
    vlns = s.part("violins", "violins", pan=0.2, send=0.35, gain_db=-1.0)
    vlns.add(mel(MOSS_A_END, 28 * B, B))
    vlns.ramp(28 * B, 29 * B, 90, 120)

    # oom-pah lilt: pizz bass on 1 and 4, pizz chords on 3 and 6
    pz_b = s.part("bass_pizz", "basses_pizz", pan=-0.05, send=0.2, gain_db=-1.0, human_ms=6)
    pz_b.add(bass(full, ((0, 2, "R"), (3, 2, "5")), lo=36, hi=50, vel=88, gate=0.9))
    cel = s.part("celli_pizz", "celli_pizz", pan=-0.25, send=0.22, gain_db=-1.0, human_ms=6)
    cel.add(bass(full, ((0, 2, "R"), (3, 2, "5")), lo=48, hi=60, vel=74))
    pzc = s.part("chord_pizz", "violins_pizz", pan=0.35, send=0.25, gain_db=-3.0, human_ms=7)
    ch_notes = [n for n in pad(full, 60, 76, 3, vel=62, gate=0.5) if True]
    for n in ch_notes:  # re-strike on 3 and 6
        for off in (2, 5):
            if off < n.dur:
                pzc.notes.append(Note(n.beat + off, 1, n.pitch, n.vel, 0.6))
    acc = s.part("accordion", "accordion", pan=-0.4, send=0.3, gain_db=-12.0, human_ms=4, late_ms=10)
    acc.add([n for n in pad(full, 53, 70, 3, vel=55) if n.beat < 20 * B or n.beat >= 28 * B and n.beat < 36 * B])
    acc.ramp(0, 2 * B, 70, 110)
    harp = s.part("harp", "harp", pan=-0.45, send=0.4, gain_db=-3.0, human_ms=5)
    harp_pat = [0, 2, 4, 5, 4, 2]
    harp.add([n for n in arp(full, harp_pat, 53, 84, vel=58, step=1, gate=2.0)
              if 12 * B <= n.beat < 20 * B or n.beat >= 36 * B])
    strings = s.part("strings", "strings_slow", pan=0.0, send=0.45, gain_db=-9.0, late_ms=20)
    strings.add([n for n in pad(full, 55, 74, 4, vel=60) if 20 * B <= n.beat < 28 * B or 36 * B <= n.beat < 44 * B])
    bsn = s.part("bassoon", "bassoon", pan=0.15, send=0.25, gain_db=-4.0)
    bsn.add([n for n in bass(full, ((0, 1, "R"), (2, 1, "5"), (3, 1, "8"), (5, 1, "5")), lo=41, hi=55, vel=72, gate=0.55)
             if 20 * B <= n.beat < 28 * B])
    glock = s.part("glock", "glock", pan=0.4, send=0.4, gain_db=-12.0)
    glock.add([n for n in mel(MOSS_A_END, 28 * B, B, transpose=12) if n.dur >= 2 or n.beat % 6 == 0])

    perc = s.part("perc", "orch_kit", pan=0.25, send=0.2, gain_db=-6.0, human_ms=5)
    for bar in range(4, 48):
        b0 = bar * B
        dense = 28 <= bar < 36
        perc.notes += drum_pattern("X o o x o o" if dense else "x . o x . o", "shaker", b0, 1, vel=60)
        if dense or 12 <= bar < 20:
            perc.notes += drum_pattern(". . . x . .", "tamb", b0, 1, vel=58)
        if bar % 2 == 0 and (bar < 36 or bar >= 44):
            perc.hit(b0, "bd", 62)
    perc.hit(44 * B - 1, "tri", 70)
    perc.hit(4 * B, "tri", 60)

    return s, total


# =============================================================================================
# TITLE — "The Verdant Oath", the main theme. D major, 4/4, 84 bpm, 40 bars (114 s).
# intro 4 | A 8 (vessel flute + harp) | A' 8 (violins, horn counter) | B 8 (oboe, B minor) |
# A'' 8 (tutti, horns + violins) | outro 4 (back to the intro's harp)
# =============================================================================================

THEME_A_CH = "D | G | Em | A | D | C | G A | D"
THEME_A = ("D5:1.5 E5:.5 F#5:.5 E5:.5 D5:1 | B5:2 A5:1 G5:.5 F#5:.5 | G5:1.5 F#5:.5 E5:1 B4:1 | E5:3 A4:.5 C#5:.5 | "
           "D5:1.5 E5:.5 F#5:.5 E5:.5 D5:1 | E5:1 G5:1 C6:2 | B5:1.5 A5:.5 G5:.5 F#5:.5 E5:1 | D5:3 r:1")
THEME_B_CH = "Bm | G | D/F# | A | Bm | G | Em7 | Asus4 A"
THEME_B = ("F#5:1.5 D5:.5 B4:1 A4:.5 B4:.5 | E5:1.5 D5:.5 B4:2 | A5:1.5 F#5:.5 D5:1 E5:.5 F#5:.5 | E5:2 C#5:1 A4:1 | "
           "F#5:1.5 D5:.5 B4:1 D5:.5 F#5:.5 | B5:2 A5:1 G5:1 | G5:1.5 F#5:.5 E5:1 D5:1 | D5:2 C#5:2")
THEME_COUNTER = ("F#4:2 A4:2 | G4:2 D4:2 | E4:2 G4:2 | A4:2 C#5:2 | D5:2 A4:2 | G4:2 E4:2 | D4:2 E4:1 C#4:1 | D4:2 A3:2")
THEME_B_CELLO = ("B3:2 D4:2 | G3:2 B3:2 | F#3:2 A3:2 | A3:2 G3:2 | F#3:2 B3:2 | D4:2 B3:2 | E3:2 G3:2 | A3:4")


@track
def title():
    s = Song("title", bpm=84, beats_per_bar=4)
    s.reverb = dict(dur=3.2, predelay=0.03, damp_hi=0.4, bright=7000, key="title")
    B = 4
    ch = charts(4, (0, "D | G/D | D | Asus4 A"), (16, THEME_A_CH), (48, THEME_A_CH), (80, THEME_B_CH),
                (112, THEME_A_CH), (144, "D | Bm | G | Asus4 A"))
    total = 40 * B
    s.rit(total - 2, total, 84, 78)  # breathe into the loop point
    s.set_tempo(0, 84)

    lead = s.part("ocarina", "ocarina", pan=0.05, send=0.38, gain_db=0.0, human_ms=8)
    lead.add(mel("@mf " + THEME_A, 16, B))
    lead.add(mel("@mp D5:1.5 E5:.5 F#5:.5 E5:.5 D5:1 | B4:4 | r:4 | r:4", 144, B))
    flute = s.part("flute", "flute", pan=0.2, send=0.4, gain_db=-4.0)
    flute.add(mel("@mp " + THEME_A, 112, B, transpose=12), vel=-8)
    horn_call = s.part("horn_call", "horn", pan=-0.2, send=0.5, gain_db=-4.0)
    horn_call.add(mel("@mp r:2 A3:1 D4:1 | D4:3 E4:1 | F#4:2 E4:1 D4:1 | E4:4", 0, B))
    vln = s.part("violins_lead", "violins", pan=0.28, send=0.4, gain_db=-0.5, human_ms=7)
    vln.add(mel("@mf " + THEME_A, 48, B))
    vln.add(mel("@f " + THEME_A, 112, B))
    vln.ramp(48, 50, 80, 115)
    vln.ramp(112, 113, 100, 127)
    horns = s.part("horns", "horn", pan=-0.25, send=0.45, gain_db=-3.0)
    horns.add(mel("@mf " + THEME_COUNTER, 48, B))
    horns.add(mel("@f " + THEME_A, 112, B, transpose=-12), vel=6)
    oboe = s.part("oboe", "oboe", pan=0.15, send=0.4, gain_db=-2.5, human_ms=10)
    oboe.add(mel("@mf " + THEME_B, 80, B))
    cello = s.part("cello_line", "celli", pan=-0.3, send=0.35, gain_db=-3.0)
    cello.add(mel("@mf " + THEME_B_CELLO, 80, B))

    string_choir(s, ch, [(0, 16), (16, 48), (80, 112), (144, 160)], lo=57, hi=76, vel=58, gain=-2)
    string_choir_full = string_choir  # same helper, louder for the tutti
    for p in string_choir_full(s, ch, [(48, 80), (112, 144)], lo=55, hi=74, vel=70, gain=-1):
        p.name += "_t"
    harp = s.part("harp", "harp", pan=-0.4, send=0.45, gain_db=-2.0, human_ms=4)
    harp.add(within(arp(ch, [0, 2, 4, 6, 7, 6, 4, 2], 50, 86, vel=62, step=0.5, gate=2.5), (0, 48), (80, 112), (144, 160)))
    harp.add(within(arp(ch, [0, 4, 7, 9], 55, 91, vel=70, step=1, gate=2.5), (112, 144)))
    cel = s.part("celesta", "celesta", pan=0.45, send=0.55, gain_db=-9.0)
    cel.add(within(arp(ch, [4, 5, 6, 5], 72, 96, vel=55, step=1, gate=1.5), (16, 48), (144, 160)))
    timp = s.part("timpani", "timpani", pan=-0.1, send=0.35, gain_db=-4.0)
    for bar in range(28, 36):
        b0 = bar * B
        root = {"D": 38, "G": 43, "E": 40, "A": 45, "C": 36, "B": 47}
        sym = [c for bb, d, c in ch if bb == b0][0]
        timp.notes.append(Note(b0, 1, root.get(sym[0], 38), 82, 1.0))
    timp.notes += [Note(139 + i * 0.25, 0.25, 45, 60 + i * 8, 1.0) for i in range(4)]
    timp.notes.append(Note(140, 2, 38, 100, 1.0))
    perc = s.part("cymbal", "orch_kit", pan=0.1, send=0.5, gain_db=-8.0)
    perc.hit(112, "crash", 90)
    perc.hit(48, "tri", 70)
    perc.hit(80, "tri", 60)
    perc.notes += [Note(108 + i * 0.25, 0.25, 49, 25 + i * 4, 1.0) for i in range(0, 16, 2)]
    return s, total


# =============================================================================================
# GREENREACH (day) — open field. The main theme varied as a gallop. D major, 126 bpm, 60 bars.
# intro 4 | A 8 (horns) | A' 8 (violins + flute) | B 8 (field tune, G) | B' 8 (+ trumpet) |
# C 8 (B minor bridge) | A'' 8 (tutti, octave up) | D 8 (woodwind cool-down, back to intro)
# =============================================================================================

FIELD_A = ("D5:1 E5:.5 F#5:.5 E5:1 D5:1 | B5:2 A5:1 G5:.5 A5:.5 | E5:1 G5:.5 F#5:.5 E5:1 B4:1 | "
           "E5:2 C#5:.5 D5:.5 E5:.5 A5:.5 | F#5:1 E5:.5 F#5:.5 A5:1 D6:1 | C6:1.5 G5:.5 E5:1 G5:1 | "
           "B5:1 A5:.5 G5:.5 A5:1 C#6:1 | D6:2 A5:1 F#5:1")
FIELD_B_CH = "G | D/F# | Em | C | G | Bm | C | A7"
FIELD_B = ("D5:1.5 G5:.5 B5:1 A5:.5 G5:.5 | A5:1.5 F#5:.5 D5:2 | E5:1 F#5:.5 G5:.5 B5:1.5 G5:.5 | C6:2 G5:1 E5:1 | "
           "D5:1.5 G5:.5 B5:1 D6:1 | D6:1.5 C#6:.5 B5:1 F#5:1 | E5:1 G5:1 C6:2 | C#6:1.5 B5:.5 A5:1 G5:1")
FIELD_C_CH = "Bm | G | Em | F# | Bm | G | Em | A"
FIELD_C = ("F#5:2 D5:1 B4:1 | G5:2 E5:1 B4:1 | E5:1.5 F#5:.5 G5:1 B5:1 | A#5:2 F#5:2 | "
           "B5:2 F#5:1 D5:1 | G5:2 E5:1 D5:1 | E5:1 G5:1 B5:1 D6:1 | C#6:2 A5:2")
FIELD_D_CH = "G | D | Em | Bm | C | G/B | Am7 | Asus4 A"
FIELD_D = ("B4:1 D5:1 G5:2 | F#5:1 E5:1 D5:2 | E5:1 G5:1 B5:1.5 A5:.5 | F#5:4 | "
           "E5:1 G5:1 C6:1.5 B5:.5 | B5:1 A5:1 G5:2 | A5:1.5 G5:.5 E5:1 C5:1 | D5:2 C#5:2")
FIELD_COUNTER = ("A4:2 F#4:2 | G4:2 B4:2 | B4:2 G4:2 | A4:2 C#5:2 | A4:2 D5:2 | E5:2 C5:2 | D5:2 E5:2 | F#5:2 D5:2")


@track
def greenreach_day():
    s = Song("greenreach_day", bpm=126, beats_per_bar=4)
    s.reverb = dict(dur=2.4, predelay=0.02, damp_hi=0.45, bright=8000, key="field")
    B = 4
    A, A2, Bs, B2, C, A3, D = 16, 48, 80, 112, 144, 176, 208
    ch = charts(4, (0, "D | D | G/D | A7sus4"), (A, THEME_A_CH), (A2, THEME_A_CH), (Bs, FIELD_B_CH), (B2, FIELD_B_CH),
                (C, FIELD_C_CH), (A3, THEME_A_CH), (D, FIELD_D_CH))
    total = 60 * B

    horns = s.part("horns", "horn", pan=-0.22, send=0.42, gain_db=-1.5)
    horns.add(mel("@mf r:2 A3:.5 A3:.25 A3:.25 D4:1 | F#4:2 E4:1 D4:1 | B3:2 D4:1 G4:1 | A4:4", 0, B))
    horns.add(mel("@f " + FIELD_A, A, B, transpose=-12))
    horns.add(mel("@mf " + FIELD_COUNTER, A2, B, transpose=-12))
    horns.add(mel("@f " + FIELD_C, C, B, transpose=-12))
    horns.add(mel("@f " + FIELD_COUNTER, A3, B, transpose=-12))
    vln = s.part("violins_lead", "violins", pan=0.28, send=0.38, gain_db=-1.0, human_ms=6)
    vln.add(mel("@f " + FIELD_A, A2, B))
    vln.add(mel("@f " + FIELD_B, B2, B))
    vln.add(mel("@ff " + FIELD_A, A3, B, transpose=12), vel=-6)
    vln.ramp(A2, A2 + 1, 90, 120)
    flute = s.part("flute", "flute", pan=0.18, send=0.38, gain_db=-1.5)
    flute.add(mel("@mf " + FIELD_A, A2, B, transpose=12), vel=-10)
    flute.add(mel("@mf " + FIELD_B, Bs, B))
    flute.add(mel("@mp " + FIELD_D, D, B, transpose=0))
    trumpet = s.part("trumpet", "trumpet", pan=0.05, send=0.4, gain_db=-6.0)
    trumpet.add(mel("@mf " + FIELD_B, B2, B, transpose=-12))
    clar = s.part("clarinet", "clarinet", pan=-0.3, send=0.35, gain_db=-4.0)
    clar.add(mel("@mp D4:4 | D4:4 | E4:4 | D4:4 | C4:2 E4:2 | D4:4 | C4:2 E4:2 | E4:4", D, B))

    # gallop strings + sustained low strings
    gal = s.part("gallop_violas", "violas", pan=-0.15, send=0.3, gain_db=-5.0, human_ms=4)
    gal.add(gallop(ch, [(0, A3 + 32)], 57, 74, vel=72, n=2))
    gal2 = s.part("gallop_vln2", "violins2", pan=0.15, send=0.3, gain_db=-7.0, human_ms=4)
    gal2.add(gallop(ch, [(A2, Bs), (B2, D)], 62, 81, vel=66, n=1))
    low = s.part("celli", "celli", pan=-0.3, send=0.3, gain_db=-3.0)
    low.add(within(bass(ch, ((0, 1.5, "R"), (1.5, 0.5, "R"), (2, 2, "5")), lo=38, hi=55, vel=82, gate=0.8), (0, D)))
    low.add(within(bass(ch, ((0, 4, "R"),), lo=38, hi=55, vel=64, gate=1.0), (D, total)))
    cb = s.part("basses", "basses_pizz", pan=0, send=0.25, gain_db=0.0)
    cb.add(bass(ch, ((0, 1, "R"), (2, 1, "5")), lo=28, hi=43, vel=88))
    string_choir(s, ch, [(Bs, Bs + 32), (C, C + 32), (D, total)], lo=55, hi=74, vel=58, gain=-6, basses=False)
    harp = s.part("harp", "harp", pan=-0.42, send=0.4, gain_db=-4.0, human_ms=4)
    harp.add(within(arp(ch, [0, 2, 4, 6, 4, 2, 4, 6], 50, 86, vel=62, step=0.5, gate=2.0), (Bs, Bs + 32), (D, total)))
    glock = s.part("glock", "glock", pan=0.4, send=0.45, gain_db=-13.0)
    glock.add([n for n in mel(FIELD_B, B2, B, transpose=12) if n.dur >= 1])
    timp = s.part("timpani", "timpani", pan=-0.1, send=0.3, gain_db=-5.0, human_ms=4)
    for bb, d, c in ch:
        if A <= bb < D and bb % 8 == 0:
            from lib.theory import bass_note
            m = bass_note(c, 38, 50)
            timp.notes += [Note(bb, 0.5, m, 84, 1.0), Note(bb + 3.5, 0.25, m, 60, 1.0), Note(bb + 3.75, 0.25, m, 70, 1.0)]
    perc = s.part("perc", "orch_kit", pan=0.2, send=0.25, gain_db=-7.0, human_ms=5)
    for bar in range(0, 60):
        b0 = bar * B
        if bar < 4 or D <= b0:
            perc.notes += drum_pattern("x.o.x.o.x.o.x.oo", "shaker", b0, 0.25, vel=56)
        else:
            perc.notes += drum_pattern("X.ox x.ox X.ox x.ox", "snare", b0, 0.25, vel=44)
            perc.notes += drum_pattern("....x.......x...", "tamb", b0, 0.25, vel=62)
        if b0 in (A, A2, Bs, C, A3):
            perc.hit(b0, "crash", 84)
    perc.notes += drum_pattern("....x.x.xxxxXXXX", "snare", A - 4, 0.25, vel=50)
    perc.notes += drum_pattern("x.x.xxxxXXXXXXXX", "snare", A3 - 4, 0.25, vel=56)
    return s, total


# =============================================================================================
# ROOTDEEP HOLLOW — dungeon. C minor, 92 bpm, 48 bars (125 s). Pizz/spiccato low ostinato, frame
# drums and toms, bassoon tune, muted horn calls, tremolo strings, wooden plinks, choir mist.
# intro 4 | A 8 (bassoon) | A' 8 (+ horns, violas) | B 8 (tremolo, horn) | break 4 | A'' 8 | C 8 (lament)
# =============================================================================================

ROOT_A_CH = "Cm | Cm | Ab | G | Cm | Fm | Db | G"
ROOT_A = ("C4:1.5 D4:.5 Eb4:1 G4:1 | F4:1.5 Eb4:.5 D4:2 | Eb4:1 C4:1 Ab3:1 C4:1 | B3:3 r:1 | "
          "C4:1.5 D4:.5 Eb4:1 G4:1 | Ab4:2 G4:1 F4:1 | F4:1.5 Eb4:.5 Db4:2 | D4:2 B3:2")
ROOT_B_CH = "Ab | Fm | Db | C | Ab | Fm | Bbm | G"
ROOT_B = ("Eb4:2 C4:1 Ab3:1 | F4:3 C4:1 | Db4:1.5 F4:.5 Ab4:2 | G4:4 | Eb4:2 C4:1 Ab3:1 | F4:2 Ab4:1 C5:1 | "
          "Bb4:1.5 Ab4:.5 F4:1 Db4:1 | D4:2 B3:2")
ROOT_C_CH = "Cm | G/B | Cm/Bb | F/A | Fm/Ab | Cm/G | Db | G"
ROOT_C = "G5:4 | G5:2 F5:2 | G5:2 Eb5:2 | F5:4 | Ab5:4 | G5:2 Eb5:2 | F5:2 Db5:2 | D5:2 B4:2"


def ostinato(ch, spans, lo=36, hi=50, vel=80):
    """Driving 8th-note figure on each chord root: R R 5v R 3 R (b2|2) R."""
    from lib.theory import bass_note, parse_chord
    out, prev = [], None
    for beat, dur, sym in ch:
        if not any(b0 <= beat < b1 for b0, b1 in spans):
            continue
        root, iv, _ = parse_chord(sym)
        r = bass_note(sym, lo, hi, prev)
        prev = r
        third = iv[1]
        sec = 1 if sym.startswith("G") else 2
        figure = [0, 0, -5, 0, third, 0, sec, 0]
        for i in range(int(dur * 2)):
            off = figure[i % 8]
            out.append(Note(beat + i * 0.5, 0.5, r + off, vel + (14 if i % 4 == 0 else (-8 if i % 2 else 0)), 0.5))
    return out


@track
def rootdeep():
    s = Song("rootdeep", bpm=92, beats_per_bar=4)
    s.reverb = dict(dur=3.8, predelay=0.04, damp_hi=0.35, bright=5500, key="cave")
    s.master_eq = (("hp", 30), ("peak", 250, -1.5, 0.8), ("highshelf", 8000, -1.0))
    B = 4
    A, A2, Bs, BRK, A3, C = 16, 48, 80, 112, 128, 160
    ch = charts(4, (0, "Cm | Cm | Cm | G"), (A, ROOT_A_CH), (A2, ROOT_A_CH), (Bs, ROOT_B_CH), (BRK, "Cm | Cm | Ab | G"),
                (A3, ROOT_A_CH), (C, ROOT_C_CH))
    total = 48 * B

    ost = s.part("ost_celli", "celli", pan=-0.25, send=0.25, gain_db=-2.0, human_ms=5)
    ost.add(ostinato(ch, [(A, BRK), (A3, C)], 36, 50, vel=78))
    ostp = s.part("ost_pizz", "celli_pizz", pan=-0.15, send=0.3, gain_db=-1.0, human_ms=5)
    ostp.add(ostinato(ch, [(0, A), (BRK, A3), (C, total)], 36, 50, vel=80))
    cb = s.part("basses", "basses_pizz", pan=0, send=0.25, gain_db=1.0)
    cb.add(within(bass(ch, ((0, 1, "R"), (2.5, 1, "R")), lo=28, hi=41, vel=90), (A, total)))
    bsn = s.part("bassoon", "bassoon", pan=0.15, send=0.4, gain_db=-1.0, human_ms=10)
    bsn.add(mel("@mf " + ROOT_A, A, B))
    bsn.add(mel("@mf " + ROOT_A, A3, B, transpose=-12), vel=6)
    clar = s.part("clarinet", "clarinet", pan=0.3, send=0.45, gain_db=-4.0, human_ms=10)
    clar.add(mel("@mp " + ROOT_A, A2, B, transpose=12))
    horn = s.part("horns", "horn", pan=-0.2, send=0.5, gain_db=-3.0)
    horn.add(mel("@mf " + ROOT_B, Bs, B))
    horn.add(mel("@f " + ROOT_A, A3, B))
    horn.add(mel("@p G3:4 | G3:4 | Ab3:4 | G3:4", 0, B))
    choir = s.part("choir", "oohs", pan=0.0, send=0.7, gain_db=-11.0, late_ms=30)
    choir.add(within(pad(ch, 55, 70, 3, vel=58), (A2, BRK), (C, total)))
    choir.ramp(C, total, 60, 115, num=11)
    trem = s.part("trem", "violins_trem", pan=0.3, send=0.5, gain_db=-3.0)
    trem.add(within(pad(ch, 67, 84, 2, vel=60), (Bs, BRK), (A3, C)))
    trem.ramp(Bs, Bs + 8, 50, 110)
    vln = s.part("violins", "violins_slow", pan=0.28, send=0.5, gain_db=-3.0)
    vln.add(mel("@mf " + ROOT_C, C, B))
    vln.ramp(C, C + 16, 70, 120)
    vla = s.part("violas", "violas_slow", pan=-0.1, send=0.45, gain_db=-5.0)
    vla.add(within(pad(ch, 53, 67, 2, vel=60), (A2, Bs), (C, total)))
    drone = s.part("drone", "contrabass", pan=0, send=0.4, gain_db=-8.0, late_ms=0)
    drone.add([Note(0, 15.9, 36, 70, 1.0), Note(BRK, 15.9, 36, 66, 1.0)])

    # wooden plinks (marimba / kalimba), harp harmonics
    plink = s.part("plinks", "kalimba", pan=0.5, send=0.65, gain_db=-8.0, human_ms=12)
    plink.add(mel("r:2.5 G5:.5 Eb5:1 | r:4 | r:1.5 C6:.5 B5:1 r:1 | r:4", 0, B))
    plink.add(mel("r:2.5 G5:.5 Eb5:1 | r:4 | r:1.5 Ab5:.5 G5:1 r:1 | r:3 D6:.5 B5:.5", BRK, B))
    plink.add(within(arp(ch, [None, None, None, 2, None, None, 1, None], 67, 84, vel=60, step=0.5), (Bs, BRK)))
    mar = s.part("marimba", "marimba", pan=-0.45, send=0.5, gain_db=-9.0, human_ms=6)
    mar.add(within(arp(ch, [0, None, 2, None, 1, None, 2, 3], 60, 79, vel=62, step=0.5, gate=0.6), (A2, Bs), (A3, C)))

    perc = s.part("drums", "orch_kit", pan=0.0, send=0.35, gain_db=-4.0, human_ms=6)
    for bar in range(48):
        b0 = bar * B
        if b0 < A:
            if bar >= 2:
                perc.notes += drum_pattern("x.......x.......", "tom_lo", b0, 0.25, vel=60)
            continue
        if BRK <= b0 < A3:
            perc.notes += drum_pattern("x.......x.....o.", "tom_lo", b0, 0.25, vel=58)
            continue
        perc.notes += drum_pattern("X..x..x.X.....x.", "tom_lo", b0, 0.25, vel=70)
        perc.notes += drum_pattern("....x.......x..o", "tom_mid", b0, 0.25, vel=56)
        if b0 >= A2:
            perc.notes += drum_pattern("x.x.x.xxx.x.x.xx", "shaker", b0, 0.25, vel=48)
        if b0 >= A3 and b0 < C:
            perc.notes += drum_pattern("X...............", "bd", b0, 0.25, vel=80)
        if b0 >= C:
            perc.notes += drum_pattern("o.o.o.o.o.o.o.o.", "snare", b0, 0.25, vel=40 + (bar - 40) * 5)
    perc.notes += drum_pattern("x.x.x.x.XXXXXXXX", "tom_hi", A3 - 4, 0.25, vel=60)
    taiko = s.part("taiko", "taiko", pan=-0.1, send=0.4, gain_db=-5.0)
    taiko.add([Note(b, 1, 36, 100, 1.0) for b in (A, A2, Bs, A3, C)])
    taiko.add([Note(b, 1, 36, 70 + (i % 2) * 20, 1.0) for i, b in enumerate(range(C + 16, total, 2))])
    return s, total


# =============================================================================================
# GREENREACH (night) — the main theme in D dorian, sparse. 76 bpm, 28 bars (88 s).
# intro 4 (stars) | A 8 (alto flute) | interlude 4 (harp) | A' 8 (clarinet, low, celesta counter) | outro 4
# =============================================================================================

NIGHT_A_CH = "Dm | G/D | C | Am | Dm | Bbmaj7 | C Asus4 | Dm"
NIGHT_A = ("D5:1.5 E5:.5 F5:.5 E5:.5 D5:1 | B5:2 A5:1 G5:.5 F5:.5 | G5:1.5 F5:.5 E5:1 C5:1 | E5:3 r:1 | "
           "D5:1.5 E5:.5 F5:.5 E5:.5 D5:1 | F5:1 A5:1 D6:2 | C6:1.5 Bb5:.5 A5:1 E5:1 | D5:4")
NIGHT_STARS = "r:1 A6:.5 r:1.5 E6:1 | r:2 D7:.5 r:1.5 | r:1 G6:.5 r:2.5 | r:2.5 C7:.5 r:1 "


@track
def greenreach_night():
    s = Song("greenreach_night", bpm=76, beats_per_bar=4)
    s.reverb = dict(dur=4.0, predelay=0.04, damp_hi=0.35, bright=6500, key="night")
    B = 4
    ch = charts(4, (0, "Dm | Cmaj7 | Bbmaj7 | Asus4 A"), (16, NIGHT_A_CH), (48, "Dm | Cmaj7 | Bbmaj7 | Asus4 A"),
                (64, NIGHT_A_CH), (96, "Dm | Bbmaj7 | Gm7 | Asus4 A"))
    total = 28 * B
    fl = s.part("flute", "flute", pan=0.1, send=0.55, gain_db=-1.0, human_ms=12)
    fl.add(mel("@mp " + NIGHT_A, 16, B))
    fl.ramp(16, 20, 85, 110)
    cl = s.part("clarinet", "clarinet", pan=-0.15, send=0.5, gain_db=-1.5, human_ms=12)
    cl.add(mel("@mp " + NIGHT_A, 64, B, transpose=-12))
    cel = s.part("celesta", "celesta", pan=0.45, send=0.7, gain_db=-8.0, human_ms=15)
    cel.add(mel(NIGHT_STARS, 0, B, vel=60))
    cel.add(mel(NIGHT_STARS, 48, B, vel=55))
    cel.add(mel("@p " + NIGHT_A, 64, B, transpose=12)[::2], vel=-20)
    cel.add(mel(NIGHT_STARS, 96, B, vel=55))
    harp = s.part("harp", "harp", pan=-0.4, send=0.6, gain_db=-4.0, human_ms=8)
    harp.add(within(arp(ch, [0, 2, 4, 2, 5, 4, None, None], 50, 79, vel=54, step=0.5, gate=3), (16, 48), (64, 96)))
    harp.add(within(arp(ch, [0, 3, 5, 7, 8, 7, 5, 3], 50, 84, vel=60, step=0.5, gate=3), (48, 64)))
    string_choir(s, ch, [(0, total)], lo=55, hi=72, vel=48, gain=-9, send=0.6)
    hi = s.part("harmonics", "violins_slow", pan=0.3, send=0.7, gain_db=-14.0)
    hi.add(within(pad(ch, 81, 93, 2, vel=45), (0, 16), (48, 64), (96, total)))
    bassn = s.part("contrabass", "basses_slow", pan=0, send=0.4, gain_db=-6.0)
    bassn.add(bass(ch, ((0, 4, "R"),), lo=26, hi=40, vel=60))
    horn = s.part("horn", "horn", pan=-0.3, send=0.75, gain_db=-12.0)
    horn.add(mel("@p r:4 | r:4 | A3:3 r:1 | E4:2 C#4:2", 96, B))
    owlf = s.part("owl_flute", "panflute", pan=-0.6, send=0.8, gain_db=-16.0)
    owlf.add(mel("@p r:2 A5:.75 F5:1.25 | r:4", 48, B))
    return s, total


# =============================================================================================
# THE WARDEN'S GROVE — sacred, misty. E minor, 3/4, 66 bpm, 22 bars (60 s). Built on the Warden's
# Lullaby (B A E | G A D | E): flute, then wordless choir, then strings; harp throughout.
# =============================================================================================

LULLABY = "B5:2 A5:1 | E5:3 | G5:2 A5:1 | D5:2 E5:1~ | E5:3 | r:3"
LULLABY_CH = "Em | C | G | D | Em | Cadd9"
LULLABY_CH2 = "Em | C | G | Bm | C | D"
LULLABY_CH3 = "Em | Cadd9 | G/B | D | Em | Em"


@track
def warden_grove():
    s = Song("warden_grove", bpm=66, beats_per_bar=3)
    s.reverb = dict(dur=5.0, predelay=0.05, damp_hi=0.35, bright=6500, key="grove")
    B = 3
    P1, P2, P3, BR = 6, 24, 42, 60
    ch = charts(3, (0, "Em | Cadd9"), (P1, LULLABY_CH), (P2, LULLABY_CH2), (P3, LULLABY_CH3), (BR, "Cadd9 | D"))
    total = 22 * B
    fl = s.part("flute", "flute", pan=0.1, send=0.6, gain_db=-1.0, human_ms=10)
    fl.add(mel("@mp " + LULLABY, P1, B))
    fl.ramp(P1, P1 + 6, 90, 115)
    choir_mel = s.part("choir_mel", "choir", pan=0.0, send=0.7, gain_db=-3.0, human_ms=6)
    choir_mel.add(mel("@mf " + LULLABY, P2, B, transpose=-12))
    choir_mel.ramp(P2, P2 + 6, 70, 120)
    vln = s.part("violin", "violins_slow", pan=0.25, send=0.6, gain_db=-2.0)
    vln.add(mel("@mf B5:2 A5:1 | E5:3 | G5:2 A5:1 | D6:2 B5:1~ | B5:3 | r:3", P3, B))
    choir = s.part("choir", "oohs", pan=0, send=0.75, gain_db=-8.0, late_ms=30)
    choir.add(pad(ch, 52, 69, 4, vel=56))
    choir.ramp(0, 6, 40, 110)
    pad_s = s.part("mist", synth=soft_pad, pan=0, send=0.8, gain_db=-14.0, width=0.6)
    pad_s.add(pad(ch, 40, 59, 2, vel=70))
    harp = s.part("harp", "harp", pan=-0.4, send=0.6, gain_db=-2.0, human_ms=6)
    harp.add(arp(ch, [0, 2, 4, 5, 4, 2], 52, 86, vel=58, step=0.5, gate=3))
    cel = s.part("celesta", "celesta", pan=0.45, send=0.75, gain_db=-11.0)
    cel.add(mel("@p r:2 E6:.5 G6:.5 | B6:3", 0, B))
    cel.add(mel("@p r:2 B6:.5 A6:.5 | E6:3", P3 + 12, B))
    cel.add(mel("@p r:1 D7:.5 B6:.5 A6:1 | F#6:3", BR, B))
    bassn = s.part("contrabass", "basses_slow", pan=0, send=0.45, gain_db=-7.0)
    bassn.add(bass(ch, ((0, 3, "R"),), lo=28, hi=43, vel=60))
    bells = s.part("bells", "church_bell", pan=-0.2, send=0.8, gain_db=-17.0)
    bells.add([Note(0, 3, 40, 70, 1.0), Note(P2, 3, 40, 60, 1.0), Note(P3, 3, 40, 60, 1.0)])
    return s, total


# =============================================================================================
# MINIBOSS — the Barkknight. A minor, 140 bpm, 40 bars (69 s). Spiccato ostinato, wooden knocks
# (temple blocks, log drums), horn motif, brass stabs, timpani.
# intro 4 | A 8 (horns) | A' 8 (+ trumpets, strings up) | B 8 (tension) | A'' 8 (tutti) | turn 4
# =============================================================================================

MB_A_CH = "Am | Am | F | E | Am | Am | Dm | E"
MB_A = ("A4:1.5 C5:.5 B4:1 E4:1 | A4:1 B4:.5 C5:.5 E5:2 | F5:1.5 E5:.5 D5:1 C5:1 | B4:2 G#4:2 | "
        "A4:1.5 C5:.5 B4:1 E4:1 | A4:1 B4:.5 C5:.5 E5:1 A5:1 | F5:1.5 E5:.5 D5:1 F5:1 | E5:4")
MB_B_CH = "F | E | F | E | Dm | E/G# | F | E7"
MB_B = "A5:4 | G#5:4 | A5:2 C6:2 | B5:4 | A5:2 F5:2 | E5:2 D5:2 | C5:2 D5:2 | E5:2 G#4:2"


def spiccato(ch, spans, lo, hi, vel=74, pattern=(0, 0, 2, 0, 1, 0, 2, 3)):
    """8th-note ostinato over chord tones: indices into the sorted chord tones in [lo, hi]."""
    from lib.theory import chord_pcs, tones_in_range
    out = []
    for beat, dur, sym in ch:
        if not any(b0 <= beat < b1 for b0, b1 in spans):
            continue
        tones = tones_in_range(chord_pcs(sym), lo, hi)
        for i in range(int(dur * 2)):
            idx = pattern[i % len(pattern)]
            out.append(Note(beat + i * 0.5, 0.5, tones[min(idx, len(tones) - 1)], vel + (12 if i % 4 == 0 else 0), 0.45))
    return out


@track
def miniboss():
    s = Song("miniboss", bpm=140, beats_per_bar=4)
    s.reverb = dict(dur=2.6, predelay=0.03, damp_hi=0.4, bright=6500, key="miniboss")
    B = 4
    A, A2, Bs, A3, T = 16, 48, 80, 112, 144
    ch = charts(4, (0, "Am | Am | Am | E"), (A, MB_A_CH), (A2, MB_A_CH), (Bs, MB_B_CH), (A3, MB_A_CH), (T, "F | Dm | E | E7"))
    total = 40 * B
    vla = s.part("spicc_violas", "violas", pan=-0.15, send=0.25, gain_db=-3.0, human_ms=4)
    vla.add(spiccato(ch, [(0, total)], 52, 69, vel=76))
    vc = s.part("spicc_celli", "celli", pan=-0.3, send=0.25, gain_db=-2.0, human_ms=4)
    vc.add(spiccato(ch, [(A, total)], 40, 55, vel=80, pattern=(0, 0, 1, 0, 0, 0, 1, 2)))
    vln = s.part("spicc_vln", "violins2", pan=0.2, send=0.3, gain_db=-6.0, human_ms=4)
    vln.add(spiccato(ch, [(A2, Bs), (A3, total)], 64, 81, vel=72, pattern=(2, 1, 0, 1, 2, 3, 2, 1)))
    cb = s.part("basses", "basses", pan=0, send=0.2, gain_db=-1.0)
    cb.add(bass(ch, ((0, 1.5, "R"), (1.5, 1, "R"), (2.5, 1.5, "R")), lo=28, hi=40, vel=90, gate=0.6))
    horns = s.part("horns", "horn", pan=-0.25, send=0.4, gain_db=0.0)
    horns.add(mel("@f " + MB_A, A, B, transpose=-12))
    horns.add(mel("@ff " + MB_A, A3, B, transpose=-12))
    horns.add(mel("@mf A3:4 | G#3:4 | A3:4 | B3:4 | A3:2 F3:2 | E3:2 D3:2 | C3:2 D3:2 | E3:4", Bs, B))
    tpt = s.part("trumpets", "trumpet", pan=0.15, send=0.4, gain_db=-4.0)
    tpt.add(mel("@f " + MB_A, A2, B))
    tpt.add(mel("@f " + MB_A, A3, B))
    trem = s.part("trem", "violins_trem", pan=0.3, send=0.45, gain_db=-4.0)
    trem.add(mel("@mf " + MB_B, Bs, B))
    trem.ramp(Bs, Bs + 32, 70, 125)
    brass = s.part("stabs", "brass", pan=-0.05, send=0.4, gain_db=-7.0)
    from lib.theory import voice
    prev = None
    for bb, d, c in ch:
        if bb < A:
            continue
        v = voice(c, prev, 52, 67, 3)
        prev = v
        hits = (0, 1.5) if bb % 8 == 0 else (0,)
        for h in hits:
            brass.notes += [Note(bb + h, 0.5, m, 96, 0.6) for m in v]
    blocks = s.part("blocks", "temple_blocks", pan=0.35, send=0.3, gain_db=-10.0, human_ms=3)
    for bar in range(40):
        b0 = bar * B
        # the soundfont's temple blocks live on keys 58/60/62 (low/mid/high block)
        blocks.add(mel("D4:.5 r:.5 Bb3:.25 Bb3:.25 r:.5 D4:.5 r:.5 C4:.5 r:.5" if bar % 2 == 0 else
                       "D4:.5 r:1 Bb3:.5 r:.5 D4:.25 D4:.25 C4:.5 D4:.5", b0, B, vel=78))
    drums = s.part("drums", "orch_kit", pan=0, send=0.3, gain_db=-4.0, human_ms=4)
    for bar in range(40):
        b0 = bar * B
        drums.notes += drum_pattern("X.....x.X.......", "bd", b0, 0.25, vel=90)
        drums.notes += drum_pattern("....x.......x.xx" if bar % 4 == 3 else "....x.......x...", "tom_mid", b0, 0.25, vel=70)
        if b0 >= A:
            drums.notes += drum_pattern("x.x.x.x.x.x.x.x.", "snare", b0, 0.25, vel=42)
        if b0 in (A, A2, A3):
            drums.hit(b0, "crash", 100)
    timp = s.part("timp", "timpani", pan=-0.1, send=0.3, gain_db=-7.0)
    for bb, d, c in ch:
        if bb >= A and bb % 4 == 0:
            from lib.theory import bass_note
            m = bass_note(c, 40, 52)
            timp.notes += [Note(bb, 0.5, m, 90, 1.0), Note(bb + 2.5, 0.5, m, 76, 1.0)]
    timp.notes += [Note(T + 8 + i * 0.25, 0.25, 40, 60 + i * 3, 1.0) for i in range(32)]
    return s, total


# =============================================================================================
# BOSS — Gorrath the Thornmother. D minor / phrygian, 156 bpm, 48 bars (74 s). Driving low strings,
# taiko/timpani, choir stabs, a hammering brass theme with a chromatic sting, a rising B section.
# intro 4 | A 8 (low brass) | A' 8 (+ choir, horns) | B 8 (rising) | C 8 (break) | A'' 8 (tutti) | turn 4
# =============================================================================================

BOSS_A_CH = "Dm | Dm | Bb | A | Dm | Gm | Eb | A"
BOSS_A = ("D4:.5 D4:.5 F4:1 E4:.5 D4:.5 C#4:1 | D4:2 A3:2 | F4:.5 F4:.5 Bb4:1 A4:.5 G4:.5 F4:1 | E4:2 C#4:2 | "
          "D4:.5 D4:.5 F4:1 E4:.5 D4:.5 C#4:1 | D4:1 G4:1 Bb4:1 D5:1 | Eb5:1.5 D5:.5 Bb4:1 G4:1 | C#5:2 A4:2")
BOSS_B_CH = "Bb | C | Dm | Dm | Bb | C | A | A7"
BOSS_B = "F4:4 | G4:4 | A4:4 | F4:2 A4:2 | D5:4 | E5:4 | E5:2 C#5:2 | A4:2 G4:2"
BOSS_B_HI = "D5:4 | E5:4 | F5:4 | A5:4 | Bb5:4 | C6:4 | C#6:4 | E6:4"
BOSS_C_CH = "Dm | Eb | Dm | Eb | Dm | Eb | Dm | A"


def boss_ostinato(ch, spans, lo=38, hi=50, vel=84):
    """Hammering 8ths: R R R b2 R R R b7 (phrygian bite)."""
    from lib.theory import bass_note
    out, prev = [], None
    for beat, dur, sym in ch:
        if not any(b0 <= beat < b1 for b0, b1 in spans):
            continue
        r = bass_note(sym, lo, hi, prev)
        prev = r
        fig = [0, 0, 0, 1, 0, 0, 0, -2] if sym in ("Dm", "Gm") else [0, 0, 0, 0, 0, 0, 0, -1]
        for i in range(int(dur * 2)):
            out.append(Note(beat + i * 0.5, 0.5, r + fig[i % 8], vel + (14 if i % 4 == 0 else 0), 0.45))
    return out


@track
def boss():
    s = Song("boss", bpm=156, beats_per_bar=4)
    s.reverb = dict(dur=3.0, predelay=0.03, damp_hi=0.35, bright=6000, key="boss")
    s.comp = dict(thresh_db=-18, ratio=2.2, attack=0.02, release=0.2)
    B = 4
    A, A2, Bs, C, A3, T = 16, 48, 80, 112, 144, 176
    ch = charts(4, (0, "Dm | Dm | Eb | A"), (A, BOSS_A_CH), (A2, BOSS_A_CH), (Bs, BOSS_B_CH), (C, BOSS_C_CH), (A3, BOSS_A_CH),
                (T, "Dm | Eb | Dm | A7"))
    total = 48 * B
    lo = s.part("ost_celli", "celli", pan=-0.25, send=0.25, gain_db=-1.0, human_ms=3)
    lo.add(boss_ostinato(ch, [(0, total)], 38, 50, vel=82))
    cb = s.part("ost_basses", "basses", pan=0, send=0.2, gain_db=-2.0, human_ms=3)
    cb.add(boss_ostinato(ch, [(A, total)], 26, 38, vel=84))
    pno = s.part("piano_low", "piano", pan=-0.1, send=0.2, gain_db=-8.0, human_ms=2)
    from lib.theory import bass_note
    for bb, d, c in ch:
        if bb >= A:
            m = bass_note(c, 26, 38)
            pno.notes += [Note(bb, 1, m, 110, 0.9), Note(bb, 1, m + 12, 100, 0.9)]
    brass = s.part("trombones", "trombone", pan=-0.15, send=0.35, gain_db=-1.0)
    brass.add(mel("@f " + BOSS_A, A, B))
    brass.add(mel("@ff " + BOSS_A, A3, B))
    horns = s.part("horns", "horn", pan=-0.3, send=0.4, gain_db=-2.0)
    horns.add(mel("@f " + BOSS_A, A2, B))
    horns.add(mel("@f " + BOSS_B, Bs, B))
    horns.add(mel("@ff " + BOSS_A, A3, B, transpose=12), vel=-6)
    choir = s.part("choir", "choir", pan=0, send=0.5, gain_db=-4.0)
    from lib.theory import voice
    prev = None
    for bb, d, c in ch:
        v = voice(c, prev, 55, 72, 4)
        prev = v
        if A2 <= bb < Bs or A3 <= bb < T:
            choir.notes += [Note(bb, 1.5, m, 96, 0.9) for m in v] + [Note(bb + 2.5, 1.5, m, 88, 0.9) for m in v]
        elif Bs <= bb < C:
            choir.notes += [Note(bb, d, m, 84, 1.0) for m in v]
    choir.ramp(Bs, C, 70, 125)
    trem = s.part("trem", "violins_trem", pan=0.3, send=0.45, gain_db=-4.0)
    trem.add(mel("@f " + BOSS_B_HI, Bs, B))
    trem.add(mel("@mf A5:4 | Bb5:4 | A5:4 | Bb5:4 | A5:4 | Bb5:4 | A5:4 | C#6:4", C, B))
    trem.ramp(C, A3, 60, 125)
    vln = s.part("violins", "violins", pan=0.25, send=0.35, gain_db=-4.0, human_ms=3)
    vln.add(mel("@f " + BOSS_A, A3, B, transpose=12))
    tpt = s.part("trumpets", "trumpet", pan=0.15, send=0.4, gain_db=-6.0)
    tpt.add(mel("@f r:3 A4:.5 A4:.5 | D5:4 | r:3 A4:.5 A4:.5 | Eb5:4", T, B))
    bells = s.part("bells", "bells", pan=0.4, send=0.5, gain_db=-12.0)
    bells.add([Note(b, 2, 74, 90, 1.0) for b in range(C, A3, 8)] + [Note(b + 4, 2, 75, 85, 1.0) for b in range(C, A3, 8)])
    drums = s.part("drums", "orch_kit", pan=0, send=0.3, gain_db=-3.0, human_ms=3)
    for bar in range(48):
        b0 = bar * B
        if b0 < A:
            drums.notes += drum_pattern("X.......x.......", "bd", b0, 0.25, vel=95)
            drums.notes += drum_pattern("x.x.x.x.xxxxXXXX" if bar == 3 else "................", "snare", b0, 0.25, vel=60)
            continue
        drums.notes += drum_pattern("X.....x.X.x.....", "bd", b0, 0.25, vel=96)
        drums.notes += drum_pattern("....X.......X...", "snare", b0, 0.25, vel=80)
        drums.notes += drum_pattern("x.x.x.x.x.x.x.x.", "hat_pedal", b0, 0.25, vel=40) if b0 < C or b0 >= A3 else []
        if C <= b0 < A3:
            drums.notes += drum_pattern("x..x..x.x..x..x.", "tom_lo", b0, 0.25, vel=82)
        if b0 in (A, A2, Bs, A3):
            drums.hit(b0, "crash", 105)
    taiko = s.part("taiko", "taiko", pan=-0.1, send=0.35, gain_db=-3.0)
    for bar in range(4, 48):
        b0 = bar * B
        taiko.notes += [Note(b0, 1, 38, 110, 1.0), Note(b0 + 1.5, 0.5, 38, 85, 1.0), Note(b0 + 2.5, 0.5, 38, 95, 1.0)]
    timp = s.part("timp", "timpani", pan=0.1, send=0.3, gain_db=-4.0)
    timp.notes += [Note(T + 12 + i * 0.125, 0.125, 45, 60 + i * 2, 1.0) for i in range(32)]
    timp.notes += [Note(b, 1, 38, 110, 1.0) for b in (A, A2, A3)]
    return s, total


# =============================================================================================
# SHOP — Pell's shop. Bb major, light swing, 112 bpm, 32 bars (69 s). Clarinet, marimba, bassoon,
# pizzicato, glockenspiel winks, brushes.
# =============================================================================================

SHOP_A_CH = "Bb | Gm | Cm F | Bb | Bb | Eb | C7 | F7"
SHOP_A = ("F4:.5 Bb4:.5 D5:.5 F5:.5 D5:1 Bb4:1 | G4:.5 Bb4:.5 D5:.5 G5:.5 F5:1 D5:1 | Eb5:.5 D5:.5 C5:1 C5:.5 Bb4:.5 A4:1 | "
          "Bb4:2 r:1 F4:1 | F4:.5 Bb4:.5 D5:.5 F5:.5 G5:1 F5:1 | Eb5:1 G5:1 Bb5:1.5 G5:.5 | E5:.5 G5:.5 Bb5:.5 G5:.5 E5:1 C5:1 | "
          "F5:1 Eb5:.5 C5:.5 A4:1 F4:1")
SHOP_B_CH = "Eb | Bb/D | Cm | F | Gm | Eb | C7 | F7"
SHOP_B = ("G5:1.5 F5:.5 Eb5:1 Bb4:1 | F5:1.5 D5:.5 Bb4:2 | Eb5:1 D5:.5 C5:.5 G4:1 C5:1 | A4:3 r:1 | "
          "Bb4:.5 D5:.5 G5:1 G5:.5 A5:.5 Bb5:1 | G5:1.5 F5:.5 Eb5:2 | E5:1 G5:1 Bb5:1 C6:1 | A5:2 F5:2")
SHOP_BSN = ("Bb2:1 F3:1 D3:1 F3:1 | G2:1 D3:1 Bb2:1 D3:1 | C3:1 G3:1 F2:1 C3:1 | Bb2:1 D3:1 F3:1 F2:1 | "
            "Bb2:1 F3:1 D3:1 Bb2:1 | Eb3:1 Bb2:1 G2:1 Bb2:1 | C3:1 G3:1 E3:1 C3:1 | F2:1 A2:1 C3:1 Eb3:1")


@track
def shop():
    s = Song("shop", bpm=112, beats_per_bar=4, swing=0.3)
    s.reverb = dict(dur=1.6, predelay=0.015, damp_hi=0.5, bright=8000, key="shop")
    B = 4
    A, A2, Bs, A3 = 0, 32, 64, 96
    ch = charts(4, (A, SHOP_A_CH), (A2, SHOP_A_CH), (Bs, SHOP_B_CH), (A3, SHOP_A_CH))
    total = 32 * B
    cl = s.part("clarinet", "clarinet", pan=-0.15, send=0.3, gain_db=-1.0, human_ms=9)
    cl.add(mel("@mf " + SHOP_A, A, B))
    cl.add(mel("@mp " + SHOP_B, Bs, B, transpose=-12))
    mar = s.part("marimba", "marimba", pan=0.25, send=0.3, gain_db=-1.0, human_ms=6)
    mar.add(mel("@f " + SHOP_A, A2, B))
    mar.add(mel("@f " + SHOP_A, A3, B))
    fl = s.part("flute", "flute", pan=0.2, send=0.35, gain_db=-3.0)
    fl.add(mel("@mf " + SHOP_B, Bs, B))
    pz = s.part("pizz_vln", "violins_pizz", pan=0.3, send=0.3, gain_db=-4.0, human_ms=6)
    pz.add(mel("@mf " + SHOP_A, A3, B), vel=-4)
    bsn = s.part("bassoon", "bassoon", pan=0.1, send=0.25, gain_db=-3.0, human_ms=6)
    bsn.add(mel("@mf " + SHOP_BSN, A2, B, gate=0.55))
    bsn.add(mel("@mf " + SHOP_BSN, A3, B, gate=0.55))
    cb = s.part("bass_pizz", "basses_pizz", pan=0, send=0.2, gain_db=0.0)
    cb.add(bass(ch, ((0, 1, "R"), (2, 1, "5")), lo=33, hi=46, vel=86))
    chords = s.part("chords_pizz", "violas_pizz", pan=-0.3, send=0.25, gain_db=-5.0, human_ms=6)
    chords.add([n for n in pad(ch, 58, 72, 3, vel=64, gate=0.4, split=1.0) if n.beat % 2 == 1])
    acc = s.part("accordion", "accordion", pan=-0.4, send=0.3, gain_db=-14.0)
    acc.add(within(pad(ch, 55, 70, 3, vel=50), (Bs, A3)))
    glock = s.part("glock", "glock", pan=0.45, send=0.4, gain_db=-12.0)
    for b0 in (A + 12, A2 + 12, A3 + 12):
        glock.add(mel("r:2.5 F6:.5 Bb6:1", b0, None, vel=80))
    for b0 in (A + 28, A2 + 28, A3 + 28):
        glock.add(mel("r:2.5 C6:.5 F6:1", b0, None, vel=80))
    kit = s.part("brushes", "brush_kit", pan=0.1, send=0.25, gain_db=-7.0, human_ms=6, eq=(("lp", 9000), ("peak", 6000, -3, 1)))
    for bar in range(32):
        b0 = bar * B
        kit.notes += drum_pattern("x.x.x.x.", "ride", b0, 0.5, vel=50)
        kit.notes += drum_pattern("..x...x.", "snare", b0, 0.5, vel=44)
        kit.notes += drum_pattern("x.......", "kick", b0, 0.5, vel=60)
    wb = s.part("woodblock", "orch_kit", pan=-0.35, send=0.3, gain_db=-12.0)
    for b0 in range(Bs, A3, 8):
        wb.notes += drum_pattern("....x.x.", "wood_hi", b0 + 4, 0.5, vel=70)
    return s, total


# =============================================================================================

def render_track(name):
    t0 = time.time()
    s, loop_beats = TRACKS[name]()
    from lib import scorecheck
    here = os.path.dirname(os.path.abspath(__file__))
    scorecheck.report(s, limit=25, ignore=("blocks", "taiko", "timp", "timpani"))
    scorecheck.piano_roll(s, os.path.join(here, "_build", "roll", name + ".png"))
    x = s.render(loop_beats=loop_beats, tail=6.0)
    # stem balance report: RMS of each stem (with its gain/eq) while it is playing, relative to the mix
    import numpy as np
    bal = []
    for p in s.parts:
        st = s.stems[p.name]
        st = dsp.eq(st, *p.eq) if p.eq else st
        st = st * dsp.undb(p.gain_db)
        e = np.sqrt(np.mean(st ** 2, axis=1))
        act = e > np.max(e) * 0.05 if np.max(e) > 0 else e > 0
        bal.append((dsp.db(np.sqrt(np.mean(st[act] ** 2)) if act.any() else 0), p.name))
    bal.sort(reverse=True)
    print("   stems (active RMS dB):", ", ".join(f"{n} {v:.0f}" for v, n in bal))
    path = out_path("Music", name)
    dsp.write_ogg(path, x)
    dsp.write_wav(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build", "wav", name + ".wav"), x)
    print(f"{name}: {len(x) / dsp.SR:.2f}s  LUFS {dsp.lufs(x):.1f}  TP {dsp.true_peak_db(x):.1f} dBTP  ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    names = sys.argv[1:] or list(TRACKS)
    for n in names:
        render_track(n)
