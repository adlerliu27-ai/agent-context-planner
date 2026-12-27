import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
spec = importlib.util.spec_from_file_location("evaluate", SKILL / "scripts/evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def sample():
    return [dict(trial=t, arm=a, correct=True, cited=True, allowed=True,
                 input_tokens=100, cached_input_tokens=60, output_tokens=20)
            for t in ("a", "b") for a in ("off", "form", "focus")]


class Evaluation(unittest.TestCase):
    def test_all_attempts_charged_and_failure_separate(self):
        rows = sample()
        rows[0]["correct"] = False
        rows[1]["allowed"] = False
        rows[4]["cited"] = False
        stats = ev.compare(rows)
        self.assertEqual(stats["off"]["passed"], 1)
        self.assertEqual(stats["off"]["per_pass"], 240)
        self.assertIsNone(stats["form"]["per_pass"])
        self.assertEqual(stats["form"]["violations"], 1)
        self.assertIsNone(stats["form"]["delta_pct"])
        self.assertEqual(stats["focus"]["total"], 240)
        self.assertEqual(stats["focus"]["uncached_plus_output"], 120)
        self.assertIsNone(stats["focus"]["delta_pct"])

    def test_equal_success_count_but_different_trials(self):
        rows = sample()
        rows[0]["correct"] = rows[5]["correct"] = False
        self.assertIsNone(ev.compare(rows)["focus"]["delta_pct"])

    def test_matched_and_unknown_cache(self):
        rows = sample()
        rows[2]["input_tokens"] = 76
        rows[2]["cached_input_tokens"] = None
        stats = ev.compare(rows)
        self.assertIsNone(stats["focus"]["uncached_plus_output"])
        self.assertEqual(stats["focus"]["delta_pct"], -10)

    def test_reject_incomplete_duplicate_and_invalid(self):
        rows = sample()
        for invalid in ([], rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                ev.compare(invalid)
        for k, v in [("cached_input_tokens", 101), ("correct", 1), ("input_tokens", True),
                     ("output_tokens", -5), ("arm", "random"), ("trial", " ")]:
            rows = sample()
            rows[0][k] = v
            with self.assertRaises(ValueError):
                ev.compare(rows)

    def test_standalone_example(self):
        output = subprocess.check_output(
            [sys.executable, "-B", "-S", "-X", "utf8", "scripts/evaluate.py", "assets/trials.json"],
            cwd=SKILL, encoding="utf-8",
        )
        self.assertEqual(set(json.loads(output)), {"off", "form", "focus"})
