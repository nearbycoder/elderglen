#!/bin/sh
# Regenerate every Elderglen audio asset, check it, and refresh docs/progress/audio.md.
set -e
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
Tools/audio/fetch_soundfont.sh
$PY Tools/audio/gen_music.py
$PY Tools/audio/gen_jingles.py
$PY Tools/audio/gen_sfx.py
$PY Tools/audio/gen_ambience.py
$PY Tools/audio/gen_voice.py
$PY Tools/audio/check_audio.py "$@"
$PY Tools/audio/make_doc.py
