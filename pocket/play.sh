#!/bin/sh
# Builds the app, opens it in an iPhone simulator, plays through it, and leaves the pictures and the log in the folder OUT. It needs a Mac with Xcode.
# Does the build or the player fail? Then OUT holds failed.txt, with what Xcode said. All went well: then there is no such file.
#     sh pocket/play.sh OUT
set -eu
mkdir -p "$1"
out="$(cd "$1" && pwd)"
cd "$(dirname "$0")"
command -v xcodegen >/dev/null || HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew install -q xcodegen
xcodegen generate -q

# The newest iPhone of the newest system that is there. Its number is the last word.
phone="$(xcrun simctl list devices available -j | python3 -c '
import json, re, sys
found = []
for system, phones in json.load(sys.stdin)["devices"].items():
    number = re.search(r"iOS-(\d+)-(\d+)", system)
    for one in phones if number else []:
        kind = re.fullmatch(r"iPhone (\d+)", one["name"])
        if kind:
            found.append(((int(number[1]), int(number[2])), int(kind[1]), one["name"], one["udid"]))
if not found:
    sys.exit("There is no iPhone in the simulator here.")
system, _, name, udid = max(found)
print(name, "with iOS", ".".join(map(str, system)), udid)')"
echo "$phone"
phone="${phone##* }"
xcrun simctl boot "$phone" 2>/dev/null || true
xcrun simctl bootstatus "$phone" -b >/dev/null
xcrun simctl status_bar "$phone" override --time 9:41 --batteryState charged --batteryLevel 100 --wifiBars 3 --cellularBars 4   # so two pictures of the same thing are the same

said="${TMPDIR:-/tmp}/pocket-said.txt"
if ! TEST_RUNNER_OUT="$out" xcodebuild test -quiet -project Pocket.xcodeproj -scheme Pocket -destination "id=$phone" -derivedDataPath "${TMPDIR:-/tmp}/pocket-build" > "$said" 2>&1; then
  tail -n 200 "$said" > "$out/failed.txt"
  cat "$out/failed.txt"
  exit 1
fi
ls "$out"
test -s "$out/log.txt"
