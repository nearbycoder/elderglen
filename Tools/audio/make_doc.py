"""Regenerate the asset table in docs/progress/audio.md from Tools/audio/_build/check.tsv.

    .venv/bin/python Tools/audio/check_audio.py && .venv/bin/python Tools/audio/make_doc.py

The prose above the '<!-- table -->' marker in the doc is kept; everything below it is rewritten.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DOC = os.path.join(ROOT, "docs", "progress", "audio.md")
TSV = os.path.join(HERE, "_build", "check.tsv")

PURPOSE = {
    # music loops
    "title": "Title screen / main theme 'The Verdant Oath' (D major). The game's signature melody.",
    "mossbrook": "Mossbrook village (F major 6/8 lilt: flute, fiddle, pizzicato, accordion).",
    "greenreach_day": "Greenreach field by day: the main theme as a gallop + field tune (D major).",
    "greenreach_night": "Greenreach at night: the main theme in D dorian, sparse alto flute/clarinet, celesta stars.",
    "warden_grove": "The Warden's Grove: sacred, misty; choir, harp, built on the Warden's Lullaby (E minor 3/4).",
    "rootdeep": "Rootdeep Hollow dungeon: C minor low ostinato, frame drums, bassoon tune, tremolo strings.",
    "miniboss": "Barkknight fight: A minor spiccato ostinato, horns, brass stabs, temple blocks.",
    "boss": "Gorrath the Thornmother: D minor/phrygian, trombones, choir, taiko, hammering low strings.",
    "shop": "Pell's shop: playful Bb major swing (clarinet, marimba, bassoon, brushes).",
    # jingles
    "jingle_item_get": "Major item obtained (held overhead). Duck music under it.",
    "jingle_small_item": "Minor item / small key / seeds obtained.",
    "jingle_chest_open": "Chest lid build-up; ends on a suspended A that resolves into jingle_item_get.",
    "jingle_puzzle_solved": "Puzzle solved (bars open, block in place, torches lit).",
    "jingle_secret": "Secret found / hidden path revealed.",
    "jingle_heart_container": "Heart container obtained.",
    "jingle_boss_defeated": "Gorrath defeated (victory fanfare quoting the main theme).",
    "jingle_game_over": "Game over.",
    "jingle_song_learned": "A Reed Pipe song learned.",
    "jingle_door_unlock": "Locked/boss door opened with a key.",
    "pipe_note_a": "Reed Pipe note A = D5. Steady body 0.05-1.5 s; fade 0.1-0.2 s on release.",
    "pipe_note_down": "Reed Pipe note down = E5.",
    "pipe_note_right": "Reed Pipe note right = G5.",
    "pipe_note_left": "Reed Pipe note left = A5.",
    "pipe_note_up": "Reed Pipe note up = B5.",
    "song_dawn": "Song of Dawn performed (solo + accompanied reprise); play after the player completes it.",
    "song_warden_lullaby": "Warden's Lullaby performed (solo + accompanied reprise).",
    # sfx
    "swing": "Sword swing (combo slashes).",
    "swing_heavy": "Combo finisher / jump attack swing.",
    "spin_attack": "Spin attack release.",
    "sword_hit_flesh": "Blade hits a creature.",
    "sword_hit_wood": "Blade hits wood (Barkknight shield, posts, Twiglings).",
    "sword_hit_stone": "Blade hits stone/metal: clang + sparks (walls, deflects).",
    "shield_block": "Attack blocked by the Bark Shield.",
    "shield_raise": "Shield raised.",
    "roll": "Forward roll.",
    "jump": "Jump take-off (auto-jump off ledges).",
    "land": "Landing from a jump/fall.",
    "step_grass": "Footstep on grass/earth.",
    "step_stone": "Footstep on stone.",
    "step_wood": "Footstep on wooden floors/bridges.",
    "hero_attack": "Wren's attack shout (wordless).",
    "hero_hurt": "Wren hurt (wordless).",
    "hero_fall": "Wren falls into a pit / off a cliff.",
    "low_health_beep": "Low-health warning; repeat every ~1.2 s while at <= 1 heart.",
    "glimmer_pickup": "Green/blue glimmer collected.",
    "glimmer_pickup_big": "Red/violet glimmer collected.",
    "heart_pickup": "Recovery heart collected.",
    "key_pickup": "Small key collected.",
    "chest_small_open": "Small chest opened.",
    "chest_big_open": "Big chest opened (play jingle_chest_open with it).",
    "door_slide": "Stone dungeon door slides open/shut.",
    "door_unlock": "Key turns in a lock.",
    "bars_open": "Iron bars rise.",
    "block_push_loop": "Stone block being pushed/pulled (loop while moving).",
    "switch_press": "Floor switch pressed.",
    "eye_switch_hit": "Eye switch hit by a seed.",
    "torch_ignite": "Torch lit (Ember Branch).",
    "torch_loop": "Burning torch (3D, loop, low volume).",
    "pot_break": "Pot smashed.",
    "grass_cut": "Grass tuft cut.",
    "bush_cut": "Bush cut.",
    "water_splash": "Entering water / object into water.",
    "seed_shot": "Seed Sling fired.",
    "seed_hit": "Seed hits a surface.",
    "sling_draw": "Seed Sling drawn/aimed.",
    "enemy_hit": "Generic enemy takes damage.",
    "enemy_die": "Enemy defeated: puff/burst.",
    "snapvine_snap": "Snapvine lunges and bites.",
    "podspitter_spit": "Podspitter spits a seed.",
    "duskwing_flap": "Duskwing wing flaps (loop-friendly one-shot).",
    "duskwing_screech": "Duskwing swoop screech.",
    "twigling_rattle": "Twigling rises / shambles (rattling twigs).",
    "barkknight_clank": "Barkknight armour/axe impact, footfalls.",
    "boss_roar": "Gorrath roar.",
    "boss_hit": "Gorrath takes damage (eye struck).",
    "boss_die": "Gorrath's death.",
    "fen_hey": "Fen calls for attention ('Hey!', two-note chime).",
    "fen_listen": "Fen: 'Listen' (three-note call).",
    "fen_watch_out": "Fen: 'Watch out!' (urgent repeated chime).",
    "ui_move": "Menu cursor move.",
    "ui_select": "Menu confirm.",
    "ui_back": "Menu back/cancel.",
    "ui_open_menu": "Pause menu opens.",
    "ui_close_menu": "Pause menu closes.",
    "text_blip": "Dialogue text tick (when no NPC voice).",
    "text_next": "Dialogue advance.",
    "save": "Game saved.",
    # ambience
    "amb_forest_day": "Mossbrook / forest by day: birds, leaves, distant brook.",
    "amb_field_day": "Greenreach by day: wind gusts, grass, larks.",
    "amb_field_night": "Greenreach at night: crickets, breeze, distant owl.",
    "amb_dungeon": "Rootdeep Hollow: drips, low drone, distant creaks and rumbles.",
    "amb_brook": "Brook / water-wheel (3D emitter near water).",
    "amb_wind_grove": "Warden's Grove: mystical breeze, wind chimes on the pipe's scale.",
}


def purpose(fid):
    if fid in PURPOSE:
        return PURPOSE[fid]
    base = re.sub(r"_\d+$", "", fid)
    if base in PURPOSE:
        return PURPOSE[base]
    m = re.match(r"voice_(\w+?)_\d+$", fid)
    if m:
        return f"{m.group(1).capitalize()} speech-babble syllable; pick one at random every few typed characters."
    return ""


def main():
    rows = [ln.rstrip("\n").split("\t") for ln in open(TSV)][1:]
    groups = {}
    for r in rows:
        kind = r[0].split("/")[0]
        groups.setdefault(kind, []).append(r)
    out = ["<!-- table -->", "", "## Files", "",
           "Generated by `Tools/audio/make_doc.py` from the last `check_audio.py` run. Lengths in seconds; "
           "LUFS is integrated loudness; dBTP is true peak.", ""]
    for kind in ("Music", "SFX", "Ambience", "Voice"):
        rs = groups.get(kind, [])
        if not rs:
            continue
        out += [f"### {kind} ({len(rs)} files) — `Assets/Game/Audio/{kind}/`", "",
                "| id | length | loop | ch | LUFS | dBTP | for |", "|---|---|---|---|---|---|---|"]
        for r in rs:
            fid = os.path.basename(r[0])[:-4]
            out.append(f"| `{fid}` | {r[1]} | {'yes' if r[3] == 'loop' else 'no'} | {r[2]} | {r[6]} | {r[5]} | {purpose(fid)} |")
        out.append("")
    doc = open(DOC).read() if os.path.exists(DOC) else ""
    head = doc.split("<!-- table -->")[0].rstrip() + "\n\n"
    open(DOC, "w").write(head + "\n".join(out) + "\n")
    print(f"wrote {DOC} ({len(rows)} files)")


if __name__ == "__main__":
    main()
