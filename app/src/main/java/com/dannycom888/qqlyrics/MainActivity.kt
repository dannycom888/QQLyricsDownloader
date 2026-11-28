// SPDX-License-Identifier: GPL-3.0-only
package com.dannycom888.qqlyrics

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.documentfile.provider.DocumentFile
import androidx.lifecycle.viewmodel.compose.viewModel
import com.dannycom888.qqlyrics.core.LyricsConvert
import com.dannycom888.qqlyrics.core.SongCandidate
import com.dannycom888.qqlyrics.core.TimeFmt

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                AppScreen()
            }
        }
    }

    fun takePersistable(uri: Uri) {
        try {
            contentResolver.takePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
            )
        } catch (_: Exception) {
        }
    }
}

@Composable
private fun AppScreen(vm: AppViewModel = viewModel()) {
    val activity = androidx.compose.ui.platform.LocalContext.current as MainActivity
    val selected = vm.selectedSong()
    if (selected != null) {
        DetailScreen(vm, selected, activity)
        return
    }

    val libPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree(),
    ) { uri ->
        if (uri != null) {
            activity.takePersistable(uri)
            val name = DocumentFile.fromTreeUri(activity, uri)?.name ?: uri.lastPathSegment ?: ""
            vm.setLibrary(uri, name)
        }
    }
    val outPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree(),
    ) { uri ->
        if (uri != null) {
            activity.takePersistable(uri)
            val name = DocumentFile.fromTreeUri(activity, uri)?.name ?: uri.lastPathSegment ?: ""
            vm.setOutput(uri, name)
        }
    }

    var filter by remember { mutableStateOf("") }
    val counts = vm.categoryCounts()

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("QQ歌词下载", style = MaterialTheme.typography.headlineSmall)
        Text(
            "从 QQ 音乐下载真逐字歌词，转成增强 LRC 放到单独的输出文件夹；原歌库不动。",
            style = MaterialTheme.typography.bodySmall,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { libPicker.launch(null) }) { Text("选歌库文件夹") }
            Button(onClick = { outPicker.launch(null) }) { Text("选输出文件夹") }
        }
        Text(
            "歌库：${vm.libraryUri?.let { "已选" } ?: "未选"}　输出：${vm.outputFolderName.ifEmpty { "未选" }}",
            style = MaterialTheme.typography.bodySmall,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { vm.scan() }, enabled = !vm.scanning) {
                Text(if (vm.scanning) "扫描中…" else "重新扫描")
            }
            OutlinedButton(onClick = { vm.exportReport() }) { Text("导出结果清单") }
        }
        if (vm.batchRunning || vm.batchTotal > 0) {
            LinearProgressIndicator(
                progress = { if (vm.batchTotal == 0) 0f else vm.batchDone.toFloat() / vm.batchTotal },
                modifier = Modifier.fillMaxWidth(),
            )
            Text("批量进度：${vm.batchDone} / ${vm.batchTotal}", style = MaterialTheme.typography.bodySmall)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { vm.startBatch() }, enabled = !vm.batchRunning) { Text("开始批量") }
            if (vm.batchRunning && !vm.batchPaused) {
                OutlinedButton(onClick = { vm.pauseBatch() }) { Text("暂停") }
            }
            if (vm.batchRunning && vm.batchPaused) {
                OutlinedButton(onClick = { vm.resumeBatch() }) { Text("继续") }
            }
            if (vm.batchRunning) {
                OutlinedButton(onClick = { vm.cancelBatch() }) { Text("取消") }
            }
        }
        Text(
            "逐字成功 ${counts.first} · 没找到 ${counts.second} · 时长存疑 ${counts.third}",
            style = MaterialTheme.typography.bodyMedium,
        )
        if (vm.message.isNotEmpty()) {
            Text(vm.message, style = MaterialTheme.typography.bodySmall, color = Color(0xFF1565C0))
        }
        OutlinedTextField(
            value = filter,
            onValueChange = { filter = it },
            label = { Text("搜索歌单（文件名）") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        HorizontalDivider()
        val shown = vm.songs.filter {
            filter.isEmpty() || it.scanned.song.stem.contains(filter, ignoreCase = true)
        }
        LazyColumn(modifier = Modifier.fillMaxSize()) {
            items(shown, key = { it.scanned.song.relativePath }) { ui ->
                val song = ui.scanned.song
                Column(
                    modifier = Modifier.fillMaxWidth()
                        .clickable { vm.openDetail(song.stem) }
                        .padding(vertical = 8.dp),
                ) {
                    Text(song.stem, style = MaterialTheme.typography.bodyLarge)
                    Text(
                        "时长 ${TimeFmt.formatDuration(song.durationSec)} · ${ui.status.label}" +
                            (if (ui.note.isNotEmpty()) " · ${ui.note}" else ""),
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                HorizontalDivider()
            }
        }
    }
}

@Composable
private fun DetailScreen(vm: AppViewModel, ui: UiSong, activity: MainActivity) {
    val song = ui.scanned.song
    androidx.compose.runtime.LaunchedEffect(ui.scanned.song.stem) { vm.loadCandidatesIfNeeded(ui) }
    var keyword by remember { mutableStateOf("${song.artist} ${song.title}") }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        OutlinedButton(onClick = { vm.closeDetail() }) { Text("← 返回歌单") }
        Text(song.stem, style = MaterialTheme.typography.headlineSmall)
        Text(
            "歌手：${song.artist}　歌名：${song.title}\n" +
                "MP3 时长：${TimeFmt.formatDuration(song.durationSec)}（${"%.2f".format(song.durationSec)}s）\n" +
                "状态：${ui.status.label}",
            style = MaterialTheme.typography.bodyMedium,
        )
        ui.result?.let { r ->
            Text(
                "结果：${r.category.label}\n选用：${r.chosenDesc ?: "—"}\n${r.detail}",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        if (ui.note.isNotEmpty()) {
            Text(ui.note, style = MaterialTheme.typography.bodySmall, color = Color(0xFFB71C1C))
        }
        Spacer(Modifier.height(4.dp))
        Text("手动搜索", style = MaterialTheme.typography.titleMedium)
        OutlinedTextField(
            value = keyword,
            onValueChange = { keyword = it },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        Button(
            onClick = { vm.manualSearch(ui, keyword) },
            enabled = !vm.detailSearching,
        ) { Text(if (vm.detailSearching) "搜索中…" else "搜索候选") }
        Spacer(Modifier.height(4.dp))
        Text("候选（点一首即用它下载；时长差 ≤5s 才算同版本）", style = MaterialTheme.typography.titleMedium)
        LazyColumn(modifier = Modifier.fillMaxSize()) {
            items(ui.candidates, key = { it.songId }) { cand ->
                CandidateRow(cand, song.durationSec, enabled = !vm.detailProcessing) {
                    vm.applyCandidate(ui, cand)
                }
                HorizontalDivider()
            }
        }
    }
}

@Composable
private fun CandidateRow(
    cand: SongCandidate,
    localDurationSec: Double,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val delta = cand.deltaSec(localDurationSec)
    val passes = LyricsConvert.passesDurationGate(cand.durationSec, localDurationSec)
    Column(
        modifier = Modifier.fillMaxWidth()
            .clickable(enabled = enabled) { onClick() }
            .padding(vertical = 8.dp),
    ) {
        Text("${cand.artist} - ${cand.title}", style = MaterialTheme.typography.bodyLarge)
        Text(
            "专辑：${cand.album}　时长：${cand.durationSec}s　差：${"%.2f".format(delta)}s" +
                if (passes) "（过时长门）" else "（超时长门）",
            style = MaterialTheme.typography.bodySmall,
            color = if (passes) Color(0xFF2E7D32) else Color(0xFFB71C1C),
        )
    }
}
