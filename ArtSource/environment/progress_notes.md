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
- **Climbable:** `Dng_Wall_Vines` and `Ruin_Tower` (-Y face) (`socket_climb_bottom` / `socket_climb_top`), ladders `Ladder_3m/5m` (climb face -Y),
  plus the ladders built into the stilt houses, `Deck_Platform` and `House_Ysolde`. Their positions are in the notes.
- **Glimmer** is one mesh. Swap the material for the value: `M_GlimmerGreen` 1, `M_GlimmerBlue` 5, `M_GlimmerRed` 20, `M_GlimmerViolet` 50.
- **Emissive materials** (`M_WindowGlow`, `M_Flame`, `M_RuneGlow`, `M_EyeAmber`, `M_SpiritGlow`, `M_MushroomGlow`) are good bloom
  sources. `M_WindowGlow` makes the round windows glow warmly, day and night.
- Foliage vertex colour R is 0 at the root and 1 at the tips, scaled per asset (grass: by height; trees: by height in the crown plus
  distance from the trunk). Bark is `lit` and does not sway.

## Polish pass (2026-11-03)

Model-by-model audit of every FBX from six angles (front 3/4, back 3/4, side, top-down, from below without ground, close-up)
plus an automated geometry lint, then fixes in the generators. QA tools (all read the EXPORTED FBX):

- `blender -b -P ArtSource/environment/audit_views.py -- [Category|Id ...]` -> `ArtSource/_renders/environment/_audit/<Cat>/<Id>.png`
- `blender -b -P ArtSource/environment/lint_geometry.py -- [Category|Id ...]` -> `_logs/lint.md`: inverted closed parts,
  floating solid parts (nothing within 3 cm and no intersection), coplanar same-facing faces of different parts (z-fighting),
  dungeon grid limits (x +-2.0, top 6.0, flat cap area). Remaining findings are hidden or same-material overlaps (see below).
- `blender -b -P ArtSource/environment/closeups.py -- <Cat>/<Id> name:x,y,z:tx,ty,tz[:fov] ...` -> `_audit/_close/`
- `dioramas.py -- dungeon_ceiling`: 12 x 12 m room with ceiling tiles at 6.0 + a neighbouring room's walls back to back
  (`_dioramas/dungeon_ceiling_inside.png`, `dungeon_wall_tops.png`).

What was wrong and what changed:

- **Half-timbered walls were inside out** (`env_arch.timber_wall`): the timber frame and the round windows were built on the
  INSIDE face of every wall of `House_Stilt_A/B` and `Shop_Pell`, so their outsides were blank plaster from all sides. The frame,
  windows (with sills) now sit on the outside, studs/braces never cross a window or door, corners get one stud (no doubles).
- **Gables / roofs:** the gable ends were single-sided triangles recessed behind the wall face, and the roof floated ~0.28 m
  above the eave walls (a slot into the attic). Roofs now sit on the walls (`gable_eave_for_wall`), gables are solid
  infill up to the roof underside with a king post, braces and a vent window (`gable_end`); roof slopes no longer share
  end planes at the ridge (z-fight) and the ridge cap overhangs. Chimney cap stones sit on the stack.
- `Shop_Pell`: back/side windows (were inside), interior seen through the counter (plank floor, shelves of pots/bundles),
  open apple crate with a false bottom (apples used to poke through a crate stacked on top), wares sit on the counter,
  barrels no longer clip the plinth, door fills its frame.
- Stump houses (`House_Stump_A/B/C`, `House_Ysolde`): buttress roots are rounded, tapered and more numerous (were thin
  blades) and never run up across a window; two back windows each; the woodpile no longer pushes into the trunk.
- `Footbridge`: planks sat 6 cm above the stringers; now on them; rail posts stand on the stringers; collider = deck surface.
- Props: `TrainingDummy` rope rings hugged nothing at the top (now follow the body), `BannerPole` emblem follows the banner,
  `Bench` seat sits on its legs, `Palisade_4m` rails touch the logs, `Fence_2m` rails end inside the posts, pots/woodpile/
  mushrooms rounder (more segments), mushrooms got bulbous feet and a skirt.
- **Dungeon walls**: tops are exactly 6.0 m (chipped cornice blocks used to poke up to 6.01-6.32, roots to 6.41), widths
  exactly +-2.0 (roots reached 2.07, arch piers 2.06), nothing behind y=0.6. `Dng_Wall_Roots` roots are smooth curves
  (were zig-zag polylines) capped flat under the cornice. Proud blocks never overlap; door voussoirs/lintel and arch
  end blocks no longer share a front plane. `Dng_Corner_Pillar`/`Dng_Pillar*` caps flat at 6.0.
- **`Dng_Ceiling` rebuilt** as a real tiling ceiling (thin soffit, rib, joists, periodic roots, root curtains); the old
  0.6 m block slab read as floating bricks.
- `Dng_Door_Locked`: the chains were loose rings 10-17 cm apart; now interlocking links hung from wall staples.
  `Dng_Ramp` curbs follow the slope (were a z-fighting strip at the base). `Dng_RootColumn_A/B`: strands capped (open tubes
  were visible from above), glowing mushrooms grow ON the strands (were floating spheres). Boss arena thorns rooted.
  Rune glyph strokes never share a plane.
- **Trees**: canopies are built from 3-card clumps (a cap facing out of the crown + an X pair containing the outward
  axis), so no clump is ever seen edge-on; extra clumps on the underside of the crown near existing ones thicken the
  canopy seen from below. Pines got a third, near-vertical card per spray. Giant trees: denser, lower dome whose clumps
  stay near their twigs (bare twigs used to hang below the leaves), smoother trunk/buttress geometry and the new 2048^2
  `T_BarkAncient` bark (deep mossy furrows, 2.4 m tile) on `M_BarkAncient` (also used by the stump houses). Logs: broken
  branch stubs instead of pegs.
- **Antlered Warden**: carved fur (mane locks, flank/leg strands), weathering cracks, darkened grooves, rain streaks and
  warm patches baked into vertex colour; moss decided on the smooth (uncarved) form, so it lies in clean patches instead of
  per-triangle confetti; finer, tapering stag head (cheeks, brow, nostrils, swept ears) and coronets at the antler bases;
  eyes ray-cast onto the face with a carved rim (they were buried 0.3 m inside the head; `socket_eye_L/R` moved with them);
  `M_Stone` texture now 2048^2. Doorway: the frame stones floated 0.4-1.8 m in front of the plinth; a gatehouse front now
  bridges both tiers, the frame/keystone sit flush on it, the oath runes lie in the stones' plane (they were rotated
  edge-on), the tunnel linings no longer z-fight, the arch roots hug the gatehouse and the spill-over roots hug the tier
  faces (projected onto the plinth) and keep clear of the doorway (the old exclusion test never fired).
- `StoneBridge`: the arch ring rose ABOVE the deck and parapets and the spandrel walls were self-intersecting (inverted);
  rise is now 2.4 m (ring and vault below the deck), vault reaches the spandrel walls.
- `Ruin_Wall_A/B/C`: no block without support below. Standing stones / waystone: runes projected onto the stone surface
  (they floated or sank).

New assets:

| Id | Size | Pivot | Objects / sockets | Notes |
|---|---|---|---|---|
| `Village/Footbridge_Long` | 7.0 m span (X) x 1.6 m, deck top z=0 at x=+-3.5, +0.6 m at the middle | deck centre line at the ends' height (z=0), centre of span | `collider` (walkable deck surface, faces up), `collider_rail_L/R` | same style as `Footbridge`, heavier stringers, cross-bracing under the crown; for the ~4.5 m village brook |
| `Trees/Stump_Island` | ~3.6 m wide foot, ~2.9 m top, roots to ~4 m from the centre; **top at exactly z=2.5** | base centre | `collider` (flat-topped cylinder r 1.41, top 2.5), `socket_chest` (0, 0.2, 2.5) | Training Grove centrepiece: sawn end-grain top with moss patches, buttress roots, bracket fungi, grass at the foot |
| `Field/Ruin_Tower` | 4.0 x 4.0 m (plinth course 0.12 proud), **walkable top at exactly z=7.0**, parapet stubs to 8.05 | base centre | `collider` (4 x 4 x 7 box), `collider_parapet_0..5`, `socket_climb_bottom` (0, -2.5, 0), `socket_climb_top` (0, -1.7, 7.0) | climbable vine lattice on the -Y face (x -1.6..1.6, z 0..7, 0.18 m proud); -Y top edge open; blocked doorway at the back, arrow slits, missing blocks, rubble |

Changed materials: `M_BarkAncient` now uses `T_BarkAncient_*` at 2.4 m per tile (was `T_BarkOak_*` at 3.2 m). No material
was renamed. Footprints, pivots and sockets of existing assets are unchanged except `Warden_Statue` (eye sockets on the
visible eyes) and `StoneBridge` (lower arch: same deck, same ends).

## Verification

- `ArtSource/environment/_logs/verify.md`: every FBX re-imported into a clean Blender scene. It checks sizes against the export log
  (catches axis or scale flips), that every material is `M_*` and in the manifest, UVs and `Col` on render meshes, LOD0/LOD1 pairs,
  and colliders without materials. Last run: see the summary line at the top of that file.
- Preview renders: `ArtSource/_renders/environment/<Category>/<Id>.png` and `_sheet_<Category>.png`. Dioramas built only from
  the exported FBX are in `ArtSource/_renders/environment/_dioramas/` (`village_corner*.png`, `dungeon_room.png`,
  `warden_grove.png`, `greenreach_field.png`). The renders are gitignored, so run `build_all.sh` to recreate them.

## Known issues / next steps

- Tree canopies are 3-card clumps with spherical normals: no edge-on slivers, but up close they still read as cards
  (alpha-clipped leaves). A billboard/impostor LOD2 for distant trees is not done yet. Giant tree LOD0 is ~20k tris.
- Cliff modules have flat end caps. Overlap neighbouring modules by about 0.6 m, or tuck the ends into terrain or another cliff.
- The Warden is still metaball-sculpted under the carving: from the ground it reads as a carved stag, but from straight in
  front at head height the muzzle is a little long/soft. LOD0 is ~45k tris (the landmark of the slice); LOD1 ~11k.
- Lint leftovers (all invisible or same-material): coplanar bottom faces of chest bodies/trims at z=0, crossing bars of
  `Dng_Door_Bars`, two flagstones of the boss-arena floor, sliver triangles at the gable/wall joints of the timber houses,
  `Cliff_Corner_A` faces below ground, `Dng_Brazier` embers (a separate child object, lint checks objects one by one).
- Terrain textures are 1024^2. 2048 would sharpen close-ups of paths. The generators take `N` at the top of the file.
- No water meshes. Water (river, brook, well surface) belongs to the shader/level workstream. The well and the river banks leave room for it.
