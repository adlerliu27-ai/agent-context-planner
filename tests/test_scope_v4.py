"""Read-only scope checks on explicit synthetic Skill roots."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
SCRIPT = SOURCE / "scripts/install.py"
PYTHON = [sys.executable, "-I", "-X", "utf8", "-B", "-S"]


def snapshot(path):
    return {p.relative_to(path).as_posix(): sha256(p.read_bytes()).hexdigest() if p.is_file() else None
            for p in path.rglob("*")}


class ScopeV4(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.tmp / "私有 scope"
        self.copy = self.root / SOURCE.name
        shutil.copytree(SOURCE, self.copy, ignore=shutil.ignore_patterns("__pycache__"))
        files = {k: v for k, v in snapshot(self.copy).items() if v}
        self.assertEqual(len(files), 41)
        self.pin = sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def inspect(self, *args, probe="", rc=0):
        prefix = [*PYTHON, "-c", probe] if probe else PYTHON
        p = subprocess.run([*prefix, SCRIPT, *args], cwd=self.tmp, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=20)
        self.assertEqual(p.returncode, rc, p.stderr[:300])
        self.assertFalse(p.stderr)
        self.assertNotIn(str(self.tmp), p.stdout.decode())
        return json.loads(p.stdout)

    def test_multiple_copies_deduplicated_by_identity_not_content(self):
        other = self.tmp / "second"
        shutil.copytree(self.root, other)
        empty = self.tmp / "empty"
        empty.mkdir()
        before = snapshot(self.tmp)
        data = self.inspect("--inspect-root", self.root, "--inspect-root", other,
                            "--inspect-root=./" + self.root.name, "--inspect-root", empty,
                            "--digest", self.pin)
        self.assertEqual(data, dict(copies=2, multiple=True, roots=[
            dict(root=1, status="match", same_as=None), dict(root=2, status="match", same_as=None),
            dict(root=3, status="match", same_as=1), dict(root=4, status="absent", same_as=None)]))
        self.assertEqual(snapshot(self.tmp), before)
        (other / SOURCE.name / "SKILL.md").write_bytes(b"changed")
        changed = self.inspect("--inspect-root", other)
        self.assertEqual(changed, dict(copies=1, multiple=False, roots=[
            dict(root=1, status="different", same_as=None)]))

    def test_no_sibling_enumeration_no_unknown_file_contents(self):
        (self.root / "other-skill").mkdir()
        (self.root / "other-skill/private").write_bytes(b"synthetic private")
        (self.copy / "scripts/extra").write_bytes(b"unknown")
        before = snapshot(self.tmp)
        # Fail if the root is listed, a sibling is visited, or any destination
        # file is opened despite the unrecognized target manifest.
        probe = """import os, runpy, sys
from pathlib import Path
sys.argv.pop(0)
root = Path(sys.argv[2])
dest = root / 'agent-context-planner'
def guard(event, args):
    if event in ('open', 'os.listdir', 'os.scandir') and isinstance(args[0], str):
        p = Path(args[0]).absolute()
        if p.is_relative_to(root) and (event == 'open' or not p.is_relative_to(dest)):
            os._exit(91)
sys.addaudithook(guard)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        data = self.inspect("--inspect-root", self.root, probe=probe)
        self.assertEqual(data["roots"], [dict(root=1, status="different", same_as=None)])
        self.assertEqual(snapshot(self.tmp), before)

    def test_unsafe_missing_and_redirected_roots_are_blocked(self):
        os.link(self.copy / "LICENSE", self.tmp / "duplicate")
        probe = """import runpy, sys
from pathlib import Path
sys.argv.pop(0)
Path.is_junction = lambda p: p == Path(sys.argv[4])
Path.is_symlink = lambda p: p == Path(sys.argv[6]) / 'agent-context-planner'
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        other = self.tmp / "junction"
        linked = self.tmp / "linked"
        other.mkdir()
        linked.mkdir()
        before = snapshot(self.tmp)
        data = self.inspect("--inspect-root", self.root, "--inspect-root", other,
                            "--inspect-root", linked, "--inspect-root", self.tmp / "missing",
                            "--inspect-root", other / ".." / self.root.name, probe=probe, rc=2)
        self.assertEqual(data, dict(copies=0, multiple=False, roots=[
            dict(root=i, status="blocked", same_as=None) for i in range(1, 6)]))
        self.assertEqual(snapshot(self.tmp), before)

    def test_scope_pin_and_argument_guards(self):
        args = ["--inspect-root", self.root]
        before = snapshot(self.tmp)
        repeated = self.inspect(*(args * 8))
        self.assertEqual(len(repeated["roots"]), 8)
        self.assertEqual(repeated["copies"], 1)
        self.assertFalse(repeated["multiple"])
        for extra in (["--apply"], ["--check"], ["--project", self.tmp], args * 8,
                      ["--digest", self.pin] * 2, ["--inspect-root", ""]):
            self.assertEqual(self.inspect(*args, *extra, rc=2), {"error": "invalid_arguments"})
        self.assertEqual(self.inspect(*args, "--digest", "0"*64, rc=2), {"error": "digest_mismatch"})
        self.assertEqual(snapshot(self.tmp), before)

    def test_unsupported_python_exits_before_parsing_or_installing(self):
        probe = """import runpy, sys
sys.argv.pop(0)
sys.version_info = (3, 11, 9)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        before = snapshot(self.tmp)
        p = subprocess.run([*PYTHON, "-c", probe, SCRIPT, "--project", self.tmp, "--apply"],
                           cwd=self.tmp, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        self.assertEqual(p.returncode, 1)
        self.assertFalse(p.stdout)
        self.assertEqual(p.stderr.strip(), b"Python 3.12+ required")
        self.assertEqual(snapshot(self.tmp), before)


if __name__ == "__main__":
    unittest.main()
