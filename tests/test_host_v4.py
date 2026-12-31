"""Host-facing behavior with synthetic data and a private project only."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
PYTHON = [sys.executable, "-I", "-X", "utf8", "-B", "-S"]


class HostBoundaries(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()

    def cli(self, *args, status=0):
        p = subprocess.run([*PYTHON, *args], cwd=self.home, capture_output=True,
                           timeout=20, stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, status, p.stderr[:160])
        return p

    def test_old_interpreter_stops_before_dispatch(self):
        stub = ("import sys,runpy; sys.version_info=(3,9,6);"
                "runpy.run_path(sys.argv[1],run_name='__main__')")
        for name in ("planner", "candidate", "evaluate", "continuity", "install",
                     "resume_card", "reorient", "workspace", "workflow", "handoff"):
            with self.subTest(script=name):
                result = self.cli("-c", stub, SKILL/"scripts"/(name+".py"), status=1)
                self.assertEqual(result.stderr.strip(), b"Python 3.12+ required")
                self.assertEqual(result.stdout, b"")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_private_entry_readable_by_installing_user(self):
        self.cli(SKILL/"scripts/install.py", "--project", self.home, "--apply")
        entry = self.home/".agents/skills/agent-context-planner/SKILL.md"
        self.assertEqual(entry.read_bytes(), (SKILL/"SKILL.md").read_bytes())
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(entry.stat().st_mode), 0o600)

    def test_review_uses_full_status_without_reading_a_saved_note(self):
        script = SKILL/"scripts/resume_card.py"
        assets = SKILL/"assets/recovery"
        current = assets/"current.json"
        packet = assets/"checkpoint.json"
        store = self.home/"state"
        args = ["--root", assets, "--store", store, "--current", current,
                "--goal", json.loads(current.read_bytes())["goal"]]
        card = self.cli(script, "save", *args, "--expected", "0", "--input", packet).stdout
        path = self.home/"card.json"
        path.write_bytes(card)
        check = [script, "resume", *args, "--expected", "1", "--card", path,
                 "--anchor", json.loads(card)["anchor"]]
        invalid = self.cli(*check, "--fact", "main", status=3)
        self.assertEqual(invalid.stdout, b"")
        self.assertEqual(json.loads(invalid.stderr)["status"], "fact_unavailable")
        view = json.loads(self.cli(*check).stdout)
        self.assertEqual((view["decision"], view["generation"]), ("review", 1))
        self.assertNotIn("selected", view)
        self.assertEqual(path.read_bytes(), card)


if __name__ == "__main__":
    unittest.main()
