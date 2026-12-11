# SPDX-License-Identifier: GPL-3.0-only
"""QQ歌词下载 — Tkinter desktop GUI (Chinese UI).

Mirrors the Android app: pick library folder -> scan -> pick output folder
-> batch download with pause/resume/cancel -> three-category results ->
per-song detail with candidate list, manual search and manual candidate
pick. Output goes ONLY to the output folder; the library is never written.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import report as report_mod
from .models import Category
from .pipeline import (
    STATUS_ERROR,
    STATUS_PENDING,
    STATUS_RUNNING,
    STATUS_SKIPPED,
    BatchRunner,
    refresh_skip_status,
    scan_library,
)
from .processor import describe
from .qq_api import QqApi
from .timefmt import format_duration

APP_TITLE = "QQ歌词下载"


def _assets_dir() -> Path:
    return Path(__file__).parent / "assets"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1060x720")
        self.minsize(880, 560)
        self._set_icon()

        self.library_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.status_var = tk.StringVar(value="先选歌库文件夹")
        self.count_var = tk.StringVar(value="")
        self.search_var = tk.StringVar()

        self.entries: list = []
        self.runner = BatchRunner()
        self.runner.on_update = lambda e: self._events.put(("update", e))
        self.runner.on_progress = lambda d, t: self._events.put(("progress", (d, t)))
        self.runner.on_finished = lambda: self._events.put(("finished", None))
        self._events: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None
        self._current_entry = None

        self._build_ui()
        self.after(120, self._poll_events)

    # ---- icon ------------------------------------------------------------

    def _set_icon(self) -> None:
        assets = _assets_dir()
        ico = assets / "app.ico"
        png = assets / "app.png"
        try:
            if ico.exists():
                self.iconbitmap(default=str(ico))
        except Exception:
            pass
        try:
            if png.exists():
                self._icon_img = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._icon_img)
        except Exception:
            pass

    # ---- layout ------------------------------------------------------------

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="歌库文件夹：").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.library_var, width=72).grid(row=0, column=1, sticky="ew")
        ttk.Button(top, text="选择…", command=self._pick_library).grid(row=0, column=2, padx=4)
        ttk.Label(top, text="输出文件夹：").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(top, textvariable=self.output_var, width=72).grid(row=1, column=1, sticky="ew")
        ttk.Button(top, text="选择…", command=self._pick_output).grid(row=1, column=2, padx=4)
        top.columnconfigure(1, weight=1)

        bar = ttk.Frame(self, padding=(8, 0, 8, 4))
        bar.pack(fill="x")
        self.btn_start = ttk.Button(bar, text="开始批量下载", command=self._start_batch)
        self.btn_start.pack(side="left")
        self.btn_pause = ttk.Button(bar, text="暂停", command=self._pause_batch, state="disabled")
        self.btn_pause.pack(side="left", padx=4)
        self.btn_resume = ttk.Button(bar, text="继续", command=self._resume_batch, state="disabled")
        self.btn_resume.pack(side="left")
        self.btn_cancel = ttk.Button(bar, text="取消", command=self._cancel_batch, state="disabled")
        self.btn_cancel.pack(side="left", padx=4)
        ttk.Button(bar, text="导出结果清单", command=self._export_report).pack(side="left", padx=8)
        ttk.Label(bar, textvariable=self.count_var).pack(side="right")

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=8)

        mid = ttk.Frame(self, padding=(8, 4))
        mid.pack(fill="both", expand=True)
        cols = ("stem", "artist", "title", "duration", "status")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=16)
        for col, text, width in [
            ("stem", "文件", 300), ("artist", "歌手", 130), ("title", "歌名", 200),
            ("duration", "时长", 70), ("status", "状态", 170),
        ]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        sb.pack(side="left", fill="y")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        detail = ttk.LabelFrame(self, text="歌曲详情 / 候选（双击或选中歌曲查看；可手动搜索、选候选重新下载）", padding=6)
        detail.pack(fill="x", padx=8, pady=4)
        self.detail_info = ttk.Label(detail, text="未选择歌曲")
        self.detail_info.pack(anchor="w")
        cand_frame = ttk.Frame(detail)
        cand_frame.pack(fill="x", pady=2)
        self.cand_list = tk.Listbox(cand_frame, height=5)
        self.cand_list.pack(side="left", fill="x", expand=True)
        csb = ttk.Scrollbar(cand_frame, orient="vertical", command=self.cand_list.yview)
        csb.pack(side="left", fill="y")
        self.cand_list.configure(yscrollcommand=csb.set)
        row = ttk.Frame(detail)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="手动搜索：").pack(side="left")
        ttk.Entry(row, textvariable=self.search_var, width=36).pack(side="left")
        ttk.Button(row, text="搜索", command=self._manual_search).pack(side="left", padx=4)
        ttk.Button(row, text="用选中候选下载", command=self._use_candidate).pack(side="left", padx=8)

        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w").pack(fill="x", side="bottom")

    # ---- folder picking / scan --------------------------------------------

    def _pick_library(self) -> None:
        path = filedialog.askdirectory(title="选择歌库文件夹")
        if not path:
            return
        self.library_var.set(path)
        if not self.output_var.get():
            self.output_var.set(str(Path(path).parent / "QQLyrics"))
        self.status_var.set("正在扫描歌库…")
        threading.Thread(target=self._scan_worker, args=(path,), daemon=True).start()

    def _scan_worker(self, path: str) -> None:
        try:
            entries = scan_library(path)
            self._events.put(("scanned", entries))
        except Exception as e:  # noqa: BLE001
            self._events.put(("error", f"扫描失败：{e}"))

    def _pick_output(self) -> None:
        path = filedialog.askdirectory(title="选择输出文件夹（歌词只写到这里）")
        if not path:
            return
        self.output_var.set(path)
        if self.entries:
            refresh_skip_status(self.entries, path)
            self._refresh_tree()
            self._update_counts()

    # ---- batch -------------------------------------------------------------

    def _start_batch(self) -> None:
        if self.runner.running:
            return
        out = self.output_var.get().strip()
        if not out:
            messagebox.showwarning(APP_TITLE, "请先选输出文件夹")
            return
        if not self.entries:
            messagebox.showwarning(APP_TITLE, "请先选歌库文件夹并扫描")
            return
        refresh_skip_status(self.entries, out)
        self._refresh_tree()
        todo = [e for e in self.entries if e.status in (STATUS_PENDING, STATUS_ERROR)]
        if not todo:
            self.status_var.set("没有待处理的歌（都已跳过或已完成）")
            return
        Path(out).mkdir(parents=True, exist_ok=True)
        self.progress.configure(maximum=len(todo), value=0)
        self._set_batch_buttons(running=True)
        self.status_var.set(f"批量下载中：共 {len(todo)} 首")
        self._worker = threading.Thread(
            target=self.runner.run_batch, args=(self.entries, out), daemon=True)
        self._worker.start()

    def _pause_batch(self) -> None:
        self.runner.pause()
        self.status_var.set("已暂停")
        self.btn_pause.configure(state="disabled")
        self.btn_resume.configure(state="normal")

    def _resume_batch(self) -> None:
        self.runner.resume()
        self.status_var.set("继续下载…")
        self.btn_pause.configure(state="normal")
        self.btn_resume.configure(state="disabled")

    def _cancel_batch(self) -> None:
        self.runner.cancel()
        self.status_var.set("正在取消…")

    def _set_batch_buttons(self, running: bool) -> None:
        self.btn_start.configure(state="disabled" if running else "normal")
        self.btn_pause.configure(state="normal" if running else "disabled")
        self.btn_resume.configure(state="disabled")
        self.btn_cancel.configure(state="normal" if running else "disabled")

    # ---- detail / manual -----------------------------------------------------

    def _selected_entry(self):
        sel = self.tree.selection()
        if not sel:
            return None
        idx = int(sel[0])
        return self.entries[idx] if 0 <= idx < len(self.entries) else None

    def _on_select(self, _event=None) -> None:
        entry = self._selected_entry()
        self._current_entry = entry
        self.cand_list.delete(0, "end")
        if entry is None:
            self.detail_info.configure(text="未选择歌曲")
            return
        song = entry.song
        info = f"{song.stem}｜时长 {format_duration(song.duration_sec)}｜状态：{entry.status}"
        if entry.result is not None:
            if entry.result.chosen_desc:
                info += f"\n选用：{entry.result.chosen_desc}"
            if entry.result.detail:
                info += f"\n{entry.result.detail}"
        elif entry.note:
            info += f"\n{entry.note}"
        self.detail_info.configure(text=info)
        self.search_var.set(f"{song.artist} {song.title}")
        self._fill_candidates(entry)

    def _fill_candidates(self, entry) -> None:
        self.cand_list.delete(0, "end")
        for c in entry.candidates:
            from .convert import passes_duration_gate
            gate = "✓过门" if passes_duration_gate(c.duration_sec, entry.song.duration_sec) else "✗超时长门"
            self.cand_list.insert(
                "end",
                f"{describe(c, entry.song.duration_sec)} [{gate}]",
            )

    def _manual_search(self) -> None:
        entry = self._current_entry
        keyword = self.search_var.get().strip()
        if entry is None or not keyword:
            return
        self.status_var.set("搜索中…")

        def work():
            try:
                cands = self.runner.api.classic_search(keyword)
                entry.candidates = cands
                self._events.put(("candidates", entry))
            except Exception as e:  # noqa: BLE001
                self._events.put(("error", f"搜索失败：{e}"))

        threading.Thread(target=work, daemon=True).start()

    def _use_candidate(self) -> None:
        entry = self._current_entry
        out = self.output_var.get().strip()
        if entry is None or not out:
            messagebox.showwarning(APP_TITLE, "请先选好歌曲和输出文件夹")
            return
        sel = self.cand_list.curselection()
        if not sel or sel[0] >= len(entry.candidates):
            messagebox.showwarning(APP_TITLE, "请先在候选列表里选一个候选")
            return
        chosen = entry.candidates[sel[0]]
        Path(out).mkdir(parents=True, exist_ok=True)
        self.status_var.set(f"正在下载：{entry.song.stem}")

        def work():
            try:
                self.runner.process_entry_chosen(entry, out, entry.candidates, chosen)
            except Exception as e:  # noqa: BLE001
                self._events.put(("error", f"下载失败：{e}"))
            self._events.put(("update", entry))

        threading.Thread(target=work, daemon=True).start()

    # ---- report ---------------------------------------------------------------

    def _export_report(self, silent: bool = False) -> None:
        out = self.output_var.get().strip()
        results = [e.result for e in self.entries if e.result is not None]
        if not out or not results:
            if not silent:
                messagebox.showwarning(APP_TITLE, "还没有可导出的结果（先跑批量，或先选输出文件夹）")
            return
        text = report_mod.build_text(results, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        path = Path(out) / "结果清单.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if not silent:
            self.status_var.set(f"清单已导出：{path}")

    # ---- event pump -------------------------------------------------------------

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self._events.get_nowait()
                if kind == "scanned":
                    self.entries = payload
                    if self.output_var.get():
                        refresh_skip_status(self.entries, self.output_var.get())
                    self._refresh_tree()
                    self._update_counts()
                    self.status_var.set(f"扫描完成：{len(self.entries)} 首")
                elif kind == "update":
                    self._refresh_row(payload)
                    self._update_counts()
                    if self._current_entry is payload:
                        self._on_select()
                elif kind == "progress":
                    done, total = payload
                    self.progress.configure(maximum=total, value=done)
                elif kind == "candidates":
                    if self._current_entry is payload:
                        self._fill_candidates(payload)
                    self.status_var.set(f"搜索到 {len(payload.candidates)} 个候选")
                elif kind == "finished":
                    self._set_batch_buttons(running=False)
                    self._update_counts()
                    self.status_var.set("批量结束")
                    self._export_report(silent=True)
                elif kind == "error":
                    self.status_var.set(str(payload))
        except queue.Empty:
            pass
        self.after(120, self._poll_events)

    def _refresh_tree(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(self.entries):
            s = e.song
            self.tree.insert("", "end", iid=str(i), values=(
                s.relative_path, s.artist, s.title,
                format_duration(s.duration_sec), e.status,
            ))

    def _refresh_row(self, entry) -> None:
        idx = self.entries.index(entry)
        s = entry.song
        self.tree.item(str(idx), values=(
            s.relative_path, s.artist, s.title,
            format_duration(s.duration_sec), entry.status,
        ))

    def _update_counts(self) -> None:
        counts = {c: 0 for c in Category}
        skipped = 0
        pending = 0
        for e in self.entries:
            if e.result is not None:
                counts[e.result.category] += 1
            elif e.status == STATUS_SKIPPED:
                skipped += 1
            elif e.status == STATUS_PENDING:
                pending += 1
        self.count_var.set(
            f"逐字成功 {counts[Category.VERBATIM_OK]}｜没找到 {counts[Category.NOT_FOUND]}｜"
            f"时长存疑 {counts[Category.DOUBTFUL]}｜已跳过 {skipped}｜未处理 {pending}"
        )


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
