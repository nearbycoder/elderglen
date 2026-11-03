# ELDERGLEN — The Verdant Oath

An original 3D action-adventure that plays like the late-90s classic adventure games (lock-on
combat, a context "action" button, a hub field, puzzle dungeons with keys, a boss, an instrument
that plays songs) but looks like it was remade twenty years later: stylised-realistic forms,
painterly PBR materials, rich lighting, fog, god rays, wind in the grass.

Everything is **original**: names, characters, story, places, music. Nothing is copied from any
existing game. Avoid pointed green caps, triangle relics, fairy names, and other signature
iconography of existing franchises.

Engine: **Unity 6000.6.2f1, URP 17.6** (one project, quality tiers for desktop / mobile).
Art: **Blender 4.5 LTS, fully scripted** (`ArtSource/`). Audio: **synthesised / rendered in Python**
(`Tools/audio/`). Platforms: Linux, Windows, macOS, Android, iOS (Xcode project), controller first,
touch on mobile, keyboard and mouse as a fallback.

---

## 1. The world (vertical slice)

**Story.** Elderglen is a hidden forest vale watched over by the *Antlered Warden*, a colossal
stag of stone and moss whose spirit keeps the *Verdant Oath*, an old pact that keeps the vale green.
A thorn blight is creeping out of *Rootdeep Hollow*, the shrine beneath the Warden's roots. Wren,
a village kid who has never left Mossbrook, is woken by **Fen** (a lantern-moth sprite sent by the
Warden). Wren earns a blade and shield, descends into Rootdeep Hollow, and burns out the heart of
the blight, **Gorrath the Thornmother**. The Warden then speaks of the *Ashen King* beyond the
vale, which sets up the wider game.

### Characters

| Id | Who | Look |
|---|---|---|
| `Wren` | Hero, 15, Sylvan folk (slightly pointed ears) | 1.50 m. Tousled copper-auburn hair. Moss-green tunic to mid-thigh with a short **hooded mantle** in ochre/mustard (hood down), cream linen undershirt sleeves, a wide brown leather belt with a brass buckle and a small pouch, leaf-shaped bracer on the left forearm, fingerless leather gloves, dark-olive leggings, soft tall brown boots with wraps. Big earnest hazel-green eyes. |
| `Fen` | Companion sprite | A walnut-sized glowing body with two pairs of pale, veined moth wings. Pale warm-white glow; tints blue (people), amber (enemies), green (things). Mostly a VFX in Unity; Blender supplies the wing mesh. |
| `Ysolde` | Village elder | Tall, thin old woman with a long silver braid, a deep-green hooded shawl over a russet robe, a gnarled staff topped with a glowing seed-pod, bead necklace. |
| `Tamsin` | Wren's best friend, 14 | Red-brown hair in two short bunches, freckles, a teal pinafore dress over a cream blouse, striped stockings, little satchel. Gives Wren the **Reed Pipe**. |
| `Pell` | Shopkeeper | Stout, middle-aged, bushy moustache, rolled sleeves, leather apron over a mustard shirt, flat cap. |
| `Kit` | Cocky village boy, 13 | Spiky dark hair, red bandana tied on his head, sleeveless vest, a wooden practice sword on his back. Blocks the village gate until Wren has a sword and a shield. |
| `Bram` | Woodcutter | Big, broad, braided red beard, plaid shirt, axe on shoulder. |
| `Lia` | Villager | A young mother, headscarf, apron, basket on hip. |

### Enemies

| Id | What | Behaviour |
|---|---|---|
| `Snapvine` | Rooted carnivorous plant: a thick stalk with a big toothed seed-pod head | Sways, lunges at Wren when close, recoils; cut the stalk while recoiling. Drops **Ember Branches**. |
| `Podspitter` | Small burrowed bulb creature with a leafy crown and a tube mouth | Pops up and spits seeds; reflect them back with the shield; flees after a hit. |
| `Duskwing` | Cave bat with ragged leaf-like wings and one glowing eye | Flutters, swoops at Wren. |
| `Twigling` | Night skeleton made of twisted roots and twigs with a skull-like gourd head | Rises from the field ground at night, shambles, swipes. |
| `Thornling` | Small thorny spiderling | Boss adds, skitter and bite. |
| `Barkknight` | Mini-boss: a living armoured tree-stump warrior with a stone axe and bark shield | Blocks frontal hits, telegraphs a heavy overhead; strike after it swings. |
| `Gorrath` | Boss: Gorrath the Thornmother. A huge bramble-spider (8 m legspan) with a single huge glowing amber eye-bulb in her body | Clings to the ceiling and drops; stun her eye with the **Seed Sling**, then strike the eye. Summons Thornlings. |

### Places

1. **Mossbrook** village: a glade ringed by giant ancient trees. Homes built into great stumps and on
   stilts, rope bridges, ladders, a brook with a water-wheel, the shop, Ysolde's house, the
   **Training Grove** (a small maze with a chest holding the **Wayblade** sword) and the village gate.
2. **The Warden's Grove**: a misty clearing where the colossal **Antlered Warden** statue stands.
   The entrance to Rootdeep Hollow is between its roots.
3. **Greenreach**: the big hub field outside the gate. Rolling hills, a river with a stone bridge,
   ruined arches, lone trees, wild flowers, a day/night cycle (Twiglings at night).
4. **Rootdeep Hollow** dungeon: entry hall; a 3-storey central chamber; a block-push room; a key room;
   a Duskwing room; a torch puzzle room (Ember Branch); the **Seed Sling** room (mini-boss Barkknight);
   eye-switch puzzles; the map, compass and boss key; Gorrath's lair.

### Items

Wayblade (sword), Bark Shield (40 glimmers from Pell), Seed Sling (+ seeds), Reed Pipe, Ember
Branch, small keys, boss key, dungeon map, compass, heart pieces, heart containers.
Currency **glimmers** (cut crystals): green = 1, blue = 5, red = 20, violet = 50.

### Songs (Reed Pipe, 5 notes: A, down, right, left, up on the pad)

- *Song of Dawn*: swaps day and night.
- *Warden's Lullaby*: opens song-sealed doors and calms the Warden.

---

## 2. Controls (Xbox names; PlayStation/Switch map by position)

| Input | Action |
|---|---|
| Left stick | Move (analog: walk to run) |
| Right stick | Orbit the camera (pitch and yaw) |
| **LT** | Target lock-on (hold; tap re-centres the camera behind Wren). While locked: strafe, side-hop, back-flip |
| **RT** | Raise shield (hold) |
| **A** | Context action (shown on HUD): talk, check, open, roll, climb, push/pull, pick up/throw, drop down |
| **B** | Sword. Repeated presses combo; while locked, stick direction picks slash/thrust; hold then release for a spin attack |
| **X, Y, RB** | Item slots (equip from the pause menu) |
| D-pad | Reed Pipe notes while playing |
| Start | Pause menu (Items / Equipment / Map / Quest-Save) |
| Back/View | Map toggle |

Keyboard and mouse: WASD, mouse orbit, Space = A, Left mouse = sword, Right mouse = shield, Q = target,
1/2/3 = items, Esc = pause. Touch: virtual stick (left), camera drag (right), A/B/target/shield and item
buttons.

---

## 3. Technical contracts

### 3.1 Folders

```
ArtSource/                 Blender + Python generators (never imported by Unity)
  lib/                     shared Blender helpers
  characters/              character, enemy, prop generators  (characters workstream)
  environment/             environment kit generators          (environment workstream)
  materials/*.json         material manifests (see 3.4), one file per workstream
  _renders/                preview renders (gitignored)
Tools/audio/               audio generators (audio workstream)
Tools/textures/            texture generators (environment workstream)
Assets/Game/Art/Characters/      <Id>.fbx (+ Props/<Id>.fbx)
Assets/Game/Art/Environment/<Category>/<Id>.fbx
Assets/Game/Art/Textures/<domain>/T_<Name>_{albedo,normal,mask}.png
Assets/Game/Art/UI/                 icons, sprites
Assets/Game/Audio/{Music,SFX,Ambience}/<id>.ogg
Assets/Game/Scripts/ ...            gameplay code (Unity workstream)
```

### 3.2 Units, axes, export

- 1 Blender unit = 1 metre. Model in Blender with **Z up, character facing −Y**. Pivot at the
  ground centre (feet) for characters and props, base centre for environment pieces.
- Export FBX (Blender 4.5):
  ```python
  bpy.ops.export_scene.fbx(filepath=..., use_selection=True,
      apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y',
      apply_unit_scale=True, bake_space_transform=False,
      object_types={'ARMATURE','MESH','EMPTY'}, use_mesh_modifiers=True,
      mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False,
      primary_bone_axis='Y', secondary_bone_axis='X', armature_nodetype='NULL',
      bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
      bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
      path_mode='STRIP', use_custom_props=False)
  ```
  (`bake_anim=False` for static meshes.) Apply all transforms on meshes before export.
- Mesh object names inside an FBX are free, except:
  - `collider` (or `collider_*`): simplified collision mesh, hidden in game, used as a MeshCollider.
  - `*_LOD0`, `*_LOD1`, `*_LOD2`: Unity builds a LODGroup from these.
  - Empties named `socket_*` mark attachment points (e.g. `socket_light` for a lantern flame).

### 3.3 Characters (skinned)

- One armature object named `Armature`. Humanoid characters (hero, NPCs, Twigling, Barkknight)
  **all use these bone names** (Blender `.L/.R` suffixes):
  `root` (at the ground, parent of all), `hips`, `spine`, `chest`, `neck`, `head`,
  `shoulder.L`, `upper_arm.L`, `forearm.L`, `hand.L`, `fingers.L`, `thumb.L`
  (and `.R`), `thigh.L`, `shin.L`, `foot.L`, `toe.L` (and `.R`),
  plus attachment bones `socket_weapon` (child of `hand.R`; +Y along the blade),
  `socket_shield` (child of `forearm.L`, shield face pointing outwards),
  `socket_back` (child of `chest`, where the sheathed sword and shield hang), `socket_head_top`.
  Optional extra bones (hair, mantle, braid, beard) may be added and animated.
- Blend shapes (shape keys) on the face mesh: `blink` (both eyes closed), `mouth_open`, `smile`.
- **Animations**: actions named exactly as below, 30 fps, **in place** (no root translation; the game
  moves the character), first and last frames equal for loops. Each humanoid FBX carries the set
  that character needs.
  - Hero `Wren` (all): `idle`, `idle_alert` (sword drawn, lock-on stance), `walk`, `run`,
    `walk_back`, `strafe_left`, `strafe_right`, `roll`, `jump`, `fall`, `land`, `backflip`,
    `sidehop_left`, `sidehop_right`, `slash_1`, `slash_2`, `slash_3` (combo finisher), `thrust`,
    `jump_attack`, `spin_charge` (loop), `spin_attack`, `shield_hold` (loop), `shield_walk`,
    `shield_hit`, `hurt`, `knockback`, `die`, `push` (loop), `pull` (loop), `climb_up`
    (ledge mantle), `hang` (loop), `ladder_climb` (loop), `open_chest`, `item_get` (hold item
    above head, loop at the end), `talk`, `play_pipe` (loop), `aim` (sling, loop), `throw`, `swim` (loop),
    `sheathe`, `draw`, `crouch`, `sit` (loop), `wave`.
  - NPCs: `idle`, `idle_2`, `talk`, `walk`, `wave`, plus one personality loop each
    (`Ysolde`: `staff_idle`; `Pell`: `wipe_counter`; `Bram`: `chop`; `Lia`: `sweep`; `Kit`: `swing_practice`;
    `Tamsin`: `play_pipe`).
  - Enemies: `idle`, `move`, `attack`, `hurt`, `die`, plus specials (`Snapvine`: `lunge`, `recoil`;
    `Podspitter`: `hide`, `popup`, `spit`; `Duskwing`: `fly` (loop), `swoop`; `Twigling`: `rise`;
    `Barkknight`: `block`, `heavy_attack`, `stagger`; `Gorrath`: `ceiling_idle`, `drop`, `stunned`, `roar`, `summon`).
- Loops are named in the importer; any action whose name ends in `_loop` is also looped.
- Separate prop FBX in `Assets/Game/Art/Characters/Props/`: `Wayblade`, `Sheath`, `BarkShield`, `SeedSling`,
  `ReedPipe`, `EmberBranch`, `PracticeSword`, `YsoldeStaff`, `BramAxe`, `FenWings`.
  Prop pivots sit where the hand grips (+Y along the blade or handle).
- Budgets: hero 20–35k tris; NPCs 10–20k; enemies 4–15k; boss up to 40k.
  One or two materials per character, with baked texture atlases (1024–2048).

### 3.4 Materials (manifest → Unity)

Blender material names start with `M_`. Every material used in an exported FBX must appear in a
manifest `ArtSource/materials/<workstream>.json` (Unity builds the real material from it and remaps
FBX materials by name):

```json
{
  "M_Bark": {
    "shader": "lit",               // lit | foliage | character | cutout | emissive | water | unlit
    "color": "#ffffff",            // multiplied with albedo
    "albedo": "Assets/Game/Art/Textures/env/T_Bark_albedo.png",
    "normal": "Assets/Game/Art/Textures/env/T_Bark_normal.png",   // optional
    "mask":   "Assets/Game/Art/Textures/env/T_Bark_mask.png",     // optional: R metallic, G AO, A smoothness
    "smoothness": 0.25, "metallic": 0.0,
    "emission": "#000000", "emissionStrength": 0.0,
    "doubleSided": false, "alphaClip": 0.0,
    "tiling": [1, 1]
  }
}
```

- `foliage`: alpha-clipped leaves/grass with wind. Wind weight in **vertex colour R** (0 at the root,
  1 at the tips), random phase in **G**, leaf-flutter amount in **B**. Double-sided.
- `character`: skin/cloth with soft wrap lighting and a rim light.
- Vertex colour is multiplied into albedo for `lit`, `character` and `cutout` (bake AO or tint into it,
  or leave it white). Export a colour attribute named `Col`.

### 3.5 Environment kit grid

- Dungeon: 4 m grid. Walls 4 m wide, 6 m tall, 0.6 m thick, pivot at the bottom centre of the wall's
  inner face. Floors 4 × 4 m tiles, top at Z=0. Door openings 2.4 m wide × 3.2 m tall.
- Village/forest: free placement, real-world scale (doors 2.1 m tall).

### 3.6 Audio

48 kHz, OGG Vorbis (`ffmpeg -c:a libvorbis -q:a 6`). Music loops seamlessly end-to-start; jingles do not loop.
SFX are short and normalised to about -3 dBFS peak; footsteps come in 4 variations
(`step_grass_1..4`, etc.).
