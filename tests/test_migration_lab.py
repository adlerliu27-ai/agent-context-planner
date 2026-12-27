"""Run the migration lesson as a student would, without access to personal stores."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]


class MigrationLesson(unittest.TestCase):
    def run_lab(self, *args):
        with tempfile.TemporaryDirectory() as scratch:
            env = dict(os.environ, TEMP=scratch, TMP=scratch, TMPDIR=scratch,
                       PYTHONUTF8="0", PYTHONIOENCODING="cp936:strict")
            p = subprocess.run([sys.executable, "-B", "-S", "-m", "labs.migration", *args],
                               cwd=PROJECT, env=env, capture_output=True, encoding="utf-8",
                               timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stderr, "")
            self.assertEqual(list(Path(scratch).iterdir()), [])
            self.assertNotIn(scratch, p.stdout)
            self.assertNotIn("token", p.stdout)
            return p.stdout

    def test_machine_readable_results_include_both_loss_cases(self):
        self.assertEqual(json.loads(self.run_lab("--json")), {
            "generations": [2, 3], "legacy": "legacy_expected", "effect": "skip",
            "next_read": "fee", "total_cny": 103, "receipt_loss": "receipt_missing",
            "pair_loss": "generation_mismatch", "rollback": "rolled_back",
            "advanced": "destination_advanced",
        })

    def test_student_output_identifies_the_decision_at_each_branch(self):
        output = self.run_lab()
        for observation in ("skip", "fee", "103", "rolled_back", "destination_advanced",
                            "receipt_missing", "generation_mismatch"):
            self.assertIn(observation, output)
