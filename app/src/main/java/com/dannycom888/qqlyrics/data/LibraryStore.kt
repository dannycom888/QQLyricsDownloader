// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.data

import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import androidx.documentfile.provider.DocumentFile
import com.dannycom888.qqlyrics.core.FilenameParser
import com.dannycom888.qqlyrics.core.LocalSong

/**
 * SAF access to the user's library (read-only) and the separate output folder
 * (write-only target). The library tree is never written to.
 */
class LibraryStore(private val context: Context) {

    data class ScannedSong(val song: LocalSong, val uri: Uri)

    fun scanLibrary(treeUri: Uri): List<ScannedSong> {
        val root = DocumentFile.fromTreeUri(context, treeUri) ?: return emptyList()
        val out = mutableListOf<ScannedSong>()
        fun walk(dir: DocumentFile, prefix: String) {
            for (child in dir.listFiles()) {
                val name = child.name ?: continue
                if (child.isDirectory) {
                    walk(child, "$prefix$name/")
                } else if (child.isFile && name.lowercase().endsWith(".mp3")) {
                    val stem = name.dropLast(4)
                    val parsed = FilenameParser.parse(stem) ?: continue
                    val dur = readDuration(child.uri) ?: continue
                    out.add(
                        ScannedSong(
                            LocalSong(
                                stem = stem,
                                artist = parsed.artist,
                                title = parsed.title,
                                durationSec = dur,
                                relativePath = "$prefix$name",
                            ),
                            child.uri,
                        ),
                    )
                }
            }
        }
        walk(root, "")
        return out.sortedBy { it.song.relativePath }
    }

    private fun readDuration(uri: Uri): Double? {
        val mmr = MediaMetadataRetriever()
        return try {
            mmr.setDataSource(context, uri)
            val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)
                ?.toLongOrNull() ?: return null
            ms / 1000.0
        } catch (e: Exception) {
            null
        } finally {
            try {
                mmr.release()
            } catch (_: Exception) {
            }
        }
    }

    /** Finds (without creating) the output file for a relative .lrc path. */
    fun findOutputFile(treeUri: Uri, relativePath: String): DocumentFile? {
        var dir = DocumentFile.fromTreeUri(context, treeUri) ?: return null
        val parts = relativePath.split("/")
        for ((i, part) in parts.withIndex()) {
            val next = dir.findFile(part) ?: return null
            if (i == parts.lastIndex) return next
            if (!next.isDirectory) return null
            dir = next
        }
        return null
    }

    fun outputExists(treeUri: Uri, relativePath: String): Boolean =
        findOutputFile(treeUri, relativePath)?.exists() == true

    /** Writes text into the output tree, creating subfolders as needed. */
    fun writeOutput(treeUri: Uri, relativePath: String, text: String) {
        var dir = DocumentFile.fromTreeUri(context, treeUri)
            ?: throw IllegalStateException("输出文件夹不可用")
        val parts = relativePath.split("/")
        for (part in parts.dropLast(1)) {
            dir = dir.findFile(part)?.takeIf { it.isDirectory }
                ?: dir.createDirectory(part)
                ?: throw IllegalStateException("无法创建文件夹：$part")
        }
        val name = parts.last()
        val existing = dir.findFile(name)
        val file = existing ?: dir.createFile("text/plain", name)
            ?: throw IllegalStateException("无法创建文件：$name")
        context.contentResolver.openOutputStream(file.uri, "wt")?.use {
            it.write(text.toByteArray(Charsets.UTF_8))
        } ?: throw IllegalStateException("无法写入文件：$name")
    }
}
