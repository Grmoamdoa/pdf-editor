# -*- mode: python ; coding: utf-8 -*-

import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("frontend", "frontend")]
datas += collect_data_files("webview")

hiddenimports = collect_submodules("webview.platforms")
hiddenimports += [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
]

a = Analysis(
    ["desktop_app.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Free PDF Editor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=(sys.platform != "win32"),
    console=False,
    contents_directory=("." if sys.platform == "win32" else "_internal"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=(sys.platform != "win32"),
    upx_exclude=[],
    name="Free PDF Editor",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Free PDF Editor.app",
        icon=None,
        bundle_identifier="local.freepdfeditor",
    )
