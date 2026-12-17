# -*- mode: python ; coding: utf-8 -*-

import plistlib
from importlib.util import find_spec
from pathlib import Path
from runpy import run_path

project_root = Path(SPECPATH).parents[1]
tokenizer_dir = Path(find_spec("deepseek_tokenizer").origin).parent
app_info = plistlib.loads((Path(SPECPATH) / "Info.plist").read_bytes())
frozen_stdlib = run_path(str(Path(SPECPATH) / "frozen_sysconfig.py"))["prepare_sysconfig"](Path(workpath))
hidden_imports = [
    "cryptography",
    "keyring.backends.chainer",
    "keyring.backends.macOS",
    "keyring.backends.null",
    "PIL",
    "pypdf",
    "yaml",
]

analysis = Analysis(
    [str(project_root / "packaging/macos/engine_entry.py")],
    pathex=[str(frozen_stdlib), str(project_root / "src")],
    binaries=[],
    datas=[(str(tokenizer_dir / "*.json"), "deepseek_tokenizer")],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=1,
)
python_archive = PYZ(analysis.pure)
executable = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="research-radar-engine",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    target_arch="arm64",
    codesign_identity=None,
    entitlements_file=None,
)
collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="research-radar-engine",
)
engine_app = BUNDLE(
    collection,
    name="ResearchRadarEngine.app",
    bundle_identifier="com.researchradar.engine",
    info_plist={
        "LSUIElement": True,
        **{key: app_info[key] for key in (
            "CFBundleShortVersionString", "CFBundleVersion", "ResearchRadarReleaseVersion"
        )},
    },
)
