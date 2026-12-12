#!/bin/zsh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$ROOT/build/macos-engine"
DIST="$ROOT/dist/macos-engine"
SPEC="$ROOT/packaging/macos/research-radar-engine.spec"

cd "$ROOT"
if (( $# == 1 )); then
  WORK="$1/work"
  DIST="$1/engine"
  mkdir "$WORK" "$DIST"
  builder=("$ROOT/.venv/bin/python" -m PyInstaller)
elif (( $# == 0 )); then
  for output_path in "$WORK" "$DIST"; do
    if [[ -e "$output_path" ]]; then
      /usr/bin/trash "$output_path"
    fi
  done
  mkdir -p "$WORK" "$DIST"
  builder=(uv run --extra app-build pyinstaller)
else
  exit 2
fi
"${builder[@]}" \
  --noconfirm \
  --workpath "$WORK" \
  --distpath "$DIST" \
  "$SPEC"

ENGINE_APP="$DIST/ResearchRadarEngine.app"
ENGINE="$ENGINE_APP/Contents/MacOS/research-radar-engine"
if [[ ! -x "$ENGINE" ]]; then
  print -u2 "Frozen engine was not created at $ENGINE"
  exit 1
fi
print "$ENGINE_APP"
