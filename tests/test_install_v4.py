"""Offline candidate installer tests on disposable copies only."""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
PYTHON = [sys.executable, "-I", "-X", "utf8", "-B", "-S"]


def tree(directory):
    return {p.relative_to(directory).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*") if p.is_file()}


def digest(files):
    return sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class InstallV4(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.project = self.work / "本地 Project"
        self.project.mkdir()
        self.dest = self.project / ".agents/skills/agent-context-planner"
        self.source = self.work / "release"
        shutil.copytree(SKILL, self.source, ignore=shutil.ignore_patterns("__pycache__"))
        self.files = tree(self.source)
        self.assertEqual(len(self.files), 41)
        self.pin = digest(self.files)

    def command(self, *options, fault="", project=None):
        script = self.source / "scripts/install.py"
        cmd = PYTHON.copy()
        if fault:
            cmd.extend(["-c", fault])
        return [*cmd, script, "--project", project or self.project, *options]

    def cli(self, *options, fault="", status=0, project=None):
        p = subprocess.run(self.command(*options, fault=fault, project=project),
                           stdin=subprocess.DEVNULL, cwd=self.work,
                           capture_output=True, timeout=20)
        self.assertEqual(p.returncode, status, p.stderr[:300])
        if status == 0:
            self.assertFalse(p.stderr)
            self.assertTrue(p.stdout.decode().rstrip().endswith("SHA256 " + self.pin))
        else:
            self.assertFalse(p.stdout)
        return p.stdout

    def test_preview_apply_check_bind_independent_digest(self):
        (self.source / ".env").write_bytes(b"do not copy or include in digest")
        for option, label in [((), b"PREVIEW 41 "), (("--apply",), b"INSTALLED 41 "),
                              (("--check",), b"VERIFIED 41 ")]:
            out = self.cli(*option, "--digest", self.pin)
            self.assertTrue(out.startswith(label))
            if not option:
                self.assertFalse(list(self.project.iterdir()))
            else:
                self.assertEqual(tree(self.dest), self.files)
        self.cli("--apply", "--digest", self.pin, status=2)
        self.assertEqual(tree(self.dest), self.files)

    def test_wrong_pin_source_drift_and_missing_source_never_install(self):
        for pin in ("0"*64, self.pin[:63], self.pin.upper(), "invalid"):
            self.cli("--apply", "--digest", pin, status=2)
        self.cli("--apply", "--digest", "0"*64, "--digest", self.pin, status=2)
        file = self.source / "scripts/workspace.py"
        file.write_bytes(file.read_bytes() + b"\n")
        self.cli("--apply", "--digest", self.pin, status=2)
        file.unlink()
        self.cli("--apply", status=2)
        self.assertFalse(list(self.project.iterdir()))

    def test_pin_detects_identical_edits_on_both_sides(self):
        self.cli("--apply", "--digest", self.pin)
        for base in (self.source, self.dest):
            (base / "references/workspace.md").write_bytes(b"same edit")
        self.cli("--check", "--digest", self.pin, status=2)
        self.assertEqual((self.dest / "references/workspace.md").read_bytes(), b"same edit")

    def test_source_and_destination_hard_links_fail_closed(self):
        peer = self.work / "alias"
        os.link(self.source / "LICENSE", peer)
        self.cli("--apply", status=2)
        self.assertFalse(list(self.project.iterdir()))
        peer.unlink()
        self.cli("--apply")
        os.link(self.dest / "references/workflow.md", peer)
        self.cli("--check", status=2)
        self.assertTrue(peer.is_file())

    def test_hard_stop_during_payload_leaves_no_entry_point(self):
        crash = """import os, runpy, sys
sys.argv.pop(0)
os.fsync = lambda *args: os._exit(73)
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        self.cli("--apply", fault=crash, status=73)
        self.assertTrue(self.dest.is_dir())
        self.assertFalse((self.dest / "SKILL.md").exists())
        before = tree(self.dest)
        self.cli("--apply", status=2)
        self.cli("--check", status=2)
        self.assertEqual(tree(self.dest), before)

    def test_hard_stop_immediately_before_activation(self):
        crash = """import os, runpy, sys
sys.argv.pop(0)
os.link = lambda *args, **kwargs: os._exit(74)
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        self.cli("--apply", fault=crash, status=74)
        self.assertFalse((self.dest / "SKILL.md").exists())
        before = tree(self.dest)
        self.assertTrue(set(self.files) - {"SKILL.md"} <= set(before))
        self.cli("--check", status=2)
        self.cli("--apply", status=2)
        self.assertEqual(tree(self.dest), before)

    def test_hard_stop_after_link_is_detectable_and_non_destructive(self):
        crash = """import os, runpy, sys
sys.argv.pop(0)
link = os.link
def linked(*args, **kwargs):
    link(*args, **kwargs)
    os._exit(75)
os.link = linked
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        self.cli("--apply", fault=crash, status=75)
        before = tree(self.dest)
        self.assertEqual({k:before[k] for k in self.files}, self.files)
        self.assertEqual((self.dest / "SKILL.md").stat().st_nlink, 2)
        self.cli("--check", status=2)
        self.cli("--apply", status=2)
        self.assertEqual(tree(self.dest), before)

    def test_modified_staging_area_never_activates(self):
        fault = """import os, runpy, sys
from pathlib import Path
sys.argv.pop(0)
project = Path(sys.argv[sys.argv.index("--project")+1])
sync = os.fsync
def drift(fd):
    target = project/".agents"/"skills"/"agent-context-planner"/"LICENSE"
    if target.exists() and (target.parent/"scripts"/"workflow.py").exists():
        target.write_bytes(b"changed")
    sync(fd)
os.fsync = drift
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        self.cli("--apply", fault=fault, status=2)
        self.assertFalse((self.dest / "SKILL.md").exists())
        self.assertEqual((self.dest / "LICENSE").read_bytes(), b"changed")

    def test_concurrent_apply_never_replaces_winner(self):
        argv = self.command("--apply", "--digest", self.pin)
        with ExitStack() as stack:
            writers = [stack.enter_context(subprocess.Popen(argv, cwd=self.work,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)) for _ in range(2)]
            output = [p.communicate(timeout=25) for p in writers]
        self.assertEqual(sorted(p.returncode for p in writers), [0, 2])
        self.assertEqual(sum(stdout.startswith(b"INSTALLED 41 ") for stdout, _ in output), 1)
        self.cli("--check", "--digest", self.pin)
        self.assertEqual(tree(self.dest), self.files)

    def test_parent_components_must_be_real(self):
        injection = """import runpy, sys
from pathlib import Path
sys.argv.pop(0)
project = Path(sys.argv[sys.argv.index("--project")+1])
Path.is_junction = lambda p: p == project.parent
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        self.cli("--apply", fault=injection, status=2)
        self.assertFalse(list(self.project.iterdir()))
        self.cli("--apply", project=self.project/".."/self.project.name, status=2)
        self.assertFalse(list(self.project.iterdir()))


if __name__ == "__main__":
    unittest.main()
