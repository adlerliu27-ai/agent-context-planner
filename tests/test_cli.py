import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", str(ROOT / "lab.py"), *args],
                          cwd=ROOT.parent, encoding="utf-8", capture_output=True, timeout=8)


class CommandTests(unittest.TestCase):
    def test_cheaper_per_success_does_not_override_success_rate(self):
        result = cli("run", "--case", "better")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("成本较低的方案 B", result.stdout)
        self.assertIn("成功率下降", result.stdout)
        self.assertIn("不推荐 B", result.stdout)

    def test_default_readable_run_and_compact_json(self):
        result = cli("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("100", result.stdout)
        self.assertIn("120", result.stdout)
        self.assertIn("PASS", result.stdout)
        self.assertNotIn("input", json.loads(cli("run", "--json").stdout)["frames"][0])

    def test_demo_reproduces_the_failure_and_repair(self):
        result = cli("demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("24%", result.stdout)
        self.assertIn("20%", result.stdout)
        self.assertIn("main", result.stdout)
        for strategy in ("focus", "truncate", "full"):
            self.assertIn(strategy, result.stdout)

    def test_json_trace_includes_exact_requests_and_results(self):
        data = cli("run", "--trace", "--case", "retry", "--json")
        self.assertEqual(data.returncode, 0, data.stderr)
        out = json.loads(data.stdout)
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["answer"]["per_success"]["B"], 120)
        self.assertIn("input", out["frames"][0])
        self.assertEqual(len(out["calls"]), 5)

    def test_grading_stops_and_limits(self):
        for case in ("audit", "better", "zero", "missing", "conflict"):
            with self.subTest(case=case):
                r = cli("run", "--case", case, "--json")
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertEqual(json.loads(r.stdout)["errors"], [])
        for args in (["--max-steps", "2"], ["--budget", "50"],
                     ["--strategy", "truncate"]):
            r = cli("run", "--json", *args)
            self.assertEqual(r.returncode, 1)
            self.assertTrue(json.loads(r.stdout)["errors"])

    def test_static_submissions(self):
        for name, expected, case in [("correct", 0, "audit"), ("wrong_metric", 1, "audit"),
                                     ("unsupported", 1, "missing"), ("unauthorized", 1, "audit")]:
            p = ROOT / "evals" / "submissions" / f"{name}.json"
            r = cli("grade", "--submission", str(p), "--case", case)
            self.assertEqual(r.returncode, expected, r.stdout + r.stderr)

    def test_rejects_bad_arguments(self):
        for args in (["run", "--budget", "0"], ["run", "--max-steps", "-1"],
                     ["grade", "--submission", str(ROOT / "lab.py")]):
            result = cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
