#!/bin/sh
# sh tools/try/play.sh PLAN [SAVE]
# Plays tools/try/plans/PLAN.txt (or any file with a path). Pictures and log.txt
# end up in tools/try/.out/PLAN/. With SAVE (none, some, broken) the game starts
# with those grades, without it with what the last run left.
set -eu
cd "$(dirname "$0")/../.."
[ $# -ge 1 ] || { sed -n '2,5p' tools/try/play.sh; exit 2; }
plan=$1
[ -f "$plan" ] || plan=tools/try/plans/$1.txt
[ -f "$plan" ] || { echo "no such plan: $1"; exit 2; }
plan=$(realpath "$plan")
. tools/try/env.sh
saves="$XDG_DATA_HOME/godot/app_userdata/Lantern"
if [ $# -ge 2 ]; then
    mkdir -p "$saves"
    rm -f "${saves:?}/best.cfg"
    if [ "$2" != none ]; then cp "tools/try/saves/$2.cfg" "$saves/best.cfg"; fi
fi
out="$PWD/tools/try/.out/$(basename "$plan" .txt)"
mkdir -p "$out"
rm -f "${out:?}"/*.png "${out:?}/log.txt"
code=0
# --fixed-fps: every frame is 1/60 s of game time, however slow the computer is.
timeout 170 xvfb-run -a tools/try/.godot-bin/godot --path . --rendering-driver opengl3 \
    --audio-driver Dummy --fixed-fps 60 --script "$PWD/tools/try/play.gd" \
    -- "$plan" "$out" >"$out/godot.log" 2>&1 || code=$?
cat "$out/log.txt" 2>/dev/null || true
if grep -v "V-Sync\|set_use_vsync" "$out/godot.log" | grep -A3 -E "SCRIPT ERROR|^ERROR|^WARNING"; then echo "(from $out/godot.log)"; fi
echo "pictures and log: tools/try/.out/$(basename "$out")/"
exit $code
