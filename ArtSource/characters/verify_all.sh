#!/bin/sh
# Re-import every exported character FBX and check bones / actions against DESIGN 3.3.
cd "$(dirname "$0")/../.."
V="blender -b -P ArtSource/characters/verify_fbx.py --"
D=Assets/Game/Art/Characters
HERO=idle,idle_alert,walk,run,walk_back,strafe_left,strafe_right,roll,jump,fall,land,backflip,sidehop_left,sidehop_right,slash_1,slash_2,slash_3,thrust,jump_attack,spin_charge,spin_attack,shield_hold,shield_walk,shield_hit,hurt,knockback,die,push,pull,climb_up,hang,ladder_climb,open_chest,item_get,talk,play_pipe,aim,throw,swim,sheathe,draw,crouch,sit,wave
NPC=idle,idle_2,talk,walk,wave
EN=idle,move,attack,hurt,die
check() { out=$($V "$@" 2>&1 | grep -E "VERIFY (RESULT|missing|mesh)"); echo "== $1"; echo "$out" | cut -c1-260; }
check $D/Wren.fbx --humanoid --expect $HERO
check $D/Ysolde.fbx --humanoid --expect $NPC,staff_idle
check $D/Tamsin.fbx --humanoid --expect $NPC,play_pipe
check $D/Pell.fbx --humanoid --expect $NPC,wipe_counter
check $D/Kit.fbx --humanoid --expect $NPC,swing_practice
check $D/Bram.fbx --humanoid --expect $NPC,chop
check $D/Lia.fbx --humanoid --expect $NPC,sweep
check $D/Twigling.fbx --humanoid --expect $EN,rise
check $D/Barkknight.fbx --humanoid --expect $EN,block,heavy_attack,stagger
check $D/Snapvine.fbx --expect $EN,lunge,recoil
check $D/Podspitter.fbx --expect $EN,hide,popup,spit
check $D/Duskwing.fbx --expect $EN,fly,swoop
check $D/Thornling.fbx --expect $EN
check $D/Gorrath.fbx --expect $EN,ceiling_idle,drop,stunned,roar,summon
