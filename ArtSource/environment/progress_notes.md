## UI art: `Assets/Game/Art/UI/`

| File(s) | Size | Notes |
|---|---|---|
| `Hearts/UI_Heart_{Full,3Q,Half,1Q,Empty}.png` | 128^2 | Quarters fill clockwise from the top-left lobe. Empty is a dark socket with the rim. |
| `Icons/UI_Icon_Glimmer.png`, `UI_Icon_Key.png` | 128^2 | Currency counter / small-key counter. The glimmer icon is green; tint it with the sprite colour for other values if needed. |
| `Items/UI_Item_{Sword,Shield,Sling,Pipe,EmberBranch,Seeds,Map,Compass,BossKey,SmallKey,HeartContainer,HeartPiece}.png` | 256^2 | Rendered from the real FBX: character props (`Characters/Props/*`) with the character manifest materials, and environment pickups. Dark outline + soft shadow baked in. |
| `Panels/UI_Panel_Dialogue.png` | 512x256 | Leather frame, parchment centre, gold leaf-and-gem corner ornaments. **9-slice border 64 px** on all sides. |
| `Panels/UI_Panel_Parchment.png` | 256^2 | Menus and item cards. **9-slice border 48 px**. |
| `Panels/UI_Panel_Small.png` | 128x64 | HUD backer (counters). **9-slice border 24 px**. |
| `Glyphs/UI_Btn_{A,B,X,Y,LB,RB,LT,RT,Start,Back,LStick,RStick,DPad}.png` | 128^2 | Controller prompts (Xbox naming/colours, DESIGN section 2). |
| `Logo/UI_Logo_Elderglen.png` | 2048 x ~660 | Title logo: gold "ELDERGLEN" over a dark-green outline, subtitle "The Verdant Oath", gold leaf flourishes. Transparent, includes a soft drop shadow. |

All PNGs are RGBA with straight alpha. Import as Sprite (2D and UI) and set the 9-slice borders above in the Sprite Editor.

**Fonts** (`Assets/Game/Art/Fonts/`, SIL OFL; the licence files sit next to them):
`CinzelDecorative-{Regular,Bold,Black}.ttf` (titles, display), `Cinzel-VariableWeight.ttf` (UI labels, small caps),
`Alegreya-VariableWeight.ttf` + `Alegreya-Italic-VariableWeight.ttf` (dialogue and body text). The variable fonts
import at their default (Regular) instance in TextMeshPro. Create Bold font assets from the variable files if needed.

## Integration notes for Unity

- **Rotating kit pieces:** every asset's "front" is local -Y in Blender, which is **+Z (forward) in Unity**.
  To make a dungeon wall's inner face look into a room, give the wall a yaw that points its local forward at the room
  centre. The diorama script `ArtSource/environment/dioramas.py` shows a correct 12 x 12 m room: walls on the +Y edge at yaw 0,
  the +X edge at -90 deg, the -X edge at +90 deg (Blender degrees about Z).
- **Moving parts are child objects with their pivot on the axis.** Animate the child, not the root:
  `VillageGate/door_L, door_R` (Z hinge), `WaterWheel/wheel` (X axle), `Dng_Chest_*/lid` (X hinge, open about -100 deg),
  `Dng_Door_Locked/lock`, `Dng_Door_Boss/lock`, `Dng_FloorSwitch/plate` (down 0.07 m),
  `Dng_EyeSwitch/iris, lids` (lids stored at scale Z 0.08 = open), `Dng_SpikeTrap/spikes` (+Z 0.68 m),
  `Dng_Torch_Wall/embers` and `Dng_Brazier/embers` (hide when unlit), `Dng_BossArena/walls, ceiling_web`.
- **Fire, smoke and glow are not modelled.** Spawn VFX and lights at `socket_light*` (lanterns, torches, braziers, Ysolde's seed pods,
  the Warden doorway) and `socket_smoke*` (chimneys). The Warden statue has `socket_entrance`, `socket_eye_L/R` and `socket_spirit`.
  The boss arena has `socket_boss_ceiling`, `socket_boss_floor` and `socket_entrance`. Chests have `socket_item`.
- **Cuttable bushes** (`Bush_Cuttable_A/B`) and **breakable pots/crates/barrels** are single meshes. Swap them for VFX + loot on hit.
- **Bombable wall:** `Dng_Wall_Cracked` (with `socket_bomb`) becomes `Dng_Wall_Cracked_Open` (same pivot) after the blast.
- **Climbable:** `Dng_Wall_Vines` (`socket_climb_bottom` / `socket_climb_top`), ladders `Ladder_3m/5m` (climb face -Y),
  plus the ladders built into the stilt houses, `Deck_Platform` and `House_Ysolde`. Their positions are in the notes.
- **Glimmer** is one mesh. Swap the material for the value: `M_GlimmerGreen` 1, `M_GlimmerBlue` 5, `M_GlimmerRed` 20, `M_GlimmerViolet` 50.
- **Emissive materials** (`M_WindowGlow`, `M_Flame`, `M_RuneGlow`, `M_EyeAmber`, `M_SpiritGlow`, `M_MushroomGlow`) are good bloom
  sources. `M_WindowGlow` makes the round windows glow warmly, day and night.
- Foliage vertex colour R is 0 at the root and 1 at the tips, scaled per asset (grass: by height; trees: by height in the crown plus
  distance from the trunk). Bark is `lit` and does not sway.

## Verification

- `ArtSource/environment/_logs/verify.md`: every FBX re-imported into a clean Blender scene. It checks sizes against the export log
  (catches axis or scale flips), that every material is `M_*` and in the manifest, UVs and `Col` on render meshes, LOD0/LOD1 pairs,
  and colliders without materials. Last run: see the summary line at the top of that file.
- Preview renders: `ArtSource/_renders/environment/<Category>/<Id>.png` and `_sheet_<Category>.png`. Dioramas built only from
  the exported FBX are in `ArtSource/_renders/environment/_dioramas/` (`village_corner*.png`, `dungeon_room.png`,
  `warden_grove.png`, `greenreach_field.png`). The renders are gitignored, so run `build_all.sh` to recreate them.

## Known issues / next steps

- The tree canopies are hand-placed cluster cards with spherical normals. They read well at mid and long range, but cards can
  still show edge-on near silhouettes up close. A billboard/impostor LOD2 for distant trees is not done yet.
- Cliff modules have flat end caps. Overlap neighbouring modules by about 0.6 m, or tuck the ends into terrain or another cliff.
- The Warden's body is metaball-sculpted. It reads at gameplay distance but is soft up close: no carved fur or muscle detail yet.
- Terrain textures are 1024^2. 2048 would sharpen close-ups of paths. The generators take `N` at the top of the file.
- No water meshes. Water (river, brook, well surface) belongs to the shader/level workstream. The well and the river banks leave room for it.
