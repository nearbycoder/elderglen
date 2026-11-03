# Characters workstream: progress log

Owner: characters (character art and animation). Generators live in `ArtSource/characters/`
(see `ArtSource/characters/README.md` for how to regenerate everything; `sh ArtSource/characters/build_all.sh`
rebuilds all of it).

## Status: every asset in DESIGN 1 and 3.3 is exported and verified (first full pass plus one polish pass)

| Asset | File (`Assets/Game/Art/Characters/`) | Tris | Materials | Actions |
|---|---|---|---|---|
| **Wren** (hero) | `Wren.fbx` | 34.2k | `M_Wren` | all 44 from DESIGN 3.3 |
| Ysolde | `Ysolde.fbx` | 21.7k | `M_Ysolde` | idle, idle_2, talk, walk, wave, staff_idle |
| Tamsin | `Tamsin.fbx` | 21.5k | `M_Tamsin` | idle, idle_2, talk, walk, wave, play_pipe |
| Pell | `Pell.fbx` | 19.5k | `M_Pell` | idle, idle_2, talk, walk, wave, wipe_counter |
| Kit | `Kit.fbx` | 20.4k | `M_Kit` | idle, idle_2, talk, walk, wave, swing_practice |
| Bram | `Bram.fbx` | 19.6k | `M_Bram` | idle, idle_2, talk, walk, wave, chop |
| Lia | `Lia.fbx` | 20.2k | `M_Lia` | idle, idle_2, talk, walk, wave, sweep |
| Snapvine | `Snapvine.fbx` | 7.3k | `M_Snapvine` | idle, move, attack, hurt, die, lunge, recoil |
| Podspitter | `Podspitter.fbx` | 4.5k | `M_Podspitter`, `M_Podspitter_Glow` | idle, move, attack, hurt, die, hide, popup, spit |
| Duskwing | `Duskwing.fbx` | 5.8k | `M_Duskwing`, `M_Duskwing_Glow` | idle, move, attack, hurt, die, fly, swoop |
| Twigling | `Twigling.fbx` | 10.5k | `M_Twigling`, `M_Twigling_Glow` | idle, move, attack, hurt, die, rise |
| Thornling | `Thornling.fbx` | 4.6k | `M_Thornling`, `M_Thornling_Glow` | idle, move, attack, hurt, die |
| Barkknight | `Barkknight.fbx` | 15.3k | `M_Barkknight`, `M_Barkknight_Glow` | idle, move, attack, hurt, die, block, heavy_attack, stagger |
| Gorrath (boss) | `Gorrath.fbx` | 27.2k | `M_Gorrath`, `M_Gorrath_Glow` | idle, move, attack, hurt, die, ceiling_idle, drop, stunned, roar, summon |

Props (`Characters/Props/`, static, one material `M_<Id>` each): `Wayblade` (2.6k), `Sheath` (1.8k),
`BarkShield` (3k), `SeedSling` (2k), `ReedPipe` (2k), `EmberBranch` (1.5k, empty `socket_light` at
the burning tip), `PracticeSword` (1.5k), `YsoldeStaff` (3k, plus `M_YsoldeStaff_Glow` on the seed-pod
and an empty `socket_light`), `BramAxe` (2.2k), `FenWings` (four objects `wing_FL/FR/BL/BR`, 48 tris
each, pivot at Fen's body centre, `M_FenWings`: cutout, double-sided, painted alpha; flap them
about their local Y axis).

Textures (`Assets/Game/Art/Textures/characters/`): `T_<Id>_albedo.png`, `T_<Id>_normal.png`
(tangent space, OpenGL/Y+ like Unity), `T_<Id>_mask.png` (R metallic, G AO, A smoothness). Sizes:
humanoids, Barkknight and Gorrath 2048; other enemies 1024 or 512; props 512 or 1024 (props have no
normal map). Manifest: `ArtSource/materials/characters.json` (31 materials). Regenerate it with
`python3 ArtSource/characters/write_manifest.py`.

## Notes for the Unity integrator (important)

1. **Clip names carry a prefix.** With the contract's export settings (`bake_anim_use_all_actions`),
   Blender names every FBX take `Armature|<action>` (e.g. `Armature|idle`). Strip everything up to
   and including the last `|`; the rest is exactly the DESIGN 3.3 name. The takes also animate the
   `Armature` node itself with a constant (rest) transform, which is harmless.
2. **Loops** (first frame == last frame):
   - Wren: `idle, idle_alert, walk, run, walk_back, strafe_left, strafe_right, shield_walk,
     shield_hold, spin_charge, fall, push, pull, hang, ladder_climb, talk, play_pipe, aim, swim,
     crouch, sit`.
   - NPCs: `idle, idle_2, talk, walk` plus the personality loop.
   - Enemies: `idle, move`, plus `fly`, `ceiling_idle`, `stunned`, `block`.
   - One-shots that end on a hold: `item_get` ends in a held pose and `die` ends lying down; hold the
     last frame of each.
3. **In place**: the root bone never moves. `hips` (humanoids) or `body` (creatures) carries vertical
   motion, plus some horizontal motion in roll, backflip, knockback, die, sit and the climbing clips.
4. **Climbing (Wren)**:
   - `hang` and `climb_up` have the **root on the ledge top**, where Wren ends up standing, 0.25 m
     behind the edge.
   - While hanging, the hands are at root height + 0.02 m and 0.2 m in front (+Y), with the body below.
   - `climb_up` ends standing on the root.
   - `ladder_climb`: the body stays still while hands and feet cycle on rungs 0.3 m apart, about 0.2 m
     in front. Move the character up 0.6 m per 30-frame loop.
5. **Special enemy conventions**:
   - Podspitter: `hide` ends with the body 0.5 m underground, and `popup` starts there.
   - Twigling: `rise` starts 1.3 m underground.
   - Duskwing: the root is the body centre (it flies).
   - Gorrath: in `ceiling_idle` the root is **on the ceiling** (feet at z=0, body hanging upside down
     below it). `drop` starts in that pose, flips upright and lands at frame ~20, so translate the
     root from ceiling to floor over frames 0–20. Gorrath is about 10 m across the leg tips and 5.3 m
     tall.
6. **Meshes**: one SkinnedMeshRenderer per character (the mesh is named like the Id). Humanoid shape
   keys `blink`, `mouth_open` and `smile` are on that mesh. A white vertex colour `Col` is exported.
   Faces are consistently outward-wound (backface culling is safe), and max 4 bone influences per
   vertex.
7. **Sockets are bones** (humanoids):
   - `socket_weapon`: child of `hand.R`, +Y along the blade, out of the fist's thumb side.
   - `socket_shield`: child of `forearm.L`, +Y towards the wrist, +Z outward (the shield face normal).
   - `socket_back`: child of `chest`, on the upper back, +Y diagonally up towards the right shoulder,
     +Z backwards.
   - `socket_head_top`.
8. **Props**: the grip is at the origin, the blade/handle runs along Blender +Z (Unity +Y), and the
   front/face points along Blender −Y (Unity +Z). With *Bake Axis Conversion* on, parenting a prop under
   a socket with an identity local transform gives the intended grip. The Blender previews use
   `bone_matrix @ Rx(-90°)`, which is the same thing.
   - Sheath: pivot at its middle, opening towards +Z (fits `socket_back`).
   - BarkShield: pivot at the handle on its back, so it fits `socket_shield` directly.
   - Barkknight's axe and shield are part of its mesh.
   - NPC prop usage: Ysolde holds `YsoldeStaff` in `socket_weapon` in all her clips. Bram rests
     `BramAxe` (in `socket_weapon`) on his shoulder in all clips and chops with it in `chop`. Kit wears
     `PracticeSword` on `socket_back`; move it to `socket_weapon` for `swing_practice`. Tamsin can hold
     `ReedPipe` during `play_pipe`.
9. Facing −Y in Blender (Unity +Z), feet on Z=0, metres, 30 fps. Humanoids share bone names, rest
   orientations and rolls, so any humanoid clip can be retargeted by name.

## Verification done

- `sh ArtSource/characters/verify_all.sh` re-imports every character FBX into an empty Blender scene:
  - all 14 report OK;
  - every humanoid has all 30 contract bones;
  - every action required by DESIGN 3.3 is present;
  - humanoids carry the `blink/mouth_open/smile` shape keys;
  - material names match the manifest;
  - UV is `UVMap` and the colour attribute is `Col`;
  - feet are on z=0 and the face is on the −Y side.
- All ten prop FBXs re-import with the expected objects, materials and `socket_light` empties.
- **Animation round trip**: Wren/Bram/Ysolde `idle/walk/talk/slash_1` were sampled on the source rig
  and on the re-imported FBX. Bone world positions match within about 2 cm, a constant ≈1.6 cm
  offset equal to the hips' vertical key, likely an evaluation-order difference. Gotcha if you
  re-import into Blender 4.5: imported actions need their slot bound
  (`animation_data.action_slot = act.slots[0]`), otherwise the first take sticks.
- Preview renders in `ArtSource/_renders/characters/` (gitignored):
  - `lineup_humans.png` and `lineup_enemies.png`, rendered from the exported FBXs;
  - `<Id>_turn.png`;
  - `<Id>_face.png` (rest / blink / mouth_open / smile);
  - `<Id>_anim*.png` (6 frames per action, one row per action, alphabetical);
  - `props_all.png`.

## Known issues / todo (next polish passes)

- NPC tri counts are 19.5–21.7k, just above the 10–20k guideline (eyes and lids alone are about 2.6k).
- Animation is serviceable, not final:
  - timing, arcs and overlap could use another pass;
  - swim and the climbing clips are simple;
  - long robes and skirts can clip the legs at full stride (Ysolde walks with a short stride for
    this reason);
  - no smear geometry on sword swings (use a VFX trail between the Wayblade's guard and tip).
- No hair/mantle/braid secondary bones; hair is rigid on `head` (Ysolde's braid is skinned to
  head/neck/chest).
- Faces are appealing at game distance but simple close up. Blink lids pick up some baked AO, so they
  look a little dark while closed.
- UV packing is fragmented (smart project on decimated meshes), so texel use is around 60%.
- Small region-boundary specks on some NPC trousers (Pell's knees, Kit's knees).
- Enemies use `lit` shader entries; switch them to `character` if you want the rim light on enemies too.
