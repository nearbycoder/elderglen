"""Score sanity checks: piano-roll PNG per song and a report of harsh clashes (minor seconds,
major sevenths and minor ninths between sustained notes of different parts on strong beats)."""
import os

import numpy as np


def clashes(song, grid=0.5, min_overlap=0.25, ignore=()):
    """Return [(beat, part_a, pitch_a, part_b, pitch_b)] for semitone-class clashes sounding together
    on grid points, where both notes are held for at least min_overlap beats around that point."""
    parts = [p for p in song.parts if not p.drum and p.name not in ignore]
    end = max(n.beat + n.dur for p in parts for n in p.notes)
    out = []
    b = 0.0
    while b < end:
        sounding = []
        for p in parts:
            for n in p.notes:
                s, e = n.beat, n.beat + n.dur * min(1.0, n.gate)
                if s <= b < e and (e - b) >= min_overlap and (b - s) >= 0 and (s == b or b - s < 4):
                    sounding.append((p.name, n.pitch, s == b))
        for i in range(len(sounding)):
            for j in range(i + 1, len(sounding)):
                pa, ma, sa = sounding[i]
                pb, mb, sb = sounding[j]
                if pa == pb:
                    continue
                iv = abs(ma - mb)
                if iv in (1, 11, 13, 23, 25) and (sa or sb):
                    out.append((b, pa, ma, pb, mb))
        b += grid
    return out


def report(song, limit=40, **kw):
    cl = clashes(song, **kw)
    names = "C C# D Eb E F F# G Ab A Bb B".split()

    def nm(m):
        return f"{names[m % 12]}{m // 12 - 1}"
    bar = song.bpb
    lines = [f"  bar {int(b // bar) + 1:3d} beat {b % bar + 1:4.1f}: {pa} {nm(ma)} vs {pb} {nm(mb)}" for b, pa, ma, pb, mb in cl]
    print(f"[{song.name}] {len(cl)} semitone clashes on note onsets")
    for ln in lines[:limit]:
        print(ln)
    return cl


def piano_roll(song, path, beats=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    parts = [p for p in song.parts if not p.drum and p.notes]
    end = beats or max(n.beat + n.dur for p in parts for n in p.notes)
    fig, ax = plt.subplots(figsize=(min(60, 6 + end / 6), 9))
    cmap = plt.get_cmap("tab20")
    for i, p in enumerate(parts):
        for n in p.notes:
            ax.add_patch(plt.Rectangle((n.beat, n.pitch - 0.4), n.dur * n.gate, 0.8, color=cmap(i % 20),
                                       alpha=min(1.0, 0.35 + 0.6 * n.vel / 127)))
        ax.plot([], [], color=cmap(i % 20), lw=6, label=p.name)
    lo = min(n.pitch for p in parts for n in p.notes)
    hi = max(n.pitch for p in parts for n in p.notes)
    ax.set_xlim(0, end)
    ax.set_ylim(lo - 2, hi + 2)
    for b in np.arange(0, end, song.bpb):
        ax.axvline(b, color="k", lw=0.3, alpha=0.4)
    for m in range(lo - lo % 12, hi + 2, 12):
        ax.axhline(m, color="r", lw=0.3, alpha=0.4)
    ax.legend(loc="upper right", fontsize=7, ncol=2)
    ax.set_title(song.name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=60)
    plt.close(fig)
