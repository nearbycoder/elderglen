# Elderglen characters: scripted Blender pipeline

Everything here is generated from Python in Blender 4.5 (headless). No hand-edited .blend files.
Outputs:

- `Assets/Game/Art/Characters/<Id>.fbx`: skinned characters with all their actions.
- `Assets/Game/Art/Characters/Props/<Id>.fbx`: props (static).
- `Assets/Game/Art/Textures/characters/T_<Id>_{albedo,mask}.png`: baked atlases (mask: R metallic, G AO, A smoothness).
- `ArtSource/materials/characters.json`: material manifest (DESIGN 3.4).
- `ArtSource/_renders/characters/`: preview renders (gitignored).

## Regenerate

```sh
# one character (Wren, Ysolde, Tamsin, Pell, Kit, Bram, Lia, Snapvine, Podspitter, Duskwing,
#                Twigling, Thornling, Barkknight, Gorrath, and the wildlife: Bird_Sparrow, Bird_Jay,
#                Butterfly_A, Butterfly_B, Dragonfly_A, Fish_Trout, Squirrel_A, Deer_Doe)
blender -b -P ArtSource/characters/build_character.py -- Wren
#   --stage geo   quick geometry-only turnaround (no rig/bake/export)
#   --quick       1024 bake instead of 2048 (512 for creatures)
#   --noanim      skip actions
#   --nosheets    skip the animation contact sheets

# props (all, or a list)
blender -b -P ArtSource/characters/props.py
blender -b -P ArtSource/characters/props.py -- Wayblade BarkShield

# everything (props first: character previews attach them)
sh ArtSource/characters/build_all.sh

# rebuild the manifest from the baked textures (plain python)
python3 ArtSource/characters/write_manifest.py

# verify an export by re-importing it into an empty scene
blender -b -P ArtSource/characters/verify_fbx.py -- Assets/Game/Art/Characters/Wren.fbx --humanoid --expect idle,walk
```

Build times on the dev box: Wren about 3 min, an NPC about 2 min, a creature 30-80 s, all props about 1.5 min.
Normal maps are baked from the pre-decimation surface (pass `--nonormal` to skip). Each build also
saves `ArtSource/_renders/characters/<Id>_debug.blend` (the rigged, animated scene) for inspection.

## How it works

| File | Role |
|---|---|
| `../lib/char_sdf.py` | Signed distance field primitives and operators, plus `polygonise()`: numpy surface nets (narrow-band sampling, Newton projection). Runs in Blender's Python (no scikit-image). |
| `../lib/char_core.py` | Field → mesh parts with material *regions*, decimation (border-aware), joining, armature from `BoneSpec`s (mirrored rolls), envelope skin weights, shape keys, FBX export with the DESIGN 3.2 settings. |
| `../lib/char_bake.py` | Procedural region materials (weave / leather / bark / hair / metal / eye / plaid…), numpy `tint` paint layer, per-group smart UV + pack, Cycles bakes (base colour via emission, AO ×2, roughness, metal) → albedo + mask, final `M_<Id>` material, manifest entries. |
| `../lib/char_render.py` | EEVEE preview setup, turnarounds, contact sheets. |
| `humanoid.py` | Parametric humanoid: `Body` joints from params, `skeleton()` (DESIGN 3.3 bone names; roll conventions in the docstring), body/head/hand/foot fields, cloth helpers (skirt profiles, bands), hair clumps, eyes + lids, mouth/blink shape-key deltas. |
| `wren.py` | The hero: head, body (sleeves/leggings/boots with wraps), fingerless gloves, tunic (solid over the hips, hollow skirt), dagged hooded mantle, belt/buckle/pouch, leaf bracer, clump hair, brows, eyes. |
| `npc_common.py` + `ysolde.py tamsin.py pell.py kit.py bram.py lia.py` | Composable NPC builder (same head/eye/hand/face-key code as Wren) + garments (skirt/robe, shawl, apron, braid, beard…). |
| `humanoid_build.py` | Humanoid pipeline: geometry → hide covered faces → skin → join → face keys → tint → bake → rig → actions → FBX → previews. |
| `rig_humanoid.py` | Animation runtime: pose dict DSL (auto-mirroring `.L`→`.R`; `.L!` = left only), monotone-cubic interpolation (cyclic for loops), analytic 2-bone IK for legs/arms/creature legs, per-frame quaternion baking into actions, contact sheets. |
| `anim_humanoid.py` | Shared humanoid clip library: all 44 hero clips (procedural locomotion with IK feet, keyed combat/traversal clips) + NPC sets and personality loops. Poses are bone-local Euler degrees, so they transfer to every humanoid. |
| `creature_build.py` | Pipeline for enemies/boss (custom skeletons, optional emissive `M_<Id>_Glow`). |
| `snapvine.py podspitter.py duskwing.py thornling.py gorrath.py spider.py twigling.py barkknight.py` | Enemies (Twigling and Barkknight use the humanoid skeleton and clip library). |
| `props.py` | Wayblade, Sheath, BarkShield, SeedSling, ReedPipe, EmberBranch, FenWings, FenBody, PracticeSword, YsoldeStaff, BramAxe. |
| `bird.py` + `bird_sparrow.py bird_jay.py` | Songbirds: round SDF body with regions (cap, cheek, bib, breast...), cambered wing slabs with scalloped primaries, stick legs; clips idle/hop/peck/fly/glide with a folded-wing perch pose. |
| `insect.py` + `butterfly.py butterfly_a.py butterfly_b.py dragonfly_a.py` | Winged insects: tiny baked body + flat wing cards with hand-made UVs into an atlas rectangle that `post_textures` paints procedurally (outline alpha, veins, spots, eye-spots); `FREE_RECT` keeps the baked body in a strip. |
| `fish_trout.py` | Trout: profiled body, vertical-plane fins (`vslab`), spots pattern, swim/dart lateral wave. |
| `squirrel_a.py`, `deer_doe.py` | Quadrupeds: envelope-skinned SDF bodies, four-leg IK gaits (`gait()` -> `solve_chain` targets with the end bone kept at its rest orientation), bound/gallop/walk cycles, sit/graze/alert poses. |
| `spider.py` (`spider_centrelines`, `spider_tint`) | Shared seam polylines and painterly tint for the bramble spiders (Thornling, Gorrath's thorn-red accent). |
| `verify_fbx.py`, `verify_all.sh` | Re-import check: bones, actions vs DESIGN 3.3, shape keys, materials, bbox, facing (`sh ArtSource/characters/verify_all.sh` checks every character). |
| `lineup.py` | Renders the *exported* FBXs side by side (`-- humans` / `-- enemies`). Note: actions imported back into Blender 4.5 need their slot bound (`animation_data.action_slot = act.slots[0]`); the script does this. |
| `pose_test.py` | Pose iteration harness: renders candidate pose dicts on a character's `_renders/characters/<Id>_debug.blend` with props attached. |
| `write_manifest.py`, `build_all.sh` | Manifest regeneration; full rebuild. |
| `anim_audit.py`, `audit_par.py` | Clip interpenetration audit (see below). |
| `pose_probe.py` | Prop clearance (mm) for clip frames or pose dicts: `blender -b <Id>_debug.blend -P pose_probe.py -- "clip:slash_1@0,5" "pose:ALERT:{...}"`. |
| `prop_fit.py` | Wayblade-in-Sheath fit check + `sheath_fit.png`. |
| `closeup.py`, `montage.py`, `uv_stats.py` | Close-up renders from a debug .blend, sheet stacking, UV atlas coverage of exported FBXs. |

### Clip audit (clipping checks)

```sh
python3 ArtSource/characters/audit_par.py Wren -j 8 [--sheet s] [--clips a,b] [--rebuild-all]
blender -b ArtSource/_renders/characters/Wren_debug.blend -P ArtSource/characters/anim_audit.py -- Wren \
    --clips slash_1 [--rebuild] [--save] [--shots] [--sheet tag]
```

Every frame of every action is evaluated on the debug .blend (saved by each build, with a `dbg_part`
attribute naming the part every vertex came from). Triangle pairs that intersect but did not at rest
are grouped by (part, dominant bone); for each group the depth (mm) of the crossing vertices inside the
other surface is reported, ignoring vertices that were already under that layer at rest. Props are
attached per clip as the game does (`prop_config`: Wren's sword/shield in hand only in drawn clips,
sheathed on the back otherwise; NPC props). `--sheet` renders contact sheets with those props,
`--shots` close-ups of the worst contact per clip. `--rebuild` re-bakes actions from the current clip
code without rebuilding geometry, so pose iteration takes seconds.

### Seam-based unwrap (`char_bake.seam_unwrap`)

Tube-built characters (Twigling, Thornling) give `centrelines()`: polylines for every limb bundle, rib,
strand, leg and body axis (optionally with a reference direction that places the seam). Every vertex is
assigned to its nearest polyline and an angle around it; edges that cross the angle wrap, join two
polylines or lie on a region border become seams, so tubes flatten to strips and bodies to pelts
(angle-based unwrap, uniform texel density, then packed). Smart projection shattered these meshes
into hundreds of slivers (21-25 % atlas use); the seams give 40 %.

### Creature module extras (wildlife)

`SHADER`/`DOUBLE_SIDED`/`ALPHA_CLIP`/`SMOOTHNESS` (manifest entry), `AO` (occlusion distances),
`NSCALE`/`NORMAL` (normal bake), `SIGMA` (skin softness), `UV_ANGLE`/`UV_MARGIN`, `FREE_RECT` +
`uvfixed` face attribute (hand-made UVs kept, the rest packed into a rectangle), `post_textures(obj,
albedo, mask)` (paint into the baked images), `PREVIEW_ACTION`/`PREVIEW_YAWS`/`PREVIEW_PITCH`.

### Skinning modes (`pipeline.compute_weights`)

- `env`: envelope capsules + smoothing (bodies, hands).
- `follow`: copy the weights of the nearest points of the *full* body surface (snapshotted before hidden
  faces are deleted). Mantles, shawls, vests, belts, bracers, Barkknight's head: they move exactly like
  the skin under them.
- `skirt[:kmax]`: `follow` above the hips; below, each half follows its own thigh (up to `kmax` at the
  hem, centre shared), and below the knee part of that moves with the shin (long robes).
- `spider_body`: cephalothorax rigid on `body`, abdomen on `abdomen`, short blend across the waist.
- `rigid`: one bone.

### Modelling approach

Each body part or garment is a smooth SDF (smooth unions of ellipsoids, round cones, chains, tori
and profiled skirts). Surface nets turn it into a quad mesh, which is then decimated to budget.
Material regions are assigned per face from region fields, and borders are protected during
decimation. Faces hidden under clothing are deleted. Every part is skinned before joining:
envelope-capsule soft-min ownership plus Laplacian smoothing, with special modes for skirts
(hips plus a fading thigh influence), mantles and rigid accessories. All parts are then joined
into one mesh with one material.

### Animation approach

Clips are lists of keyed poses (bone-local Euler degrees) interpolated with monotone cubics.
Procedural layers (breathing, sway, tremble) and IK targets (planted feet, hands on ledges and
rungs, spider gaits) are evaluated per frame. Every frame is baked as quaternion keys. Loops have
identical first and last frames, and the root never moves.
