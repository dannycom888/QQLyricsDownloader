# SPDX-License-Identifier: GPL-3.0-only
"""QQ歌词下载 (QQ Lyrics Downloader) — desktop entry point.

Run from source:  python app.py
Windows exe: built by PyInstaller (see qqlyrics_desktop.spec and
.github/workflows/desktop-windows.yml).
"""
from qqlyrics_desktop.gui import main

if __name__ == "__main__":
    main()
