# SPDX-License-Identifier: GPL-3.0-only
# Core data models. Lyric word/line structures follow LDDC's models
# (https://github.com/chenmozhijin/LDDC, GPL-3.0); mirrors the Android
# app's Models.kt.
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


@dataclass
class LyricWord:
    """One word with its native start/end timestamps in milliseconds."""
    start_ms: int
    end_ms: int
    text: str


@dataclass
class LyricLine:
    """One lyric line: start/end in milliseconds plus its words."""
    start_ms: int
    end_ms: int
    words: list

    @property
    def text(self) -> str:
        return "".join(w.text for w in self.words)


@dataclass
class SongCandidate:
    """A QQ Music search candidate."""
    song_id: int
    mid: str | None
    title: str
    artist: str
    album: str
    duration_sec: int  # candidate duration in seconds (QQ `interval`)

    def delta_sec(self, local_duration_sec: float) -> float:
        return abs(self.duration_sec - local_duration_sec)


@dataclass
class LocalSong:
    """A local MP3 found in the user's library, parsed from filename only."""
    stem: str            # file name without extension, exactly as in library
    artist: str
    title: str
    duration_sec: float  # real MP3 duration in seconds
    relative_path: str   # e.g. "中文男/任贤齐 - 心太软.mp3"

    @property
    def output_relative_path(self) -> str:
        return self.relative_path[:-4] + ".lrc"

    @property
    def display_name(self) -> str:
        return f"{self.artist} - {self.title}"


class Category(Enum):
    """The three result categories (user, 2026-11-28)."""
    VERBATIM_OK = "逐字成功"
    NOT_FOUND = "没找到"
    DOUBTFUL = "时长存疑待人工确认"


@dataclass
class SongResult:
    stem: str
    category: Category
    chosen_desc: str | None = None
    detail: str = ""
    written: bool = False


@dataclass
class ProcessOutcome:
    result: SongResult
    lrc_text: str | None
    candidates: list = field(default_factory=list)
