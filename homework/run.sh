#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export PYTHONPATH="$root/src${PYTHONPATH:+:$PYTHONPATH}"

if [ "${1:-}" = test ]; then
    exec python3 -m unittest discover -s "$root/tests" -v
fi
exec python3 "$root/src/main.py" "$@"
