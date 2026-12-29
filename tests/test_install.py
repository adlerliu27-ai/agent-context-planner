import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"


class ProjectInstallation(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.project = self.base / "练习 project"
        self.project.mkdir()
        self.dest = self.project / ".agents/skills/agent-context-planner"

    def command(self, *options, source=SOURCE, result=0, project=None):
        proc = subprocess.run(
            [sys.executable, "-B", "-S", "-X", "utf8", str(source / "scripts/install.py"),
             "--project", str(project or self.project), *options],
            capture_output=True, encoding="utf-8", cwd=self.base, timeout=15,
        )
        self.assertEqual(proc.returncode, result, proc.stderr)
        return proc.stdout

    def test_dry_run_then_standalone(self):
        self.assertIn("PREVIEW", self.command())
        self.assertFalse(self.dest.parent.exists())
        self.command("--check", result=2)
        self.command("--apply")
        self.assertEqual((self.dest / "LICENSE").read_bytes(), (SOURCE / "LICENSE").read_bytes())
        self.command("--check")
        p = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", "scripts/planner.py", "focus",
                            "assets/audit.json"], cwd=self.dest, capture_output=True,
                           encoding="utf-8")
        self.assertEqual(p.returncode, 0)

    def test_no_replacement_and_drift_detection(self):
        self.command("--apply")
        entry = self.dest / "SKILL.md"
        entry.write_text("local changes", encoding="utf-8")
        self.command("--apply", result=2)
        self.command("--check", result=2)
        self.assertEqual(entry.read_text(encoding="utf-8"), "local changes")

    def test_extra_file_or_empty_directory_blocks_verification(self):
        self.command("--apply")
        local = self.dest / "local.md"
        local.write_bytes(b"project notes")
        self.command("--check", result=2)
        self.assertEqual(local.read_bytes(), b"project notes")
        local.unlink()
        extra = self.dest / "assets/extra"
        extra.mkdir()
        self.command("--check", result=2)
        self.assertTrue(extra.is_dir())

    def test_only_shipped_files(self):
        src = self.base / "copy"
        shutil.copytree(SOURCE, src, ignore=shutil.ignore_patterns(".local", "__pycache__"))
        (src / ".local").mkdir()
        for f in [".local/draft.json", "references/extra.md", ".env"]:
            (src / f).write_text("sample", encoding="utf-8")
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

    def test_install_rejects_junctions_before_writing(self):
        spec = importlib.util.spec_from_file_location("installer", SOURCE / "scripts/install.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        project = self.project.resolve()
        for link in (project, project / ".agents"):
            with self.subTest(link=link), patch.object(Path, "is_junction", lambda p: p == link):
                with self.assertRaises(ValueError):
                    installer.run(project, apply=True, check=False)
                self.assertEqual(list(project.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "requires Windows directory junctions")
    def test_ntfs_junctions_refuse_installation(self):
        import _winapi

        outside = self.base / "other"
        outside.mkdir()
        for link in (self.base / "alias", self.project / ".agents"):
            with self.subTest(link=link):
                try:
                    _winapi.CreateJunction(str(outside), str(link))
                    self.assertTrue(link.is_junction())
                    self.assertFalse(link.is_symlink())
                    target = link if link.parent == self.base else self.project
                    self.assertEqual(self.command("--apply", project=target, result=2), "")
                    self.assertEqual(list(outside.iterdir()), [])
                finally:
                    if link.is_junction():
                        link.rmdir()

    def test_missing_project(self):
        self.project = self.base / "typo"
        self.command("--apply", result=2)
        self.assertFalse(self.project.exists())
