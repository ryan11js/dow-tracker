# -*- mode: python ; coding: utf-8 -*-
# Build:  .venv\Scripts\pyinstaller DowTracker.spec   ->  dist\DowTracker.exe

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PIL', 'numpy', 'pandas', 'PyQt5.QtWebEngineWidgets', 'PyQt5.QtQml',
              'PyQt5.QtQuick', 'PyQt5.QtMultimedia', 'PyQt5.QtSql', 'PyQt5.QtTest'],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DowTracker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\app.ico'],
)
