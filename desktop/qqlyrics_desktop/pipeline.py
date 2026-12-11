# SPDX-License-Identifier: GPL-3.0-only
# Library scan + batch runner, mirroring the Android app's LibraryStore /
# AppViewModel semantics:
# - scan: recursive .mp3 walk, filename-only parsing, real durations;
#   unparseable names / unreadable durations are skipped silently.
# - output: written ONLY into the chosen output folder, mirroring the
#   library's relative subfolders, same file stems. The library is never
#   written to.
# - resume: a song whose output .lrc already exists is "skipped".
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import convert, filename_parser
from .duration import mp3_duration
from .models import Category, LocalSong, SongResult
from .processor import SongProcessor, rejected_detail
from .qq_api import QqApi

STATUS_PENDING = "未处理"
STATUS_RUNNING = "处理中"
STATUS_SKIPPED = "已跳过（输出已有）"
STATUS_ERROR = "出错"


@dataclass
class SongEntry:
    song: LocalSong
    status: str = STATUS_PENDING
    result: SongResult | None = None
    candidates: list = field(default_factory=list)
    note: str = ""


def scan_library(root) -> list:
    root = Path(root)
    entries: list = []
    files = sorted(
        (p for p in root.rglob("*") if p.is_file() and p.name.lower().endswith(".mp3")),
        key=lambda p: str(p.relative_to(root)),
    )
    for p in files:
        stem = p.name[:-4]
        parsed = filename_parser.parse(stem)
        if parsed is None:
            continue
        try:
            dur = mp3_duration(p)
        except Exception:
            continue
        rel = str(p.relative_to(root))
        entries.append(SongEntry(LocalSong(stem, parsed.artist, parsed.title, dur, rel)))
    return entries


def output_path(output_root, song: LocalSong) -> Path:
    return Path(output_root) / song.output_relative_path


def refresh_skip_status(entries: list, output_root) -> None:
    for e in entries:
        if e.status in (STATUS_PENDING, STATUS_SKIPPED) and output_path(output_root, e.song).exists():
            e.status = STATUS_SKIPPED
        elif e.status == STATUS_SKIPPED and not output_path(output_root, e.song).exists():
            e.status = STATUS_PENDING


def write_output(output_root, song: LocalSong, text: str) -> Path:
    out = output_path(output_root, song)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


class BatchRunner:
    """Runs the auto-match pipeline over pending entries in a worker
    thread. pause()/resume()/cancel() are thread-safe. Callbacks:
    on_update(entry), on_progress(done, total), on_finished()."""

    def __init__(self, api: QqApi | None = None) -> None:
        self.api = api or QqApi()
        self.processor = SongProcessor(self.api)
        self._pause = threading.Event()
        self._cancel = threading.Event()
        self._pause.set()  # set = running (not paused)
        self.running = False
        self.on_update = lambda entry: None
        self.on_progress = lambda done, total: None
        self.on_finished = lambda: None

    def pause(self) -> None:
        self._pause.clear()

    def resume(self) -> None:
        self._pause.set()

    def cancel(self) -> None:
        self._cancel.set()
        self._pause.set()

    @property
    def paused(self) -> bool:
        return not self._pause.is_set()

    def process_entry_auto(self, entry: SongEntry, output_root) -> None:
        """Auto-match one entry (search -> gate -> download -> write)."""
        song = entry.song
        entry.status = STATUS_RUNNING
        self.on_update(entry)
        try:
            candidates = self.api.classic_search(f"{song.artist} {song.title}")
            entry.candidates = candidates
            chosen = convert.choose_candidate(candidates, song.title, song.duration_sec)
            if chosen is None:
                entry.result = SongResult(
                    song.stem, Category.NOT_FOUND, None,
                    "QQ 无候选" if not candidates
                    else "候选全被时长门拒绝：" + rejected_detail(candidates, song.duration_sec),
                    written=False,
                )
                entry.status = Category.NOT_FOUND.value
                self.on_update(entry)
                return
            self.process_entry_chosen(entry, output_root, candidates, chosen)
        except Exception as e:  # noqa: BLE001
            entry.status = STATUS_ERROR
            entry.note = str(e) or "未知错误"
            self.on_update(entry)

    def process_entry_chosen(self, entry: SongEntry, output_root, candidates: list, chosen) -> None:
        song = entry.song
        outcome = self.processor.process(song, candidates, chosen)
        if outcome.lrc_text is not None:
            write_output(output_root, song, outcome.lrc_text)
        entry.result = outcome.result
        entry.candidates = candidates
        entry.status = outcome.result.category.value
        self.on_update(entry)

    def run_batch(self, entries: list, output_root) -> None:
        todo = [e for e in entries if e.status in (STATUS_PENDING, STATUS_ERROR)]
        total = len(todo)
        self.running = True
        self._cancel.clear()
        self._pause.set()
        done = 0
        try:
            for entry in todo:
                while not self._pause.wait(timeout=0.25):
                    if self._cancel.is_set():
                        break
                if self._cancel.is_set():
                    if entry.status == STATUS_RUNNING:
                        entry.status = STATUS_PENDING
                    break
                # resume support: output may have appeared since scan
                if output_path(output_root, entry.song).exists():
                    entry.status = STATUS_SKIPPED
                    self.on_update(entry)
                else:
                    self.process_entry_auto(entry, output_root)
                done += 1
                self.on_progress(done, total)
        finally:
            self.running = False
            self.on_finished()
