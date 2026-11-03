"""Build one character: blender -b -P ArtSource/characters/build_character.py -- <Id> [--stage geo|full] [--noanim]"""
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import pipeline as PL  # noqa: E402
import char_core as C  # noqa: E402

args = C.args_after_dashes()
cid = args[0]
stage = args[args.index("--stage") + 1] if "--stage" in args else "full"
mod = importlib.import_module({"Wren": "wren"}.get(cid, cid.lower()))
t0 = time.time()
if hasattr(mod, "main"):
    mod.main(stage, args)
elif getattr(mod, "KIND", "") == "creature":
    import creature_build
    creature_build.build_creature(mod, cid, stage, args)
else:
    import humanoid_build
    humanoid_build.build_humanoid(mod, cid, stage, args)
PL.log("done", cid, f"{time.time() - t0:.1f}s")
