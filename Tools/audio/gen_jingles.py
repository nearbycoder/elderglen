"""Elderglen jingles (non-looping stingers), Reed Pipe notes and the two Reed Pipe songs.

    .venv/bin/python Tools/audio/gen_jingles.py [name ...]

Writes Assets/Game/Audio/Music/<name>.ogg. All melodies are original.

Reed Pipe pitches (G major pentatonic, lowest to highest):
    A = D5, down = E5, right = G5, left = A5, up = B5
Song of Dawn      : A, right, down, left, right, up        (D5 G5 E5 A5 G5 B5)
Warden's Lullaby  : up, left, down, right, left, A, down   (B5 A5 E5 G5 A5 D5 E5)
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402
from lib.arrange import arp, pad  # noqa: E402
from lib.instruments import chime, reed_pipe, sparkle  # noqa: E402
from lib.score import Song, out_path  # noqa: E402
from lib.theory import Note, chart, mel, midi  # noqa: E402

JINGLES = {}
PIPE = {"A": "D5", "down": "E5", "right": "G5", "left": "A5", "up": "B5"}
SONG_DAWN = ["A", "right", "down", "left", "right", "up"]
SONG_LULLABY = ["up", "left", "down", "right", "left", "A", "down"]


def jingle(fn):
    JINGLES[fn.__name__] = fn
    return fn


def notes_of(chord_syms, lo, hi, n, beat, dur, vel):
    out = []
    prev = None
    from lib.theory import voice
    for sym in chord_syms:
        v = voice(sym, prev, lo, hi, n)
        prev = v
    return [Note(beat, dur, m, vel, 1.0) for m in prev]


def chords(part, text, lo, hi, n=4, vel=70, bpb=4, gate=1.0, at=0.0):
    part.add([nn for nn in pad(chart(text, bpb), lo, hi, n, vel=vel, gate=gate)], at=at)


# ---------------------------------------------------------------------------------------------

@jingle
def jingle_item_get():
    """Big triumphant 'you got it!' (~4.5 s). D major, rising triplet into a held D, IV-V-I."""
    s = Song("jingle_item_get", bpm=104)
    s.reverb = dict(dur=2.6, predelay=0.02, damp_hi=0.45, bright=8000, key="jit")
    s.lufs = -14.5
    lead = "D5:1/3 E5:1/3 F#5:1/3 A5:1.5 G5:.5 | B5:1 C#6:1 D6:3"
    for name, inst, tr, g, pan in (("tpt", "trumpet", 0, -3, 0.1), ("vln", "violins", 0, -2, 0.3), ("flute", "flute", 12, -8, 0.2),
                                   ("horn", "horn", -12, -3, -0.2)):
        p = s.part(name, inst, pan=pan, send=0.35, gain_db=g, human_ms=3)
        p.add(mel("@f " + lead, transpose=tr))
    hrm = s.part("brass_chords", "brass", pan=-0.1, send=0.4, gain_db=-8.0, human_ms=3)
    hrm.add([Note(0, 2.5, m, 84, 1.0) for m in (62, 66, 69)] + [Note(2.5, 1, m, 86, 1.0) for m in (62, 67, 71)]
            + [Note(3.5, 1, m, 90, 1.0) for m in (64, 69, 73)] + [Note(4.5, 3, m, 100, 1.0) for m in (62, 66, 69, 74)])
    st = s.part("strings", "strings", pan=0, send=0.45, gain_db=-6.0)
    st.add([Note(0, 2.5, m, 80, 1.0) for m in (50, 57, 62)] + [Note(2.5, 1, m, 84, 1.0) for m in (43, 55, 59)]
           + [Note(3.5, 1, m, 88, 1.0) for m in (45, 57, 61)] + [Note(4.5, 3, m, 100, 1.0) for m in (38, 50, 57, 62, 66)])
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-3.0, human_ms=0)
    harp.add([Note(4.5 + i * 0.07, 0.5, m, 70 + i, 1.0) for i, m in enumerate([62, 66, 69, 74, 78, 81, 86, 90, 93])])
    timp = s.part("timp", "timpani", send=0.3, gain_db=-3.0)
    timp.add([Note(i * 0.125, 0.125, 45, 50 + i * 4, 1.0) for i in range(8)] + [Note(4.5, 1, 38, 110, 1.0)])
    cym = s.part("cym", "orch_kit", send=0.5, gain_db=-8)
    cym.hit(4.5, "crash", 95)
    cel = s.part("glock", "glock", pan=0.4, send=0.5, gain_db=-10)
    cel.add(mel("@f D6:1/3 E6:1/3 F#6:1/3 A6:1.5 r:.5 | r:2 D7:3"))
    return s


@jingle
def jingle_small_item():
    """Quick bright pickup flourish (~1.5 s), G major."""
    s = Song("jingle_small_item", bpm=150)
    s.lufs = -16
    s.reverb = dict(dur=1.6, predelay=0.01, damp_hi=0.5, bright=9000, key="jsi")
    up = "G5:.25 B5:.25 D6:.25 G6:1.25"
    for name, inst, g, pan in (("cel", "celesta", -2, 0.2), ("harp", "harp", -3, -0.3), ("glock", "glock", -9, 0.4)):
        p = s.part(name, inst, pan=pan, send=0.4, gain_db=g, human_ms=2)
        p.add(mel("@f " + up))
    fl = s.part("flute", "flute", pan=0.1, send=0.4, gain_db=-6)
    fl.add(mel("@mf r:.75 B5:1.25"))
    pz = s.part("pizz", "violins_pizz", pan=-0.1, send=0.3, gain_db=-4)
    pz.add([Note(0.75, 1, m, 80, 1.0) for m in (55, 62, 67, 71)])
    return s


@jingle
def jingle_chest_open():
    """Rising build while the lid creaks open (~2.2 s), ends on a suspended A that resolves into item_get."""
    s = Song("jingle_chest_open", bpm=120)
    s.lufs = -16.5
    s.reverb = dict(dur=2.2, predelay=0.02, damp_hi=0.4, bright=7000, key="jco")
    tr = s.part("trem", "strings_trem", pan=0, send=0.45, gain_db=-3)
    tr.add([Note(0, 4.4, m, 60, 1.0) for m in (45, 57, 62, 64)])
    tr.ramp(0, 4.2, 40, 127)
    rise = s.part("rise", "violins_trem", pan=0.25, send=0.45, gain_db=-4)
    rise.add([Note(i * 0.5, 0.5, m, 60 + i * 5, 1.0) for i, m in enumerate([69, 71, 73, 74, 76, 78, 79, 81])] + [Note(4.0, 0.4, 81, 100, 1.0)])
    rise.ramp(0, 4.2, 50, 127)
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-4)
    harp.add([Note(i * 0.25, 0.3, m, 54 + i * 2, 1.0) for i, m in enumerate([57, 62, 64, 69, 74, 76, 81, 86, 88, 93, 74, 76, 81, 86, 88, 93])])
    timp = s.part("timp", "timpani", send=0.3, gain_db=-4)
    timp.add([Note(i * 0.125, 0.125, 45, 40 + i * 2, 1.0) for i in range(34)])
    cel = s.part("cel", "celesta", pan=0.4, send=0.6, gain_db=-8)
    cel.add([Note(3.0 + i * 0.25, 0.3, m, 70, 1.0) for i, m in enumerate([81, 86, 88, 93])])
    rc = s.part("revcym", "orch_kit", send=0.4, gain_db=-12)
    rc.notes += [Note(i * 0.25, 0.25, 49, 15 + i * 5, 1.0) for i in range(16)]
    return s


@jingle
def jingle_puzzle_solved():
    """Bright ascending arpeggio (~2.2 s): Eb major -> lydian F/Eb -> Eb, celesta + harp + flute."""
    s = Song("jingle_puzzle_solved", bpm=132)
    s.lufs = -16
    s.reverb = dict(dur=2.0, predelay=0.015, damp_hi=0.5, bright=9500, key="jps")
    run = [("Bb4", 0), ("Eb5", 1), ("G5", 2), ("Bb5", 3), ("A5", 4), ("C6", 5), ("D6", 6), ("F6", 7), ("G6", 8.5)]
    for name, inst, g, pan, tr in (("cel", "celesta", -1, 0.25, 0), ("harp", "harp", -2, -0.3, 0), ("glock", "glock", -12, 0.45, 0)):
        p = s.part(name, inst, pan=pan, send=0.4, gain_db=g, human_ms=2)
        p.add([Note(b / 3, 0.5 if b < 8 else 2.5, midi(m) + tr, 84 + int(b), 1.0) for m, b in run])
    fl = s.part("flute", "flute", pan=0.1, send=0.45, gain_db=-5)
    fl.add(mel("@mf r:2.67 Bb5:.16 Eb6:2.5"))
    st = s.part("strings", "strings", pan=0, send=0.5, gain_db=-8)
    st.add([Note(0, 1.33, m, 70, 1.0) for m in (51, 58, 63, 67)] + [Note(1.33, 1.33, m, 74, 1.0) for m in (51, 57, 65, 69)]
           + [Note(2.83, 2.5, m, 80, 1.0) for m in (51, 58, 63, 67, 70)])
    tri = s.part("tri", "orch_kit", send=0.5, gain_db=-8)
    tri.hit(2.83, "tri", 90)
    return s


@jingle
def jingle_secret():
    """Discovery shimmer (~3 s): E lydian, harp gliss + celesta motif + choir bloom."""
    s = Song("jingle_secret", bpm=96)
    s.lufs = -16.5
    s.reverb = dict(dur=3.2, predelay=0.03, damp_hi=0.4, bright=8000, key="jse")
    harp = s.part("harp", "harp", pan=-0.35, send=0.55, gain_db=-3, human_ms=0)
    gl = [64, 66, 68, 70, 71, 73, 75, 76, 78, 80, 82, 83, 85, 87, 88]
    harp.add([Note(i * 0.07, 0.5, m, 60 + i * 2, 1.0) for i, m in enumerate(gl)])
    cel = s.part("cel", "celesta", pan=0.3, send=0.6, gain_db=-2, human_ms=3)
    cel.add(mel("@f r:1 B5:.5 A#5:.5 F#5:.5 G#5:.5 | E6:3"))
    choir = s.part("choir", "choir", pan=0, send=0.7, gain_db=-8, late_ms=0)
    choir.add([Note(1, 4.5, m, 70, 1.0) for m in (64, 68, 70, 71, 75)])
    choir.ramp(1, 3, 40, 120)
    bell = s.part("bells", "vibes", pan=0.45, send=0.6, gain_db=-10)
    bell.add([Note(3, 3, m, 70, 1.0) for m in (76, 83, 87)])
    return s


@jingle
def jingle_heart_container():
    """Warm swell for a new heart (~4 s): F major, horns + strings + choir, IV-V-vi-IV-I with a sigh."""
    s = Song("jingle_heart_container", bpm=104)
    s.lufs = -15
    s.reverb = dict(dur=3.0, predelay=0.025, damp_hi=0.4, bright=7500, key="jhc")
    lead = "@f C5:.5 F5:.5 A5:2 | G5:.5 Bb5:.5 D6:1 C6:1/2 Bb5:1/2 | C6:3"
    vln = s.part("vln", "violins", pan=0.3, send=0.45, gain_db=-1)
    vln.add(mel(lead))
    hn = s.part("horn", "horn", pan=-0.25, send=0.5, gain_db=-4)
    hn.add(mel(lead, transpose=-12))
    st = s.part("strings", "strings_slow", pan=0, send=0.5, gain_db=-6)
    chords(st, "F . Bb/F | Gm C | F", 48, 72, 4, vel=78, at=0)
    choir = s.part("choir", "choir", pan=0, send=0.7, gain_db=-9)
    chords(choir, "F . Bb/F | Gm C | F", 57, 72, 3, vel=70)
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-4)
    harp.add(arp(chart("F . Bb/F | Gm C | F", 4), [0, 2, 4, 5, 6, 7], 53, 89, vel=64, step=0.25, gate=2))
    timp = s.part("timp", "timpani", send=0.3, gain_db=-6)
    timp.add([Note(0, 0.5, 41, 70, 1.0), Note(0.5, 0.5, 41, 50, 1.0), Note(4, 0.5, 41, 80, 1.0), Note(4.5, 0.5, 41, 55, 1.0), Note(8, 1, 41, 90, 1.0)])
    cel = s.part("cel", "celesta", pan=0.4, send=0.6, gain_db=-8)
    cel.add(mel("@mf r:8 F6:.25 A6:.25 C7:.25 F7:2"))
    return s


@jingle
def jingle_boss_defeated():
    """Victory after Gorrath (~7 s): low hit, then a broad brass statement of the title's opening."""
    s = Song("jingle_boss_defeated", bpm=92)
    s.lufs = -14.5
    s.reverb = dict(dur=3.4, predelay=0.03, damp_hi=0.4, bright=7500, key="jbd")
    lead = "@f r:1 A4:1/3 A4:1/3 A4:1/3 D5:1.5 E5:.5 F#5:.5 E5:.5 D5:1 | B5:2 A5:1 G5:.5 F#5:.5 | E5:1 C#6:1 D6:4"
    for name, inst, tr, g, pan in (("tpt", "trumpet", 0, -3, 0.1), ("vln", "violins", 0, -1, 0.3), ("horn", "horn", -12, -2, -0.25),
                                   ("flute", "flute", 12, -9, 0.2)):
        p = s.part(name, inst, pan=pan, send=0.4, gain_db=g, human_ms=4)
        p.add(mel(lead, transpose=tr))
    st = s.part("strings", "strings", pan=0, send=0.5, gain_db=-5)
    st.add([Note(0, 1, m, 110, 1.0) for m in (38, 50)])
    chords(st, "D | G | A D", 50, 74, 4, vel=82, at=2)
    st.add([Note(10, 4, m, 100, 1.0) for m in (38, 50, 57, 62, 66)])
    br = s.part("brass", "brass", pan=-0.1, send=0.45, gain_db=-9)
    chords(br, "D | G | A D", 55, 72, 3, vel=88, at=2)
    br.add([Note(10, 4, m, 100, 1.0) for m in (57, 62, 66, 69)])
    timp = s.part("timp", "timpani", send=0.3, gain_db=-3)
    timp.add([Note(0, 1, 38, 120, 1.0)] + [Note(9 + i * 0.125, 0.125, 45, 50 + i * 6, 1.0) for i in range(8)] + [Note(10, 1, 38, 115, 1.0)])
    cym = s.part("cym", "orch_kit", send=0.5, gain_db=-7)
    cym.hit(0, "crash", 100)
    cym.hit(10, "crash", 100)
    cym.hit(0, "bd", 110)
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-4)
    harp.add([Note(10 + i * 0.08, 0.5, m, 70, 1.0) for i, m in enumerate([62, 66, 69, 74, 78, 81, 86, 90])])
    return s


@jingle
def jingle_game_over():
    """Sad falling phrase (~6 s): D minor, oboe over strings and harp, ends on a hollow D."""
    s = Song("jingle_game_over", bpm=76)
    s.lufs = -17
    s.reverb = dict(dur=3.6, predelay=0.03, damp_hi=0.35, bright=6000, key="jgo")
    ob = s.part("oboe", "oboe", pan=0.15, send=0.45, gain_db=-1, human_ms=12)
    ob.add(mel("@mf A5:1 F5:.5 D5:.5 E5:1.5 C#5:.5 | D5:1 Bb4:1 A4:2"))
    st = s.part("strings", "strings_slow", pan=0, send=0.55, gain_db=-5)
    chords(st, "Dm A/C# | Bb Dm/A", 50, 69, 4, vel=66)
    st.add([Note(8, 3, m, 60, 1.0) for m in (38, 50, 57, 62)])
    vc = s.part("cello", "cello", pan=-0.3, send=0.45, gain_db=-4)
    vc.add(mel("@mp D3:2 C#3:2 | Bb2:2 A2:2 | D2:3"))
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-5)
    harp.add(arp(chart("Dm A/C# | Bb Dm/A", 4), [0, 2, 4, 6], 50, 81, vel=56, step=0.5, gate=2))
    bell = s.part("bell", "celesta", pan=0.4, send=0.6, gain_db=-10)
    bell.add(mel("@mp r:8 D5:3"))
    return s


@jingle
def jingle_song_learned():
    """'You learned a song' (~4.5 s): the pipe's pentatonic as a bright call, strings + harp answer."""
    s = Song("jingle_song_learned", bpm=100)
    s.lufs = -15
    s.reverb = dict(dur=2.8, predelay=0.025, damp_hi=0.45, bright=8000, key="jsl")
    pipe = s.part("pipe", synth=lambda p, sec, v: reed_pipe(p, sec, v), pan=0.05, send=0.4, gain_db=0)
    pipe.add(mel("@f D5:.5 G5:.5 A5:.5 B5:1 A5:.5 B5:.5 D6:.5 | E6:2"))
    vln = s.part("vln", "violins", pan=0.3, send=0.5, gain_db=-4)
    vln.add(mel("@mf r:4 | B5:2.5"))
    st = s.part("strings", "strings", pan=0, send=0.5, gain_db=-6)
    chords(st, "G . Em . | C D", 55, 74, 4, vel=70, at=0)
    st.add([Note(6, 2.5, m, 84, 1.0) for m in (43, 55, 59, 62, 67)])
    harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-3)
    harp.add(arp(chart("G Em | C D", 4), [0, 2, 4, 6], 55, 88, vel=60, step=0.25, gate=2))
    harp.add([Note(6 + i * 0.06, 0.5, m, 70, 1.0) for i, m in enumerate([67, 71, 74, 79, 83, 86, 91])])
    cel = s.part("cel", "celesta", pan=0.4, send=0.6, gain_db=-7)
    cel.add(mel("@mf r:6 G6:.25 B6:.25 D7:2"))
    tri = s.part("tri", "orch_kit", send=0.5, gain_db=-9)
    tri.hit(6, "tri", 90)
    return s


@jingle
def jingle_door_unlock():
    """Lock gives way (~1.6 s): low pizz knock, then a plagal lift with harp + bell."""
    s = Song("jingle_door_unlock", bpm=120)
    s.lufs = -17
    s.reverb = dict(dur=1.8, predelay=0.015, damp_hi=0.45, bright=8000, key="jdu")
    pz = s.part("pizz", "celli_pizz", pan=-0.2, send=0.3, gain_db=-2)
    pz.add([Note(0, 0.5, 43, 100, 1.0), Note(0.5, 0.5, 48, 90, 1.0)])
    harp = s.part("harp", "harp", pan=-0.3, send=0.5, gain_db=-3)
    harp.add([Note(1 + i * 0.08, 1.5, m, 76, 1.0) for i, m in enumerate([60, 65, 69, 72, 77])])
    harp.add([Note(2 + i * 0.08, 1.5, m, 80, 1.0) for i, m in enumerate([60, 64, 67, 72, 76])])
    bell = s.part("bell", "glock", pan=0.35, send=0.5, gain_db=-8)
    bell.add(mel("@f r:2 C7:1.5"))
    st = s.part("strings", "strings", pan=0, send=0.5, gain_db=-9)
    st.add([Note(1, 1, m, 70, 1.0) for m in (53, 60, 65, 69)] + [Note(2, 1.6, m, 76, 1.0) for m in (48, 55, 64, 67, 72)])
    return s


# ---------------------------------------------------------------------------------------------
# Reed Pipe: single notes and the two songs

def pipe_notes():
    for key, name in PIPE.items():
        x = reed_pipe(midi(name), 1.5, 96, release=0.3, seed=7)
        x = dsp.reverb(x, wet=0.18, dur=1.4, predelay=0.012, damp_hi=0.5, bright=8000, key="pipe")
        x = dsp.trim_tail(x, -60, fadeout=0.1)
        x = dsp.to_lufs(x, -17)
        x = dsp.limiter(x, -1.0)
        save(f"pipe_note_{key.lower()}", x)


def pipe_song(name, keys, rhythm, bpm, bpb, chart_text, accomp, reprise_vel=72):
    """Solo statement of the song on the pipe, then an accompanied reprise."""
    s = Song(name, bpm=bpm, beats_per_bar=bpb)
    s.reverb = dict(dur=2.8, predelay=0.025, damp_hi=0.45, bright=8000, key=name)
    s.lufs = -16
    pipe = s.part("pipe", synth=lambda p, sec, v: reed_pipe(p, sec, v), pan=0.0, send=0.35, gain_db=0, human_ms=6)
    toks = " ".join(f"{PIPE[k]}:{d}" for k, d in zip(keys, rhythm))
    solo_len = sum(rhythm)
    pipe.add(mel("@f " + toks))
    start = solo_len + bpb - solo_len % bpb if solo_len % bpb else solo_len + bpb
    pipe.add(mel("@f " + toks, at=start), vel=-8)
    accomp(s, start)
    return s


def song_dawn():
    keys = SONG_DAWN
    rhythm = [0.5, 1.0, 0.5, 1.0, 0.5, 2.5]   # short-long pairs rising like the sun (6 beats)

    def acc(s, at):
        st = s.part("strings", "strings", pan=0, send=0.5, gain_db=-6)
        chords(st, "G | Am7 D | G | C D | G", 50, 74, 4, vel=66, bpb=2, at=at)
        st.ramp(at, at + 8, 70, 115)
        harp = s.part("harp", "harp", pan=-0.4, send=0.5, gain_db=-3)
        harp.add(arp(chart("G | Am7 D | G | C D | G", 2), [0, 2, 4, 5], 55, 86, vel=60, step=0.5, gate=2), at=at)
        fl = s.part("flute", "flute", pan=0.3, send=0.5, gain_db=-8)
        fl.add(mel("@mp r:6 E6:.5 G6:.5 A6:.5 F#6:.5 G6:2", at=at))
        cel = s.part("cel", "celesta", pan=0.45, send=0.6, gain_db=-9)
        cel.add(mel("@mp r:8 D6:.25 G6:.25 B6:.25 D7:2.25", at=at))
        bird = s.part("bird", "piccolo", pan=0.5, send=0.6, gain_db=-14)
        bird.add(mel("@p r:9 B6:.25 D7:.25 B6:.25 r:.25 D7:.25 G7:.75", at=at))
        tri = s.part("tri", "orch_kit", send=0.5, gain_db=-10)
        tri.hit(at + 8, "tri", 80)
    s = pipe_song("song_dawn", keys, rhythm, 92, 2, None, acc)
    return s


def song_warden_lullaby():
    keys = SONG_LULLABY
    rhythm = [2, 1, 3, 2, 1, 2, 4]            # 3/4: B-A | E-- | G-A | D- E... (15 beats)

    def acc(s, at):
        st = s.part("strings", "strings_slow", pan=0, send=0.6, gain_db=-6)
        chords(st, "Em | C | G | D | Em", 52, 71, 4, vel=62, bpb=3, at=at)
        st.add([Note(at + 15, 3, m, 58, 1.0) for m in (40, 52, 59, 64, 67)])
        harp = s.part("harp", "harp", pan=-0.4, send=0.6, gain_db=-3)
        harp.add(arp(chart("Em | C | G | D | Em | Em", 3), [0, 2, 4, 5, 4, 2], 52, 83, vel=56, step=0.5, gate=2.5), at=at)
        choir = s.part("choir", "oohs", pan=0, send=0.75, gain_db=-10)
        chords(choir, "Em | C | G | D | Em | Em", 55, 71, 3, vel=60, bpb=3, at=at)
        cel = s.part("cel", "celesta", pan=0.4, send=0.7, gain_db=-11)
        cel.add(mel("@p r:15 E6:.5 G6:.5 B6:2", at=at))
    s = pipe_song("song_warden_lullaby", keys, rhythm, 84, 3, None, acc)
    return s


# ---------------------------------------------------------------------------------------------

def save(name, x):
    dsp.write_ogg(out_path("Music", name), x)
    dsp.write_wav(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build", "wav", name + ".wav"), x)
    print(f"{name}: {len(x) / dsp.SR:.2f}s  LUFS {dsp.lufs(x):.1f}  TP {dsp.true_peak_db(x):.1f}")


def render(name):
    if name == "pipe_notes":
        return pipe_notes()
    if name in ("song_dawn", "song_warden_lullaby"):
        s = globals()[name]()
    else:
        s = JINGLES[name]()
    x = s.render(loop_beats=None, tail=3.0, trim_db=-48 if name.startswith("jingle") else -56, fadeout=0.6)
    # never start on a hard attack: tiny fade-in, and leave 10 ms of pre-roll
    x = np.concatenate([np.zeros((dsp.n_of(0.005), 2)), dsp.fade(x, 0.002, 0.0)])
    save(name, x)


ALL = list(JINGLES) + ["pipe_notes", "song_dawn", "song_warden_lullaby"]

if __name__ == "__main__":
    t0 = time.time()
    for n in sys.argv[1:] or ALL:
        render(n)
    print(f"done in {time.time() - t0:.0f}s")
