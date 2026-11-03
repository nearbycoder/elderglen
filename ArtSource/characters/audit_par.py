#!/usr/bin/env python3
"""Run anim_audit.py for one character split over several Blender processes, print a merged report.

    python3 ArtSource/characters/audit_par.py Wren [-j 8] [--rebuild] [--clips a,b] [extra anim_audit args]
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CLIPS = {
    "Wren": "idle,idle_alert,walk,run,walk_back,strafe_left,strafe_right,roll,jump,fall,land,backflip,sidehop_left,sidehop_right,"
            "slash_1,slash_2,slash_3,thrust,jump_attack,spin_charge,spin_attack,shield_hold,shield_walk,shield_hit,hurt,knockback,die,"
            "push,pull,climb_up,hang,ladder_climb,open_chest,item_get,talk,play_pipe,aim,throw,swim,sheathe,draw,crouch,sit,wave",
    "Ysolde": "idle,idle_2,talk,walk,wave,staff_idle", "Tamsin": "idle,idle_2,talk,walk,wave,play_pipe",
    "Pell": "idle,idle_2,talk,walk,wave,wipe_counter", "Kit": "idle,idle_2,talk,walk,wave,swing_practice",
    "Bram": "idle,idle_2,talk,walk,wave,chop", "Lia": "idle,idle_2,talk,walk,wave,sweep",
    "Twigling": "idle,move,attack,hurt,die,rise", "Barkknight": "idle,move,attack,hurt,die,block,heavy_attack,stagger",
    "Snapvine": "idle,move,attack,hurt,die,lunge,recoil", "Podspitter": "idle,move,attack,hurt,die,hide,popup,spit",
    "Duskwing": "idle,move,attack,hurt,die,fly,swoop", "Thornling": "idle,move,attack,hurt,die",
    "Gorrath": "idle,move,attack,hurt,die,ceiling_idle,drop,stunned,roar,summon",
}


def main():
    a = sys.argv[1:]
    cid = a.pop(0)
    j = 8
    if "-j" in a:
        i = a.index("-j")
        j = int(a[i + 1])
        del a[i:i + 2]
    clips = CLIPS[cid].split(",")
    if "--clips" in a:
        i = a.index("--clips")
        clips = a[i + 1].split(",")
        del a[i:i + 2]
    j = max(1, min(j, len(clips)))
    chunks = [clips[i::j] for i in range(j)]
    blend = os.path.join(REPO, "ArtSource", "_renders", "characters", f"{cid}_debug.blend")
    if "--rebuild-all" in a:
        a.remove("--rebuild-all")
        subprocess.run(["blender", "-b", blend, "-P", os.path.join(HERE, "anim_audit.py"), "--", cid, "--rebuild-all", "--save", "--no-audit"],
                       cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    tagged = None
    if "--sheet" in a:
        i = a.index("--sheet")
        tagged = a[i + 1]
        del a[i:i + 2]
    tmp = tempfile.mkdtemp()
    procs = []
    for k, ch in enumerate(chunks):
        js = os.path.join(tmp, f"{k}.json")
        cmd = ["blender", "-b", blend, "-P", os.path.join(HERE, "anim_audit.py"), "--", cid, "--clips", ",".join(ch), "--json", js] + a
        if tagged:
            cmd += ["--sheet", f"{tagged}{k}"]
        procs.append((subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=REPO,
                                       env=dict(os.environ, OMP_NUM_THREADS="2")), js))
    report = {}
    for p, js in procs:
        out, _ = p.communicate()
        for line in out.splitlines():
            if "Error" in line or "Traceback" in line:
                print(line)
        if os.path.exists(js):
            report.update(json.load(open(js)))
    total = 0
    for name in clips:
        rep = report.get(name, {})
        sc = sum(v[0] for v in rep.values())
        total += sc
        print(f"AUDIT clip {name:14s} score {sc:5d}")
        for k, v in sorted(rep.items(), key=lambda kv: -kv[1][0])[:6]:
            print(f"AUDIT     {v[0]:3d}mm @f{v[1]:<3d} ({v[2]:3d} tris) {k}")
    print("AUDIT TOTAL", cid, total)
    if tagged:
        rd = os.path.join(REPO, "ArtSource", "_renders", "characters")
        subprocess.run(["blender", "-b", "-P", os.path.join(HERE, "montage.py"), "--", os.path.join(rd, f"{cid}_clips_{tagged}.png")]
                       + [os.path.join(rd, f"{cid}_clips_{tagged}{k}.png") for k in range(len(chunks))],
                       cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = os.path.join(REPO, "ArtSource", "_renders", "characters", f"audit_{cid}.json")
    json.dump(report, open(out, "w"), indent=1)


main()
