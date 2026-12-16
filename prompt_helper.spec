# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for Prompt Helper (Linux & Windows)."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve()
ENTRY = ROOT / "prompt_helper.py"

hiddenimports = [
    "socks",
    "requests",
    "urllib3",
    "charset_normalizer",
    "certifi",
    "PyQt6.QtNetwork",
]

excludes = [
    "tkinter",
    "matplotlib",
    "numpy",
    "scipy",
    "gi",
    "PyQt5",
    "PySide6",
    "unittest",
    "pytest",
]

a = Analysis(
    [str(ENTRY)],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PromptHelper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PromptHelper",
)
