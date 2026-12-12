#!/bin/zsh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
uv sync --extra dev --extra app-build
"$ROOT/script/swift_test.sh"
"$ROOT/script/build_macos_swift.sh"
"$ROOT/script/build_macos_engine.sh"
"$ROOT/script/assemble_macos_app.sh"

ENGINE="$ROOT/dist/ResearchRadar.app/Contents/Helpers/ResearchRadarEngine.app/Contents/MacOS/research-radar-engine"
"$ROOT/.venv/bin/python" "$ROOT/script/run_macos_engine_smoke.py" \
  --engine "$ENGINE" \
  --root "$ROOT/.build/frozen-engine-smoke"

print "$ROOT/dist/ResearchRadar.app"
