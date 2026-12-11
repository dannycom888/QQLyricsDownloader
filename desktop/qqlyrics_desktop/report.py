# SPDX-License-Identifier: GPL-3.0-only
# Three-category result report, mirroring the Android app's Report.kt.
from __future__ import annotations

from .models import Category


def build_text(results: list, generated_at: str) -> str:
    parts = ["QQ歌词下载 结果清单\n", f"生成时间：{generated_at}\n"]
    by_cat = [(cat, [r for r in results if r.category == cat]) for cat in Category]
    summary = "，".join(f"{cat.value} {len(lst)}" for cat, lst in by_cat)
    parts.append(f"总计 {len(results)} 首：{summary}\n\n")
    for cat, lst in by_cat:
        parts.append(f"== {cat.value}（{len(lst)}）==\n")
        for r in lst:
            parts.append(r.stem + ("（存疑）" if cat == Category.DOUBTFUL else "") + "\n")
            if r.chosen_desc:
                parts.append(f"  选用：{r.chosen_desc}\n")
            if r.detail.strip():
                parts.append(f"  {r.detail}\n")
        parts.append("\n")
    return "".join(parts)
