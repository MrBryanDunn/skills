#!/bin/sh
set -eu
SKILL_SCRIPTS=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TASK_DATA="${AMAZON_CATEGORIZE_DATA:-$HOME/.local/share/amazon-categorize}"
TASK_PYTHON="$TASK_DATA/venv/bin/python"
if [ ! -x "$TASK_PYTHON" ]; then
  echo "Run $SKILL_SCRIPTS/setup.sh first." >&2
  exit 1
fi
exec "$TASK_PYTHON" "$SKILL_SCRIPTS/amazon-categorize.py" "$@"
