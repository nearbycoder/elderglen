#!/bin/sh
# Rebuild every character asset. Props first (character previews attach them).
set -e
cd "$(dirname "$0")/../.."
blender -b -P ArtSource/characters/props.py
for id in Wren Snapvine Podspitter Duskwing Twigling Thornling Barkknight Gorrath Ysolde Tamsin Pell Kit Bram Lia; do
  blender -b -P ArtSource/characters/build_character.py -- "$id" "$@"
done
python3 ArtSource/characters/write_manifest.py
