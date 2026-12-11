# SPDX-License-Identifier: GPL-3.0-only
"""Golden regression against the Android app's fixtures for 任贤齐 - 心太软:
encrypted QRC (hex) -> decrypt -> parse -> clean -> enhanced LRC.

Expected diff vs the golden .lrc: the golden file was generated BEFORE the
2026-11-19 cleaning rule, so it still contains the 3 credit lines
（词：小虫 / 曲：小虫 / 编曲：Christopher Troy). The app strips them; every
remaining body line must match the golden line-for-line, in order.
(Mirrors the Android QrcGoldenTest.)
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qqlyrics_desktop import cleaner, convert, qrc_parser
from qqlyrics_desktop.qrc_decrypt import DecryptException, decrypt_hex

FIXTURES = (Path(__file__).resolve().parent.parent.parent
            / "app/src/test/resources/fixtures")


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@unittest.skipUnless(FIXTURES.exists(), "fixtures not present")
class QrcGoldenTest(unittest.TestCase):
    def test_decrypt_matches_golden_xml(self):
        decrypted = decrypt_hex(fixture("xintairuan_qrc_enc.hex"))
        self.assertEqual(fixture("xintairuan_qrc_dec.xml").strip(), decrypted.strip())

    def test_decrypt_rejects_blank(self):
        with self.assertRaises(DecryptException):
            decrypt_hex("")

    def test_parse_convert_matches_golden_minus_credits(self):
        decrypted = decrypt_hex(fixture("xintairuan_qrc_enc.hex"))
        parsed = qrc_parser.parse(decrypted)
        self.assertIsNotNone(parsed)
        self.assertTrue(qrc_parser.is_verbatim(parsed.lines))

        lines = convert.drop_qrc_header(parsed.lines, "心太软", "任贤齐")
        lines = cleaner.clean(lines, english_song=False)
        lrc = convert.to_enhanced_lrc(lines, "任贤齐", "心太软")

        golden_lines = [ln for ln in fixture("xintairuan_golden.lrc").splitlines() if ln]
        self.assertEqual(golden_lines[0], lrc.splitlines()[0])

        tag_re = re.compile(r"[\[<][^\]>]*[\]>]")
        expected_body = [ln for ln in golden_lines[1:]
                         if not cleaner.is_credit_line(tag_re.sub("", ln))]
        credit_count = len(golden_lines) - 1 - len(expected_body)
        self.assertEqual(credit_count, 3, "golden should contain exactly the 3 known credit lines")
        self.assertEqual([ln for ln in lrc.splitlines() if ln][1:], expected_body)


if __name__ == "__main__":
    unittest.main()
