#!/bin/sh
# From a fresh copy to ready. Safe to run twice.
set -e
cd "$(dirname "$0")/../.."
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
sh tools/try/fresh.sh
