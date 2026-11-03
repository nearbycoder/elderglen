#!/usr/bin/env bash
# Build every platform in turn; summary in Logs/build-all.txt
cd "$(dirname "$0")/.."
: > Logs/build-all.txt
for t in linux windows mac android ios; do
  start=$(date +%s)
  Tools/unity.sh build-$t > /dev/null 2>&1
  res=$(grep -E "\[EG\] .* build (Succeeded|Failed)" Logs/build-$t.log | tail -1)
  [ -z "$res" ] && res="(no result line — see Logs/build-$t.log)"
  echo "$t: $res ($(( $(date +%s) - start ))s)" >> Logs/build-all.txt
done
echo done >> Logs/build-all.txt
