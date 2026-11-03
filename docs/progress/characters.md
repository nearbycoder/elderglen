# Characters workstream — progress log

Owner: characters (character art + animation). Generators live in `ArtSource/characters/`
(see `ArtSource/characters/README.md` for how to regenerate everything).

## Status (all first-pass assets exported; polish passes ongoing)

| Asset | File | Tris | Materials | Actions |
|---|---|---|---|---|
| **Wren** (hero) | `Characters/Wren.fbx` | ~34.5k | `M_Wren` | all 44 from DESIGN 3.3 |
| Ysolde | `Characters/Ysolde.fbx` | ~20k | `M_Ysolde` | idle, idle_2, talk, walk, wave, staff_idle |
| Tamsin | `Characters/Tamsin.fbx` | ~20k | `M_Tamsin` | idle, idle_2, talk, walk, wave, play_pipe |
| Pell | `Characters/Pell.fbx` | ~18k | `M_Pell` | idle, idle_2, talk, walk, wave, wipe_counter |
| Kit | `Characters/Kit.fbx` | ~19k | `M_Kit` | idle, idle_2, talk, walk, wave, swing_practice |
| Bram | `Characters/Bram.fbx` | ~19k | `M_Bram` | idle, idle_2, talk, walk, wave, chop |
| Lia | `Characters/Lia.fbx` | ~19k | `M_Lia` | idle, idle_2, talk, walk, wave, sweep |
| Snapvine | `Characters/Snapvine.fbx` | 7.3k | `M_Snapvine` | idle, move, attack, hurt, die, lunge, recoil |
| Podspitter | `Characters/Podspitter.fbx` | 4.5k | `M_Podspitter`, `M_Podspitter_Glow` | idle, move, attack, hurt, die, hide, popup, spit |
| Duskwing | `Characters/Duskwing.fbx` | 5.8k | `M_Duskwing`, `M_Duskwing_Glow` | idle, move, attack, hurt, die, fly, swoop |
| Twigling | `Characters/Twigling.fbx` | 10.5k | `M_Twigling`, `M_Twigling_Glow` | idle, move, attack, hurt, die, rise |
| Thornling | `Characters/Thornling.fbx` | 4.6k | `M_Thornling`, `M_Thornling_Glow` | idle, move, attack, hurt, die |
| Barkknight | `Characters/Barkknight.fbx` | 15.3k | `M_Barkknight`, `M_Barkknight_Glow` | idle, move, attack, hurt, die, block, heavy_attack, stagger |
| Gorrath (boss) | `Characters/Gorrath.fbx` | 27.2k | `M_Gorrath`, `M_Gorrath_Glow` | idle, move, attack, hurt, die, ceiling_idle, drop, stunned, roar, summon |

Props (`Characters/Props/`, static, one material `M_<Id>` each): `Wayblade` (2.6k), `Sheath` (2.2k),
`BarkShield` (3k), `SeedSling` (2k), `ReedPipe` (2k), `EmberBranch` (1.5k, empty `socket_light` at
the tip), `PracticeSword` (1.5k), `YsoldeStaff` (3k, plus `M_YsoldeStaff_Glow` on the seed-pod and an
empty `socket_light`), `BramAxe` (2.2k), `FenWings` (4 quads objects `wing_FL/FR/BL/BR`, pivot at
the body centre, `M_FenWings` cutout and double-sided; flap them about their local axes).

Textures: `Assets/Game/Art/Textures/characters/T_<Id>_albedo.png` (+ `T_<Id>_mask.png`: R
metallic, G AO, A smoothness). Humanoids use 2048, Barkknight and Gorrath 2048, other enemies 1024 or 512,
props 512 or 1024. Manifest: `ArtSource/materials/characters.json` (every `M_*` above;
regenerate with `python3 ArtSource/characters/write_manifest.py`).

## Notes for the Unity integrator (important)

1. **Clip names carry a prefix.** With the contract's export settings (`bake_anim_use_all_actions`),
   Blender names every FBX take `Armature|<action>` (e.g. `Armature|idle`). Strip everything up to
   and including the last `|`. The rest is exactly the DESIGN 3.3 name.
2. **Loops** (first frame == last frame): Wren `idle, idle_alert, walk, run, walk_back, strafe_left,
   strafe_right, shield_walk, shield_hold, spin_charge, fall, push, pull, hang, ladder_climb, talk,
   play_pipe, aim, swim, crouch, sit`. NPCs `idle, idle_2, talk, walk` + the personality loop (`wave`
   is one-shot). Enemies: `idle, move` (+ `fly`, `ceiling_idle`, `stunned`, `block`). `item_get` ends in
   a held pose (hold the last frame). `die` ends lying down (hold the last frame).
3. **In place**: the root bone never moves. `hips` (humanoids) or `body` (creatures) carries vertical
   motion, plus some horizontal motion in roll/backflip/knockback/die/sit/climbing.
4. **Climbing (Wren)**: `hang` and `climb_up` have the **root on the ledge top** where Wren ends up
   standing, 0.25 m behind the edge. While hanging, the hands are at root height + 0.02 m, 0.2 m in
   front (+Y), with the body below. `climb_up` ends standing on the root. `ladder_climb`: the body stays
   still while hands and feet cycle on rungs 0.3 m apart about 0.2 m in front. Move the character up
   0.6 m per 30-frame loop.
5. **Special enemy conventions**: Podspitter `hide` ends with the body 0.5 m underground and `popup`
   starts there. Twigling `rise` starts 1.3 m underground. Duskwing's root is the body centre (it
   flies). Gorrath `ceiling_idle` has the root **on the ceiling** (feet at z=0, body hanging upside
   down below). `drop` starts in that pose, flips upright and lands at frame ~20, so translate the
   root from ceiling to floor over frames 0–20.
6. **Meshes**: one SkinnedMeshRenderer per character (mesh named like the Id). Humanoid shape keys
   `blink`, `mouth_open` and `smile` are on that mesh. A white vertex colour `Col` is exported.
7. **Sockets are bones** (humanoids): `socket_weapon` (child of `hand.R`, +Y along the blade out of
   the fist's thumb side), `socket_shield` (child of `forearm.L`, +Y towards the wrist, +Z outward =
   shield face normal), `socket_back` (child of `chest`, upper back, +Y diagonally up towards the right
   shoulder, +Z backwards), `socket_head_top`.
8. **Props** have the grip at the origin, the blade/handle along Blender +Z (Unity +Y), and the
   front/face along Blender −Y (Unity +Z). With *Bake Axis Conversion* on, parenting a prop under a
   socket with identity local transform gives the intended grip. Blender previews use
   `bone_matrix @ Rx(-90°)`, which is the same thing. The Sheath pivot is its middle, with the
   opening towards +Z (fits `socket_back`). The BarkShield pivot is the handle on its back.
   Barkknight's axe and shield are part of its mesh.
   NPC prop usage: Ysolde holds `YsoldeStaff` in `socket_weapon` in all her clips. Bram holds
   `BramAxe` in `socket_weapon` on his shoulder (and chops with it in `chop`). Kit wears
   `PracticeSword` on `socket_back`; move it to `socket_weapon` for `swing_practice`. Tamsin can hold
   `ReedPipe` during `play_pipe`.
9. Facing −Y in Blender (Unity +Z), feet on Z=0, metres, 30 fps.

## Verification

- `ArtSource/characters/verify_fbx.py` re-imports an FBX into an empty scene and checks bones,
  actions, shape keys, materials, bbox and facing. Wren: all 30 contract bones present, 44/44 actions,
  shape keys `blink/mouth_open/smile`, one material `M_Wren`, `UVMap`, `Col`, bbox z from 0 to 1.50 m,
  face on the −Y side → OK.
- Preview renders in `ArtSource/_renders/characters/`: `<Id>_turn.png`, `<Id>_face.png` (rest /
  blink / mouth_open / smile), `<Id>_anim*.png` (6 frames per action, one row per action,
  alphabetical), `props_all.png`.

## Known issues / todo (polish passes)

- Animation polish (timing, arcs, overlap) is ongoing. Climbing and swim are serviceable but
  simple. Sword swings have no smear geometry (use a VFX trail between the Wayblade's guard and tip).
- No hair/mantle secondary bones yet (the hair is rigid on `head`).
- Normal maps not baked yet (albedo + mask only).
- Enemies use `lit` shader entries. Switch to `character` if you want the rim light on them too.
