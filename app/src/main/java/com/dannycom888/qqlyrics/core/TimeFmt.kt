// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

/**
 * Formats milliseconds as mm:ss.xx, rounding to the nearest 10 ms exactly like
 * LDDC's ms2roundedtime (which the user's existing library was built with).
 */
object TimeFmt {
    fun format(ms: Long): String {
        val rounded = Math.round(ms / 10.0) * 10
        val totalSec = rounded / 1000
        val m = totalSec / 60
        val s = totalSec % 60
        val cs = (rounded % 1000) / 10
        return "%02d:%02d.%02d".format(m, s, cs)
    }

    fun formatDuration(sec: Double): String {
        val total = sec.toLong()
        return "%d:%02d".format(total / 60, total % 60)
    }
}
