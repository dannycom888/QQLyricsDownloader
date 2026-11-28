// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

/**
 * Parses "歌手 - 歌名" from a file name stem. Filename is the ONLY source of
 * truth (tags are ignored). Split happens on the FIRST hyphen; spaces around
 * the hyphen are optional ("张宇 -雨一直下", "歌手-歌名" both work).
 */
object FilenameParser {

    data class ArtistTitle(val artist: String, val title: String)

    fun parse(stem: String): ArtistTitle? {
        val idx = stem.indexOf('-')
        if (idx < 0) return null
        val artist = stem.substring(0, idx).trim()
        val title = stem.substring(idx + 1).trim()
        if (artist.isEmpty() || title.isEmpty()) return null
        return ArtistTitle(artist, title)
    }
}
