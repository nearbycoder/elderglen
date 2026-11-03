"""Listen-check the generated audio numerically.

    .venv/bin/python Tools/audio/check_audio.py [--png] [glob ...]     # default: all of Assets/Game/Audio

For each .ogg: duration, channels, sample rate, peak / true peak, integrated loudness (EBU R128),
DC offset, clipped samples, and for loops the seam continuity (decoded last sample -> first sample
step compared to the file's typical step, plus the RMS just before vs just after the seam).
--png writes waveform + spectrogram images to Tools/audio/_build/png/<name>.png.
Writes a machine-readable summary to Tools/audio/_build/check.tsv.
"""
import glob
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import dsp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
AUDIO = os.path.join(ROOT, "Assets", "Game", "Audio")
LOOPS = ("Music", "Ambience")
JINGLE_PREFIX = ("jingle_", "pipe_note_", "song_")
# SFX whose design is a cloud of deliberate tiny transients (lock clicks, sparks, twig knocks, grit):
# the click detector would flag them, so it is skipped for these.
DESIGNED_TRANSIENTS = {"door_unlock", "sword_hit_stone", "twigling_rattle", "step_stone", "bars_open", "chest_big_open",
                       "torch_ignite"}


def decode(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le", "-"],
                         capture_output=True, check=True).stdout
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=channels,sample_rate", "-of", "csv=p=0", path],
                          capture_output=True, text=True, check=True).stdout.strip().split(",")
    sr, ch = int(info[0]), int(info[1])
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64).reshape(-1, ch)
    return x, sr, ch


def is_loop(path):
    name = os.path.basename(path)
    kind = os.path.basename(os.path.dirname(path))
    if kind in LOOPS and not name.startswith(JINGLE_PREFIX):
        return True
    return name.endswith("_loop.ogg")


def click_count(x):
    """Count isolated broadband spikes in quiet passages (likely truncation clicks)."""
    from scipy.ndimage import median_filter
    m = x.mean(axis=1)
    hp = dsp.highpass(m, 7000, 4)
    fr = dsp.n_of(0.002)
    nfr = len(m) // fr
    if nfr < 60:
        return 0
    hpr = np.sqrt(np.mean(hp[:nfr * fr].reshape(nfr, fr) ** 2, axis=1)) + 1e-9
    full = np.sqrt(np.mean(m[:nfr * fr].reshape(nfr, fr) ** 2, axis=1)) + 1e-9
    med = median_filter(hpr, size=41) + 1e-9
    quiet = median_filter(full, size=41) < dsp.undb(-42)
    spikes = (hpr / med > 12) & quiet & (hpr > dsp.undb(-75))
    return int(np.sum(spikes[25:]))


def png(path, x, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    m = x.mean(axis=1)
    fig, ax = plt.subplots(2, 1, figsize=(14, 6), sharex=True, gridspec_kw={"height_ratios": [1, 2]})
    tt = np.arange(len(m)) / dsp.SR
    step = max(1, len(m) // 6000)
    ax[0].fill_between(tt[::step], x[::step, 0].clip(-1, 1), alpha=0.6, lw=0)
    if x.shape[1] > 1:
        ax[0].fill_between(tt[::step], -np.abs(x[::step, 1]).clip(0, 1), alpha=0.4, lw=0)
    ax[0].set_ylim(-1, 1)
    ax[0].set_title(os.path.basename(path))
    ax[1].specgram(m + 1e-9, NFFT=2048, Fs=dsp.SR, noverlap=1536, cmap="magma", vmin=-130, vmax=-20)
    ax[1].set_yscale("symlog", linthresh=500)
    ax[1].set_ylim(30, 20000)
    fig.tight_layout()
    fig.savefig(out, dpi=70)
    plt.close(fig)


def main(argv):
    want_png = "--png" in argv
    pats = [a for a in argv if not a.startswith("--")]
    files = []
    for p in pats or ["*"]:
        files += glob.glob(os.path.join(AUDIO, "**", p if p.endswith(".ogg") else p + ".ogg"), recursive=True)
    files = sorted(set(files))
    rows = []
    bad = 0
    for f in files:
        x, sr, ch = decode(f)
        dur = len(x) / sr
        peak = dsp.db(np.max(np.abs(x)))
        tp = dsp.true_peak_db(x)
        lu = dsp.lufs(x)
        dc = float(np.max(np.abs(x.mean(axis=0))))
        clip = int(np.sum(np.abs(x) >= 0.9999))
        notes = []
        loop = is_loop(f)
        seam_ratio = 0.0
        if loop:
            seam, typ = dsp.loop_seam_jump(x)
            seam_ratio = seam / (typ + 1e-9)
            w = dsp.n_of(0.05)
            r_end = np.sqrt(np.mean(x[-w:] ** 2))
            r_start = np.sqrt(np.mean(x[:w] ** 2))
            lvl_jump = abs(dsp.db(r_end + 1e-9) - dsp.db(r_start + 1e-9))
            if seam_ratio > 1.0:
                notes.append(f"SEAM step {seam_ratio:.2f}x")
            if lvl_jump > 6 and "Ambience" in f:
                notes.append(f"SEAM level {lvl_jump:.1f} dB")
        else:
            head = np.max(np.abs(x[:16]))
            if head > 0.05:
                notes.append(f"starts hot {head:.2f}")
            if np.max(np.abs(x[-16:])) > 0.01:
                notes.append("ends abruptly")
        base = os.path.basename(f)[:-4].rstrip("0123456789").rstrip("_")
        clicks = 0 if base in DESIGNED_TRANSIENTS else click_count(x)
        if clicks:
            notes.append(f"clicks? {clicks}")
        if sr != 48000:
            notes.append(f"SR {sr}")
        if tp > -0.5:
            notes.append("TRUE PEAK")
        if dc > 0.005:
            notes.append(f"DC {dc:.3f}")
        if clip:
            notes.append(f"CLIP {clip}")
        bad += bool(notes)
        rel = os.path.relpath(f, AUDIO)
        rows.append((rel, f"{dur:.2f}", ch, "loop" if loop else "-", f"{peak:.1f}", f"{tp:.1f}", f"{lu:.1f}", f"{seam_ratio:.2f}",
                     "; ".join(notes)))
        if want_png:
            out = os.path.join(HERE, "_build", "png", rel.replace("/", "__").replace(".ogg", ".png"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            png(f, x, out)
    hdr = ("file", "sec", "ch", "loop", "peak", "dBTP", "LUFS", "seam", "issues")
    w = [max(len(str(r[i])) for r in rows + [hdr]) for i in range(len(hdr))]
    for r in [hdr] + rows:
        print("  ".join(str(c).ljust(w[i]) for i, c in enumerate(r)))
    os.makedirs(os.path.join(HERE, "_build"), exist_ok=True)
    with open(os.path.join(HERE, "_build", "check.tsv"), "w") as fh:
        for r in [hdr] + rows:
            fh.write("\t".join(map(str, r)) + "\n")
    print(f"\n{len(rows)} files, {bad} with issues")


if __name__ == "__main__":
    main(sys.argv[1:])
