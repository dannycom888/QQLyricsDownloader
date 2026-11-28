// SPDX-License-Identifier: GPL-3.0-only
// Core data models. Lyric word/line structures follow LDDC's models
// (https://github.com/chenmozhijin/LDDC, GPL-3.0).
package com.dannycom888.qqlyrics.core

/** One word with its native start/end timestamps in milliseconds. */
data class LyricWord(val startMs: Long, val endMs: Long, val text: String)

/** One lyric line: start/end in milliseconds plus its words. */
data class LyricLine(val startMs: Long, val endMs: Long, val words: List<LyricWord>) {
    val text: String get() = words.joinToString("") { it.text }
}

/** A QQ Music search candidate. */
data class SongCandidate(
    val songId: Long,
    val mid: String?,
    val title: String,
    val artist: String,
    val album: String,
    /** Candidate duration in seconds (QQ `interval`). */
    val durationSec: Int,
) {
    fun deltaSec(localDurationSec: Double): Double = kotlin.math.abs(durationSec - localDurationSec)
}

/** A local MP3 found in the user's library, parsed from its filename only. */
data class LocalSong(
    /** File name without extension, exactly as in the library, e.g. "张宇 -雨一直下". */
    val stem: String,
    val artist: String,
    val title: String,
    /** Real MP3 duration in seconds. */
    val durationSec: Double,
    /** Path relative to the picked library root, e.g. "中文男/任贤齐 - 心太软.mp3". */
    val relativePath: String,
) {
    /** Relative path of the output .lrc (same folders, same stem). */
    val outputRelativePath: String get() = relativePath.removeSuffix(".mp3") + ".lrc"
    val displayName: String get() = "$artist - $title"
}
