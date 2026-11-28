// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics

import android.app.Application
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.dannycom888.qqlyrics.core.Category
import com.dannycom888.qqlyrics.core.LyricsConvert
import com.dannycom888.qqlyrics.core.Report
import com.dannycom888.qqlyrics.core.SongCandidate
import com.dannycom888.qqlyrics.core.SongResult
import com.dannycom888.qqlyrics.data.LibraryStore
import com.dannycom888.qqlyrics.data.SongProcessor
import com.dannycom888.qqlyrics.net.QqApi
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

enum class SongStatus(val label: String) {
    PENDING("未处理"),
    SKIPPED("已跳过（输出已有）"),
    RUNNING("处理中…"),
    VERBATIM_OK("逐字成功"),
    NOT_FOUND("没找到"),
    DOUBTFUL("时长存疑"),
    ERROR("出错"),
}

class UiSong(val scanned: LibraryStore.ScannedSong) {
    var status by mutableStateOf(SongStatus.PENDING)
    var result: SongResult? by mutableStateOf(null)
    var candidates: List<SongCandidate> by mutableStateOf(emptyList())
    var note by mutableStateOf("")
}

class AppViewModel(app: Application) : AndroidViewModel(app) {

    private val prefs = app.getSharedPreferences("qqlyrics", 0)
    private val store = LibraryStore(app)
    private val api = QqApi()
    private val processor = SongProcessor(api)

    var libraryUri by mutableStateOf(prefs.getString("library_uri", null)?.let(Uri::parse))
        private set
    var outputUri by mutableStateOf(prefs.getString("output_uri", null)?.let(Uri::parse))
        private set
    var outputFolderName by mutableStateOf(prefs.getString("output_name", null) ?: "")
        private set

    val songs = mutableStateListOf<UiSong>()
    var scanning by mutableStateOf(false)
        private set
    var message by mutableStateOf("")

    // batch state
    var batchRunning by mutableStateOf(false)
        private set
    var batchPaused by mutableStateOf(false)
        private set
    var batchDone by mutableStateOf(0)
        private set
    var batchTotal by mutableStateOf(0)
        private set
    private var batchJob: Job? = null

    var selectedStem by mutableStateOf<String?>(null)
    var detailSearching by mutableStateOf(false)
        private set
    var detailProcessing by mutableStateOf(false)
        private set

    fun setLibrary(uri: Uri, name: String) {
        libraryUri = uri
        prefs.edit().putString("library_uri", uri.toString()).apply()
        message = "歌库文件夹：$name"
        scan()
    }

    fun setOutput(uri: Uri, name: String) {
        outputUri = uri
        outputFolderName = name
        prefs.edit().putString("output_uri", uri.toString())
            .putString("output_name", name).apply()
        message = "输出文件夹：$name（默认名 QQLyrics，可在系统里改选）"
        refreshSkipStates()
    }

    fun scan() {
        val lib = libraryUri ?: run { message = "请先选歌库文件夹"; return }
        scanning = true
        viewModelScope.launch {
            val scanned = withContext(Dispatchers.IO) { store.scanLibrary(lib) }
            songs.clear()
            songs.addAll(scanned.map { UiSong(it) })
            scanning = false
            message = "扫描到 ${songs.size} 首 MP3"
            refreshSkipStates()
        }
    }

    private fun refreshSkipStates() {
        val out = outputUri ?: return
        viewModelScope.launch {
            val existing = withContext(Dispatchers.IO) {
                songs.map { ui ->
                    store.outputExists(out, ui.scanned.song.outputRelativePath)
                }
            }
            songs.forEachIndexed { i, ui ->
                if (existing.getOrNull(i) == true && ui.status == SongStatus.PENDING) {
                    ui.status = SongStatus.SKIPPED
                }
            }
        }
    }

    // ---- batch -----------------------------------------------------------

    fun startBatch() {
        if (batchRunning) return
        val out = outputUri ?: run { message = "请先选输出文件夹"; return }
        val todo = songs.filter {
            it.status == SongStatus.PENDING || it.status == SongStatus.ERROR
        }
        if (todo.isEmpty()) { message = "没有待处理的歌"; return }
        batchTotal = todo.size
        batchDone = 0
        batchPaused = false
        batchRunning = true
        batchJob = viewModelScope.launch {
            for (ui in todo) {
                while (batchPaused && isActive) delay(250)
                if (!isActive) break
                processAuto(ui, out)
                batchDone++
            }
            batchRunning = false
            message = "批量结束：$batchDone / $batchTotal"
        }
    }

    fun pauseBatch() { if (batchRunning) batchPaused = true }
    fun resumeBatch() { batchPaused = false }
    fun cancelBatch() { batchJob?.cancel(); batchRunning = false; batchPaused = false }

    private suspend fun processAuto(ui: UiSong, out: Uri) {
        ui.status = SongStatus.RUNNING
        try {
            val song = ui.scanned.song
            val (candidates, chosen) = withContext(Dispatchers.IO) {
                val cands = api.classicSearch("${song.artist} ${song.title}")
                cands to LyricsConvert.chooseCandidate(cands, song.title, song.durationSec)
            }
            ui.candidates = candidates
            if (chosen == null) {
                ui.result = SongResult(
                    song.stem, Category.NOT_FOUND, null,
                    if (candidates.isEmpty()) "QQ 无候选"
                    else "候选全被时长门拒绝：" + processor.rejectedDetail(candidates, song.durationSec),
                    written = false,
                )
                ui.status = SongStatus.NOT_FOUND
                return
            }
            applyChosen(ui, out, candidates, chosen)
        } catch (e: Exception) {
            ui.status = SongStatus.ERROR
            ui.note = e.message ?: "未知错误"
        }
    }

    private suspend fun applyChosen(
        ui: UiSong,
        out: Uri,
        candidates: List<SongCandidate>,
        chosen: SongCandidate,
    ) {
        val outcome = withContext(Dispatchers.IO) {
            processor.process(ui.scanned.song, candidates, chosen)
        }
        if (outcome.lrcText != null) {
            withContext(Dispatchers.IO) {
                store.writeOutput(out, ui.scanned.song.outputRelativePath, outcome.lrcText)
            }
        }
        ui.result = outcome.result
        ui.status = when (outcome.result.category) {
            Category.VERBATIM_OK -> SongStatus.VERBATIM_OK
            Category.DOUBTFUL -> SongStatus.DOUBTFUL
            Category.NOT_FOUND -> SongStatus.NOT_FOUND
        }
    }

    // ---- detail / manual ---------------------------------------------------

    fun openDetail(stem: String) { selectedStem = stem }
    fun closeDetail() { selectedStem = null }
    fun selectedSong(): UiSong? = songs.firstOrNull { it.scanned.song.stem == selectedStem }

    fun manualSearch(ui: UiSong, keyword: String) {
        detailSearching = true
        viewModelScope.launch {
            try {
                val cands = withContext(Dispatchers.IO) { api.classicSearch(keyword) }
                ui.candidates = cands
                if (cands.isEmpty()) ui.note = "没有搜到候选"
            } catch (e: Exception) {
                ui.note = "搜索失败：${e.message}"
            }
            detailSearching = false
        }
    }

    fun loadCandidatesIfNeeded(ui: UiSong) {
        if (ui.candidates.isNotEmpty() || detailSearching) return
        manualSearch(ui, "${ui.scanned.song.artist} ${ui.scanned.song.title}")
    }

    fun applyCandidate(ui: UiSong, candidate: SongCandidate) {
        val out = outputUri ?: run { message = "请先选输出文件夹"; return }
        detailProcessing = true
        viewModelScope.launch {
            try {
                applyChosen(ui, out, ui.candidates, candidate)
            } catch (e: Exception) {
                ui.note = "处理失败：${e.message}"
            }
            detailProcessing = false
        }
    }

    // ---- report --------------------------------------------------------------

    fun exportReport() {
        val out = outputUri ?: run { message = "请先选输出文件夹"; return }
        val results = songs.mapNotNull { it.result }
        if (results.isEmpty()) { message = "还没有结果可导出"; return }
        viewModelScope.launch {
            try {
                val stamp = SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US).format(Date())
                val text = Report.buildText(results, stamp)
                withContext(Dispatchers.IO) {
                    store.writeOutput(out, "结果清单.txt", text)
                }
                message = "结果清单已导出到输出文件夹根目录"
            } catch (e: Exception) {
                message = "导出失败：${e.message}"
            }
        }
    }

    fun categoryCounts(): Triple<Int, Int, Int> {
        var ok = 0; var nf = 0; var db = 0
        for (ui in songs) when (ui.result?.category) {
            Category.VERBATIM_OK -> ok++
            Category.NOT_FOUND -> nf++
            Category.DOUBTFUL -> db++
            null -> Unit
        }
        return Triple(ok, nf, db)
    }
}
