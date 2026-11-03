# Environment art: generators

Everything in the environment workstream comes from scripts. Nothing is hand-edited. Regenerate it all with:

```bash
ArtSource/environment/build_all.sh          # ~10-15 min: textures, all FBX, previews, UI, verify, dioramas, docs
```

Or run one piece:

```bash
.venv/bin/python Tools/textures/gen_terrain.py [Grass Rock ...]      # terrain layers  -> Textures/terrain
.venv/bin/python Tools/textures/gen_env_textures.py [Wood ...]       # surfaces        -> Textures/env
.venv/bin/python Tools/textures/gen_foliage_textures.py [LeafOak ...]# alpha atlases   -> Textures/env
.venv/bin/python Tools/textures/gen_ui.py                            # hearts, icons, panels, glyphs -> Art/UI
python3 ArtSource/lib/env_materials.py                               # material manifest -> ArtSource/materials/environment.json

blender -b -P ArtSource/environment/build_<cat>.py -- [AssetId ...]  # cat: trees foliage rocks village warden field dungeon far pickups
blender -b -P ArtSource/environment/build_ui_renders.py -- [icons] [logo]
blender -b -P ArtSource/environment/verify_fbx.py                    # re-import every FBX, check the contract -> _logs/verify.md
blender -b -P ArtSource/environment/dioramas.py -- [village dungeon dungeon_ceiling warden field far]
python3 ArtSource/environment/write_progress.py                      # docs/progress/environment.md

# QA on the exported FBX (polish pass)
blender -b -P ArtSource/environment/audit_views.py -- [Category|AssetId ...]   # 6-angle sheets -> _renders/environment/_audit/
blender -b -P ArtSource/environment/lint_geometry.py -- [Category|AssetId ...] # inverted / floating / z-fight / grid limits -> _logs/lint.md
blender -b -P ArtSource/environment/closeups.py -- Cat/Id name:x,y,z:tx,ty,tz[:fov] ...  # close-up shots
blender -b -P ArtSource/environment/impostor_check.py -- [Tree ids...]       # LOD0 vs LOD2 impostor side by side -> _audit/_impostor/
```

EEVEE needs a display (`DISPLAY=:0`). Village props live in `build_village_props.py`, field dressing in
`build_field_props.py` and dungeon dressing in `build_dungeon_dressing.py`; the category scripts run them too.

## Layout

| Path | What |
|---|---|
| `ArtSource/lib/env_materials.py` | **Single source of truth for materials**: every `M_*` name, shader type, textures, real-world tile size (`metres`). Writes the manifest. |
| `ArtSource/lib/env_core.py` | Blender core: preview materials built from the manifest, bmesh primitives (tube/lathe/rock/card/extrude/hull/boolean), the `Builder` (UVs in metres, moss on up-facing faces, per-corner ray-traced AO + tint into `Col`, foliage wind colours, custom normals), colliders/LODs/sockets, contract FBX export, preview studio, export log. |
| `ArtSource/lib/env_plants.py` | Branching trees, leaf blobs, curved strips (fronds, reeds, roots). |
| `ArtSource/lib/env_arch.py` | Hand-made architecture parts: planks/posts/logs with grain along the piece, decks, railings, ladders, ropes, doors, round windows, lanterns, chimneys, cone/gable roofs, timber walls, the leaf-and-antler relief emblem, spoked wheels, the hand cart, split rails. |
| `ArtSource/lib/env_impostor.py` | Tree impostors: bakes the LOD0 mesh from the front and the side under flat white light (orthographic, pure albedo), runs `Tools/textures/impostor_post.py` (dilation, bent normal map, density AO) and builds the `<Id>_LOD2` crossed cards sized exactly like the framed region. |
| `ArtSource/environment/build_*.py` | One generator per category. `ASSETS` dict = asset id -> builder. |
| `ArtSource/environment/_logs/*.json` | Export logs (size, tris, objects, notes). Feeds the progress doc. `verify.md` = re-import report. |
| `ArtSource/_renders/environment/` | Previews per asset, contact sheets (`<Cat>/_sheet_<Cat>.png`), texture sheets, dioramas (gitignored). |

## Conventions

- Blender: 1 unit = 1 m, Z up, front faces -Y, pivot at the base centre. Pickups use the visual centre.
  Dungeon walls use the inner-face pivot (DESIGN 3.5).
- Export: exactly the DESIGN 3.2 FBX call (`env_core.export_fbx`), `bake_anim=False`.
- UVs are authored in metres per material (`metres` in the registry), so the manifest `tiling` is always `[1, 1]`.
- `Col` (corner, byte): lit parts = AO x tint; foliage = R wind weight, G phase, B flutter.
- Deterministic: every generator seeds its RNGs, so reruns give identical output.

## Adding an asset

1. Write a builder function in the right `build_<cat>.py` (use `C.Builder`, `A.*`, `P.*` helpers) that
   ends with `C.finish_asset([obj, colliders...], CAT, asset_id, notes=...)`.
2. Register it in `ASSETS`. Any new material goes in `env_materials.MATERIALS`.
3. Run the category, look at `ArtSource/_renders/environment/<Cat>/<Id>.png` and its `audit_views.py` sheet (front,
   back, top, below), run `lint_geometry.py -- <Id>`, then `verify_fbx.py` and `write_progress.py`.
