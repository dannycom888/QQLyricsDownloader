// SPDX-License-Identifier: GPL-3.0-only
// Conversion to the user's enhanced LRC format, following the feasibility
// converter (qq_test.py): [mm:ss.xx] line start + inline <mm:ss.xx> per word,
// first line "[00:00.00]歌手 - 歌名".
package com.dannycom888.qqlyrics.core

object LyricsConvert {

    const val DURATION_GATE_SEC = 5.0
    const val LAST_WORD_MIN_RATIO = 0.80

    /** Duration gate: candidate counts as the same version only within ±5 s. */
    fun passesDurationGate(candidateDurationSec: Int, localDurationSec: Double): Boolean =
        kotlin.math.abs(candidateDurationSec - localDurationSec) <= DURATION_GATE_SEC

    /**
     * Picks the auto-match candidate: exact title first, then title-contains,
     * always behind the duration gate. Returns null when nothing passes.
     */
    fun chooseCandidate(
        candidates: List<SongCandidate>,
        title: String,
        localDurationSec: Double,
    ): SongCandidate? {
        val gated = candidates.filter { passesDurationGate(it.durationSec, localDurationSec) }
        return gated.firstOrNull { it.title == title }
            ?: gated.firstOrNull { it.title.contains(title) || title.contains(it.title) }
    }

    /**
     * Drops QRC's own first line when it is the built-in header containing both
     * the song title and the (first) artist name, e.g. "心太软 - 任贤齐 (Richie Jen)".
     */
    fun dropQrcHeader(lines: List<LyricLine>, title: String, artist: String): List<LyricLine> {
        if (lines.isEmpty()) return lines
        val firstText = lines.first().text
        val firstArtist = artist.split("/").first().trim()
        return if (title.isNotEmpty() && firstArtist.isNotEmpty() &&
            firstText.contains(title) && firstText.contains(firstArtist)
        ) lines.drop(1) else lines
    }

    fun toEnhancedLrc(lines: List<LyricLine>, artist: String, title: String): String {
        val sb = StringBuilder()
        sb.append("[00:00.00]").append(artist).append(" - ").append(title).append('\n')
        for (line in lines) {
            val words = line.words.filter { it.text.isNotEmpty() }
            if (words.isEmpty()) continue
            val start = line.startMs.coerceAtLeast(0)
            sb.append('[').append(TimeFmt.format(start)).append(']')
            var lastEnd: Long? = null
            for (w in words) {
                sb.append('<').append(TimeFmt.format(w.startMs.coerceAtLeast(0))).append('>')
                    .append(w.text)
                lastEnd = w.endMs
            }
            val end = maxOf(line.endMs, lastEnd ?: line.endMs)
            sb.append('<').append(TimeFmt.format(end.coerceAtLeast(0))).append('>')
            sb.append('\n')
        }
        return sb.toString()
    }

    data class Validation(
        val bodyLineCount: Int,
        val linesWithInlineTags: Int,
        val allBodyLinesHaveTags: Boolean,
        val timestampsMonotonic: Boolean,
        /** Last lyric timestamp (end of the last word) in seconds, or null. */
        val lastTsSec: Double?,
        val hasReplacementChar: Boolean,
    )

    private val TS_REGEX = Regex("""[\[<](\d+):(\d+)\.(\d+)[\]>]""")

    fun validate(lrcText: String): Validation {
        val ts = TS_REGEX.findAll(lrcText).map { m ->
            val cs = m.groupValues[3].let { if (it.length == 2) it.toInt() * 10 else it.toInt() }
            (m.groupValues[1].toLong() * 60 + m.groupValues[2].toLong()) + cs / 1000.0
        }.toList()
        val body = lrcText.lines().drop(1).filter { it.isNotBlank() }
        val withTags = body.count { '<' in it }
        return Validation(
            bodyLineCount = body.size,
            linesWithInlineTags = withTags,
            allBodyLinesHaveTags = body.isNotEmpty() && withTags == body.size,
            timestampsMonotonic = ts.zipWithNext().all { (a, b) -> b >= a },
            lastTsSec = ts.lastOrNull(),
            hasReplacementChar = lrcText.contains('\uFFFD'),
        )
    }

    /** Last-word check: the lyric must reach at least 80% of the MP3 duration. */
    fun passesLastWordCheck(lastTsSec: Double?, mp3DurationSec: Double): Boolean =
        lastTsSec != null && mp3DurationSec > 0 && lastTsSec >= mp3DurationSec * LAST_WORD_MIN_RATIO

    fun isDoubtful(lastTsSec: Double?, mp3DurationSec: Double): Boolean =
        !passesLastWordCheck(lastTsSec, mp3DurationSec)
}
