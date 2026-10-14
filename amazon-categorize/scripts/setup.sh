#!/bin/sh
set -eu
umask 077
SKILL_SCRIPTS=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TASK_DATA="${AMAZON_CATEGORIZE_DATA:-$HOME/.local/share/amazon-categorize}"
mkdir -p "$TASK_DATA"
chmod 700 "$TASK_DATA"
python3 -m venv "$TASK_DATA/venv"
"$TASK_DATA/venv/bin/python" -m pip install -r "$SKILL_SCRIPTS/requirements.txt"
"$TASK_DATA/venv/bin/python" -m playwright install chromium
"$TASK_DATA/venv/bin/python" "$SKILL_SCRIPTS/amazon-categorize.py" doctor
