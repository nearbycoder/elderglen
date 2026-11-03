# Characters workstream: progress log

Owner: characters (character art and animation). Generators live in `ArtSource/characters/`
(see `ArtSource/characters/README.md` for how to regenerate everything; `sh ArtSource/characters/build_all.sh`
rebuilds all of it).

## Status: every asset in DESIGN 1 and 3.3 is exported and verified (full pass, polish pass, a clipping/polish pass and a wildlife pass on 2026-11-03)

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

Props (`Characters/Props/`, static, one material `M_<Id>` each): `Wayblade` (2.6k), `Sheath` (2.4k),
`BarkShield` (3k), `SeedSling` (2k), `ReedPipe` (2k), `EmberBranch` (1.5k, empty `socket_light` at
the burning tip), `PracticeSword` (1.5k), `YsoldeStaff` (3k, plus `M_YsoldeStaff_Glow` on the seed-pod
and an empty `socket_light`), `BramAxe` (2.2k), `FenWings` (four objects `wing_FL/FR/BL/BR`, 48 tris
each, pivot at Fen's body centre, `M_FenWings`: cutout, double-sided, painted alpha; flap them
about their local Y axis).

Textures (`Assets/Game/Art/Textures/characters/`): `T_<Id>_albedo.png`, `T_<Id>_normal.png`
(tangent space, OpenGL/Y+ like Unity), `T_<Id>_mask.png` (R metallic, G AO, A smoothness). Sizes:
humanoids, Barkknight and Gorrath 2048; other enemies 1024 or 512; props 512 or 1024 (props have no
normal map). Manifest: `ArtSource/materials/characters.json` (41 materials). Regenerate it with
`python3 ArtSource/characters/write_manifest.py`.

### Wildlife (added 2026-11-03, see the wildlife section below)

| Asset | File | Tris | Atlas | Root | Materials | Clips (loops marked) |
|---|---|---|---|---|---|---|
| Bird_Sparrow | `Bird_Sparrow.fbx` | 1250 | 512 | feet | `M_Bird_Sparrow` | idle (L), hop, peck, fly (L), glide (L) |
| Bird_Jay | `Bird_Jay.fbx` | 1449 | 512 | feet | `M_Bird_Jay` | idle (L), hop, peck, fly (L), glide (L) |
| Butterfly_A | `Butterfly_A.fbx` | 168 | 256 + alpha | body centre | `M_Butterfly_A` (cutout) | fly (L), rest (L) |
| Butterfly_B | `Butterfly_B.fbx` | 168 | 256 + alpha | body centre | `M_Butterfly_B` (cutout) | fly (L), rest (L) |
| Dragonfly_A | `Dragonfly_A.fbx` | 312 | 256 + alpha | body centre | `M_Dragonfly_A` (cutout) | fly (L) |
| Fish_Trout | `Fish_Trout.fbx` | 969 | 512 | body centre | `M_Fish_Trout` | swim (L), dart |
| Squirrel_A | `Squirrel_A.fbx` | 2350 | 1024 | feet | `M_Squirrel_A` | idle (L), sit_eat (L), run (L), climb (L) |
| Deer_Doe | `Deer_Doe.fbx` | 5799 | 1024 | feet | `M_Deer_Doe` | idle (L), graze (L), walk (L), run (L), alert (L) |

Props added: `Props/FenBody.fbx` (1400 tris, 512 atlas, `M_FenBody` + `M_FenBody_Glow`).

## 2026-11-03 wildlife pass: what changed (read this first)

Everything in this pass was built with the same pipeline (SDF -> bake -> rig -> clips -> FBX) and
re-imported by `verify_all.sh`. All clip names are plain (strip the `Armature|` prefix as before),
30 fps, in place, first frame == last frame for loops. Facing −Y in Blender (Unity +Z).

### Wildlife rigs

Common conventions: one `Armature`, one skinned mesh named like the Id, a white `Col` attribute,
`UVMap`, max 4 influences, envelope skinning. Every clip keeps the `root` bone still.

- **Bird_Sparrow** (0.14 m, 1250 tris, 512 atlas, `M_Bird_Sparrow`) and **Bird_Jay** (0.2 m, 1449
  tris, 512, `M_Bird_Jay`, with a crest): shared generator `bird.py`.
  - Root at the **feet** (perched/hopping clips stand on z=0). Bones: `root, body` (pivot at the hips,
    so pitching the body keeps the feet planted), `neck, head, tail, wing_1.L/R` (shoulder -> wrist),
    `wing_2.L/R` (wrist -> tip), `leg.L/R, foot.L/R`.
  - Clips: `idle` 100 f loop (perched, wings folded, head turns, tail flick, wing shuffle), `hop` 16 f
    one-shot (crouch, spring ~3 cm, land; move the root ~5 cm forward over the clip), `peck` 26 f
    one-shot (two pecks at the ground, swallow), `fly` loop (10 f sparrow = 3 Hz, 12 f jay = 2.5 Hz;
    wings spread and flapping, legs tucked, the body hangs ~2 cm above the root, so place the root
    ~5 cm below where you want the bird's belly), `glide` 40 f loop (wings flat, gentle rock).
  - The wings are separate cambered slabs; perched they fold along the flanks (a rigid fold, so they
    stand a few mm off the body at the rear).
- **Butterfly_A** (orange/black) and **Butterfly_B** (pale blue, orange eye-spots): wingspan 0.08 m,
  168 tris, 256 atlas **with alpha** (`cutout`, double-sided, clip 0.4). Shared `butterfly.py`.
  - Root at the body centre (thorax). Bones: `root, body, abdomen, wing.L, wing.R`. The wing hinge is
    the bone's local X along the body: +X lifts the wing (85° = closed over the back, ~0 = flat).
  - Clips: `fly` loop (8 f A = 3.75 Hz, 10 f B = 3 Hz; −22°..78° flap with a body bob), `rest` 90 f
    loop (wings slowly open and close with a pause, abdomen twitch).
  - Both wings use the same atlas rectangle (mirrored UVs), so `uv_stats.py` reports ~140 % coverage
    and 95 % "overlap" for the insects: that overlap is intentional.
- **Dragonfly_A**: 0.1 m, 312 tris, 256 atlas with alpha (cutout, double-sided), iridescent teal ->
  blue -> violet body (tint), glassy veined wings with a dark pterostigma. Root at the body centre.
  Bones: `root, body, abdomen, wing_f.L/R, wing_b.L/R` (+X lifts). Clip: `fly` 6 f loop (5 Hz
  flutter, fore and hind pairs out of phase). The wings are painted opaque (lace cells would vanish
  at a distance under alpha clipping), so they rely on the high smoothness for the glassy look.
- **Fish_Trout**: 0.35 m, 969 tris, 512 atlas, `M_Fish_Trout` (smoothness 0.55). Root at the **body
  centre** (the game sets depth and heading). Bones: `root, body` (centre -> head), `head, tail_1`
  (centre -> peduncle), `tail_2` (caudal fin), `fin.L/R` (pectorals). Clips: `swim` 36 f loop (lateral
  wave, pectoral paddling), `dart` 20 f one-shot (C-start, snap, decaying beats; move the fish fast
  during it). Olive dappled back with black and red spots, rosy lateral band, cream belly.
- **Squirrel_A**: 0.3 m red squirrel, 2350 tris (body 1900 + tail 450), 1024 atlas, `M_Squirrel_A`.
  Root at the feet (ground centre under the body). Bones: `root, hips, spine, chest, neck, head,
  ear.L/R, tail_1..3, thigh/shin/foot.L/R, upper_arm/forearm/hand.L/R`. Clips: `idle` 100 f loop (head
  turns, ear twitch, tail flick), `sit_eat` 60 f loop (sits up on the haunches, paws at the mouth,
  nibbling; the tail curls up behind the back), `run` 12 f loop (bounding gallop, stride 11 cm per
  0.4 s loop), `climb` 18 f loop (the same bound, body pressed
  low and legs splayed; the root's ground plane is the trunk surface and "forward" is up the trunk:
  rotate the whole character so its +Z (Unity) points up the trunk and its −Y (Unity) into the bark).
- **Deer_Doe** (stretch goal, delivered): 1.2 m at the shoulder, 5799 tris, 1024 atlas, `M_Deer_Doe`.
  Root at the feet. Bones: `root, hips, spine, chest, neck_1, neck_2, head, ear.L/R, tail,
  thigh/shin/foot/toe.L/R` (hind: hip, stifle, hock, fetlock, hoof), `upper_arm/forearm/hand/fingers.L/R`
  (front: shoulder, elbow, carpus, fetlock, hoof). Clips: `idle` 150 f loop, `graze` 150 f loop (head to
  the ground, nibbling, the left fore steps forward and back), `walk` 48 f loop (four-beat, stride
  0.55 m), `run` 18 f loop (bounding gallop, stride 1.25 m), `alert` 80 f loop (frozen, head high, ears
  forward, a hoof lifted and set down). Legs are two-bone IK chains; the cannons stay vertical.

### Fen

- **`Props/FenBody.fbx`** (new): a 0.08 m fuzzy cream moth body with plumed antennae, big dark eyes
  and a segmented **glowing abdomen** (`M_FenBody` + `M_FenBody_Glow`, emission `#fff0c0` × 4).
  Pivot at the body centre (the thorax), head towards Unity +Z. Spawn it under Fen's `Body` transform
  with an identity local transform, next to `FenWings`: the wing cards hinge at x = 0 and the thorax
  (radius 11 mm) covers their roots. 1400 tris, 512 atlas.
- **`FenWings`** repainted (same geometry and alpha outline): cream-to-pale gradient from the body,
  fainter veins, soft eye-spots (a warm core, a dusky ring and a pale halo; two on each forewing, one
  on each hindwing) and a dotted darker fringe.

### Wren idle life

Two new hero clips, both **90 frames (3 s), not loops, and both start and end on the exact
frame-0 pose of `idle`** (same base pose, same planted feet, a breathing layer whose period divides
the length), so they can be blended in from and out to the idle loop at any time:

- `idle_look`: glances left (holds), back, shifts weight onto the left leg, glances right (holds),
  returns.
- `idle_stretch`: fists up to the shoulders, a V-shaped overhead stretch with a small back arch,
  hands open, then the right hand ruffles the hair behind the right ear (IK), a shoulder shrug,
  arms down.

All 44 existing clips are untouched (same generator code). Contact audit: `idle_look` 0.35k (same
contacts as `idle`), `idle_stretch` 0.71k, the only new contact being the right thumb in the hair
while scratching (≤ 39 mm, intended).

### Enemies

- **Twigling / Thornling atlases**: hand-placed seams replace smart projection
  (`char_bake.seam_unwrap`, polylines from the generators: every limb bundle, rib, strand, leg and
  body axis). Coverage 25 % -> **40.1 %** (Twigling, overlap 0.51 %) and 21 % -> **41.1 %**
  (Thornling, overlap 0.06 %). The visible result is sharper bark detail at the same atlas size.
- Twigling tint: lighter/darker twigs and warm/cool patches per strand, mossy green at the joints,
  a warm gradient on the gourd with a green blush by the stem.
- Thornling tint: greener young shoots towards the leg tips, a purple-red glaze over the abdomen.
- Gorrath: a thorn-red accent on the knees, the leg tips and the abdomen's bramble vines (subtle,
  ~0.6 strength) so she reads in the dark arena; the rest of her bramble variation matches the
  Thornling.

### Pipeline additions (for the next person)

- `char_bake`: `spots` pattern (two sets of soft dapples), `hair` with a direction vector (`pvec`)
  and patch variation, `stripes` with a direction, fixed-UV faces + `free_rect` packing, a `post`
  hook on `bake_character`, `seam_unwrap`. Islands are now always packed into UDIM tile 1001
  (`ACTIVE_UDIM`); the closest-tile default could put off-centre parts into tile 1002.
- `creature_build`: module extras listed in `ArtSource/characters/README.md`.
- `props.py`: `GLOW_REGIONS` makes any prop region an emissive second material.
- `verify_all.sh` checks the wildlife clips; `build_all.sh` builds them.

### Integrator notes for the wildlife

1. `ArtImport.LoopNames` does not yet contain `glide`, `rest`, `sit_eat`, `climb`, `graze`, `alert`;
   add them (or set `loopTime` on those clips). `idle`, `fly`, `swim`, `run`, `walk` are already looped.
   `hop`, `peck`, `dart` are one-shots.
2. The insects are alpha-clipped **cutout** materials (double-sided). Butterflies and the dragonfly
   are best lit without shadows casting on themselves.
3. The wildlife materials use the `character` shader entry (soft wrap lighting and rim); `FenBody`
   too. Enemies keep their `lit` entries (the material builder upgrades them to `character`).

### Known issues / imperfect bits

- The birds' folded wings are rigid slabs: at the rear they stand a few mm off the body in `idle`.
- Butterfly/dragonfly bodies are ~120-230 tris baked into a 70-px strip: fine at distance, blobby
  close up. Dragonfly wings are opaque cards (no lace transparency).
- Twigling overlap rose from 0.25 % to 0.51 % of texels (junction islands of the twisted strands).
- Squirrel and deer clips were checked on contact sheets but not with the interpenetration audit;
  the deer's ear insides are pale on both faces at some angles; the squirrel's run is a two-beat
  bound with no spine twist.
- No wildlife lineup render; each has `<Id>_turn.png` and `<Id>_anim.png` in `_renders/characters/`.

## 2026-11-03 clipping and polish pass: what changed (read this first after the wildlife section)

### Sword on the back: new `socket_sheath`, new Sheath pivot, `socket_back` moved

Every humanoid now has **one new bone, `socket_sheath`** (child of `chest`). No other contract names
changed.

- **`Props/Sheath.fbx` was rebuilt with a new pivot.**
  - The pivot is now the **sheathed Wayblade's grip**: parent the `Wayblade` under the `Sheath` with an
    identity transform and the blade sits exactly inside the scabbard. Only the guard, grip and pommel
    stick out of the mouth.
  - Scabbard extents (Unity local axes): the mouth/throat top is at **+Y 0.082** (just under the
    guard), and it runs along **+Y to the chape at +Y 0.70**. The leaf emblem faces local −Z.
  - `prop_fit.py` checks the fit: the only crossing triangles are the guard seating on the throat and
    the blade passing the (hidden) floor of the mouth slot. The Wayblade's tip fin was fixed too.
- **`socket_sheath` on Wren: parent the `Sheath` under it with identity.**
  - It hangs diagonally across the back, mouth and hilt up behind the **right** shoulder, tip down
    toward the **left** hip, standing just off the mantle and hood.
  - Bone +Y runs along the scabbard toward the tip; bone +Z points backwards (the scabbard's face).
  - It exists on every humanoid. NPCs don't use it.
- **`socket_back` on Wren is now the Bark Shield's mount: parent `BarkShield` under it with identity.**
  - It lies flat on the back over the sheath: +Y up, +Z backwards (the shield face).
  - **Remove the old offsets in `PlayerVisual.Attach`**: shield `(0,-0.06,0.06)`, and the world-space
    LookRotation for the sheath. Both props now go in with identity transforms.
  - On every other humanoid `socket_back` is a sword-on-the-back mount, placed and oriented like
    `socket_sheath`. Kit's `PracticeSword` under `socket_back` with identity now hangs hilt-up behind
    his right shoulder, clear of his body in all his clips (+36–64 mm).
- **`socket_shield` moved toward the wrist and further off the forearm.**
  - It is now 80% of the way down the forearm and 5.5 cm out (it was 55% and 3.5 cm out).
  - The shield is held near the hand, and its dished rim no longer cuts into the sleeve and mantle
    when the elbow bends.
  - Orientation is unchanged: +Y toward the wrist, +Z the face normal.
- **Swapping the sword between sheath and hand**:
  - In `draw`, the right hand is on the hilt (inside `socket_sheath`, solved by IK every frame) at
    **frames 4–6**. Re-parent the Wayblade from the Sheath to `socket_weapon` there.
  - In `sheathe`, the blade is home at **frames 11–14**. Re-parent it back to the Sheath there.
- Proof renders in `ArtSource/_renders/characters/`:
  - `Wren_turn.png`: sheathed sword and shield on the back, at 0/40/90/180°.
  - `sheath_fit.png`: front, side, and cut-away of the scabbard.

### Clipping audit and fixes

New tooling (see `ArtSource/characters/README.md`):

- `anim_audit.py`/`audit_par.py` check every frame of every action with the props each clip carries.
  For each contact they report the penetration depth in mm.
- `pose_probe.py` reports prop clearance for a single pose.

Results are below. Scores are the sum over all clips of the worst depth (mm) per contact group. Most of
what remains is garment layers touching (mantle over tunic, belt over tunic) by a few mm.

| | first audit of this pass | final exports |
|---|---|---|
| Wren, all 44 clips (props: sword+shield in hand when drawn, sheathed/back otherwise) | 32.6k (already with the new skinning) | 22.5k |
| Wren, worst prop contact | sword −150 mm through head/hair (slash follow-through); shield −70 to −100 mm into the mantle in every guard stance; sword −60 to −130 mm through the hip in `spin_charge` | sword ≥ +30 mm in every attack key; shield ≤ 25 mm rim contact with its own arm's mantle; sheathed sword and back shield clear in all clips |
| Pell / Tamsin | 3.5k / 3.7k | 0.39k / 0.38k |
| Ysolde / Kit / Bram / Lia | arms in hips/thighs, robe/feet, axe arm into chest | 0.72k / 0.61k / 0.67k / 0.52k |
| Gorrath | legs through the abdomen in every clip (the rear knees were *inside* the abdomen at rest) | only leg roots turning in their sockets |
| Barkknight | arms through the torso/head in attack, heavy_attack, stagger (1.5k) | 0.83k, mostly the head/trunk seam |

What changed:

- **Skinning** (`pipeline.compute_weights`):
  - `follow` mode: mantle, shawl, vest, belts, bracer, Pell's strap and Barkknight's head copy the
    weights of the body under them, so they move with the body.
  - New `skirt` weights: each half of a skirt or robe follows its own thigh, up to 80% at the hem, and
    long robes also follow the shin below the knee. Wren's tunic, Ysolde's robe and Lia's and Tamsin's
    dresses no longer let the legs punch through, so the robe-walk stride limit was removed.
  - `spider_body` gives Gorrath and Thornling a sharp body/abdomen split at the waist.
- **Hero clips**:
  - New guard and block arm poses, found by sweeping for clearance.
  - The shield arm stays in guard during attacks.
  - The blade is turned out, clear of the legs, in walk/run/jump/land/roll/backflip/hurt.
  - New `spin_charge` hold.
  - `wave` was re-solved; the hand no longer crosses the face.
  - Ladder hands now grip overhead.
  - `die` falls forward onto the front, so the shield and sheath stay on top.
  - `knockback` sits down.
  - Recoils lean from the hips, so the scabbard tip no longer swings into the tunic.
  - The roll ball is higher.
  - `draw`/`sheathe` use the hilt IK described above.
- **NPC clips**:
  - Arm abduction scales with body bulk (`arm_out`).
  - `idle_2` clasps the hands behind the back with IK; NPCs holding a prop do it one-handed.
  - Bram holds the haft with both hands in `chop` (left hand by IK); his axe arm is wider and his
    overhead pose clears his head.
- **Enemies**:
  - Gorrath and Thornling: abdomen moved behind the rear legs, rear legs angled out, and `die` curls
    each leg flat in its own sector.
  - Barkknight: the attack wind-up, overhead and stagger arms now swing outward rather than across
    his body.

### Faces (Wren and the six NPCs)

- **Eyelids**: no baked socket shadow. Lid faces get AO lifted in UV space (`bake_character(lift_faces=…)`).
- **Eyes**: set ~7 mm deeper into the sockets, with thinner lids and slightly lower upper lids. They no
  longer look like goggles.
- **Brows**: new arched, tapered strokes projected onto the skin; they had been buried under it.
  Wren's fringe is shortened so they show.
- **Colour**: painted lip colour, a little warmth on the upper lids, darker nostrils.
- **`mouth_open`** is now a hinged jaw rotation, so there are no cheek creases.
- Close-ups: `faces_all.png` (all seven, each in rest / blink / mouth_open / smile) and `<Id>_face.png`.

### Textures and UVs

- Islands are packed with fixed 4 px margins at the atlas size. Blender's default scaled margins had
  been wasting half the atlas.
- Every (uv group, region) is projected separately. A region border is always a seam, so a pocket of
  another region can't fold over its neighbour in UV. This was Kit's dark chin blotch: the mouth slit
  baked onto the chin. No colour bleeds across region borders.
- A majority filter removes one-face region specks (Pell's and Kit's knees are clean).
- Atlas coverage (`uv_stats.py`), old → new:
  - Wren 33 → ~49%
  - Gorrath 30 → ~40%
  - Barkknight 23 → ~41%
  - Snapvine 61 → ~46%
  - Podspitter/Duskwing ~45%
  - NPCs ~52–55% (about the same)
- UV overlap is now under 0.1% of texels.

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
   - `socket_back`: child of `chest`. On Wren it is the Bark Shield's back mount (+Y up, +Z backwards);
     on the other humanoids a sword-on-the-back mount like `socket_sheath`.
   - `socket_sheath` (new): child of `chest`, the sheathed sword's grip behind the right shoulder,
     +Y along the scabbard down to the left hip, +Z backwards. Parent `Sheath` (and a sheathed
     `Wayblade` under it) with identity.
   - `socket_head_top`.
8. **Props**: the grip is at the origin, the blade/handle runs along Blender +Z (Unity +Y), and the
   front/face points along Blender −Y (Unity +Z). With *Bake Axis Conversion* on, parenting a prop under
   a socket with an identity local transform gives the intended grip. The Blender previews use
   `bone_matrix @ Rx(-90°)`, which is the same thing.
   - Sheath: pivot at the sheathed Wayblade's grip, mouth at +Y 0.082, chape at +Y 0.70 (fits `socket_sheath`).
   - BarkShield: pivot at the handle on its back, so it fits `socket_shield` directly.
   - Barkknight's axe and shield are part of its mesh.
   - NPC prop usage: Ysolde holds `YsoldeStaff` in `socket_weapon` in all her clips. Bram rests
     `BramAxe` (in `socket_weapon`) on his shoulder in all clips and chops with it in `chop`. Kit wears
     `PracticeSword` on `socket_back`; move it to `socket_weapon` for `swing_practice`. Tamsin can hold
     `ReedPipe` during `play_pipe`.
9. Facing −Y in Blender (Unity +Z), feet on Z=0, metres, 30 fps. Humanoids share bone names, rest
   orientations and rolls, so any humanoid clip can be retargeted by name.

## Verification done

2026-11-03:

- `verify_all.sh` passes for all 14 characters. The humanoid bone check now includes `socket_sheath`.
- Full clip audits ran on the final exports (`audit_par.py`, every frame of every clip, with props).
  Totals:
  - Wren 22.5k over 44 clips, all residual cloth-layer contacts.
  - Ysolde 0.72k, Tamsin 0.38k, Pell 0.39k, Kit 0.61k, Bram 0.67k, Lia 0.52k.
  - Snapvine 0.41k, Podspitter 0.33k, Duskwing 0.61k, Twigling 0.70k, Thornling 0.99k,
    Barkknight 0.83k.
  - Gorrath 87k. Her search radius scales with her 10 m size; all of it is leg roots in their sockets.
- Prop clearances with `pose_probe.py`:
  - Wren's sword is +30–40 mm in every attack key.
  - Ysolde's staff +37 mm, Bram's axe +23 mm, Kit's back sword +36–64 mm.
- `uv_stats.py`:
  - Coverage: Wren 46%, NPCs 49–53%, Gorrath 49%, Barkknight 46%, Duskwing 44%, Podspitter 42%,
    Snapvine 35%, Twigling 25%, Thornling 21%.
  - Overlapping texels ≤ 0.1%, except Twigling at 0.25%.
- Renders:
  - `Wren_turn.png`: sheathed sword and shield on the back.
  - `sheath_fit.png`.
  - `faces_all.png`: seven faces × rest/blink/mouth_open/smile.
  - `<Id>_anim*.png`: every clip with the props it carries.
  - `Pell_knees.png`, `Kit_knees.png`, `Kit_mouth.png`: no specks.

Earlier:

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

After the 2026-11-03 pass:

- **Integrator, required**: in `PlayerVisual.Attach`, use `socket_sheath` for the Sheath with an identity
  transform, keep the Wayblade under the Sheath with identity, and put the BarkShield under
  `socket_back` with identity. Drop the old position/rotation offsets. Swap the sword between sheath
  and hand at `draw` frames 4–6 and `sheathe` frames 11–14.
- **Hero contacts remaining** (all ≤ 35 mm and on cloth layers):
  - The shield rim touches its own arm's mantle puff in `shield_hold`/`shield_hit`, up to ~25 mm.
  - The shield's bottom rim touches the belt for a few frames of `shield_walk`, ~35 mm.
  - The pommel brushes the skirt at the extremes of the walk arm swing with the sword drawn, ≤ 10 mm.
  - Mantle, belt and tunic layers touch each other by a few cm in deep poses (kneel, roll, die).
    They move together, so this hardly shows.
- **Enemies**:
  - Gorrath's and Thornling's leg roots turn inside their body sockets. This is the expected joint
    behaviour; the audit counts it.
  - Snapvine's jaw and pod layers, Duskwing's wing membranes, and Podspitter's leaves overlap by a
    few mm.
  - Barkknight's head/trunk seam and one 3-frame arm/chest contact at the start of `heavy_attack`.
- **NPCs**: Ysolde's and Lia's robe/dress hems still meet the shin in mid-stride for a frame or two
  (≤ 40 mm, inside the hem). The arm-on-skirt contacts are ≤ 20 mm.
- **UVs**: Twigling and Thornling are only ~21–25% covered. They are made of twig-thin pieces that
  smart-project shatters into hundreds of slivers. They need hand-placed seams or a tube unwrap to do
  better. Small atlases and noise-pattern bark make it hard to see.
- **Animation**: `swim` and the climbing clips are still simple (the ladder hands now grip overhead).
  There are still no secondary bones for hair, the mantle or the braid.
- Faces: better close up, but still stylised and smooth (no wrinkle or pore normal detail).
- NPC tri counts are 19.5–21.7k, slightly over the 10–20k guideline.
- Enemies use `lit` shader entries; switch them to `character` if you want rim light.

### Older notes (before 2026-11-03), kept for history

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
