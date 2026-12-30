#!/bin/sh
# Gets Godot into tools/try/.godot-bin and imports the project. Nothing is installed on the computer.
# Running it twice does no harm.
set -eu
cd "$(dirname "$0")/../.."
version=4.8
file=Godot_v$version-stable_linux.x86_64
sum=3b56f9fe8f0ea24c9af9ed820d6f7897664aef4aa0fba5fa8cfc2ed6022782bba1a7a1ca69b940e680b0e942b3e154c651db1609c9eb9c96f31f2fad8352193b
bin=tools/try/.godot-bin
command -v xvfb-run >/dev/null || { echo "xvfb-run is missing (apt-get install -y xvfb)"; exit 1; }
if [ ! -x "$bin/godot" ]; then
    mkdir -p "$bin"
    curl -sSLf --max-time 150 -o "$bin/godot.zip" \
        "https://github.com/godotengine/godot/releases/download/$version-stable/$file.zip"
    echo "$sum  $bin/godot.zip" | sha512sum -c --quiet
    python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$bin/godot.zip" "$bin"
    mv "$bin/$file" "$bin/godot"
    chmod +x "$bin/godot"
fi
. tools/try/env.sh
timeout 150 "$bin/godot" --headless --path . --import >"$bin/import.log" 2>&1 || { cat "$bin/import.log"; exit 1; }
if grep -E "SCRIPT ERROR|Parse Error" "$bin/import.log"; then exit 1; fi
echo "ready"
