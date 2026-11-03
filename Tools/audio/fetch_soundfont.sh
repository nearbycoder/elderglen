#!/bin/sh
# Downloads the MIT-licensed MuseScore_General soundfont used to render the music.
set -e
D="$(dirname "$0")/soundfonts/musescore_general"
B=https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General
mkdir -p "$D"
for f in MuseScore_General.sf2 MuseScore_General_License.md MuseScore_General_Readme.md VERSION; do
  [ -f "$D/$f" ] || curl -fSL -o "$D/$f" "$B/$f"
done
echo "ee51d2c4b1525e70f19a45909c4fd7a2e26d91d115fa89dbf5a6bc413d8b9bf3  $D/MuseScore_General.sf2" | sha256sum -c -
