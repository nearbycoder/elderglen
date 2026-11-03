#!/usr/bin/env bash
# Unity 6000.6 launcher for Elderglen.
#
# The editor links against libxml2.so.2; distros that only ship libxml2.so.16 need a legacy copy in .unity-libs/
# (or `sudo pacman -S libxml2-legacy`).
#
#   Tools/unity.sh                 open the project in the GUI editor
#   Tools/unity.sh setup           apply project settings, build materials and the art registry, then quit
#   Tools/unity.sh compile         import + compile only (check Logs/compile.log for errors)
#   Tools/unity.sh run <Method>    batch-run a static editor method and quit
#   Tools/unity.sh build-linux | build-windows | build-mac | build-android | build-ios | build-webgl
#   Tools/unity.sh shots [args]    run the Linux build in capture mode (screenshots in Screenshots/shots/)
set -u
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
UNITY="${UNITY:-$HOME/Unity/Hub/Editor/6000.6.2f1/Editor/Unity}"
LIBS="$PROJECT/.unity-libs"
[ -e "$LIBS/libxml2.so.2" ] || { mkdir -p "$LIBS"; cp "$HOME/Sites/LostAndFound/.unity-libs/libxml2.so.2"* "$LIBS/" 2>/dev/null || true; }
export LD_LIBRARY_PATH="$LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
mkdir -p "$PROJECT/Logs"
editor() { "$UNITY" "$@"; }
batch() { local log="$1"; shift; editor -batchmode -nographics -quit -projectPath "$PROJECT" -logFile "$PROJECT/Logs/$log" "$@"; local st=$?;
  grep -E "error CS|[A-Za-z]Exception:|\[EG\]" "$PROJECT/Logs/$log" | grep -v "^UnityEngine" | head -60; return $st; }
case "${1:-}" in
  "")            editor -projectPath "$PROJECT" ;;
  compile)       batch compile.log ;;
  setup)         batch setup.log -executeMethod Elderglen.EditorTools.ProjectSetup.ApplyAll ;;
  run)           batch run.log -executeMethod "$2" ;;
  build-linux)   batch build-linux.log -buildTarget Linux64 -executeMethod Elderglen.EditorTools.BuildScript.BuildLinux ;;
  build-windows) batch build-windows.log -buildTarget Win64 -executeMethod Elderglen.EditorTools.BuildScript.BuildWindows ;;
  build-mac)     batch build-mac.log -buildTarget OSXUniversal -executeMethod Elderglen.EditorTools.BuildScript.BuildMac ;;
  build-android) batch build-android.log -buildTarget Android -executeMethod Elderglen.EditorTools.BuildScript.BuildAndroid ;;
  build-ios)     batch build-ios.log -buildTarget iOS -executeMethod Elderglen.EditorTools.BuildScript.BuildIOS ;;
  build-webgl)   batch build-webgl.log -buildTarget WebGL -executeMethod Elderglen.EditorTools.BuildScript.BuildWebGL ;;
  shots)         shift; mkdir -p "$PROJECT/Screenshots/shots"
                 "$PROJECT/Builds/Linux/Elderglen.x86_64" -screen-fullscreen 0 -screen-width 1920 -screen-height 1080 \
                   -egShots "$PROJECT/Screenshots/shots" -logFile "$PROJECT/Logs/shots.log" "$@" ;;
  shots-offscreen) shift; mkdir -p "$PROJECT/Screenshots/shots"
                 env -u DISPLAY -u WAYLAND_DISPLAY SDL_VIDEODRIVER=offscreen "$PROJECT/Builds/Linux/Elderglen.x86_64" -batchmode -screen-width 1920 -screen-height 1080 \
                   -egShots "$PROJECT/Screenshots/shots" -logFile "$PROJECT/Logs/shots.log" "$@" ;;
  *) echo "unknown command: $1"; exit 2 ;;
esac
