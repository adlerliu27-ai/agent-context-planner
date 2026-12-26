import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"


class ProjectInstallation(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.project = self.base / "练习 project"
        self.project.mkdir()
        self.dest = self.project / ".agents/skills/agent-context-planner"

    def command(self, *options, source=SOURCE, result=0):
        proc = subprocess.run([sys.executable, "-B", "-S", str(source / "scripts/install.py"),
                               "--project", str(self.project), *options],
                              capture_output=True, text=True, cwd=self.base, timeout=15)
        self.assertEqual(proc.returncode, result, proc.stderr)
        return proc.stdout

    def test_dry_run_then_standalone(self):
        self.assertIn("PREVIEW", self.command())
        self.assertFalse(self.dest.parent.exists())
        self.command("--check", result=2)
        self.command("--apply")
        self.assertEqual((self.dest / "LICENSE").read_bytes(), (SOURCE / "LICENSE").read_bytes())
        self.command("--check")
        p = subprocess.run([sys.executable, "-B", "-S", "scripts/planner.py", "focus",
                            "assets/audit.json"], cwd=self.dest, capture_output=True)
        self.assertEqual(p.returncode, 0)

    def test_no_replacement_and_drift_detection(self):
        self.command("--apply")
        entry = self.dest / "SKILL.md"
        entry.write_text("local changes", encoding="utf-8")
        self.command("--apply", result=2)
        self.command("--check", result=2)
        self.assertEqual(entry.read_text(encoding="utf-8"), "local changes")

    def test_only_shipped_files(self):
        src = self.base / "copy"
        shutil.copytree(SOURCE, src, ignore=shutil.ignore_patterns(".local", "__pycache__"))
        (src / ".local").mkdir()
        for f in [".local/draft.json", "references/extra.md", ".env"]:
            (src / f).write_text("sample")
        self.command("--apply", source=src)
        for f in [".local", "references/extra.md", ".env"]:
            self.assertFalse((self.dest / f).exists())

    def test_reject_link_destination(self):
        outside = self.base / "other"
        outside.mkdir()
        try:
            os.symlink(outside, self.project / ".agents", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.command("--apply", result=2)
        self.assertEqual(list(outside.iterdir()), [])

    def test_missing_project(self):
        self.project = self.base / "typo"
        self.command("--apply", result=2)
        self.assertFalse(self.project.exists())
