"""Song model -> per-part MIDI -> FluidSynth stems (cached) -> Python mix with reverb buses ->
seamless loop wrap -> master (EQ, glue compression, loudness, true-peak limiter).

A Song holds Parts. A Part is either a General MIDI instrument rendered by FluidSynth from the
MuseScore_General soundfont, or a Python synth (``synth=fn(pitch, seconds, vel) -> mono``).
Timing is in beats; the tempo map converts to seconds. Humanisation is deterministic.
"""
import hashlib
import math
import os
import subprocess
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import mido
import numpy as np
import soundfile as sf

from . import dsp
from .dsp import SR
from .theory import Note

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(AUDIO))
SF2 = os.path.join(AUDIO, "soundfonts", "musescore_general", "MuseScore_General.sf2")
CACHE = os.path.join(AUDIO, "_build", "stems")
TPS = 1920  # MIDI ticks per second (tempo fixed at 120 bpm, 960 ppq)

# GM programs (bank, program) from MuseScore_General
GM = {
    "piano": (0, 0), "celesta": (0, 8), "glock": (0, 9), "musicbox": (0, 10), "vibes": (0, 11), "marimba": (0, 12),
    "xylo": (0, 13), "bells": (0, 14), "dulcimer": (0, 15), "accordion": (0, 21), "nylon": (0, 24),
    "acoustic_bass": (0, 32), "violin": (0, 40), "viola": (0, 41), "cello": (0, 42), "contrabass": (0, 43),
    "strings_trem": (0, 44), "pizz": (0, 45), "harp": (0, 46), "timpani": (0, 47), "strings": (0, 48),
    "strings_slow": (0, 49), "choir": (0, 52), "oohs": (0, 53), "synth_voice": (0, 54), "trumpet": (0, 56),
    "trombone": (0, 57), "tuba": (0, 58), "horn": (0, 60), "brass": (0, 61), "oboe": (0, 68),
    "english_horn": (0, 69), "bassoon": (0, 70), "clarinet": (0, 71), "piccolo": (0, 72), "flute": (0, 73),
    "recorder": (0, 74), "panflute": (0, 75), "bottle": (0, 76), "shakuhachi": (0, 77), "whistle": (0, 78),
    "ocarina": (0, 79), "warm_pad": (0, 89), "space_voice": (0, 91), "bowed_glass": (0, 92), "halo": (0, 94),
    "ice_rain": (0, 96), "soundtrack": (0, 97), "crystal": (0, 98), "atmosphere": (0, 99), "kalimba": (0, 108),
    "fiddle": (0, 110), "tinkerbell": (0, 112), "woodblock": (0, 115), "taiko": (0, 116), "melodic_tom": (0, 117),
    "reverse_cym": (0, 119), "mandolin": (16, 25), "orch_pad": (8, 48), "church_bell": (8, 14),
    "violins": (20, 48), "violins_slow": (20, 49), "violins_pizz": (20, 45), "violins_trem": (20, 44),
    "violins2": (25, 48), "violins2_slow": (25, 49), "violins2_pizz": (25, 45),
    "violas": (30, 48), "violas_slow": (30, 49), "violas_pizz": (30, 45), "violas_trem": (30, 44),
    "celli": (40, 48), "celli_slow": (40, 49), "celli_pizz": (40, 45), "celli_trem": (40, 44),
    "basses": (50, 48), "basses_slow": (50, 49), "basses_pizz": (50, 45), "basses_trem": (50, 44),
    "drums": (128, 0), "orch_kit": (128, 48), "brush_kit": (128, 40), "room_kit": (128, 8),
    "temple_blocks": (1, 115), "castanets": (8, 115), "concert_bd": (8, 116),
}

# GM percussion keys
PERC = {"kick": 36, "bd": 35, "rim": 37, "snare": 38, "clap": 39, "snare2": 40, "tom_lo": 41, "hat": 42,
        "tom_lo2": 43, "hat_pedal": 44, "tom_mid": 45, "hat_open": 46, "tom_mid2": 47, "tom_hi": 48, "crash": 49,
        "tom_hi2": 50, "ride": 51, "china": 52, "ride_bell": 53, "tamb": 54, "splash": 55, "cowbell": 56,
        "crash2": 57, "vibraslap": 58, "ride2": 59, "bongo_hi": 60, "bongo_lo": 61, "conga_mute": 62,
        "conga_hi": 63, "conga_lo": 64, "timbale_hi": 65, "timbale_lo": 66, "agogo_hi": 67, "agogo_lo": 68,
        "cabasa": 69, "maracas": 70, "whistle_s": 71, "whistle_l": 72, "guiro_s": 73, "guiro_l": 74,
        "claves": 75, "wood_hi": 76, "wood_lo": 77, "cuica_m": 78, "cuica_o": 79, "tri_mute": 80, "tri": 81,
        "shaker": 82, "jingle": 83, "chimes": 84, "castanet": 85, "surdo_m": 86, "surdo_o": 87}


@dataclass
class Part:
    name: str
    inst: str = "piano"
    pan: float = 0.0
    gain_db: float = 0.0
    send: float = 0.25           # reverb send (0..1)
    eq: tuple = ()               # dsp.eq bands applied to the stem
    human_ms: float = 10.0       # timing jitter (std dev, ms)
    human_vel: float = 5.0       # velocity jitter (std dev)
    late_ms: float = 0.0         # constant lag (pads sit a little behind)
    synth: object = None         # optional python synth fn(pitch, seconds, vel) -> mono array
    width: float = 0.0           # Haas widening for synth parts
    drum: bool = False
    notes: list = field(default_factory=list)
    ccs: list = field(default_factory=list)       # (beat, cc, value)
    bends: list = field(default_factory=list)     # (beat, value -8192..8191)
    transpose_oct: int = 0

    def add(self, notes, at=0.0, semis=0, vel=0):
        for n in notes:
            self.notes.append(n.shifted(at, semis, vel))
        return self

    def cc(self, beat, num, val):
        self.ccs.append((beat, num, int(max(0, min(127, val)))))

    def ramp(self, b0, b1, v0, v1, num=11, steps=None):
        steps = steps or max(2, int((b1 - b0) * 4))
        for i in range(steps + 1):
            k = i / steps
            self.cc(b0 + (b1 - b0) * k, num, v0 + (v1 - v0) * k)

    def hit(self, beat, key, vel=80, dur=0.25):
        k = PERC[key] if isinstance(key, str) else key
        self.notes.append(Note(beat, dur, k, vel, 1.0))


class Song:
    def __init__(self, name, bpm, beats_per_bar=4, swing=0.0):
        self.name = name
        self.tempo = [(0.0, float(bpm))]   # piecewise-constant (beat, bpm)
        self.bpb = beats_per_bar
        self.swing = swing                 # 0..1 pushes off-beat eighths late (0.33 = triplet swing)
        self.parts = []
        self.reverb = dict(dur=2.6, predelay=0.025, damp_hi=0.45, bright=7500, key="hall")
        self.reverb_wet = 1.0
        self.master_eq = (("hp", 28), ("peak", 280, -1.0, 0.8), ("highshelf", 9000, 1.0))
        self.comp = dict(thresh_db=-20, ratio=1.8, attack=0.03, release=0.3)
        self.lufs = -16.0
        self.ceiling = -1.0

    # ---------------------------------------------------------------- time
    def set_tempo(self, beat, bpm):
        self.tempo = [x for x in self.tempo if x[0] < beat] + [(beat, float(bpm))]
        self.tempo.sort()

    def rit(self, b0, b1, bpm0, bpm1, steps=16):
        for i in range(steps):
            k = i / steps
            self.set_tempo(b0 + (b1 - b0) * k, bpm0 + (bpm1 - bpm0) * k)
        self.set_tempo(b1, bpm1)

    def sec(self, beat):
        s = 0.0
        tm = self.tempo
        for i, (b, bpm) in enumerate(tm):
            nb = tm[i + 1][0] if i + 1 < len(tm) else math.inf
            if beat <= b:
                break
            s += (min(beat, nb) - b) * 60.0 / bpm
        return s

    def swung(self, beat):
        if not self.swing:
            return beat
        whole, frac = divmod(beat, 1.0)
        if abs(frac - 0.5) < 1e-6:
            return whole + 0.5 + self.swing * 0.5 * 0.5
        return beat

    def bars(self, n):
        return n * self.bpb

    def part(self, name, inst="piano", **kw):
        p = Part(name, inst, **kw)
        if inst in ("drums", "orch_kit", "brush_kit", "room_kit"):
            p.drum = True
        self.parts.append(p)
        return p

    # ---------------------------------------------------------------- MIDI
    def _events(self, p):
        r = np.random.default_rng(zlib.crc32((self.name + p.name).encode()))
        ev = []
        for n in p.notes:
            b0 = self.swung(n.beat)
            jit = r.normal(0, p.human_ms / 1000.0) if p.human_ms else 0.0
            jit = max(-0.03, min(0.03, jit))
            t0 = self.sec(b0) + jit + p.late_ms / 1000.0
            t1 = self.sec(self.swung(n.beat) + n.dur * n.gate) + jit * 0.5 + p.late_ms / 1000.0
            if n.gate >= 1.0:
                t1 += 0.01
            t0 = max(0.0, t0)
            t1 = max(t0 + 0.02, t1)
            v = int(round(n.vel + r.normal(0, p.human_vel))) if p.human_vel else n.vel
            v = max(1, min(127, v))
            ev.append((t0, 2, n.pitch, v, t1))
        return ev

    def write_midi(self, p, path, end_sec):
        mf = mido.MidiFile(type=0, ticks_per_beat=960)
        tr = mido.MidiTrack()
        mf.tracks.append(tr)
        ch = 9 if p.drum else 0
        bank, prog = GM[p.inst]
        msgs = [(0, mido.MetaMessage("set_tempo", tempo=500000))]
        if not p.drum:
            msgs += [(0, mido.Message("control_change", channel=ch, control=0, value=bank)),
                     (0, mido.Message("control_change", channel=ch, control=32, value=0))]
        msgs += [(0, mido.Message("program_change", channel=ch, program=prog)),
                 (0, mido.Message("control_change", channel=ch, control=7, value=110)),
                 (0, mido.Message("control_change", channel=ch, control=10, value=int(64 + p.pan * 63))),
                 (0, mido.Message("control_change", channel=ch, control=11, value=127)),
                 (0, mido.Message("control_change", channel=ch, control=91, value=0)),
                 (0, mido.Message("control_change", channel=ch, control=93, value=0))]
        ccs = sorted(p.ccs)
        if ccs and ccs[0][0] <= 0:
            pass
        for b, num, val in ccs:
            msgs.append((int(self.sec(b) * TPS), mido.Message("control_change", channel=ch, control=num, value=val)))
        for b, val in sorted(p.bends):
            msgs.append((int(self.sec(b) * TPS), mido.Message("pitchwheel", channel=ch, pitch=int(val))))
        for t0, _, pitch, v, t1 in self._events(p):
            msgs.append((int(t0 * TPS), mido.Message("note_on", channel=ch, note=pitch, velocity=v)))
            msgs.append((int(t1 * TPS) - 1, mido.Message("note_off", channel=ch, note=pitch, velocity=0)))
        # note-offs before note-ons at the same tick
        msgs.sort(key=lambda m: (m[0], 0 if m[1].type == "note_off" else (1 if m[1].type != "note_on" else 2)))
        last = 0
        for tick, m in msgs:
            tick = max(tick, last)
            tr.append(m.copy(time=tick - last))
            last = tick
        endt = int(end_sec * TPS)
        tr.append(mido.Message("control_change", channel=ch, control=110, value=0, time=max(0, endt - last)))
        tr.append(mido.MetaMessage("end_of_track", time=0))
        mf.save(path)

    # ---------------------------------------------------------------- render
    def _render_part(self, p, end_sec):
        os.makedirs(CACHE, exist_ok=True)
        if p.synth is not None:
            out = np.zeros(dsp.n_of(end_sec) + SR)
            for t0, _, pitch, v, t1 in self._events(p):
                x = p.synth(pitch, t1 - t0, v)
                i = dsp.n_of(t0)
                e = min(len(out), i + len(x))
                out[i:e] += x[:e - i]
            st = dsp.widen(out, p.width) if p.width else dsp.to_stereo(out)
            return dsp.pan(st, p.pan) if p.pan else st
        tmp_mid = os.path.join(CACHE, f"{self.name}__{p.name}.mid")
        self.write_midi(p, tmp_mid, end_sec)
        h = hashlib.sha1(open(tmp_mid, "rb").read() + p.inst.encode()).hexdigest()[:16]
        cached = os.path.join(CACHE, f"{self.name}__{p.name}__{h}.flac")
        if not os.path.exists(cached):
            for old in os.listdir(CACHE):
                if old.startswith(f"{self.name}__{p.name}__") and old.endswith((".wav", ".flac")):
                    os.unlink(os.path.join(CACHE, old))
            wav = cached[:-5] + ".wav"
            subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.5", "-r", str(SR), "-O", "float", "-T", "wav",
                            "-o", "synth.reverb.active=0", "-o", "synth.chorus.active=0",
                            "-o", "synth.polyphony=1024", "-F", wav, SF2, tmp_mid],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            y, _ = sf.read(wav, dtype="float64", always_2d=True)
            # cache as 24-bit FLAC (gain 0.5 in FluidSynth keeps stems well below full scale)
            sf.write(cached, np.clip(y, -1, 1), SR, subtype="PCM_24")
            os.unlink(wav)
        x, sr = sf.read(cached, dtype="float64", always_2d=True)
        assert sr == SR
        return x

    def render(self, loop_beats=None, tail=4.0, length_beats=None, master=True, trim_db=-66, fadeout=0.25):
        """Render to stereo. loop_beats: wrap everything after that point back onto the start."""
        total_beats = length_beats or max(n.beat + n.dur for p in self.parts for n in p.notes)
        end_sec = self.sec(loop_beats if loop_beats else total_beats) + tail
        with ThreadPoolExecutor(max_workers=16) as ex:
            stems = list(ex.map(lambda p: self._render_part(p, end_sec), self.parts))
        for p, st in zip(self.parts, stems):
            if p.notes and np.max(np.abs(st)) < 1e-4:
                print(f"WARNING [{self.name}] part {p.name!r} ({p.inst}) rendered silent: check the preset's key range")
        n = max(len(s) for s in stems)
        n = max(n, dsp.n_of(end_sec))
        dry = np.zeros((n, 2))
        bus = np.zeros((n, 2))
        for p, s in zip(self.parts, stems):
            s = dsp.eq(s, *p.eq) if p.eq else s
            s = s * dsp.undb(p.gain_db)
            dry[:len(s)] += s
            if p.send:
                bus[:len(s)] += s * p.send
        wet = dsp.convolve(bus, dsp.make_ir(**self.reverb)) * 0.5 * self.reverb_wet
        out = np.zeros((max(len(wet), n), 2))
        out[:n] += dry
        out[:len(wet)] += wet
        self.stems = dict(zip([p.name for p in self.parts], stems))
        if loop_beats:
            L = dsp.n_of(self.sec(loop_beats))
            out = dsp.wrap_tail(out, L)
            # start the file 20 ms before the downbeat so the seam never sits on a note attack
            out = np.roll(out, dsp.n_of(0.02), axis=0)
            if master:
                out = dsp.circular(self._master, out, pre=min(len(out), dsp.n_of(12)))
                out = self._loudness_and_limit(out, loop=True)
        else:
            out = dsp.trim_tail(out, trim_db, fadeout=fadeout)
            if master:
                out = self._master(out)
                out = self._loudness_and_limit(out, loop=False)
        return out

    def _master(self, x):
        x = dsp.eq(x, *self.master_eq)
        if self.comp:
            x = dsp.compress(x, **self.comp)
        return x

    def _loudness_and_limit(self, x, loop):
        for _ in range(3):
            x = dsp.to_lufs(x, self.lufs)
            if loop:
                y = dsp.circular(lambda z: dsp.limiter(z, self.ceiling), x, pre=dsp.n_of(1.0))
            else:
                y = dsp.limiter(x, self.ceiling)
            if abs(dsp.lufs(y) - self.lufs) < 0.3:
                return y
            x = y
        return y


def out_path(kind, name):
    return os.path.join(ROOT, "Assets", "Game", "Audio", kind, name + ".ogg")
