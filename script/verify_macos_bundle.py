#!/usr/bin/env python3
"""Verify that the staged macOS bundle is self-contained and private-path free."""

from __future__ import annotations

import argparse
import os
import plistlib
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path
from typing import Any

SOURCE_ROOT = Path(__file__).resolve().parents[1]


class BundleVerificationError(RuntimeError):
    """Raised when a staged bundle violates the foundation packaging contract."""


def symlink_manifest(root: Path) -> dict[str, dict[str, str]]:
    """Return a stable symlink manifest and reject links escaping root."""

    resolved_root = root.resolve(strict=True)
    manifest: dict[str, dict[str, str]] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_symlink():
            continue
        target = os.readlink(path)
        try:
            resolved = path.resolve(strict=True)
            relative_resolved = resolved.relative_to(resolved_root)
        except (OSError, ValueError) as exc:
            relative = path.relative_to(root).as_posix()
            raise BundleVerificationError(
                f"Symlink {relative} escapes the engine root or is broken."
            ) from exc
        manifest[path.relative_to(root).as_posix()] = {
            "target": target,
            "resolved": relative_resolved.as_posix(),
        }
    return manifest


def verify_engine_copy(source: Path, staged: Path) -> None:
    """Verify that an engine copy preserved links and contains no private build paths."""

    source_manifest = symlink_manifest(source)
    staged_manifest = symlink_manifest(staged)
    if source_manifest != staged_manifest:
        raise BundleVerificationError("The staged engine symlink manifest differs from source.")
    _reject_private_build_paths(staged)
    engine = staged / "Contents/MacOS/research-radar-engine"
    if engine.is_file():
        _verify_frozen_python(engine)


def verify_bundle(source_engine: Path, app: Path, *, development: bool) -> None:
    """Run all static foundation bundle checks."""

    app = app.resolve(strict=True)
    if app.suffix != ".app" or not app.is_dir():
        raise BundleVerificationError("The staged application is not an App bundle.")
    symlink_manifest(app)
    license_file = app / "Contents/Resources/LICENSE"
    if (not license_file.is_file()
            or license_file.read_bytes() != (SOURCE_ROOT / "LICENSE").read_bytes()):
        raise BundleVerificationError("App license is missing or differs from the project LICENSE.")
    staged_engine = app / "Contents/Helpers/ResearchRadarEngine.app"
    pdf_helper = app / "Contents/Helpers/ResearchRadarPDFHelper"
    verify_engine_copy(source_engine, staged_engine)
    if not pdf_helper.is_file() or not os.access(pdf_helper, os.X_OK):
        raise BundleVerificationError("The PDF helper is missing or not executable.")
    _verify_info_plist(app, development=development)
    _verify_macho_dependencies(app)
    _reject_private_build_paths(app)
    if any(path.name == "process_fixture.py" for path in app.rglob("*")):
        raise BundleVerificationError("Test fixture executable must not enter the App bundle.")


def _verify_info_plist(app: Path, *, development: bool) -> None:
    path = app / "Contents/Info.plist"
    try:
        value = plistlib.loads(path.read_bytes())
    except (OSError, plistlib.InvalidFileException) as exc:
        raise BundleVerificationError("Info.plist is missing or invalid.") from exc
    required: dict[str, Any] = {
        "CFBundleIdentifier": "ai.research-radar.macos.dev",
        "CFBundleExecutable": "ResearchRadar",
        "CFBundlePackageType": "APPL",
        "LSMinimumSystemVersion": "26.0",
        "LSUIElement": True,
    }
    for key, expected in required.items():
        if value.get(key) != expected:
            raise BundleVerificationError(f"Info.plist has an invalid {key} value.")
    if value.get("ResearchRadarDevelopmentBuild") is not development:
        raise BundleVerificationError("Development flag does not match the requested build mode.")


def _reject_private_build_paths(root: Path) -> None:
    forbidden = [
        str(SOURCE_ROOT).encode(),
        str(Path.home()).encode(),
        b"/private/tmp",
        b"/.venv/",
    ]
    executable_forbidden = [b"/opt/homebrew", b"/usr/local/"]
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise BundleVerificationError(f"Could not inspect bundled file {path.name}.") from exc
        is_binary = b"\x00" in data[:4096]
        values = forbidden
        if not is_binary and (os.access(path, os.X_OK) or path.suffix in {".py", ".sh"}):
            values = [*values, *executable_forbidden]
        if any(value in data for value in values):
            raise BundleVerificationError(
                f"Bundled file {path.name} contains a private build path."
            )
        if path.suffix == ".zip":
            try:
                with zipfile.ZipFile(path) as archive:
                    for member in archive.infolist():
                        _check_python_data(archive.read(member), f"{path.name}:{member.filename}")
            except BundleVerificationError:
                raise
            except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
                raise BundleVerificationError(
                    f"Could not inspect bundled archive {path.name}."
                ) from exc


def _check_python_data(data: bytes, member: str) -> None:
    # A redaction regex may name the generic temp root; reject concrete paths below it.
    forbidden = (str(SOURCE_ROOT).encode(), str(Path.home()).encode(), b"/private/tmp/", b"/.venv/")
    if any(value in data for value in forbidden):
        raise BundleVerificationError(
            f"Python archive member {member} contains a private build path."
        )


def _verify_frozen_python(engine: Path) -> None:
    """Inspect compressed Python bytecode without importing or running bundled modules."""
    try:
        from PyInstaller.archive.readers import ArchiveReadError, CArchiveReader
    except ImportError as exc:
        raise BundleVerificationError(
            "Frozen archive verification requires the app-build extra."
        ) from exc
    try:
        archive = CArchiveReader(str(engine))
        for name in archive.toc:
            _check_python_data(archive.extract(name), name)
            if name.endswith(".pyz"):
                embedded = archive.open_embedded_archive(name)
                for module in embedded.toc:
                    data = embedded.extract(module, raw=True)
                    if data is not None:
                        _check_python_data(data, f"{name}:{module}")
    except (OSError, ArchiveReadError, ValueError, EOFError, struct.error, zlib.error) as exc:
        raise BundleVerificationError("Could not inspect the frozen Python archive.") from exc


def _verify_macho_dependencies(app: Path) -> None:
    executable_dir = app / "Contents/MacOS"
    for binary in _macho_files(app):
        architectures = _run(["/usr/bin/lipo", "-archs", str(binary)]).split()
        if architectures != ["arm64"]:
            raise BundleVerificationError(
                f"{binary.name} must contain only arm64, found: {' '.join(architectures)}"
            )
        dependencies = _otool_dependencies(binary)
        install_name = _otool_install_name(binary)
        rpaths = _otool_rpaths(binary)
        for dependency in dependencies:
            if dependency == install_name:
                continue
            if dependency.startswith(("/System/Library/", "/usr/lib/")):
                continue
            if not _dependency_resolves_inside(
                dependency,
                binary=binary,
                executable_dir=executable_dir,
                rpaths=rpaths,
                app=app,
            ):
                raise BundleVerificationError(
                    f"Dependency {dependency} from {binary.name} does not resolve inside the App."
                )


def _macho_files(app: Path) -> list[Path]:
    found: list[Path] = []
    for path in app.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        description = _run(["/usr/bin/file", "-b", str(path)], check=False)
        if "Mach-O" in description:
            found.append(path)
    return found


def _otool_dependencies(binary: Path) -> list[str]:
    lines = _run(["/usr/bin/otool", "-L", str(binary)]).splitlines()[1:]
    return [line.strip().split(" (", 1)[0] for line in lines if line.strip()]


def _otool_install_name(binary: Path) -> str | None:
    lines = _run(["/usr/bin/otool", "-D", str(binary)], check=False).splitlines()[1:]
    return lines[0].strip() if lines else None


def _otool_rpaths(binary: Path) -> list[str]:
    lines = _run(["/usr/bin/otool", "-l", str(binary)]).splitlines()
    rpaths: list[str] = []
    for index, line in enumerate(lines):
        if line.strip() == "cmd LC_RPATH" and index + 2 < len(lines):
            path_line = lines[index + 2].strip()
            if path_line.startswith("path "):
                rpaths.append(path_line[5:].split(" (offset", 1)[0])
    return rpaths


def _dependency_resolves_inside(
    dependency: str,
    *,
    binary: Path,
    executable_dir: Path,
    rpaths: list[str],
    app: Path,
) -> bool:
    candidates: list[Path] = []
    if dependency.startswith("@loader_path/"):
        candidates.append(binary.parent / dependency.removeprefix("@loader_path/"))
    elif dependency.startswith("@executable_path/"):
        candidates.append(executable_dir / dependency.removeprefix("@executable_path/"))
    elif dependency.startswith("@rpath/"):
        suffix = dependency.removeprefix("@rpath/")
        for rpath in rpaths:
            expanded = _expand_token_path(rpath, binary=binary, executable_dir=executable_dir)
            if expanded is not None:
                candidates.append(expanded / suffix)
    elif dependency.startswith("/"):
        return False
    for candidate in candidates:
        try:
            candidate.resolve(strict=True).relative_to(app)
        except (OSError, ValueError):
            continue
        return True
    return False


def _expand_token_path(value: str, *, binary: Path, executable_dir: Path) -> Path | None:
    if value == "@loader_path":
        return binary.parent
    if value.startswith("@loader_path/"):
        return binary.parent / value.removeprefix("@loader_path/")
    if value == "@executable_path":
        return executable_dir
    if value.startswith("@executable_path/"):
        return executable_dir / value.removeprefix("@executable_path/")
    if value.startswith("/"):
        return Path(value)
    return None


def _run(command: list[str], *, check: bool = True) -> str:
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise BundleVerificationError(detail or f"Command failed: {command[0]}")
    return result.stdout.strip()


def main() -> int:
    """Verify a staged App from the command line."""

    parser = argparse.ArgumentParser()
    parser.add_argument("--source-engine", type=Path, required=True)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--mode", choices=("development", "production"), default="development")
    args = parser.parse_args()
    verify_bundle(args.source_engine, args.app, development=args.mode == "development")
    print("macOS bundle verification passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
