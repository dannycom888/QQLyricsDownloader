# SPDX-License-Identifier: GPL-3.0-only
"""End-to-end pipeline test on the 5 feasibility songs against the live QQ
Music API. Network-dependent: runs only when QQ_E2E=1 is set.

Expected (feasibility, 2026-11-17): 4x 逐字成功 + 陈楚生 -> 时长存疑
(Live candidate passes the duration gate but its lyrics end at ~249s of a
~326s MP3, failing the 80% last-word check).
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qqlyrics_desktop.models import Category
from qqlyrics_desktop.pipeline import BatchRunner, scan_library

LIB = Path.home() / "workspace/karaoke-convert/library/extracted/music chinese boy"
EXPECTED = {
    "任贤齐 - 心太软": (Category.VERBATIM_OK, 335.67),
    "刘德华 - 忘情水": (Category.VERBATIM_OK, 242.17),
    "周杰伦 - 告白气球": (Category.VERBATIM_OK, 205.90),
    "张宇 -雨一直下": (Category.VERBATIM_OK, 245.82),
    "陈楚生 - 有没有人告诉你": (Category.DOUBTFUL, 249.24),
}


@unittest.skipUnless(os.environ.get("QQ_E2E") == "1", "network e2e disabled (set QQ_E2E=1)")
@unittest.skipUnless(LIB.exists(), "local library copy not present")
class PipelineE2ETest(unittest.TestCase):
    def test_five_feasibility_songs(self):
        entries = [e for e in scan_library(LIB) if e.song.stem in EXPECTED]
        self.assertEqual(len(entries), 5)
        runner = BatchRunner()
        with tempfile.TemporaryDirectory() as tmp:
            for e in entries:
                runner.process_entry_auto(e, tmp)
                cat, last_ts = EXPECTED[e.song.stem]
                self.assertIsNotNone(e.result, e.song.stem)
                self.assertEqual(e.result.category, cat, f"{e.song.stem}: {e.result.detail}")
                self.assertIn(f"{last_ts:.2f}s", e.result.detail)
                out = Path(tmp) / e.song.output_relative_path
                if cat in (Category.VERBATIM_OK, Category.DOUBTFUL):
                    self.assertTrue(out.exists(), e.song.stem)


if __name__ == "__main__":
    unittest.main()
