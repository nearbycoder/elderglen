#!/usr/bin/env bash
# Regenerate every environment texture, FBX, preview, UI image, verification report and the
# progress doc. Run from anywhere; takes ~10-15 minutes on a 32-core machine.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
PY=.venv/bin/python
BL=${BLENDER:-blender}
export DISPLAY=${DISPLAY:-:0}

echo "== textures"
$PY Tools/textures/gen_terrain.py
$PY Tools/textures/gen_env_textures.py
$PY Tools/textures/gen_foliage_textures.py
$PY Tools/textures/gen_ui.py
python3 ArtSource/lib/env_materials.py          # writes ArtSource/materials/environment.json

echo "== models (parallel)"
rm -f ArtSource/_renders/environment/_build_*.log      # stale logs must not fail (or pass) this run
pids=()
for s in trees foliage rocks village warden field dungeon pickups far; do
  $BL -b -P ArtSource/environment/build_$s.py > "ArtSource/_renders/environment/_build_$s.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
grep -l Traceback ArtSource/_renders/environment/_build_*.log && { echo "build errors"; exit 1; } || true

echo "== UI renders, verification, dioramas, docs"
$BL -b -P ArtSource/environment/build_ui_renders.py > ArtSource/_renders/environment/_build_ui.log 2>&1
$BL -b -P ArtSource/environment/verify_fbx.py 2>&1 | grep -A200 VERIFY
for d in village dungeon dungeon_ceiling warden field far; do     # one process per scene (a shared one leaks stale collections)
  $BL -b -P ArtSource/environment/dioramas.py -- $d >> ArtSource/_renders/environment/_build_dioramas.log 2>&1
done
grep -l Traceback ArtSource/_renders/environment/_build_dioramas.log && echo "diorama errors (see log)" || true
$BL -b -P ArtSource/environment/lint_geometry.py 2>&1 | grep "LINT ->"
python3 ArtSource/environment/write_progress.py
