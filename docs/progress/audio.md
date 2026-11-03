# Audio progress (audio workstream)

Status: **complete first pass, all requested assets delivered** — 185 files in `Assets/Game/Audio/`
(9 music loops, 10 jingles, 5 Reed Pipe notes, 2 Reed Pipe songs, 105 SFX files, 6 ambience loops,
48 voice syllables). Regenerate with `Tools/audio/build_all.sh`; see `Tools/audio/README.md`.

Format (contract 3.6): OGG Vorbis 48 kHz, `libvorbis -q:a 6`. Music and ambience are stereo;
world SFX are mono (for 3D sources); UI, pickups, Fen and magic SFX are stereo.

## Reed Pipe (gameplay needs this)

Pipe pitches (G major pentatonic): **A = D5, down = E5, right = G5, left = A5, up = B5**
(`pipe_note_a/down/right/left/up`).

| Song | Button sequence | Pitches | Rhythm (beats) | Effect |
|---|---|---|---|---|
| Song of Dawn | **A, right, down, left, right, up** | D5 G5 E5 A5 G5 B5 | ½ 1 ½ 1 ½ 2½ (2/4, 92 bpm) | swaps day and night |
| Warden's Lullaby | **up, left, down, right, left, A, down** | B5 A5 E5 G5 A5 D5 E5 | 2 1 3 2 1 2 4 (3/4, 84 bpm) | opens song-sealed doors, calms the Warden |

`song_dawn` / `song_warden_lullaby` are the performed pieces (the solo phrase, then an accompanied
reprise). Play them once the player has entered the full sequence (silence or duck the music).
The Warden's Lullaby melody is also the basis of `warden_grove`, and `amb_wind_grove`'s chimes
use the pipe's five-note scale.

## Integration notes

- **Loops**: every music/ambience file and `block_push_loop`, `torch_loop` loops sample-exact
  end-to-start (tick *Loop* on the AudioSource). Music files start 20 ms before the downbeat and
  contain their own reverb tail, so no crossfade is needed. Area changes: crossfade music ~1-2 s.
- **Jingles** do not loop. Duck music (about -12 dB, or pause it) under `jingle_item_get`,
  `jingle_heart_container`, `jingle_song_learned`, `jingle_boss_defeated`, `jingle_game_over`;
  the short ones (`small_item`, `puzzle_solved`, `secret`, `door_unlock`) can play over -6 dB music.
  `jingle_chest_open` is built to lead straight into `jingle_item_get` (it ends on an unresolved A).
- **Variants**: names ending `_1.._n` are interchangeable; pick randomly and avoid repeating the
  last one. Add ±3 % pitch and ±1.5 dB volume randomisation for footsteps, swings and hits.
- **Footsteps** are normalised to -6 dBFS peak (quieter than other SFX on purpose).
- **Voices**: `voice_<npc>_1..8` — play one random syllable roughly every 2-3 typed characters
  (Ysolde and Bram are slower, Kit and Tamsin faster), skipping punctuation and spaces.
- **Pipe notes**: steady body from 0.05 s to 1.5 s, then a natural release; on button release,
  fade out over 0.1-0.2 s. Loop is not needed for normal note lengths.
- **Loudness**: music -16 LUFS integrated, ≤ -1 dBTP; jingles -14.5..-17 LUFS; ambience -24 LUFS;
  SFX peak -3 dBFS (UI -6..-12). A mixer with Music 0 dB / SFX 0 dB / Ambience 0 dB is balanced.

## Music overview

| Track | Key / metre / tempo | Form | Lead colours |
|---|---|---|---|
| `title` | D major 4/4 84 bpm | intro, A (ocarina), A' (violins + horn counter), B (oboe, B minor), A'' tutti, outro | ocarina, horns, harp, strings, celesta, timpani |
| `mossbrook` | F major 6/8 | intro, A (flute), A' (+ clarinet counter, harp), B (fiddle, D minor), A'' (strings + flute descant), C (clarinet, Bb), turnaround | flute, fiddle, pizzicato oom-pah, accordion, bassoon, shaker |
| `greenreach_day` | D major 126 bpm | main theme as a gallop (A, A'), field tune (B, B'), B minor bridge, tutti A'', woodwind cool-down | horns, violins, trumpet, gallop strings, timpani, snare |
| `greenreach_night` | D dorian 76 bpm | stars intro, theme on flute, harp interlude, theme on low clarinet | flute, clarinet, harp, celesta, string harmonics |
| `warden_grove` | E minor 3/4 66 bpm | Lullaby on flute, then wordless choir, then violins | choir, harp, soft synth mist, bells |
| `rootdeep` | C minor 92 bpm | drone intro, ostinato + bassoon tune, + horns, tremolo B section, break, tutti, lament | low strings ostinato, bassoon, horns, toms, kalimba/marimba plinks, choir |
| `miniboss` | A minor 140 bpm | intro, horn motif, + trumpets, tension B, tutti | spiccato strings, horns, brass stabs, temple blocks, timpani |
| `boss` | D minor/phrygian 156 bpm | intro, trombone theme, + choir, rising B, taiko break, tutti | trombones, horns, choir, taiko, low piano, hammering strings |
| `shop` | Bb major swing 112 bpm | A (clarinet), A' (marimba + bassoon), B (flute), A'' (pizz + glock) | clarinet, marimba, bassoon, brushes |

Main theme (title, A section, D major): `D5. E F# E D | B5- A G F# | G. F# E B4 | E5-- (A4 C#5) | D. E F# E D | E G C6- | B5. A G F# E | D--`
— it reappears as the Greenreach gallop, the night theme (dorian) and the boss-defeated fanfare.

## Verification (numeric listen-check)

`Tools/audio/check_audio.py` decodes every OGG and checks length, sample rate, true peak, EBU R128
loudness (cross-checked with `ffmpeg ebur128`), DC offset, clipping, loop seam continuity (step
across the seam vs. the file's 99.5th-percentile sample step) and isolated clicks in quiet passages.
Last run: **185 files, 0 issues**. All loops have seam steps 0.01–0.2× a normal sample step.
Waveform + spectrogram PNGs (`_build/png/`) and score piano rolls (`_build/roll/`) were reviewed;
`gen_music.py` also reports semitone clashes and stem balance per track.

## Known issues / next steps

- Not yet heard in-engine; everything was checked numerically and visually only. A listening pass in
  Unity may call for per-track gain tweaks (each is one number in the generator).
- The soundfont is General MIDI quality (MuseScore_General): orchestral but not sample-library grade.
  Mixing, reverb and humanisation hide most of it; solo strings are the weakest timbre.
- Voices and hero grunts are formant-synthesised: characterful and wordless, but clearly synthetic.
- Not requested but likely useful later: a `danger`/combat stinger loop, `item_get` variants per item
  tier, a menu-open/inventory jingle, separate stereo music stems for adaptive layering (the
  generator already renders per-part stems in `_build/stems/`).

## Log

- 2026-11-02: Pipeline built (MIDI -> FluidSynth stems -> Python mix/master, loops by tail wrap).
  Delivered core playtest set first (mossbrook, greenreach_day, rootdeep, title, jingles, pipe notes
  and songs, all SFX), then ambience, voices, greenreach_night, warden_grove, miniboss, boss, shop.
  Fixed: limiter edge dip at loop ends, non-circular filters in loops, truncated chime tails (clicks),
  temple blocks preset only mapping keys 58-62 (part was silent).

<!-- table -->

## Files

Generated by `Tools/audio/make_doc.py` from the last `check_audio.py` run. Lengths in seconds; LUFS is integrated loudness; dBTP is true peak.

### Music (26 files) — `Assets/Game/Audio/Music/`

| id | length | loop | ch | LUFS | dBTP | for |
|---|---|---|---|---|---|---|
| `boss` | 73.85 | yes | 2 | -16.0 | -2.2 | Gorrath the Thornmother: D minor/phrygian, trombones, choir, taiko, hammering low strings. |
| `greenreach_day` | 114.29 | yes | 2 | -16.0 | -4.0 | Greenreach field by day: the main theme as a gallop + field tune (D major). |
| `greenreach_night` | 88.42 | yes | 2 | -16.0 | -3.1 | Greenreach at night: the main theme in D dorian, sparse alto flute/clarinet, celesta stars. |
| `jingle_boss_defeated` | 12.07 | no | 2 | -14.5 | -3.7 | Gorrath defeated (victory fanfare quoting the main theme). |
| `jingle_chest_open` | 4.92 | no | 2 | -16.5 | -4.2 | Chest lid build-up; ends on a suspended A that resolves into jingle_item_get. |
| `jingle_door_unlock` | 5.07 | no | 2 | -17.0 | -4.7 | Locked/boss door opened with a key. |
| `jingle_game_over` | 10.81 | no | 2 | -17.0 | -6.3 | Game over. |
| `jingle_heart_container` | 9.66 | no | 2 | -15.0 | -2.8 | Heart container obtained. |
| `jingle_item_get` | 6.14 | no | 2 | -14.5 | -3.9 | Major item obtained (held overhead). Duck music under it. |
| `jingle_puzzle_solved` | 4.10 | no | 2 | -16.0 | -7.0 | Puzzle solved (bars open, block in place, torches lit). |
| `jingle_secret` | 5.65 | no | 2 | -16.5 | -4.8 | Secret found / hidden path revealed. |
| `jingle_small_item` | 2.93 | no | 2 | -15.9 | -5.6 | Minor item / small key / seeds obtained. |
| `jingle_song_learned` | 6.68 | no | 2 | -14.6 | -8.6 | A Reed Pipe song learned. |
| `miniboss` | 68.57 | yes | 2 | -16.0 | -1.9 | Barkknight fight: A minor spiccato ostinato, horns, brass stabs, temple blocks. |
| `mossbrook` | 90.00 | yes | 2 | -16.0 | -3.3 | Mossbrook village (F major 6/8 lilt: flute, fiddle, pizzicato, accordion). |
| `pipe_note_a` | 2.73 | no | 2 | -16.9 | -13.7 | Reed Pipe note A = D5. Steady body 0.05-1.5 s; fade 0.1-0.2 s on release. |
| `pipe_note_down` | 2.70 | no | 2 | -16.9 | -14.0 | Reed Pipe note down = E5. |
| `pipe_note_left` | 2.75 | no | 2 | -16.9 | -14.5 | Reed Pipe note left = A5. |
| `pipe_note_right` | 2.69 | no | 2 | -16.9 | -14.6 | Reed Pipe note right = G5. |
| `pipe_note_up` | 2.64 | no | 2 | -16.9 | -14.0 | Reed Pipe note up = B5. |
| `rootdeep` | 125.22 | yes | 2 | -16.0 | -1.6 | Rootdeep Hollow dungeon: C minor low ostinato, frame drums, bassoon tune, tremolo strings. |
| `shop` | 68.57 | yes | 2 | -16.0 | -1.3 | Pell's shop: playful Bb major swing (clarinet, marimba, bassoon, brushes). |
| `song_dawn` | 14.14 | no | 2 | -15.9 | -10.4 | Song of Dawn performed (solo + accompanied reprise); play after the player completes it. |
| `song_warden_lullaby` | 27.33 | no | 2 | -15.9 | -10.1 | Warden's Lullaby performed (solo + accompanied reprise). |
| `title` | 114.29 | yes | 2 | -16.0 | -2.6 | Title screen / main theme 'The Verdant Oath' (D major). The game's signature melody. |
| `warden_grove` | 60.00 | yes | 2 | -16.0 | -2.4 | The Warden's Grove: sacred, misty; choir, harp, built on the Warden's Lullaby (E minor 3/4). |

### SFX (105 files) — `Assets/Game/Audio/SFX/`

| id | length | loop | ch | LUFS | dBTP | for |
|---|---|---|---|---|---|---|
| `barkknight_clank_1` | 0.81 | no | 1 | -23.1 | -3.1 | Barkknight armour/axe impact, footfalls. |
| `barkknight_clank_2` | 0.85 | no | 1 | -20.3 | -2.9 | Barkknight armour/axe impact, footfalls. |
| `bars_open` | 2.04 | no | 1 | -17.1 | -2.9 | Iron bars rise. |
| `block_push_loop` | 2.00 | yes | 1 | -17.3 | -4.0 | Stone block being pushed/pulled (loop while moving). |
| `boss_die` | 4.52 | no | 1 | -15.9 | -3.3 | Gorrath's death. |
| `boss_hit_1` | 1.01 | no | 1 | -18.6 | -3.0 | Gorrath takes damage (eye struck). |
| `boss_hit_2` | 1.04 | no | 1 | -19.6 | -2.9 | Gorrath takes damage (eye struck). |
| `boss_roar` | 2.75 | no | 1 | -14.2 | -2.6 | Gorrath roar. |
| `bush_cut_1` | 0.62 | no | 1 | -20.7 | -3.5 | Bush cut. |
| `bush_cut_2` | 0.60 | no | 1 | -20.2 | -3.2 | Bush cut. |
| `chest_big_open` | 2.03 | no | 1 | -22.6 | -3.2 | Big chest opened (play jingle_chest_open with it). |
| `chest_small_open` | 1.23 | no | 1 | -22.0 | -3.1 | Small chest opened. |
| `door_slide` | 2.20 | no | 1 | -16.0 | -2.9 | Stone dungeon door slides open/shut. |
| `door_unlock` | 0.95 | no | 1 | -20.1 | -2.9 | Key turns in a lock. |
| `duskwing_flap_1` | 0.38 | no | 1 | -19.9 | -5.2 | Duskwing wing flaps (loop-friendly one-shot). |
| `duskwing_flap_2` | 0.38 | no | 1 | -21.2 | -5.1 | Duskwing wing flaps (loop-friendly one-shot). |
| `duskwing_screech_1` | 0.96 | no | 1 | -12.2 | -8.6 | Duskwing swoop screech. |
| `duskwing_screech_2` | 0.85 | no | 1 | -12.3 | -9.0 | Duskwing swoop screech. |
| `enemy_die_1` | 1.43 | no | 1 | -17.9 | -2.8 | Enemy defeated: puff/burst. |
| `enemy_die_2` | 1.41 | no | 1 | -20.1 | -3.2 | Enemy defeated: puff/burst. |
| `enemy_hit_1` | 0.30 | no | 1 | -20.4 | -3.4 | Generic enemy takes damage. |
| `enemy_hit_2` | 0.30 | no | 1 | -18.9 | -3.0 | Generic enemy takes damage. |
| `enemy_hit_3` | 0.30 | no | 1 | -19.7 | -3.0 | Generic enemy takes damage. |
| `eye_switch_hit` | 3.12 | no | 2 | -21.8 | -2.2 | Eye switch hit by a seed. |
| `fen_hey` | 2.25 | no | 2 | -18.5 | -5.0 | Fen calls for attention ('Hey!', two-note chime). |
| `fen_listen` | 2.32 | no | 2 | -17.3 | -6.0 | Fen: 'Listen' (three-note call). |
| `fen_watch_out` | 2.11 | no | 2 | -16.3 | -6.9 | Fen: 'Watch out!' (urgent repeated chime). |
| `glimmer_pickup_1` | 2.00 | no | 2 | -15.7 | -2.8 | Green/blue glimmer collected. |
| `glimmer_pickup_2` | 2.00 | no | 2 | -16.3 | -3.2 | Green/blue glimmer collected. |
| `glimmer_pickup_big` | 3.15 | no | 2 | -13.6 | -3.0 | Red/violet glimmer collected. |
| `grass_cut_1` | 0.30 | no | 1 | -20.4 | -3.8 | Grass tuft cut. |
| `grass_cut_2` | 0.30 | no | 1 | -20.3 | -4.0 | Grass tuft cut. |
| `grass_cut_3` | 0.30 | no | 1 | -18.3 | -3.6 | Grass tuft cut. |
| `heart_pickup` | 1.04 | no | 2 | -15.4 | -3.1 | Recovery heart collected. |
| `hero_attack_1` | 0.28 | no | 1 | -13.2 | -3.0 | Wren's attack shout (wordless). |
| `hero_attack_2` | 0.21 | no | 1 | -17.7 | -2.9 | Wren's attack shout (wordless). |
| `hero_attack_3` | 0.26 | no | 1 | -15.5 | -3.1 | Wren's attack shout (wordless). |
| `hero_fall` | 1.24 | no | 1 | -14.1 | -2.9 | Wren falls into a pit / off a cliff. |
| `hero_hurt_1` | 0.25 | no | 1 | -15.5 | -3.0 | Wren hurt (wordless). |
| `hero_hurt_2` | 0.22 | no | 1 | -18.2 | -2.8 | Wren hurt (wordless). |
| `hero_hurt_3` | 0.23 | no | 1 | -16.5 | -3.1 | Wren hurt (wordless). |
| `jump` | 0.22 | no | 1 | -19.0 | -3.2 | Jump take-off (auto-jump off ledges). |
| `key_pickup` | 2.70 | no | 2 | -15.1 | -2.9 | Small key collected. |
| `land_1` | 0.35 | no | 1 | -17.6 | -3.1 | Landing from a jump/fall. |
| `land_2` | 0.35 | no | 1 | -19.9 | -2.8 | Landing from a jump/fall. |
| `low_health_beep` | 0.40 | no | 1 | -15.6 | -10.0 | Low-health warning; repeat every ~1.2 s while at <= 1 heart. |
| `podspitter_spit_1` | 0.30 | no | 1 | -17.9 | -3.0 | Podspitter spits a seed. |
| `podspitter_spit_2` | 0.30 | no | 1 | -17.2 | -3.1 | Podspitter spits a seed. |
| `pot_break_1` | 0.80 | no | 1 | -18.6 | -2.9 | Pot smashed. |
| `pot_break_2` | 0.76 | no | 1 | -20.6 | -3.1 | Pot smashed. |
| `roll_1` | 0.56 | no | 1 | -15.2 | -2.9 | Forward roll. |
| `roll_2` | 0.58 | no | 1 | -15.9 | -2.9 | Forward roll. |
| `save` | 4.57 | no | 2 | -18.2 | -4.9 | Game saved. |
| `seed_hit_1` | 0.17 | no | 1 | -24.6 | -2.5 | Seed hits a surface. |
| `seed_hit_2` | 0.15 | no | 1 | -25.9 | -3.1 | Seed hits a surface. |
| `seed_shot_1` | 0.30 | no | 1 | -17.8 | -3.0 | Seed Sling fired. |
| `seed_shot_2` | 0.30 | no | 1 | -19.1 | -2.9 | Seed Sling fired. |
| `shield_block_1` | 0.45 | no | 1 | -21.5 | -2.9 | Attack blocked by the Bark Shield. |
| `shield_block_2` | 0.45 | no | 1 | -20.5 | -3.0 | Attack blocked by the Bark Shield. |
| `shield_block_3` | 0.45 | no | 1 | -21.9 | -3.0 | Attack blocked by the Bark Shield. |
| `shield_raise_1` | 0.25 | no | 1 | -21.1 | -3.1 | Shield raised. |
| `shield_raise_2` | 0.25 | no | 1 | -21.2 | -3.0 | Shield raised. |
| `sling_draw` | 0.45 | no | 1 | -16.7 | -7.7 | Seed Sling drawn/aimed. |
| `snapvine_snap_1` | 0.31 | no | 1 | -24.5 | -2.5 | Snapvine lunges and bites. |
| `snapvine_snap_2` | 0.31 | no | 1 | -24.6 | -3.1 | Snapvine lunges and bites. |
| `spin_attack` | 0.75 | no | 1 | -12.0 | -3.2 | Spin attack release. |
| `step_grass_1` | 0.17 | no | 1 | -23.5 | -6.3 | Footstep on grass/earth. |
| `step_grass_2` | 0.20 | no | 1 | -25.7 | -5.7 | Footstep on grass/earth. |
| `step_grass_3` | 0.19 | no | 1 | -24.7 | -6.0 | Footstep on grass/earth. |
| `step_grass_4` | 0.19 | no | 1 | -27.5 | -6.0 | Footstep on grass/earth. |
| `step_stone_1` | 0.11 | no | 1 | -26.1 | -5.6 | Footstep on stone. |
| `step_stone_2` | 0.13 | no | 1 | -26.5 | -5.6 | Footstep on stone. |
| `step_stone_3` | 0.12 | no | 1 | -26.6 | -6.0 | Footstep on stone. |
| `step_stone_4` | 0.13 | no | 1 | -29.6 | -5.4 | Footstep on stone. |
| `step_wood_1` | 0.25 | no | 1 | -23.8 | -6.0 | Footstep on wooden floors/bridges. |
| `step_wood_2` | 0.25 | no | 1 | -25.6 | -6.0 | Footstep on wooden floors/bridges. |
| `step_wood_3` | 0.25 | no | 1 | -24.3 | -5.9 | Footstep on wooden floors/bridges. |
| `step_wood_4` | 0.25 | no | 1 | -25.8 | -5.8 | Footstep on wooden floors/bridges. |
| `swing_1` | 0.24 | no | 1 | -16.7 | -2.9 | Sword swing (combo slashes). |
| `swing_2` | 0.27 | no | 1 | -16.4 | -2.9 | Sword swing (combo slashes). |
| `swing_3` | 0.22 | no | 1 | -19.2 | -3.4 | Sword swing (combo slashes). |
| `swing_heavy` | 0.42 | no | 1 | -15.0 | -3.4 | Combo finisher / jump attack swing. |
| `switch_press` | 0.66 | no | 1 | -21.0 | -3.0 | Floor switch pressed. |
| `sword_hit_flesh_1` | 0.32 | no | 1 | -19.6 | -3.1 | Blade hits a creature. |
| `sword_hit_flesh_2` | 0.32 | no | 1 | -20.4 | -3.0 | Blade hits a creature. |
| `sword_hit_flesh_3` | 0.32 | no | 1 | -20.8 | -3.8 | Blade hits a creature. |
| `sword_hit_stone_1` | 0.90 | no | 1 | -24.0 | -3.0 | Blade hits stone/metal: clang + sparks (walls, deflects). |
| `sword_hit_stone_2` | 0.90 | no | 1 | -26.2 | -3.2 | Blade hits stone/metal: clang + sparks (walls, deflects). |
| `sword_hit_stone_3` | 0.90 | no | 1 | -23.1 | -2.7 | Blade hits stone/metal: clang + sparks (walls, deflects). |
| `sword_hit_wood_1` | 0.33 | no | 1 | -21.4 | -3.0 | Blade hits wood (Barkknight shield, posts, Twiglings). |
| `sword_hit_wood_2` | 0.35 | no | 1 | -21.6 | -3.1 | Blade hits wood (Barkknight shield, posts, Twiglings). |
| `sword_hit_wood_3` | 0.34 | no | 1 | -23.5 | -3.0 | Blade hits wood (Barkknight shield, posts, Twiglings). |
| `text_blip` | 0.05 | no | 2 | -29.0 | -11.9 | Dialogue text tick (when no NPC voice). |
| `text_next` | 0.55 | no | 2 | -22.8 | -7.9 | Dialogue advance. |
| `torch_ignite` | 1.24 | no | 1 | -21.4 | -3.2 | Torch lit (Ember Branch). |
| `torch_loop` | 4.00 | yes | 1 | -26.6 | -8.0 | Burning torch (3D, loop, low volume). |
| `twigling_rattle_1` | 1.05 | no | 1 | -19.7 | -2.9 | Twigling rises / shambles (rattling twigs). |
| `twigling_rattle_2` | 1.09 | no | 1 | -19.0 | -2.7 | Twigling rises / shambles (rattling twigs). |
| `ui_back` | 0.85 | no | 2 | -19.7 | -7.1 | Menu back/cancel. |
| `ui_close_menu` | 1.02 | no | 2 | -21.1 | -6.1 | Pause menu closes. |
| `ui_move` | 0.15 | no | 2 | -29.1 | -9.0 | Menu cursor move. |
| `ui_open_menu` | 1.22 | no | 2 | -19.4 | -5.9 | Pause menu opens. |
| `ui_select` | 1.32 | no | 2 | -21.9 | -6.0 | Menu confirm. |
| `water_splash_1` | 0.99 | no | 1 | -21.8 | -3.0 | Entering water / object into water. |
| `water_splash_2` | 0.98 | no | 1 | -20.6 | -3.0 | Entering water / object into water. |

### Ambience (6 files) — `Assets/Game/Audio/Ambience/`

| id | length | loop | ch | LUFS | dBTP | for |
|---|---|---|---|---|---|---|
| `amb_brook` | 40.00 | yes | 2 | -24.3 | -13.1 | Brook / water-wheel (3D emitter near water). |
| `amb_dungeon` | 60.00 | yes | 2 | -24.1 | -6.8 | Rootdeep Hollow: drips, low drone, distant creaks and rumbles. |
| `amb_field_day` | 50.00 | yes | 2 | -24.2 | -10.4 | Greenreach by day: wind gusts, grass, larks. |
| `amb_field_night` | 50.00 | yes | 2 | -24.0 | -7.9 | Greenreach at night: crickets, breeze, distant owl. |
| `amb_forest_day` | 60.00 | yes | 2 | -24.2 | -9.7 | Mossbrook / forest by day: birds, leaves, distant brook. |
| `amb_wind_grove` | 60.00 | yes | 2 | -24.0 | -11.9 | Warden's Grove: mystical breeze, wind chimes on the pipe's scale. |

### Voice (48 files) — `Assets/Game/Audio/Voice/`

| id | length | loop | ch | LUFS | dBTP | for |
|---|---|---|---|---|---|---|
| `voice_bram_1` | 0.45 | no | 1 | -16.0 | -3.1 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_2` | 0.32 | no | 1 | -17.0 | -2.9 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_3` | 0.32 | no | 1 | -18.3 | -3.0 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_4` | 0.36 | no | 1 | -18.2 | -2.9 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_5` | 0.34 | no | 1 | -16.6 | -3.1 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_6` | 0.33 | no | 1 | -17.1 | -3.0 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_7` | 0.45 | no | 1 | -16.2 | -3.2 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_bram_8` | 0.33 | no | 1 | -20.7 | -2.6 | Bram speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_1` | 0.26 | no | 1 | -15.2 | -2.9 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_2` | 0.26 | no | 1 | -16.3 | -3.0 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_3` | 0.30 | no | 1 | -15.4 | -3.2 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_4` | 0.23 | no | 1 | -19.6 | -2.9 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_5` | 0.25 | no | 1 | -18.4 | -2.9 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_6` | 0.27 | no | 1 | -19.2 | -3.1 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_7` | 0.25 | no | 1 | -16.4 | -3.0 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_kit_8` | 0.25 | no | 1 | -17.0 | -2.7 | Kit speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_1` | 0.29 | no | 1 | -14.3 | -3.0 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_2` | 0.32 | no | 1 | -13.9 | -2.8 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_3` | 0.30 | no | 1 | -13.2 | -3.0 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_4` | 0.32 | no | 1 | -14.4 | -2.9 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_5` | 0.28 | no | 1 | -14.3 | -3.0 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_6` | 0.28 | no | 1 | -13.6 | -2.9 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_7` | 0.28 | no | 1 | -14.6 | -2.9 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_lia_8` | 0.28 | no | 1 | -14.9 | -2.9 | Lia speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_1` | 0.30 | no | 1 | -16.4 | -3.0 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_2` | 0.32 | no | 1 | -18.8 | -2.8 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_3` | 0.30 | no | 1 | -17.1 | -2.9 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_4` | 0.30 | no | 1 | -15.4 | -2.9 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_5` | 0.33 | no | 1 | -16.2 | -3.0 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_6` | 0.29 | no | 1 | -19.5 | -3.0 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_7` | 0.33 | no | 1 | -13.7 | -2.9 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_pell_8` | 0.28 | no | 1 | -18.9 | -2.4 | Pell speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_1` | 0.23 | no | 1 | -19.9 | -3.0 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_2` | 0.27 | no | 1 | -14.6 | -3.0 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_3` | 0.25 | no | 1 | -13.4 | -3.1 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_4` | 0.28 | no | 1 | -14.0 | -2.9 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_5` | 0.29 | no | 1 | -12.3 | -3.0 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_6` | 0.28 | no | 1 | -14.0 | -2.9 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_7` | 0.27 | no | 1 | -14.2 | -3.1 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_tamsin_8` | 0.28 | no | 1 | -15.4 | -2.9 | Tamsin speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_1` | 0.35 | no | 1 | -13.3 | -3.0 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_2` | 0.36 | no | 1 | -14.1 | -3.0 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_3` | 0.36 | no | 1 | -13.5 | -3.1 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_4` | 0.40 | no | 1 | -12.4 | -3.0 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_5` | 0.38 | no | 1 | -13.1 | -3.0 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_6` | 0.37 | no | 1 | -10.4 | -2.8 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_7` | 0.36 | no | 1 | -13.2 | -2.9 | Ysolde speech-babble syllable; pick one at random every few typed characters. |
| `voice_ysolde_8` | 0.30 | no | 1 | -15.6 | -2.9 | Ysolde speech-babble syllable; pick one at random every few typed characters. |

