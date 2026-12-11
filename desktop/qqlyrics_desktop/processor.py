# SPDX-License-Identifier: GPL-3.0-only
# QQ-only pipeline for one song, mirroring the Android app's
# SongProcessor.kt: fetch QRC for the chosen candidate, decrypt, parse,
# clean, convert, validate. No line-only substitutes: when QQ has no
# word-by-word QRC for the candidate, the song is 没找到.
from __future__ import annotations

from . import cleaner, convert, qrc_parser
from .models import Category, ProcessOutcome, SongResult


def describe(candidate, local_duration_sec: float) -> str:
    return (f"{candidate.artist} - {candidate.title}《{candidate.album}》"
            f" {candidate.duration_sec}s（差 {candidate.delta_sec(local_duration_sec):.2f}s）")


def rejected_detail(candidates: list, local_duration_sec: float) -> str:
    return "；".join(
        f"{c.artist} - {c.title} 差 {c.delta_sec(local_duration_sec):.2f}s"
        for c in candidates[:5]
    )


class SongProcessor:
    def __init__(self, api) -> None:
        self.api = api

    def process(self, song, candidates: list, chosen) -> ProcessOutcome:
        chosen_desc = describe(chosen, song.duration_sec)

        def not_found(detail: str) -> ProcessOutcome:
            return ProcessOutcome(
                SongResult(song.stem, Category.NOT_FOUND, chosen_desc, detail, written=False),
                None, candidates,
            )

        try:
            resp = self.api.fetch_lyric(chosen)
        except Exception as e:  # noqa: BLE001
            return not_found(f"下载/解密失败：{e}")
        if resp.raw_lyric_empty or resp.decrypted is None:
            return not_found("QQ 返回空歌词")
        # LDDC treats the lyric as present only when its type flag is non-zero.
        if resp.qrc_t == "0" and resp.lrc_t == "0":
            return not_found("QQ 无逐字歌词（类型标记为 0）")
        parsed = qrc_parser.parse(resp.decrypted)
        if parsed is None or not qrc_parser.is_verbatim(parsed.lines):
            return not_found("QQ 只有逐行歌词，无 QRC 逐字版")

        lines = convert.drop_qrc_header(parsed.lines, song.title, song.artist)
        english = cleaner.is_english_song(song.artist, song.title)
        lines = cleaner.clean(lines, english_song=english)
        if not lines:
            return not_found("清洗后无歌词行")

        lrc = convert.to_enhanced_lrc(lines, song.artist, song.title)
        v = convert.validate(lrc)
        last_ts = v.last_ts_sec
        doubtful = (
            not v.all_body_lines_have_tags
            or not v.timestamps_monotonic
            or v.has_replacement_char
            or convert.is_doubtful(last_ts, song.duration_sec)
        )
        detail_parts = [
            f"末字 {last_ts:.2f}s / MP3 {song.duration_sec:.2f}s" if last_ts is not None
            else f"末字 ?s / MP3 {song.duration_sec:.2f}s"
        ]
        if not v.all_body_lines_have_tags:
            detail_parts.append("存在无逐字标签的行")
        if not v.timestamps_monotonic:
            detail_parts.append("时间戳非单调")
        if v.has_replacement_char:
            detail_parts.append("含乱码替换字符")
        return ProcessOutcome(
            SongResult(
                stem=song.stem,
                category=Category.DOUBTFUL if doubtful else Category.VERBATIM_OK,
                chosen_desc=chosen_desc,
                detail="；".join(detail_parts),
                written=True,
            ),
            lrc, candidates,
        )
