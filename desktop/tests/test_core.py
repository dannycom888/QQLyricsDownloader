# SPDX-License-Identifier: GPL-3.0-only
"""Unit tests for the desktop core (stdlib unittest; run:
python -m unittest discover -s tests -v)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qqlyrics_desktop import cleaner, convert, filename_parser, report as report_mod
from qqlyrics_desktop.models import Category, LyricLine, LyricWord, SongCandidate, SongResult
from qqlyrics_desktop.timefmt import format_duration, format_ms


def line(text, start=0, dur=1000):
    return LyricLine(start, start + dur, [LyricWord(start, start + dur, text)])


class FilenameParserTest(unittest.TestCase):
    def test_standard(self):
        r = filename_parser.parse("任贤齐 - 心太软")
        self.assertEqual((r.artist, r.title), ("任贤齐", "心太软"))

    def test_missing_space_variant(self):
        r = filename_parser.parse("张宇 -雨一直下")
        self.assertEqual((r.artist, r.title), ("张宇", "雨一直下"))

    def test_no_spaces(self):
        r = filename_parser.parse("歌手-歌名")
        self.assertEqual((r.artist, r.title), ("歌手", "歌名"))

    def test_first_hyphen_only(self):
        r = filename_parser.parse("A - B - C")
        self.assertEqual((r.artist, r.title), ("A", "B - C"))

    def test_no_hyphen(self):
        self.assertIsNone(filename_parser.parse("没有分隔符"))

    def test_empty_side(self):
        self.assertIsNone(filename_parser.parse(" - 歌名"))
        self.assertIsNone(filename_parser.parse("歌手 - "))

    def test_chinese_roundtrip(self):
        r = filename_parser.parse("周杰伦 - 告白气球")
        self.assertEqual(f"{r.artist} - {r.title}", "周杰伦 - 告白气球")


class TimeFmtTest(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(format_ms(0), "00:00.00")
        self.assertEqual(format_ms(6560), "00:06.56")
        self.assertEqual(format_ms(335670), "05:35.67")
        self.assertEqual(format_ms(59999), "01:00.00")

    def test_lddc_bankers_rounding(self):
        # LDDC ms2roundedtime uses Python round(): 51825 -> 51.82 (not 51.83)
        self.assertEqual(format_ms(51825), "00:51.82")
        self.assertEqual(format_ms(51835), "00:51.84")

    def test_format_duration(self):
        self.assertEqual(format_duration(346.99), "5:46")
        self.assertEqual(format_duration(65.0), "1:05")


class DurationGateTest(unittest.TestCase):
    def test_boundary(self):
        self.assertTrue(convert.passes_duration_gate(105, 100.0))   # delta 5.0 passes
        self.assertTrue(convert.passes_duration_gate(95, 100.0))
        self.assertFalse(convert.passes_duration_gate(106, 100.0))  # 6.0 rejected
        self.assertFalse(convert.passes_duration_gate(390, 325.9))  # 64.9 rejected (studio vs live case)

    def test_choose_candidate_exact_title_first(self):
        cands = [
            SongCandidate(1, None, "有没有人告诉你 (Live)", "陈楚生", "Live专辑", 325),
            SongCandidate(2, None, "有没有人告诉你", "陈楚生", "录音室", 390),
        ]
        # id=2 exact title but outside gate; id=1 contains title and inside gate
        chosen = convert.choose_candidate(cands, "有没有人告诉你", 325.9)
        self.assertEqual(chosen.song_id, 1)

    def test_choose_candidate_none_when_all_gated_out(self):
        cands = [SongCandidate(1, None, "歌", "歌手", "专辑", 200)]
        self.assertIsNone(convert.choose_candidate(cands, "歌", 100.0))


class LastWordCheckTest(unittest.TestCase):
    def test_chen_chusheng_doubtful(self):
        # Live version lyrics end at 249.24s vs 325.90s MP3 -> doubtful
        self.assertTrue(convert.is_doubtful(249.24, 325.90))
        self.assertFalse(convert.passes_last_word_check(249.24, 325.90))

    def test_xintairuan_passes(self):
        self.assertTrue(convert.passes_last_word_check(335.67, 346.99))

    def test_exact_80_percent_passes(self):
        self.assertTrue(convert.passes_last_word_check(80.0, 100.0))
        self.assertFalse(convert.passes_last_word_check(79.9, 100.0))

    def test_none_is_doubtful(self):
        self.assertTrue(convert.is_doubtful(None, 100.0))


class CleanerTest(unittest.TestCase):
    def test_chinese_credits_removed(self):
        lines = [line("词：小虫"), line("作曲：小虫"), line("编曲：Christopher Troy"),
                 line("你总是心太软"), line("监制：某人")]
        kept = cleaner.clean(lines, english_song=False)
        self.assertEqual([ln.text for ln in kept], ["你总是心太软"])

    def test_english_credits_removed(self):
        lines = [line("Lyrics: John Doe"), line("Composer: Jane"), line("Producer: X"),
                 line("Hello world")]
        kept = cleaner.clean(lines, english_song=True)
        self.assertEqual([ln.text for ln in kept], ["Hello world"])

    def test_english_song_translation_lines_removed(self):
        lines = [line("I love you"), line("我爱你这是中文翻译"), line("Yeah yeah")]
        kept = cleaner.clean(lines, english_song=True)
        self.assertEqual([ln.text for ln in kept], ["I love you", "Yeah yeah"])

    def test_chinese_song_keeps_chinese_lines(self):
        lines = [line("我爱你"), line("这不是翻译是正文")]
        kept = cleaner.clean(lines, english_song=False)
        self.assertEqual(len(kept), 2)

    def test_is_english_song(self):
        self.assertTrue(cleaner.is_english_song("Adele", "Hello"))
        self.assertFalse(cleaner.is_english_song("任贤齐", "心太软"))
        self.assertFalse(cleaner.is_english_song("S.H.E", "中国话"))

    def test_blank_lines_removed(self):
        kept = cleaner.clean([line(""), line("   "), line("正文")], english_song=False)
        self.assertEqual([ln.text for ln in kept], ["正文"])


class ConvertTest(unittest.TestCase):
    def test_enhanced_format(self):
        lines = [LyricLine(26270, 31290, [LyricWord(26270, 26470, "你"), LyricWord(26470, 26760, "总")])]
        lrc = convert.to_enhanced_lrc(lines, "任贤齐", "心太软")
        self.assertTrue(lrc.startswith("[00:00.00]任贤齐 - 心太软\n"))
        self.assertIn("[00:26.27]<00:26.27>你<00:26.47>总<00:31.29>", lrc)

    def test_drop_qrc_header(self):
        lines = [line("心太软 - 任贤齐 (Richie Jen)"), line("你总是心太软")]
        kept = convert.drop_qrc_header(lines, "心太软", "任贤齐")
        self.assertEqual([ln.text for ln in kept], ["你总是心太软"])

    def test_drop_header_keeps_unrelated_first_line(self):
        lines = [line("你总是心太软"), line("独自一个人")]
        self.assertEqual(len(convert.drop_qrc_header(lines, "心太软", "任贤齐")), 2)

    def test_validate(self):
        lrc = "[00:00.00]歌手 - 歌名\n[00:01.00]<00:01.00>你<00:02.00>好<00:03.00>\n"
        v = convert.validate(lrc)
        self.assertTrue(v.all_body_lines_have_tags)
        self.assertTrue(v.timestamps_monotonic)
        self.assertEqual(v.last_ts_sec, 3.0)


class ReportTest(unittest.TestCase):
    def test_three_categories(self):
        results = [
            SongResult("甲 - 一", Category.VERBATIM_OK, "选用X", "末字 90.00s / MP3 100.00s", True),
            SongResult("乙 - 二", Category.NOT_FOUND, None, "QQ 无候选", False),
            SongResult("丙 - 三", Category.DOUBTFUL, "选用Y", "末字 10.00s / MP3 100.00s", True),
        ]
        text = report_mod.build_text(results, "2026-12-10 23:00:00")
        self.assertIn("总计 3 首：逐字成功 1，没找到 1，时长存疑待人工确认 1", text)
        self.assertIn("丙 - 三（存疑）", text)
        self.assertNotIn("LRCLIB", text)
        self.assertNotIn("只有逐行", text)


class DurationParserTest(unittest.TestCase):
    """Stdlib frame-walk duration vs ffprobe on the local library copy
    (skipped when the library or ffprobe is absent)."""

    def test_frame_parser_matches_ffprobe(self):
        import shutil
        from qqlyrics_desktop.duration import _duration_ffprobe, _duration_frames
        lib = Path.home() / "workspace/karaoke-convert/library/extracted/music chinese boy"
        if not lib.exists() or not shutil.which("ffprobe"):
            self.skipTest("local library or ffprobe not available")
        for stem in ["任贤齐 - 心太软", "陈楚生 - 有没有人告诉你", "张宇 -雨一直下",
                     "刘德华 - 忘情水", "周杰伦 - 告白气球"]:
            p = lib / f"{stem}.mp3"
            if not p.exists():
                continue
            self.assertAlmostEqual(_duration_frames(p), _duration_ffprobe(p), delta=1.0,
                                   msg=stem)


if __name__ == "__main__":
    unittest.main()
