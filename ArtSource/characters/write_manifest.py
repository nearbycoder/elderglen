"""Rebuild ArtSource/materials/characters.json from the baked textures (deterministic, safe to run
any time; builds also update it incrementally). Plain Python, no Blender needed:

    python3 ArtSource/characters/write_manifest.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TEX = os.path.join(REPO, "Assets", "Game", "Art", "Textures", "characters")
OUT = os.path.join(REPO, "ArtSource", "materials", "characters.json")

HUMANOIDS = {"Wren", "Ysolde", "Tamsin", "Pell", "Kit", "Bram", "Lia"}
ENEMIES = {"Snapvine", "Podspitter", "Duskwing", "Twigling", "Thornling", "Barkknight", "Gorrath"}
GLOW = {  # emissive second materials: id -> (emission colour, strength)
    "Podspitter": ("#ffa020", 4.0), "Duskwing": ("#d8ff40", 5.0), "Twigling": ("#a0ff40", 5.0),
    "Thornling": ("#ff9a20", 5.0), "Barkknight": ("#ffc840", 5.0), "Gorrath": ("#ff9418", 6.0),
    "YsoldeStaff": ("#b8ff70", 3.0),
}
SMOOTH = {"Wayblade": 0.55, "BramAxe": 0.45}


def rel(p):
    return os.path.relpath(p, REPO).replace(os.sep, "/")


def entry(shader, albedo, mask=None, smoothness=0.35, emission="#000000", strength=0.0, double=False, clip=0.0, normal=None):
    e = {"shader": shader, "color": "#ffffff", "albedo": rel(albedo)}
    if normal:
        e["normal"] = rel(normal)
    if mask:
        e["mask"] = rel(mask)
    e.update({"smoothness": smoothness, "metallic": 0.0, "emission": emission, "emissionStrength": strength,
              "doubleSided": double, "alphaClip": clip, "tiling": [1, 1]})
    return e


def main():
    data = {}
    for fn in sorted(os.listdir(TEX)):
        if not fn.endswith("_albedo.png"):
            continue
        cid = fn[2:-len("_albedo.png")]
        alb = os.path.join(TEX, fn)
        mask = os.path.join(TEX, f"T_{cid}_mask.png")
        mask = mask if os.path.exists(mask) else None
        if cid == "FenWings":
            data["M_FenWings"] = entry("cutout", alb, None, 0.4, "#fff4dc", 0.6, True, 0.4)
            continue
        shader = "character" if cid in HUMANOIDS else "lit"
        nrm = os.path.join(TEX, f"T_{cid}_normal.png")
        nrm = nrm if os.path.exists(nrm) else None
        data[f"M_{cid}"] = entry(shader, alb, mask, SMOOTH.get(cid, 0.35 if cid in HUMANOIDS else 0.3), normal=nrm)
        if cid in GLOW:
            col, s = GLOW[cid]
            data[f"M_{cid}_Glow"] = entry("emissive", alb, None, 0.6, col, s)
    with open(OUT, "w") as f:
        json.dump(dict(sorted(data.items())), f, indent=2)
        f.write("\n")
    print("wrote", OUT, len(data), "materials")


if __name__ == "__main__":
    main()
