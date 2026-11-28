// SPDX-License-Identifier: GPL-3.0-only
// QRC (decrypted XML) parser ported from LDDC's core/parser/qrc.py.
package com.dannycom888.qqlyrics.core

object QrcParser {

    private val QRC_PATTERN = Regex(
        """<Lyric_1 LyricType="1" LyricContent="(.*?)"/>""",
        RegexOption.DOT_MATCHES_ALL,
    )
    private val LINE_PATTERN = Regex("""^\[(\d+),(\d+)\](.*)$""")
    private val WORD_PATTERN = Regex(
        """(?:\[\d+,\d+\])?((?:(?!\(\d+,\d+\)).)*)\((\d+),(\d+)\)""",
    )
    private val WORD_TS_ONLY = Regex("""^\(\d+,\d+\)$""")
    private val TAG_PATTERN = Regex("""^\[(\w+):([^\]]*)\]$""")

    data class Parsed(val tags: Map<String, String>, val lines: List<LyricLine>)

    /** Returns null when the text is not a QRC document. */
    fun parse(qrcXml: String): Parsed? {
        val match = QRC_PATTERN.find(qrcXml) ?: return null
        val content = match.groupValues[1]
        if (content.isEmpty()) return null
        val tags = mutableMapOf<String, String>()
        val lines = mutableListOf<LyricLine>()
        for (raw in content.lineSequence()) {
            val line = raw.trim()
            if (line.isEmpty()) continue
            val lm = LINE_PATTERN.matchEntire(line)
            if (lm != null) {
                val start = lm.groupValues[1].toLong()
                val end = start + lm.groupValues[2].toLong()
                val body = lm.groupValues[3]
                if (body.startsWith("(") && body.endsWith(")") && WORD_TS_ONLY.matches(body)) {
                    lines.add(LyricLine(start, end, emptyList()))
                    continue
                }
                val words = WORD_PATTERN.findAll(body).mapNotNull { wm ->
                    val text = wm.groupValues[1]
                    if (text == "\r") null
                    else {
                        val ws = wm.groupValues[2].toLong()
                        LyricWord(ws, ws + wm.groupValues[3].toLong(), text)
                    }
                }.toList()
                val finalWords = if (words.isEmpty()) listOf(LyricWord(start, end, body)) else words
                lines.add(LyricLine(start, end, finalWords))
            } else {
                val tm = TAG_PATTERN.matchEntire(line)
                if (tm != null) tags[tm.groupValues[1]] = tm.groupValues[2]
            }
        }
        return Parsed(tags, lines)
    }

    /** A parsed lyric is word-by-word when at least one line has 2+ words. */
    fun isVerbatim(lines: List<LyricLine>): Boolean = lines.any { it.words.size > 1 }
}
