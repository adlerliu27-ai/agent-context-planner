import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/agent-context-planner/scripts/continuity.py"

# Run the real CLI in a child. A hard exit skips finally blocks and leaves
# temporary files in place, just as the next process would find them.
INTERRUPT = """
import os
from pathlib import Path
import runpy
import sys

when, target = sys.argv[1:3]
sys.argv = sys.argv[3:]
sys.path.insert(0, str(Path(sys.argv[0]).parent))
link = os.link

def interrupt(src, dst, *args, **kwargs):
    hit = Path(dst) == Path(target)
    if hit and when == "before":
        os._exit(75)
    link(src, dst, *args, **kwargs)
    if hit and when == "after":
        os._exit(75)

os.link = interrupt
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class CommitCrashTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        base = Path(work.name).resolve()
        self.store = base / "sessions"
        self.snapshots = self.store / "cost/run-1/checkpoints"
        self.receipts = self.store / ".receipts/cost/run-1"
        root = base / "evidence"
        root.mkdir()
        (root / "fee").write_text("10", encoding="utf-8")
        current = base / "current.json"
        current.write_text(json.dumps(dict(project="cost", task="run-1", goal="核对总额",
                                           read=["fee"], sources={"fee": dict(path="fee", revision="v1")})),
                           encoding="utf-8")
        self.common = ["--store", str(self.store), "--root", str(root), "--current", str(current)]
        self.packet = base / "input.json"
        self.write_packet("before_effect", {"status": "pending"})
        first = self.cli("checkpoint", "--input", str(self.packet), "--base", "0")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(json.loads(first.stdout)["generation"], 1)
        self.write_packet("after_effect", {"status": "confirmed", "receipt": "receipt-7"})

    def write_packet(self, reason, effect):
        data = dict(reason=reason, next="核对手续费", questions=[], facts={}, effects={"send-1": effect})
        self.packet.write_text(json.dumps(data), encoding="utf-8")

    def cli(self, action, *args, interrupt=None):
        cmd = [sys.executable, "-X", "utf8", "-B", "-S"]
        if interrupt:
            when, target = interrupt
            cmd.extend(["-c", INTERRUPT, when, str(target)])
        return subprocess.run([*cmd, str(SCRIPT), action, *self.common, *args],
                              encoding="utf-8", capture_output=True, timeout=15)

    def crash(self, when, target):
        child = self.cli("checkpoint", "--input", str(self.packet), "--base", "1",
                         interrupt=(when, target / "00000002.json"))
        self.assertEqual(child.returncode, 75, (child.stdout, child.stderr))
        self.assertEqual(child.stdout, "")

    def state(self):
        return {p: p.read_bytes() for p in self.store.rglob("*") if p.is_file()}

    def assert_recovery(self, generation, action, next_read):
        before = self.state()
        result = self.cli("resume")
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["generation"], generation)
        self.assertEqual(plan["effects"], {"send-1": action})
        self.assertEqual(plan["next_read"], next_read)
        self.assertEqual(self.state(), before)

    def test_crash_before_snapshot_keeps_pending_action(self):
        self.crash("before", self.snapshots)
        self.assertFalse((self.snapshots / "00000002.json").exists())
        self.assertFalse((self.receipts / "00000002.json").exists())
        self.assert_recovery(1, "verify_only", None)

    def test_crash_between_snapshot_and_receipt_blocks_resume_and_writes(self):
        self.crash("after", self.snapshots)
        self.assertTrue((self.snapshots / "00000002.json").is_file())
        self.assertFalse((self.receipts / "00000002.json").exists())
        before = self.state()
        # Neither the last confirmed base nor the visible snapshot is safe to advance.
        for args in (("resume",), ("checkpoint", "--input", str(self.packet), "--base", "1"),
                     ("checkpoint", "--input", str(self.packet), "--base", "2")):
            with self.subTest(command=args[0], base=args[-1]):
                result = self.cli(*args)
                self.assertEqual(result.returncode, 3, (result.stdout, result.stderr))
                self.assertEqual(result.stdout, "")
                self.assertEqual(self.state(), before)

    def test_crash_after_receipt_keeps_confirmation_without_replay(self):
        self.crash("after", self.receipts)
        for folder in (self.snapshots, self.receipts):
            self.assertTrue((folder / "00000002.json").is_file())
        self.assert_recovery(2, "skip", "fee")
