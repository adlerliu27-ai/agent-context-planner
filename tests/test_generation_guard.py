"""An independent generation must be checked before any source fingerprint."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
ASSETS = SKILL / "assets/recovery"
CLI = SKILL / "scripts/continuity.py"
sys.path.insert(0, str(CLI.parent))
import continuity as journal


class StoreCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name).resolve()
        self.store = self.work / "local state"
        self.current = journal.read_doc(ASSETS / "current.json")
        self.data = journal.read_doc(ASSETS / "checkpoint.json")
        self.folder = self.store / "demo-bill/total-01/checkpoints"
        self.receipts = self.store / ".receipts/demo-bill/total-01"

    def files(self):
        return {f: f.read_bytes() for f in self.store.rglob("*") if f.is_file()}

    def save(self, base, **changes):
        return journal.checkpoint(self.store, ASSETS, self.current, self.data | changes, base)

    def cli(self, action, *args):
        cmd = [sys.executable, "-X", "utf8", "-B", str(CLI), action, "--store", self.store,
               "--root", ASSETS, "--current", ASSETS / "current.json"]
        if action == "checkpoint":
            cmd.extend(["--input", ASSETS / "checkpoint.json"])
        return subprocess.run(cmd + list(args), capture_output=True, encoding="utf-8", timeout=10)


class ExpectedTests(StoreCase):
    def test_wrong_generation_in_both_directions_stops_before_read_or_write(self):
        self.save(0)
        self.save(1)
        before = self.files()
        for expected in (1, 3):
            with self.subTest(expected=expected), patch.object(
                    journal, "fingerprint", side_effect=AssertionError("evidence read")):
                with self.assertRaisesRegex(ValueError, "generation_mismatch"):
                    journal.resume(self.store, ASSETS, self.current, expected=expected)
                with self.assertRaisesRegex(ValueError, "generation_mismatch"):
                    journal.checkpoint(self.store, ASSETS, self.current, self.data, 2,
                                       expected=expected)
                self.assertEqual(self.files(), before)

    def test_empty_store_does_not_restart_an_expected_task(self):
        for action, args in [("resume", []), ("checkpoint", ["--base", "0"])]:
            proc = self.cli(action, *args, "--expected", "2")
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(json.loads(proc.stderr)["observed_generation"], 0)
        self.assertFalse(self.store.exists())

    def test_cli_mismatch_contains_no_old_material(self):
        self.save(0)
        before = self.files()
        for action, args in [("resume", []), ("checkpoint", ["--base", "1"])]:
            proc = self.cli(action, *args, "--expected", "2")
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(json.loads(proc.stderr), {
                "status": "generation_mismatch", "expected_generation": 2,
                "observed_generation": 1, "recovery_allowed": False})
        self.assertEqual(before, self.files())

    def test_correct_expected_keeps_cli_and_permissions(self):
        self.save(0)
        checked = self.cli("resume", "--expected", "1")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(json.loads(checked.stdout)["next_read"], "fee")
        with patch.object(journal, "fingerprint", side_effect=AssertionError("not allowed")):
            plan = journal.resume(self.store, ASSETS, self.current | {"read": []}, expected=1)
        self.assertEqual(plan["reusable"], {})
        saved = self.cli("checkpoint", "--base", "1", "--expected", "1")
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(json.loads(saved.stdout), {"generation": 2})

    def test_invalid_expected_does_not_disable_guard(self):
        self.save(0)
        for value in (0, -1, 1.0, True, "1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                journal.resume(self.store, ASSETS, self.current, expected=value)
        for value in ("0", "-1", "nan"):
            self.assertEqual(self.cli("resume", "--expected", value).returncode, 2)


class HandoffTests(StoreCase):
    def test_exact_goal_can_be_recovered_without_reusing_changed_context(self):
        self.save(0)
        changed = self.current | {"goal": self.current["goal"] + "。"}
        plan = journal.resume(self.store, ASSETS, changed, expected=1)
        self.assertTrue(plan["goal_changed"])
        self.assertEqual(plan["saved_goal"], self.current["goal"])
        self.assertEqual(plan["reusable"], {})
        self.assertIsNone(plan["historical_hint"])
        for scope in (self.current, changed | {"read": []}, changed | {"read": ["fee"]}):
            self.assertNotIn("saved_goal", journal.resume(self.store, ASSETS, scope, expected=1))

    def test_only_complete_allows_null_next(self):
        for reason in ["quota", "before_effect", "handoff", "milestone", "after_effect"]:
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                self.save(0, next=None, reason=reason)
        with self.assertRaisesRegex(journal.StateConflict, "unfinished"):
            self.save(0, reason="complete", next=None, questions=["Missing evidence?"])
        self.assertEqual(self.files(), {})
        self.save(0, reason="complete", next=None, questions=[])
        plan = journal.resume(self.store, ASSETS, self.current, expected=1)
        self.assertEqual(plan["reason"], "complete")
        self.assertIsNone(plan["historical_hint"])
