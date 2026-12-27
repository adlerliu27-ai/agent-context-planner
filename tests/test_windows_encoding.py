"""Simulate a Chinese Windows console with redirected pipes, on any platform."""
from datetime import date, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/agent-context-planner"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets"
NOTE = "变化 −10.71%"  # U+2212 cannot be encoded in cp936.


class WindowsEncodingTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name).resolve()

    def cli(self, *args, expected=0):
        # Deliberately omit -X utf8. An explicit pipe encoding also overrides that flag.
        env = dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp936:strict")
        result = subprocess.run([sys.executable, "-B", "-S", *args], cwd=ROOT, env=env,
                                capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, expected, result.stderr)
        if expected:
            self.assertEqual(result.stdout, "")
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def write(self, data):
        path = self.folder / "input.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def test_planner_focus(self):
        brief = json.loads((ASSETS / "audit.json").read_text(encoding="utf-8"))
        brief["goal"] = NOTE
        self.assertIn(NOTE, self.cli(SCRIPTS / "planner.py", "focus", self.write(brief)))

    def test_planner_error(self):
        brief = json.loads((ASSETS / "audit.json").read_text(encoding="utf-8"))
        brief[NOTE] = True
        error = self.cli(SCRIPTS / "planner.py", "focus", self.write(brief), expected=2)
        self.assertIn(NOTE, error)

    def test_checkpoint_then_resume(self):
        root = ASSETS / "recovery"
        snapshot = json.loads((root / "checkpoint.json").read_text(encoding="utf-8"))
        snapshot["facts"]["main"]["note"] = NOTE
        common = ["--root", root, "--current", root / "current.json", "--store", self.folder]
        script = SCRIPTS / "continuity.py"
        saved = self.cli(script, "checkpoint", *common, "--base", "0",
                         "--input", self.write(snapshot))
        self.assertEqual(json.loads(saved)["generation"], 1)
        plan = json.loads(self.cli(script, "resume", *common))
        self.assertEqual(plan["reusable"]["main"]["note"], NOTE)

    def test_candidate(self):
        data = json.loads((ASSETS / "candidate.json").read_text(encoding="utf-8"))
        today = date.today()
        data["checked_on"] = today.isoformat()
        data["review_on"] = (today + timedelta(days=30)).isoformat()
        data["scope"] = NOTE
        self.assertIn(NOTE, self.cli(SCRIPTS / "candidate.py", self.write(data)))

    def test_evaluate(self):
        rows = json.loads((ASSETS / "trials.json").read_text(encoding="utf-8"))
        for row in rows:
            if row["trial"] == "review":
                row["trial"] = NOTE
        summary = json.loads(self.cli(SCRIPTS / "evaluate.py", self.write(rows)))
        self.assertIn(NOTE, summary["form"]["failures"])

    def test_install_preview(self):
        project = self.folder / NOTE
        project.mkdir()
        self.assertIn(NOTE, self.cli(SCRIPTS / "install.py", "--project", project))

    def test_offline_reproduction_and_child_processes(self):
        report = self.cli("reproduce.py")
        self.assertEqual(sum(line.startswith("PASS ") for line in report.splitlines()), 8)
