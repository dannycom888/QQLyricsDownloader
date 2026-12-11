# SPDX-License-Identifier: GPL-3.0-only
"""Standalone e2e runner: processes the 5 feasibility songs through the
full desktop pipeline (live QQ API) and writes e2e_results.json next to
this file. Usage: python tests/run_e2e.py [output_dir]
Requires network; uses httpx transport + mutagen duration when available.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["NO_PROXY"] = "localhost,127.0.0.1"
os.environ["no_proxy"] = "localhost,127.0.0.1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qqlyrics_desktop.pipeline import BatchRunner, scan_library  # noqa: E402

STEMS = ["任贤齐 - 心太软", "刘德华 - 忘情水", "周杰伦 - 告白气球",
         "张宇 -雨一直下", "陈楚生 - 有没有人告诉你"]
LIB = Path.home() / "workspace/karaoke-convert/library/extracted/music chinese boy"


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="qq_e2e_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = [e for e in scan_library(LIB) if e.song.stem in STEMS]
    runner = BatchRunner()
    records = []
    for e in entries:
        runner.process_entry_auto(e, out_dir)
        r = e.result
        rec = {
            "stem": e.song.stem,
            "mp3_duration_sec": round(e.song.duration_sec, 2),
            "status": e.status,
            "category": r.category.value if r else None,
            "chosen": r.chosen_desc if r else None,
            "detail": r.detail if r else e.note,
            "written": bool(r and r.written),
            "output_file": str(out_dir / e.song.output_relative_path) if r and r.written else None,
        }
        records.append(rec)
        print(f"{rec['stem']} | mp3={rec['mp3_duration_sec']}s | {rec['category']} | {rec['detail']}")
    dest = Path(__file__).parent / "e2e_results.json"
    dest.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {dest}")


if __name__ == "__main__":
    main()
