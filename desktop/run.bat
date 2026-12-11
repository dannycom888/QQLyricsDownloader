@echo off
rem QQ Lyrics Downloader - run from source (needs Python 3.10+ and
rem "pip install -r requirements.txt"). The released exe needs none of this.
cd /d %~dp0
python app.py
pause
