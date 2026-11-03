# Characters workstream — progress log

Owner: characters (character art + animation). Generators live in `ArtSource/characters/`
(see `ArtSource/characters/README.md` for how to regenerate).

## Status

| Asset | State | File |
|---|---|---|
| Wren (hero) | **first pass exported**: rigged, skinned, 3 shape keys, all 44 actions | `Assets/Game/Art/Characters/Wren.fbx` |
| Wren textures | baked 2048 albedo + mask | `Assets/Game/Art/Textures/characters/T_Wren_{albedo,mask}.png` |
| Props | in progress | `Assets/Game/Art/Characters/Props/` |
| Enemies | not started | |
| NPCs | not started (shared humanoid generator + clip library ready) | |

## Notes for the Unity integrator (important)

1. **Clip names carry a prefix.** With the contract's export settings (`bake_anim_use_all_actions`),
   Blender names every FBX take `Armature|<action>` (e.g. `Armature|idle`, `Armature|slash_1`).
   Strip everything up to and including the last `|` when mapping clips. The part after the
   `|` is exactly the DESIGN 3.3 name.
2. **Loops**: `idle, idle_alert, walk, run, walk_back, strafe_left, strafe_right, shield_walk,
   shield_hold, spin_charge, fall, push, pull, hang, ladder_climb, talk, play_pipe, aim, swim,
   crouch, sit` loop: first frame == last frame, so set loop time on with no extra blend.
   `item_get` ends in a held pose (last ~20 frames static), so play it once and hold the last frame.
   `die` ends lying down (hold the last frame).
3. **Everything is in place**: the root bone never moves. `hips` moves vertically, and slightly
   horizontally in a few clips: roll, backflip, knockback, die, sit, climbing.
4. **Climbing conventions**: `hang` and `climb_up` assume the **root is on the ledge top** at the
   spot where Wren ends up standing, about 0.25 m behind the ledge edge. While hanging, the hands
   are at root height + 0.02 m, 0.2 m in front of (+Y, i.e. towards the wall face) the root, and the
   body hangs below. `climb_up` ends standing exactly on the root. So snap the root to the ledge top
   when the hang starts. `ladder_climb` keeps the body still while hands and feet cycle over rungs
   0.3 m apart about 0.2 m in front of the character; move the character up 0.6 m per loop (30 frames).
5. **Mesh**: one SkinnedMeshRenderer, mesh `Wren` (about 37k tris; it will drop below 35k in the
   polish pass), one material `M_Wren` (shader `character`, manifest
   `ArtSource/materials/characters.json`). The shape keys `blink`, `mouth_open` and `smile` are on that
   mesh. A vertex colour `Col` is exported and is all white.
6. **Sockets** are bones (not empties): `socket_weapon` (child of `hand.R`, +Y along the blade,
   out of the fist's thumb side), `socket_shield` (child of `forearm.L`, +Y towards the wrist, +Z =
   outward, i.e. the shield face normal), `socket_back` (child of `chest`, on the upper back, +Y
   diagonally up towards the right shoulder, +Z pointing backwards), `socket_head_top`.
7. **Props** are modelled with the grip at the origin and the blade/handle along Blender +Z, which
   is Unity +Y once axis conversion is baked. The shield face points along Blender −Y (Unity +Z).
   With the model importer's *Bake Axis Conversion* enabled, parenting a prop under a socket with
   identity local transform gives the intended grip. In Blender previews the same thing is done
   with `bone_matrix @ Rx(-90°)`.
8. Facing −Y in Blender (Unity +Z), feet on Z=0, metres.

## Verification done

- `ArtSource/characters/verify_fbx.py` re-imports the FBX into an empty scene. Wren: all 30
  contract bones present, 44/44 actions, shape keys `blink/mouth_open/smile`, one material `M_Wren`,
  UV `UVMap`, colour `Col`, bbox z from 0.0 to 1.503 m, face on the −Y side → OK.
- Preview renders: `ArtSource/_renders/characters/Wren_turn.png`, `Wren_face.png` (rest / blink /
  mouth_open / smile), `Wren_anim*.png` (6 frames per action, one action per row, alphabetical).

## Known issues / todo

- Tri count about 37k (budget 35k); trim in polish.
- Animations are a first pass: timing and arcs need a polish pass; die/knockback and the
  climbing clips still need work. Sword swings have no smear geometry (VFX can add trails).
- No hair/mantle secondary bones yet.
- Normal map not baked yet (albedo + mask only).
