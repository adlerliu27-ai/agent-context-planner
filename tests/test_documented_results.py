import json
from pathlib import Path
import subprocess
import sys
import unittest

from reproduce import pilot

ROOT = Path(__file__).resolve().parents[1]


class PublishedResults(unittest.TestCase):
    def test_both_reports_support_the_same_arithmetic(self):
        reports = [(ROOT / "reports" / name).read_text(encoding="utf-8")
                   for name in ["m3.en.md", "m3.zh-CN.md"]]
        self.assertEqual(pilot(reports[0]), pilot(reports[1]))
        self.assertEqual(pilot(reports[1])["totals"], [174724, 156004, 175324])
        self.assertEqual(pilot(reports[0])["relative_pct"], [-10.71, 0.34])

    def test_a_transcription_error_fails(self):
        text = (ROOT / "reports/m3.en.md").read_text(encoding="utf-8")
        for old, new in [("45,653", "45,645"), ("83,484 (4)", "83,484 (3)"),
                         ("58,241.33", "58,240.33"), ("+0.34%", "+0.38%")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                pilot(text.replace(old, new))

    def test_cli_from_another_working_directory(self):
        data = subprocess.check_output(
            [sys.executable, "-B", "-S", "-X", "utf8", str(ROOT / "reproduce.py"), "--json"],
            cwd=ROOT.parent, encoding="utf-8", timeout=30,
        )
        results = json.loads(data)
        self.assertEqual(len(results), 8)
        self.assertEqual(results["migration"]["generations"], [2, 3])
        self.assertEqual(results["migration"]["pair_loss"], "generation_mismatch")
        self.assertEqual(results["migration"]["total_cny"], 103)
        self.assertEqual(results["transfer"], 5)
        self.assertEqual(results["retained"], [2, 4])
        self.assertEqual(results["recovery"], [2, 4, 5])
        self.assertEqual(results["pilot_arithmetic"]["relative_pct"], [-10.71, 0.34])
