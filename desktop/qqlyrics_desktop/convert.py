# SPDX-License-Identifier: GPL-3.0-only
# Conversion to the user's enhanced LRC format, mirroring the Android app's
# LyricsConvert.kt (which follows the feasibility converter qq_test.py):
# [mm:ss.xx] line start + inline <mm:ss.xx> per word,
# first line "[00:00.00]歌手 - 歌名".
from __future__ import annotations

import re
from dataclasses import dataclass

from .models import LyricLine
from .timefmt import format_ms

DURATION_GATE_SEC = 5.0
LAST_WORD_MIN_RATIO = 0.80


def passes_duration_gate(candidate_duration_sec: int, local_duration_sec: float) -> bool:
    """Duration gate: candidate counts as the same version only within ±5 s."""
    return abs(candidate_duration_sec - local_duration_sec) <= DURATION_GATE_SEC


def choose_candidate(candidates: list, title: str, local_duration_sec: float):
    """Picks the auto-match candidate: exact title first, then
    title-contains, always behind the duration gate. None when nothing
    passes."""
    gated = [c for c in candidates if passes_duration_gate(c.duration_sec, local_duration_sec)]
    for c in gated:
        if c.title == title:
            return c
    for c in gated:
        if title and (title in c.title or c.title in title):
            return c
    return None


def drop_qrc_header(lines: list, title: str, artist: str) -> list:
    """Drops QRC's own first line when it is the built-in header containing
    both the song title and the (first) artist name, e.g.
    "心太软 - 任贤齐 (Richie Jen)"."""
    if not lines:
        return lines
    first_text = lines[0].text
    first_artist = artist.split("/")[0].strip()
    if title and first_artist and title in first_text and first_artist in first_text:
        return lines[1:]
    return lines


def to_enhanced_lrc(lines: list, artist: str, title: str) -> str:
    parts = [f"[00:00.00]{artist} - {title}\n"]
    for line in lines:
        words = [w for w in line.words if w.text != ""]
        if not words:
            continue
        start = max(line.start_ms, 0)
        buf = [f"[{format_ms(start)}]"]
        last_end = None
        for w in words:
            buf.append(f"<{format_ms(max(w.start_ms, 0))}>{w.text}")
            last_end = w.end_ms
        end = max(line.end_ms, last_end if last_end is not None else line.end_ms)
        buf.append(f"<{format_ms(max(end, 0))}>")
        parts.append("".join(buf) + "\n")
    return "".join(parts)


@dataclass
class Validation:
    body_line_count: int
    lines_with_inline_tags: int
    all_body_lines_have_tags: bool
    timestamps_monotonic: bool
    last_ts_sec: float | None
    has_replacement_char: bool


_TS_REGEX = re.compile(r"[\[<](\d+):(\d+)\.(\d+)[\]>]")


def validate(lrc_text: str) -> Validation:
    ts = []
    for m in _TS_REGEX.finditer(lrc_text):
        frac = m.group(3)
        ms_part = int(frac) * 10 if len(frac) == 2 else int(frac)
        ts.append(int(m.group(1)) * 60 + int(m.group(2)) + ms_part / 1000.0)
    body = [ln for ln in lrc_text.splitlines()[1:] if ln.strip()]
    with_tags = sum(1 for ln in body if "<" in ln)
    return Validation(
        body_line_count=len(body),
        lines_with_inline_tags=with_tags,
        all_body_lines_have_tags=len(body) > 0 and with_tags == len(body),
        timestamps_monotonic=all(b >= a for a, b in zip(ts, ts[1:])),
        last_ts_sec=ts[-1] if ts else None,
        has_replacement_char="\ufffd" in lrc_text,
    )


def passes_last_word_check(last_ts_sec: float | None, mp3_duration_sec: float) -> bool:
    """Last-word check: the lyric must reach at least 80% of the MP3 duration."""
    return last_ts_sec is not None and mp3_duration_sec > 0 and last_ts_sec >= mp3_duration_sec * LAST_WORD_MIN_RATIO


def is_doubtful(last_ts_sec: float | None, mp3_duration_sec: float) -> bool:
    return not passes_last_word_check(last_ts_sec, mp3_duration_sec)
