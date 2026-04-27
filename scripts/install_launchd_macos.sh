#!/usr/bin/env bash
# Установка LaunchAgent на macOS через CLI команду schedule install.
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
cd "$DIR"

if [ -d .venv ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

PYTHON="${PYTHON:-python3}"
exec "$PYTHON" -m orl_litgraph schedule install
