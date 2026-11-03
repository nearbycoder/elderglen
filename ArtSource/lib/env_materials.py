"""Material registry for the environment workstream (single source of truth).

Every material used by an environment FBX is defined here. `write_manifest()` writes
ArtSource/materials/environment.json in the DESIGN.md 3.4 format; Blender preview materials are
built from the same data (env_core.get_material) so renders match what Unity will build.

`metres` = real-world size of one texture tile; the generators scale UVs by 1/metres so every
manifest entry keeps tiling [1, 1].  `uv: "atlas"` materials use explicit card UVs instead.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX_ENV = "Assets/Game/Art/Textures/env"
TEX_TER = "Assets/Game/Art/Textures/terrain"


def _t(name, domain=TEX_ENV):
    return {"albedo": f"{domain}/T_{name}_albedo.png", "normal": f"{domain}/T_{name}_normal.png",
            "mask": f"{domain}/T_{name}_mask.png"}


def M(shader="lit", tex=None, domain=TEX_ENV, color="#ffffff", smoothness=0.25, metallic=0.0,
      emission="#000000", emissionStrength=0.0, doubleSided=False, alphaClip=0.0, metres=1.0, notes=None):
    d = {"shader": shader, "color": color}
    if tex:
        d.update(_t(tex, domain))
    else:
        d["albedo"] = f"{TEX_ENV}/T_White_albedo.png"   # colour-only materials
    d.update({"smoothness": smoothness, "metallic": metallic, "emission": emission,
              "emissionStrength": emissionStrength, "doubleSided": doubleSided, "alphaClip": alphaClip,
              "tiling": [1, 1]})
    meta = {"metres": metres}
    if notes:
        meta["notes"] = notes
    return d, meta


def F(tex, color="#ffffff", smooth=0.3):
    return M("foliage", tex, smoothness=smooth, doubleSided=True, alphaClip=0.5, color=color, metres=0)


MATERIALS = {
    # --- bark / wood --------------------------------------------------------------------------
    "M_BarkOak": M(tex="BarkOak", smoothness=0.2, metres=1.6),
    "M_BarkAncient": M(tex="BarkAncient", color="#f4eee0", smoothness=0.2, metres=2.4,
                       notes="giant ancient trees / village stump houses: 2048^2 bark over 2.4 m (reads at 2-5 m)"),
    "M_BarkBirch": M(tex="BarkBirch", smoothness=0.3, metres=1.4),
    "M_BarkPine": M(tex="BarkPine", smoothness=0.2, metres=1.4),
    "M_RootBark": M(tex="RootBark", smoothness=0.25, metres=1.6),
    "M_EndGrain": M(tex="EndGrain", color="#e8e0d4", smoothness=0.2, metres=0, notes="planar 0..1 UVs per cut face"),
    "M_Wood": M(tex="Wood", smoothness=0.25, metres=1.5),
    "M_WoodDark": M(tex="Wood", color="#8c7e70", smoothness=0.25, metres=1.5),
    "M_WoodRed": M(tex="Wood", color="#c87860", smoothness=0.3, metres=1.5, notes="painted doors/shutters"),
    "M_WoodGreen": M(tex="Wood", color="#8aa880", smoothness=0.3, metres=1.5),
    "M_WoodBlue": M(tex="Wood", color="#8aa0b8", smoothness=0.3, metres=1.5),
    # --- stone --------------------------------------------------------------------------------
    "M_Stone": M(tex="StoneCarved", smoothness=0.2, metres=2.0, notes="worked stone: statues, pillars, arches"),
    "M_StoneWarm": M(tex="StoneCarved", color="#f2e6d2", smoothness=0.2, metres=2.0),
    "M_StoneBlocks": M(tex="StoneBlocks", smoothness=0.2, metres=2.0, notes="masonry walls, 0.4 m courses"),
    "M_StoneFloor": M(tex="StoneFloor", smoothness=0.25, metres=2.0),
    "M_Cobble": M(tex="TerrainCobble", domain=TEX_TER, smoothness=0.25, metres=3.0),
    "M_Rock": M(tex="TerrainRock", domain=TEX_TER, smoothness=0.2, metres=6.0, notes="natural rock / cliffs"),
    "M_Moss": M(tex="Moss", smoothness=0.1, metres=1.5),
    "M_Plaster": M(tex="Plaster", smoothness=0.1, metres=2.0),
    "M_Shingles": M(tex="Shingles", smoothness=0.15, metres=1.2),
    "M_Thatch": M(tex="Thatch", smoothness=0.1, metres=1.2),
    "M_Clay": M(tex="Clay", smoothness=0.25, metres=0.8),
    "M_ClayDark": M(tex="Clay", color="#9a8a80", smoothness=0.25, metres=0.8),
    "M_Rope": M(tex="Rope", smoothness=0.1, metres=0.3),
    "M_Cloth": M(tex="Cloth", smoothness=0.08, metres=1.0, doubleSided=True),
    "M_ClothRed": M(tex="Cloth", color="#c0503c", smoothness=0.08, metres=1.0, doubleSided=True),
    "M_ClothBlue": M(tex="Cloth", color="#5878b0", smoothness=0.08, metres=1.0, doubleSided=True),
    "M_ClothYellow": M(tex="Cloth", color="#e0b048", smoothness=0.08, metres=1.0, doubleSided=True),
    "M_ClothGreen": M(tex="Cloth", color="#6a9a50", smoothness=0.08, metres=1.0, doubleSided=True),
    "M_Leather": M(tex="Leather", smoothness=0.3, metres=0.5),
    "M_Parchment": M(tex="Parchment", smoothness=0.1, metres=0.6),
    "M_Iron": M(tex="Iron", smoothness=0.45, metallic=1.0, metres=1.0,
                notes="metallic comes from mask R (rust is non-metal)"),
    "M_Gold": M(tex="Gold", smoothness=0.7, metallic=1.0, metres=0.5),
    "M_Mushroom": M(tex="Plaster", color="#e8dcc4", smoothness=0.3, metres=0.5),
    "M_MushroomRed": M(tex="Plaster", color="#d0503a", smoothness=0.45, metres=0.4),
    "M_MushroomBrown": M(tex="Plaster", color="#a87048", smoothness=0.35, metres=0.4),
    "M_MushroomGlow": M("emissive", tex="Plaster", color="#8ae0d0", emission="#40e8c8", emissionStrength=1.2, metres=0.4,
                        notes="glowing cave mushrooms (Rootdeep Hollow)"),
    "M_LilyPad": M(tex="Plaster", color="#5e9a3a", smoothness=0.55, metres=0.5),
    # --- emissive / special -------------------------------------------------------------------
    "M_WindowGlow": M("emissive", color="#4a3018", emission="#ffb860", emissionStrength=1.2, smoothness=0.6,
                      notes="warm lit window panes"),
    "M_Flame": M("emissive", color="#ffb040", emission="#ffa040", emissionStrength=4.0, notes="flame cores"),
    "M_RuneGlow": M("emissive", color="#60e0b0", emission="#5effc0", emissionStrength=2.5),
    "M_EyeAmber": M("emissive", color="#ffb030", emission="#ff9a20", emissionStrength=2.5),
    "M_SpiritGlow": M("emissive", color="#b8ffd8", emission="#9affd0", emissionStrength=1.5,
                      notes="Warden eyes / sigils"),
    "M_GlimmerGreen": M(color="#3cdc5a", smoothness=0.92, emission="#2cc84a", emissionStrength=0.6),
    "M_GlimmerBlue": M(color="#3c7cf0", smoothness=0.92, emission="#2c64e8", emissionStrength=0.6),
    "M_GlimmerRed": M(color="#e83c3c", smoothness=0.92, emission="#e02828", emissionStrength=0.6),
    "M_GlimmerViolet": M(color="#a84ce8", smoothness=0.92, emission="#9038e0", emissionStrength=0.6),
    "M_HeartRed": M(color="#e0283c", smoothness=0.8, emission="#c01830", emissionStrength=0.5),
    "M_HeartGold": M(tex="Gold", color="#fff0d0", smoothness=0.75, metallic=1.0, metres=0.5),
    # --- foliage (alpha clip, wind in vertex colour) ------------------------------------------
    "M_LeafOak": F("LeafOak"),
    "M_LeafBroad": F("LeafBroad"),
    "M_LeafBirch": F("LeafBirch"),
    "M_LeafAncient": F("LeafOak", color="#d8e8c0"),
    "M_PineNeedles": F("PineNeedles"),
    "M_Fern": F("Fern"),
    "M_GrassCards": F("GrassCards", smooth=0.2),
    "M_Flowers": F("Flowers"),
    "M_Reeds": F("Reeds", smooth=0.2),
    "M_HangingRoots": F("HangingRoots", smooth=0.2),
    "M_Vines": F("Vines"),
    "M_Cobweb": M("cutout", "Cobweb", smoothness=0.4, doubleSided=True, alphaClip=0.4, metres=0),
    # --- dressing pass (2026-11-03) ---------------------------------------------------------------
    "M_BarkDead": M(tex="BarkOak", color="#f0ebe0", smoothness=0.1, metres=1.6, notes="silvered dead wood (DeadTree_A)"),
    "M_Hay": M(tex="Hay", smoothness=0.12, metres=1.0, notes="loose golden hay / straw (Haycock_A, Cart_Hay, Beehive_Skep)"),
    "M_FarMountain": M(tex="FarRock", smoothness=0.1, metres=40.0,
                       notes="horizon mountains (Environment/Far): pale 512^2 rock detail over 40 m; rock / scree / snow are vertex colours"),
    "M_Puddle": M(color="#20262a", smoothness=0.96, notes="flat dark reflective water card (Dng_Puddle_A, the Washtub water)"),
    "M_MossPatch": M("cutout", "MossPatch", smoothness=0.1, alphaClip=0.5, metres=0,
                     notes="2x2 atlas of moss blobs for flat floor / wall moss cards (Dng_Moss_Patch_A/B)"),
    "M_BannerTorn": F("BannerTorn", smooth=0.08),
}

# tree impostors (LOD2 crossed cards): alpha-clipped, double-sided, lit WITHOUT wind -> `cutout`
IMPOSTOR_TREES = ("Tree_Oak_A", "Tree_Oak_B", "Tree_Oak_C", "Tree_Birch_A", "Tree_Field_A", "Tree_Pine_A", "Tree_Pine_B",
                  "Tree_Giant_A", "Tree_Giant_B")
for _tree in IMPOSTOR_TREES:
    MATERIALS[f"M_Impostor_{_tree}"] = M("cutout", f"Impostor_{_tree}", smoothness=0.25, doubleSided=True, alphaClip=0.5, metres=0,
                                      notes=f"LOD2 impostor of {_tree}: baked front + side views on two crossed cards; no wind")

# terrain layers (also usable as mesh materials, e.g. path strips)
for _n, _m in (("Grass", 3.0), ("FieldFlowers", 3.0), ("ForestFloor", 3.0), ("DirtPath", 3.0),
               ("Cobble", 3.0), ("Rock", 6.0), ("RiverbedSand", 2.5)):
    MATERIALS[f"M_Terrain{_n}"] = M(tex=f"Terrain{_n}", domain=TEX_TER, smoothness=0.2, metres=_m,
                                    notes=f"terrain layer; TerrainLayer.tileSize = {_m} m")

# 2x2 / 2x1 atlas cell rects in UV space (u0, v0, u1, v1), v up (Blender), cell 0 = top-left
ATLAS4 = [(0.0, 0.5, 0.5, 1.0), (0.5, 0.5, 1.0, 1.0), (0.0, 0.0, 0.5, 0.5), (0.5, 0.0, 1.0, 0.5)]
ATLAS2 = [(0.0, 0.0, 0.5, 1.0), (0.5, 0.0, 1.0, 1.0)]


def metres(name):
    return MATERIALS[name][1]["metres"]


def spec(name):
    return MATERIALS[name][0]


def write_manifest(used=None):
    """Write ArtSource/materials/environment.json. Keeps every registered material (Unity only
    builds what FBX files reference)."""
    out = {}
    for k in sorted(MATERIALS):
        out[k] = MATERIALS[k][0]
    path = os.path.join(ROOT, "ArtSource", "materials", "environment.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    return path


if __name__ == "__main__":
    print(write_manifest())
