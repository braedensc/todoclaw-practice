#!/bin/sh
# Back to the beginning: the made-up inbox, no database, no reports, no messages.
set -e
cd "$(dirname "$0")"
rm -rf work
mkdir work
cp ../../stalls.toml work/
cp -R market work/inbox
