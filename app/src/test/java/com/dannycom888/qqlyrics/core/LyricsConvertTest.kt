// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LyricsConvertTest {

    private fun cand(id: Long, title: String, dur: Int) =
        SongCandidate(id, null, title, "歌手", "专辑", dur)

    @Test
    fun durationGateAcceptsWithin5s() {
        assertTrue(LyricsConvert.passesDurationGate(350, 346.99))
        assertTrue(LyricsConvert.passesDurationGate(215, 215.15))
        assertTrue(LyricsConvert.passesDurationGate(300, 305.0)) // exactly 5.0
    }

    @Test
    fun durationGateRejectsBeyond5s() {
        assertFalse(LyricsConvert.passesDurationGate(261, 325.90)) // studio vs MP3: 64.9s off
        assertFalse(LyricsConvert.passesDurationGate(300, 305.01))
    }

    @Test
    fun choosePrefersExactTitleBehindGate() {
        val cands = listOf(
            cand(1, "心太软 (Live)", 200),
            cand(2, "心太软", 350),
            cand(3, "心太软", 100),
        )
        val chosen = LyricsConvert.chooseCandidate(cands, "心太软", 346.99)
        assertEquals(2L, chosen!!.songId)
    }

    @Test
    fun chooseReturnsNullWhenAllGatedOut() {
        val cands = listOf(cand(1, "有没有人告诉你", 261))
        assertNull(LyricsConvert.chooseCandidate(cands, "有没有人告诉你", 325.90))
    }

    @Test
    fun lastWordCheckChenChushengIsDoubtful() {
        // Live version: lyrics end at 249.24s but the MP3 runs 325.90s (< 80%).
        assertTrue(LyricsConvert.isDoubtful(249.24, 325.90))
        assertFalse(LyricsConvert.passesLastWordCheck(249.24, 325.90))
    }

    @Test
    fun lastWordCheckNormalSongPasses() {
        assertTrue(LyricsConvert.passesLastWordCheck(335.67, 346.99))
        assertFalse(LyricsConvert.isDoubtful(335.67, 346.99))
    }

    @Test
    fun validateDetectsTagsAndMonotonic() {
        val lrc = "[00:00.00]任贤齐 - 心太软\n" +
            "[00:26.27]<00:26.27>你<00:26.47>总<00:31.29>\n"
        val v = LyricsConvert.validate(lrc)
        assertEquals(1, v.bodyLineCount)
        assertTrue(v.allBodyLinesHaveTags)
        assertTrue(v.timestampsMonotonic)
        assertEquals(31.29, v.lastTsSec!!, 0.001)
        assertFalse(v.hasReplacementChar)
    }

    @Test
    fun convertProducesEnhancedFormat() {
        val lines = listOf(
            LyricLine(26274, 31294, listOf(
                LyricWord(26274, 26474, "你"),
                LyricWord(26474, 26764, "总"),
            )),
        )
        val lrc = LyricsConvert.toEnhancedLrc(lines, "任贤齐", "心太软")
        val out = lrc.lines()
        assertEquals("[00:00.00]任贤齐 - 心太软", out[0])
        assertEquals("[00:26.27]<00:26.27>你<00:26.47>总<00:31.29>", out[1])
    }

    @Test
    fun dropQrcHeaderOnlyWhenTitleAndArtistPresent() {
        val header = LyricLine(0, 6560, listOf(LyricWord(0, 437, "心太软 - 任贤齐 (Richie Jen)")))
        val body = LyricLine(6560, 13130, listOf(LyricWord(6560, 8202, "词")))
        val dropped = LyricsConvert.dropQrcHeader(listOf(header, body), "心太软", "任贤齐")
        assertEquals(listOf(body), dropped)
        val kept = LyricsConvert.dropQrcHeader(listOf(body), "心太软", "任贤齐")
        assertEquals(listOf(body), kept)
    }
}
