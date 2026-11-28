// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics.core

/** The three result categories (user, 2026-11-28). */
enum class Category(val label: String) {
    VERBATIM_OK("逐字成功"),
    NOT_FOUND("没找到"),
    DOUBTFUL("时长存疑待人工确认"),
}

data class SongResult(
    val stem: String,
    val category: Category,
    /** Chosen candidate description, when one was used. */
    val chosenDesc: String? = null,
    /** Human-readable detail: deltas of rejected candidates, failure stage, etc. */
    val detail: String = "",
    /** Whether an .lrc file was written to the output folder. */
    val written: Boolean = false,
)

object Report {

    fun buildText(results: List<SongResult>, generatedAt: String): String {
        val sb = StringBuilder()
        sb.append("QQ歌词下载 结果清单\n")
        sb.append("生成时间：").append(generatedAt).append('\n')
        val byCat = Category.entries.map { cat -> cat to results.filter { it.category == cat } }
        sb.append("总计 ").append(results.size).append(" 首：")
            .append(byCat.joinToString("，") { (cat, list) -> "${cat.label} ${list.size}" })
            .append("\n\n")
        for ((cat, list) in byCat) {
            sb.append("== ").append(cat.label).append("（").append(list.size).append("）==\n")
            for (r in list) {
                sb.append(r.stem)
                if (cat == Category.DOUBTFUL) sb.append("（存疑）")
                sb.append('\n')
                r.chosenDesc?.let { sb.append("  选用：").append(it).append('\n') }
                if (r.detail.isNotBlank()) sb.append("  ").append(r.detail).append('\n')
            }
            sb.append('\n')
        }
        return sb.toString()
    }
}
