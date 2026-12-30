#!/bin/sh
# tally on the made-up market, talking only to the stand-ins (services.py).
# Nothing real is used, whatever the environment holds.
set -e
cd "$(dirname "$0")/../.."
export TALLY_RATES_URL=http://127.0.0.1:8765/v1/daily
export TALLY_RATES_KEY="${TRY_RATES_KEY:-made-up-rates-key}"
export TALLY_NOTIFY_URL=http://127.0.0.1:8765/chat
export TALLY_NOTIFY_TOKEN=made-up-chat-token
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
exec .venv/bin/python -m tally --root tools/try/work "$@"
