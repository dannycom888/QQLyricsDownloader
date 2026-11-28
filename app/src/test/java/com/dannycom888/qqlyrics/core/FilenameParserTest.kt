// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FilenameParserTest {

    @Test
    fun standardSpaces() {
        val r = FilenameParser.parse("任贤齐 - 心太软")!!
        assertEquals("任贤齐", r.artist)
        assertEquals("心太软", r.title)
    }

    @Test
    fun missingSpaceAfterHyphen() {
        val r = FilenameParser.parse("张宇 -雨一直下")!!
        assertEquals("张宇", r.artist)
        assertEquals("雨一直下", r.title)
    }

    @Test
    fun noSpacesAtAll() {
        val r = FilenameParser.parse("歌手-歌名")!!
        assertEquals("歌手", r.artist)
        assertEquals("歌名", r.title)
    }

    @Test
    fun splitOnFirstHyphenOnly() {
        val r = FilenameParser.parse("陈楚生 - 有没有人-告诉你")!!
        assertEquals("陈楚生", r.artist)
        assertEquals("有没有人-告诉你", r.title)
    }

    @Test
    fun noHyphenReturnsNull() {
        assertNull(FilenameParser.parse("心太软"))
    }

    @Test
    fun chineseRoundTrip() {
        val stem = "刘德华 - 忘情水"
        val r = FilenameParser.parse(stem)!!
        assertEquals(stem, "${r.artist} - ${r.title}")
        // Search keyword built from the parse must keep the Chinese intact.
        assertEquals("刘德华 忘情水", "${r.artist} ${r.title}")
    }
}
