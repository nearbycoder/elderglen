#!/usr/bin/env bash
# Records the trailer tour offscreen and encodes it: docs/media/trailer.mp4 (1080p30, H.264, with the title theme).
set -e
cd "$(dirname "$0")/.."
rm -rf Screenshots/shots/trailer
Tools/unity.sh shots-offscreen -egTour trailer
frames=$(ls Screenshots/shots/trailer | wc -l)
secs=$(python3 -c "print(round($frames/30, 2))")
mkdir -p docs/media
ffmpeg -y -loglevel error -framerate 30 -i Screenshots/shots/trailer/f%05d.jpg -i Assets/Game/Audio/Music/title.ogg \
  -filter_complex "[0:v]fade=t=in:st=0:d=1,fade=t=out:st=$(python3 -c "print($secs-1.5)"):d=1.5,format=yuv420p[v];[1:a]atrim=0:$secs,afade=t=in:st=0:d=1,afade=t=out:st=$(python3 -c "print($secs-2.5)"):d=2.5[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 27 -tune film -c:a aac -b:a 192k -movflags +faststart docs/media/trailer.mp4
echo "trailer: $frames frames, ${secs}s -> docs/media/trailer.mp4 ($(du -h docs/media/trailer.mp4 | cut -f1))"
