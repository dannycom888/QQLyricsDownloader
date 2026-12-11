# SPDX-License-Identifier: GPL-3.0-only
# QRC (decrypted XML) parser ported from LDDC's core/parser/qrc.py and the
# Android app's QrcParser.kt (same semantics).
from __future__ import annotations

import re
from dataclasses import dataclass

from .models import LyricLine, LyricWord

_QRC_PATTERN = re.compile(r'<Lyric_1 LyricType="1" LyricContent="(.*?)"/>', re.DOTALL)
_LINE_PATTERN = re.compile(r"^\[(\d+),(\d+)\](.*)$")
_WORD_PATTERN = re.compile(r"(?:\[\d+,\d+\])?(?P<content>(?:(?!\(\d+,\d+\)).)*)\((?P<start>\d+),(?P<duration>\d+)\)")
_WORD_TS_ONLY = re.compile(r"^\(\d+,\d+\)$")
_TAG_PATTERN = re.compile(r"^\[(\w+):([^\]]*)\]$")


@dataclass
class Parsed:
    tags: dict
    lines: list


def parse(qrc_xml: str) -> Parsed | None:
    """Returns None when the text is not a QRC document."""
    m = _QRC_PATTERN.search(qrc_xml)
    if not m:
        return None
    content = m.group(1)
    if not content:
        return None
    tags: dict = {}
    lines: list = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line:
            continue
        lm = _LINE_PATTERN.match(line)
        if lm:
            start = int(lm.group(1))
            end = start + int(lm.group(2))
            body = lm.group(3)
            if body.startswith("(") and body.endswith(")") and _WORD_TS_ONLY.match(body):
                lines.append(LyricLine(start, end, []))
                continue
            words = []
            for wm in _WORD_PATTERN.finditer(body):
                text = wm.group("content")
                if text == "\r":
                    continue
                ws = int(wm.group("start"))
                words.append(LyricWord(ws, ws + int(wm.group("duration")), text))
            if not words:
                words = [LyricWord(start, end, body)]
            lines.append(LyricLine(start, end, words))
        else:
            tm = _TAG_PATTERN.match(line)
            if tm:
                tags[tm.group(1)] = tm.group(2)
    return Parsed(tags, lines)


def is_verbatim(lines: list) -> bool:
    """A parsed lyric is word-by-word when at least one line has 2+ words."""
    return any(len(line.words) > 1 for line in lines)
