// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LyricsCleanerTest {

    private fun line(text: String, start: Long = 0) =
        LyricLine(start, start + 1000, listOf(LyricWord(start, start + 1000, text)))

    @Test
    fun chineseCreditLinesRemovedBodyKept() {
        val lines = listOf(
            line("词：小虫"),
            line("曲：小虫"),
            line("编曲：Christopher Troy"),
            line("你总是心太软"),
        )
        val cleaned = LyricsCleaner.clean(lines, englishSong = false)
        assertEquals(listOf("你总是心太软"), cleaned.map { it.text })
    }

    @Test
    fun englishSongCreditsAndTranslationsRemoved() {
        val lines = listOf(
            line("Lyrics: John Doe"),
            line("Composer: Jane Doe"),
            line("We were dancing in the dark"),
            line("我们在黑暗中跳舞"),
        )
        val cleaned = LyricsCleaner.clean(lines, englishSong = true)
        assertEquals(listOf("We were dancing in the dark"), cleaned.map { it.text })
    }

    @Test
    fun chineseSongKeepsChineseBodyLines() {
        val lines = listOf(line("我们在黑暗中跳舞"))
        assertEquals(1, LyricsCleaner.clean(lines, englishSong = false).size)
    }

    @Test
    fun creditDetection() {
        assertTrue(LyricsCleaner.isCreditLine("作词：林夕"))
        assertTrue(LyricsCleaner.isCreditLine("作曲:黄沾"))
        assertFalse(LyricsCleaner.isCreditLine("词不达意的心"))
    }

    @Test
    fun englishSongDetection() {
        assertTrue(LyricsCleaner.isEnglishSong("Michael Jackson", "Billie Jean"))
        assertFalse(LyricsCleaner.isEnglishSong("任贤齐", "心太软"))
    }
}
