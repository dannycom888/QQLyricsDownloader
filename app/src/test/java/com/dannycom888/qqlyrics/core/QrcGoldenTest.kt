// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Golden test against the feasibility fixtures for 任贤齐 - 心太软:
 * encrypted QRC (hex) -> decrypt -> parse -> clean -> enhanced LRC.
 *
 * Expected diff vs the golden .lrc: the golden file was generated BEFORE the
 * 2026-11-19 cleaning rule, so it still contains the 3 credit lines
 * （词：小虫 / 曲：小虫 / 编曲：Christopher Troy). The app strips them; every
 * remaining body line must match the golden line-for-line, in order.
 */
class QrcGoldenTest {

    private fun fixture(name: String): String =
        javaClass.getResourceAsStream("/fixtures/$name")!!
            .readBytes().toString(Charsets.UTF_8)

    @Test
    fun decryptMatchesGoldenXml() {
        val decrypted = QrcDecrypt.decryptHex(fixture("xintairuan_qrc_enc.hex"))
        assertEquals(fixture("xintairuan_qrc_dec.xml").trim(), decrypted.trim())
    }

    @Test
    fun decryptRejectsBlank() {
        try {
            QrcDecrypt.decryptHex("")
            throw AssertionError("expected DecryptException")
        } catch (e: QrcDecrypt.DecryptException) {
            // expected
        }
    }

    @Test
    fun parseConvertMatchesGoldenMinusCredits() {
        val decrypted = QrcDecrypt.decryptHex(fixture("xintairuan_qrc_enc.hex"))
        val parsed = QrcParser.parse(decrypted)
        assertNotNull(parsed)
        assertTrue(QrcParser.isVerbatim(parsed!!.lines))

        var lines = LyricsConvert.dropQrcHeader(parsed.lines, "心太软", "任贤齐")
        lines = LyricsCleaner.clean(lines, englishSong = false)
        val lrc = LyricsConvert.toEnhancedLrc(lines, "任贤齐", "心太软")

        val goldenLines = fixture("xintairuan_golden.lrc").lines().filter { it.isNotEmpty() }
        assertEquals(goldenLines.first(), lrc.lines().first())

        val goldenBody = goldenLines.drop(1)
        val tagRegex = Regex("""[\[<][^\]>]*[\]>]""")
        val expectedBody = goldenBody.filter { line ->
            !LyricsCleaner.isCreditLine(line.replace(tagRegex, ""))
        }
        val creditCount = goldenBody.size - expectedBody.size
        assertEquals("golden should contain exactly the 3 known credit lines", 3, creditCount)

        val ourBody = lrc.lines().filter { it.isNotEmpty() }.drop(1)
        assertEquals(expectedBody, ourBody)

        val v = LyricsConvert.validate(lrc)
        assertTrue(v.allBodyLinesHaveTags)
        assertTrue(v.timestampsMonotonic)
        assertTrue(LyricsConvert.passesLastWordCheck(v.lastTsSec, 346.99))
    }
}
