// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReportTest {

    @Test
    fun reportHasExactlyThreeCategories() {
        val results = listOf(
            SongResult("任贤齐 - 心太软", Category.VERBATIM_OK, "任贤齐 - 心太软《心太软》", "", true),
            SongResult("某人 - 某歌", Category.NOT_FOUND, null, "QQ 无候选", false),
            SongResult("陈楚生 - 有没有人告诉你", Category.DOUBTFUL, "Live 版", "末字 249.24s", true),
        )
        val text = Report.buildText(results, "2026-11-28 10:00")
        assertTrue(text.contains("逐字成功 1"))
        assertTrue(text.contains("没找到 1"))
        assertTrue(text.contains("时长存疑待人工确认 1"))
        assertTrue(text.contains("陈楚生 - 有没有人告诉你（存疑）"))
        // No other source may appear anywhere in the report.
        assertFalse(text.contains("LRCLIB", ignoreCase = true))
        assertFalse(text.contains("只有逐行"))
    }
}
