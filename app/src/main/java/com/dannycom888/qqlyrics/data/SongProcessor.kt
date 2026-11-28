// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.data

import com.dannycom888.qqlyrics.core.Category
import com.dannycom888.qqlyrics.core.LocalSong
import com.dannycom888.qqlyrics.core.LyricsCleaner
import com.dannycom888.qqlyrics.core.LyricsConvert
import com.dannycom888.qqlyrics.core.QrcParser
import com.dannycom888.qqlyrics.core.SongCandidate
import com.dannycom888.qqlyrics.core.SongResult
import com.dannycom888.qqlyrics.net.QqApi

/** Outcome of processing one song against one chosen candidate. */
data class ProcessOutcome(
    val result: SongResult,
    /** Enhanced LRC text to write to the output folder, or null. */
    val lrcText: String?,
    val candidates: List<SongCandidate>,
)

/**
 * QQ-only pipeline for one song: fetch QRC for the chosen candidate, decrypt,
 * parse, clean, convert, validate. No line-only substitutes: when QQ has no
 * word-by-word QRC for the candidate, the song is 没找到.
 */
class SongProcessor(private val api: QqApi) {

    fun describe(candidate: SongCandidate, localDurationSec: Double): String =
        "${candidate.artist} - ${candidate.title}《${candidate.album}》" +
            " ${candidate.durationSec}s（差 ${"%.2f".format(candidate.deltaSec(localDurationSec))}s）"

    fun rejectedDetail(candidates: List<SongCandidate>, localDurationSec: Double): String =
        candidates.take(5).joinToString("；") { c ->
            "${c.artist} - ${c.title} 差 ${"%.2f".format(c.deltaSec(localDurationSec))}s"
        }

    fun process(
        song: LocalSong,
        candidates: List<SongCandidate>,
        chosen: SongCandidate,
    ): ProcessOutcome {
        val chosenDesc = describe(chosen, song.durationSec)
        fun notFound(detail: String) = ProcessOutcome(
            SongResult(song.stem, Category.NOT_FOUND, chosenDesc, detail, written = false),
            null, candidates,
        )
        val resp = try {
            api.fetchLyric(chosen)
        } catch (e: Exception) {
            return notFound("下载/解密失败：${e.message}")
        }
        if (resp.rawLyricEmpty || resp.decrypted == null) return notFound("QQ 返回空歌词")
        // LDDC treats the lyric as present only when its type flag is non-zero.
        if (resp.qrcT == "0" && resp.lrcT == "0") return notFound("QQ 无逐字歌词（类型标记为 0）")
        val parsed = QrcParser.parse(resp.decrypted)
            ?: return notFound("QQ 只有逐行歌词，无 QRC 逐字版")
        if (!QrcParser.isVerbatim(parsed.lines)) return notFound("QQ 只有逐行歌词，无 QRC 逐字版")

        var lines = LyricsConvert.dropQrcHeader(parsed.lines, song.title, song.artist)
        val english = LyricsCleaner.isEnglishSong(song.artist, song.title)
        lines = LyricsCleaner.clean(lines, englishSong = english)
        if (lines.isEmpty()) return notFound("清洗后无歌词行")

        val lrc = LyricsConvert.toEnhancedLrc(lines, song.artist, song.title)
        val v = LyricsConvert.validate(lrc)
        val lastTs = v.lastTsSec
        val doubtful = !v.allBodyLinesHaveTags || !v.timestampsMonotonic ||
            v.hasReplacementChar || LyricsConvert.isDoubtful(lastTs, song.durationSec)
        val detail = buildString {
            append("末字 ${lastTs?.let { "%.2f".format(it) } ?: "?"}s / MP3 ${"%.2f".format(song.durationSec)}s")
            if (!v.allBodyLinesHaveTags) append("；存在无逐字标签的行")
            if (!v.timestampsMonotonic) append("；时间戳非单调")
            if (v.hasReplacementChar) append("；含乱码替换字符")
        }
        return ProcessOutcome(
            SongResult(
                stem = song.stem,
                category = if (doubtful) Category.DOUBTFUL else Category.VERBATIM_OK,
                chosenDesc = chosenDesc,
                detail = detail,
                written = true,
            ),
            lrc, candidates,
        )
    }
}
