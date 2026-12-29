import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

DIR = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
sys.path.insert(0, str(DIR / "scripts"))
import continuity as session


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve()
        self.store = self.base / "sessions"
        self.root = self.base / "evidence"
        self.root.mkdir()
        for key in ("main", "fee"):
            (self.root / key).write_text("10", encoding="utf-8")
        self.current = dict(project="cost", task="run-1", goal="核对总额", read=["main", "fee"],
                            sources={k: dict(path=k, revision="v1") for k in ("main", "fee")})
        self.data = dict(reason="quota", next="核对手续费", questions=["旧分母是否有效"],
                         facts={"main": dict(note="账单主项 10", sha256=hashlib.sha256(b"10").hexdigest())},
                         effects={})

    def save(self, data=None, base=0, current=None):
        return session.checkpoint(self.store, self.root, current or self.current, data or self.data, base)

    def resume(self, current=None):
        return session.resume(self.store, self.root, current or self.current)

    def test_resume_across_processes_and_read_only(self):
        self.assertEqual(self.save(), 1)
        path = self.base / "current.json"
        path.write_text(json.dumps(self.current), encoding="utf-8")
        def snapshot():
            return {p: p.read_bytes() for p in self.store.rglob("*") if p.is_file()}
        old = snapshot()
        run = subprocess.run([sys.executable, "-X", "utf8", "-B", str(DIR / "scripts/continuity.py"),
                              "resume", "--store", str(self.store), "--root", str(self.root),
                              "--current", str(path)], encoding="utf-8", capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["reusable"]["main"]["note"], "账单主项 10")
        self.assertEqual(result["next_read"], "fee")
        self.assertEqual(result["generation"], 1)
        self.assertEqual(snapshot(), old)

    def test_rerun_only_changed_dependency_even_with_same_revision(self):
        self.save()
        (self.root / "main").write_text("11", encoding="utf-8")
        plan = self.resume()
        self.assertEqual(plan["changed"]["main"], "content")
        self.assertEqual(plan["next_read"], "main")
        self.assertNotIn("账单主项", str(plan))
        self.assertNotIn(self.data["next"], str(plan))

    def test_missing_and_changed_versions_are_not_reused(self):
        self.save()
        current = copy.deepcopy(self.current)
        current["sources"]["main"]["revision"] = "v2"
        self.assertEqual(self.resume(current)["changed"]["main"], "revision")
        (self.root / "main").unlink()
        self.assertIn("main", self.resume()["blocked"])

    def test_current_permission_precedes_old_allowlist_and_old_hints(self):
        self.save()
        current = dict(self.current, read=["fee"])
        with patch.object(session, "fingerprint", side_effect=AssertionError("forbidden read")):
            report = self.resume(current)
        self.assertEqual(report["blocked"]["main"], "permission")
        self.assertNotIn("账单主项", str(report))
        self.assertNotIn(self.data["next"], str(report))
        self.assertNotIn("旧分母", str(report))

    def test_goal_change_requires_fresh_interpretation(self):
        self.save()
        plan = self.resume(dict(self.current, goal="复核单位成本"))
        self.assertTrue(plan["goal_changed"])
        self.assertEqual(plan["reusable"], {})
        self.assertNotIn("账单主项", str(plan))
        self.assertIn("main", plan["changed"])

    def test_stale_writer_and_half_written_file(self):
        self.save()
        folder = self.store / "cost/run-1/checkpoints"
        (folder / ".half.tmp").write_bytes(b"{")
        with self.assertRaises(ValueError):
            self.save(base=0)
        self.assertEqual(self.resume()["generation"], 1)
        self.assertEqual(self.save(base=1), 2)
        (folder / "00000002.json").write_bytes(b"{")
        with self.assertRaises(ValueError):
            self.resume()

    def test_refuse_mismatched_source_and_path_escape(self):
        data = copy.deepcopy(self.data)
        data["facts"]["main"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            self.save(data)
        for value in ("../main", "/etc/hosts", "https://example.invalid", ""):
            data = copy.deepcopy(self.current)
            data["sources"]["main"]["path"] = value
            with self.subTest(path=value), self.assertRaises(ValueError):
                self.save(current=data)
        with self.assertRaises(ValueError):
            self.save(current=dict(self.current, task="../orphan"))

    def test_refuse_symlink_source(self):
        target = self.base / "outside"
        target.write_text("10", encoding="utf-8")
        (self.root / "main").unlink()
        try:
            (self.root / "main").symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        with self.assertRaises(ValueError):
            self.save()

    def test_pending_or_confirmed_actions_never_become_replay_orders(self):
        pending = dict(self.data, reason="before_effect", effects={"send-1": {"status": "pending"}})
        self.save(pending)
        report = self.resume()
        self.assertEqual(report["effects"]["send-1"], "verify_only")
        self.assertIsNone(report["next_read"])
        with self.assertRaises(ValueError):
            self.save(base=1)
        final = dict(self.data, reason="after_effect",
                     effects={"send-1": {"status": "confirmed", "receipt": "receipt-7"}})
        self.save(final, 1)
        self.assertEqual(self.resume()["effects"]["send-1"], "skip")
        with self.assertRaises(ValueError):
            self.save(pending, 2)

    def test_checkpoints_reject_unlabelled_action_transitions(self):
        pending = dict(self.data, effects={"job": {"status": "pending"}})
        confirmed = dict(self.data, effects={"job": {"status": "confirmed", "receipt": "r1"}})
        with self.assertRaisesRegex(session.StateConflict, "record_before_effect"):
            self.save(pending)
        with self.assertRaisesRegex(session.StateConflict, "backfill_required"):
            self.save(dict(confirmed, reason="after_effect"))
        self.assertFalse(self.store.exists())
        self.save(dict(pending, reason="before_effect"))
        with self.assertRaisesRegex(session.StateConflict, "record_after_effect"):
            self.save(confirmed, 1)
        self.assertEqual(self.resume()["effects"], {"job": "verify_only"})

    def test_resuming_another_task_never_reads_this_head(self):
        self.save()
        with self.assertRaises(ValueError):
            self.resume(dict(self.current, project="other"))

    def test_bad_current_input_rejected(self):
        self.save()
        for edit in ({"read": ["unknown"]}, {"read": ["fee", "fee"]},
                     {"read": "fee"}, {"write": ["main"]}, {"goal": ""}):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.resume(dict(self.current, **edit))

    def test_save_never_inherits_permissions_from_snapshot(self):
        with patch.object(session, "fingerprint", side_effect=AssertionError("unauthorized")):
            with self.assertRaises(ValueError):
                self.save(current=dict(self.current, read=[]))
            with self.assertRaises(ValueError):
                self.save(dict(self.data, read=["main"]), current=dict(self.current, read=[]))

    def test_no_effect_verified_needs_a_new_authorization(self):
        self.save(dict(self.data, reason="before_effect", effects={"act": {"status": "pending"}}))
        (self.root / "main").unlink()
        self.save(dict(self.data, reason="after_effect", facts={},
                       effects={"act": {"status": "not_executed", "receipt": "ref-03"}}), 1)
        plan = self.resume()
        self.assertEqual(plan["effects"]["act"], "new_authorization_required")
        self.assertEqual(plan["next_read"], "main")

    def test_two_processes_cannot_commit_the_same_generation(self):
        current = self.base / "current.json"
        current.write_text(json.dumps(self.current), encoding="utf-8")
        clients = []
        for tag in ("one", "two"):
            packet = self.base / f"{tag}.json"
            packet.write_text(json.dumps(dict(self.data, next=tag)), encoding="utf-8")
            clients.append(subprocess.Popen(
                [sys.executable, "-X", "utf8", "-B", str(DIR / "scripts/continuity.py"),
                 "checkpoint", "--store", str(self.store), "--root", str(self.root),
                 "--current", str(current), "--input", str(packet), "--base", "0"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8"))
        results = [child.communicate(timeout=15) for child in clients]
        codes = [child.returncode for child in clients]
        # On Windows an unlocked peer can see an incomplete pair and fail closed.
        if os.name == "nt" and sorted(codes) == [0, 3]:
            output, error = results[codes.index(3)]
            self.assertEqual(output, "")
            conflict = json.loads(error)
            self.assertFalse(conflict["recovery_allowed"])
            self.assertIn(conflict["status"], {"receipt_missing", "snapshot_missing"})
        else:
            self.assertEqual(sorted(codes), [0, 2], results)
        self.assertEqual(self.resume()["historical_hint"], ("one", "two")[codes.index(0)])
        self.assertEqual(self.resume()["generation"], 1)

    def test_reject_altered_checkpoint_even_when_json_parses(self):
        self.save()
        path = self.store / "cost/run-1/checkpoints/00000001.json"
        modified = json.loads(path.read_text(encoding="utf-8"))
        modified["snapshot"]["facts"]["main"]["note"] = "unverified change"
        path.write_text(json.dumps(modified), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "损坏"):
            self.resume()
