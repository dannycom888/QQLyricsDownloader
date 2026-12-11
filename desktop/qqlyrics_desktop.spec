# SPDX-License-Identifier: GPL-3.0-only
# PyInstaller spec for the Windows desktop build.
# Build:  pyinstaller qqlyrics_desktop.spec   (from this desktop/ folder)
# Output: dist/QQLyricsDownloader.exe (one-file, windowed, with the
# user-approved icon from qqlyrics_desktop/assets/app.ico).
from pathlib import Path

SPEC_DIR = Path(SPECPATH)

a = Analysis(
    [str(SPEC_DIR / "app.py")],
    pathex=[str(SPEC_DIR)],
    binaries=[],
    datas=[
        (str(SPEC_DIR / "qqlyrics_desktop" / "assets" / "app.ico"), "qqlyrics_desktop/assets"),
        (str(SPEC_DIR / "qqlyrics_desktop" / "assets" / "app.png"), "qqlyrics_desktop/assets"),
    ],
    hiddenimports=["mutagen.mp3", "httpx", "h2"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="QQLyricsDownloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,  # windowed GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(SPEC_DIR / "qqlyrics_desktop" / "assets" / "app.ico"),
)
