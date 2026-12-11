# SPDX-License-Identifier: GPL-3.0-only
"""Parses "歌手 - 歌名" from a file name stem. Filename is the ONLY source of
truth (tags are ignored). Split happens on the FIRST hyphen; spaces around
the hyphen are optional ("张宇 -雨一直下", "歌手-歌名" both work).
Mirrors the Android app's FilenameParser.kt.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ArtistTitle:
    artist: str
    title: str


def parse(stem: str) -> ArtistTitle | None:
    idx = stem.find("-")
    if idx < 0:
        return None
    artist = stem[:idx].strip()
    title = stem[idx + 1:].strip()
    if not artist or not title:
        return None
    return ArtistTitle(artist, title)
