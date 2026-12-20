#!/usr/bin/env python3
"""Update the existing locally signed daily App without touching its data."""

from __future__ import annotations

import ctypes
import fcntl
import hashlib
import json
import os
import plistlib
import subprocess
import tempfile
from pathlib import Path

from sign_macos_bundle import select_identity, validate_identity

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist/ResearchRadar.app"
ENGINE = Path("Contents/Helpers/ResearchRadarEngine.app")
BUILD = ROOT / ".build"
STATE = BUILD / "daily-app.json"


def _digest(*inputs: str | Path, root: Path = ROOT) -> str:
    digest = hashlib.sha256()
    for name in inputs:
        source = root / name
        for path in sorted(source.rglob("*")) if source.is_dir() else [source]:
            if path.is_dir() or "__pycache__" in path.parts or path.name == ".DS_Store":
                continue
            digest.update(os.fsencode(path.relative_to(root)) + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _inputs() -> dict[str, str]:
    return {
        "engine": _digest(
            "src/research_radar",
            "pyproject.toml",
            "uv.lock",
            "packaging/macos/Info.plist",
            "packaging/macos/engine_entry.py",
            "packaging/macos/frozen_sysconfig.py",
            "packaging/macos/research-radar-engine.spec",
            "script/build_macos_engine.sh",
        ),
        "app": _digest(
            "LICENSE",
            "apps/macos/ResearchRadar/Package.swift",
            "apps/macos/ResearchRadar/Sources",
            "script/build_macos_swift.sh",
            "script/assemble_macos_app.sh",
            "script/sign_macos_bundle.py",
            "script/verify_macos_bundle.py",
        ),
    }


def _verify(app: Path, identity: str) -> str:
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if app.is_symlink() or info.get("ResearchRadarDevelopmentBuild") is not True:
        raise SystemExit(f"Not a local development bundle: {app}")
    requirement = f'identifier "ai.research-radar.macos.dev" and certificate leaf = H"{identity}"'
    subprocess.run(
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", f"-R={requirement}", app],
        check=True,
    )
    # Signed nested code can change independently of the outer executable.
    return _digest(
        "Contents/MacOS/ResearchRadar", ENGINE / "Contents/MacOS/research-radar-engine", root=app
    )


def _require_idle() -> None:
    commands = subprocess.check_output(["/bin/ps", "-axww", "-o", "comm="], text=True)
    if any(line.strip().startswith(f"{APP}/") for line in commands.splitlines()):
        raise SystemExit("Wait for running jobs to finish and quit ResearchRadar before updating.")


def _swap(staged: Path) -> None:
    # Darwin renamex_np(RENAME_SWAP) exchanges both bundles in one filesystem operation.
    if ctypes.CDLL(None, use_errno=True).renamex_np(os.fsencode(APP), os.fsencode(staged), 2):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def _build(stage: Path, reuse_engine: bool) -> Path:
    subprocess.run(
        [
            "uv",
            "sync",
            "--offline",
            "--check",
            "--locked",
            "--extra",
            "dev",
            "--extra",
            "app-build",
        ],
        check=True,
    )
    subprocess.run(["script/build_macos_swift.sh"], check=True)
    engine = APP / ENGINE
    if not reuse_engine:
        subprocess.run(["script/build_macos_engine.sh", stage], check=True)
        engine = stage / "engine/ResearchRadarEngine.app"
    subprocess.run(["script/assemble_macos_app.sh", "--development", stage, engine], check=True)
    return stage / APP.name


def update() -> None:
    """Stage and smoke-test changed inputs, then exchange the two signed bundles."""
    identity = validate_identity(select_identity(None))
    if identity == "-":
        raise SystemExit("Daily updates require the existing local signing certificate.")
    installed = _verify(APP, identity)
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    inputs = _inputs()
    if previous == dict(inputs, installed=installed):
        print(f"Unchanged; no build or replacement: {APP}")
        return

    _require_idle()
    stage = Path(tempfile.mkdtemp(prefix="daily-update-", dir=BUILD))
    print(f"Staging in {stage}", flush=True)
    try:
        reuse = (
            previous.get("installed") == installed and previous.get("engine") == inputs["engine"]
        )
        staged = _build(stage, reuse)
        signed = _verify(staged, identity)
        subprocess.run(
            [
                ".venv/bin/python",
                "script/run_macos_engine_smoke.py",
                "--engine",
                staged / ENGINE / "Contents/MacOS/research-radar-engine",
                "--root",
                stage / "smoke",
            ],
            check=True,
        )
        if inputs != _inputs() or installed != _verify(APP, identity):
            raise SystemExit("Source or installed App changed during build; not replacing.")
        _require_idle()
        _swap(staged)
        try:
            if _verify(APP, identity) != signed:
                raise SystemExit("Installed bundle differs from the staged App.")
        except BaseException:
            _swap(staged)
            raise
        STATE.write_text(json.dumps(dict(inputs, installed=signed)) + "\n")
        print(f"Updated and verified: {APP}", flush=True)
    finally:
        # After a successful exchange the old App is inside this directory.
        subprocess.run(["/usr/bin/trash", stage], check=True)


if __name__ == "__main__":
    os.chdir(ROOT)
    BUILD.mkdir(exist_ok=True)
    with (BUILD / "daily-app.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        update()
