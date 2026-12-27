"""Exercise the standalone Skill with the synthetic handoff in separate processes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
ASSETS = Path("assets/recovery")


class HandoffCliTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.store = Path(work.name).resolve()
        self.current = ASSETS / "current.json"
        self.snapshot = ASSETS / "checkpoint.json"

    def cli(self, action, *, base=0, expected=0):
        args = [sys.executable, "-B", "-S", "-X", "utf8", "scripts/continuity.py", action]
        if action != "probe":
            args.extend(["--store", self.store])
        args.extend(["--root", ASSETS, "--current", self.current])
        if action == "checkpoint":
            args.extend(["--input", self.snapshot, "--base", str(base)])
        run = subprocess.run(args, cwd=SKILL, capture_output=True, encoding="utf-8")
        self.assertEqual(run.returncode, expected, run.stderr)
        if expected:
            self.assertEqual(run.stdout, "")
            return run.stderr
        return json.loads(run.stdout)

    def variant(self, filename, **changes):
        doc = json.loads((SKILL / ASSETS / filename).read_text(encoding="utf-8"))
        path = self.store / filename
        path.write_text(json.dumps({**doc, **changes}), encoding="utf-8")
        return path

    def test_handoff_uses_system_temp_directory(self):
        self.assertEqual(self.store.parent, Path(tempfile.gettempdir()).resolve())

    def test_quota_handoff(self):
        hashes = self.cli("probe")
        self.assertEqual(set(hashes), {"main", "fee"})
        self.assertEqual(self.cli("checkpoint"), {"generation": 1})
        plan = self.cli("resume")
        self.assertEqual(plan["reason"], "quota")
        self.assertEqual(plan["reusable"], {
            "main": {"note": "主项金额为 100 元。", "sha256": hashes["main"]}
        })
        self.assertEqual(plan["next_read"], "fee")
        self.assertEqual(plan["pending"], ["fee"])
        self.assertIn("基线过期", self.cli("checkpoint", expected=2))
        self.assertEqual(self.cli("resume"), plan)

    def test_narrower_permission_applies_to_all_commands(self):
        self.cli("checkpoint")
        self.current = self.variant("current.json", read=["fee"])
        self.assertEqual(set(self.cli("probe")), {"fee"})
        plan = self.cli("resume")
        self.assertEqual(plan["blocked"], {"main": "permission"})
        self.assertEqual(plan["reusable"], {})
        self.assertIsNone(plan["historical_hint"])
        self.assertIn("超出当前可读范围", self.cli("checkpoint", base=1, expected=2))
        self.snapshot = self.variant("checkpoint.json", read=["main", "fee"])
        self.assertIn("禁止自带授权", self.cli("checkpoint", base=1, expected=2))
        self.assertEqual(self.cli("resume")["generation"], 1)

    def test_pending_action_requires_verification(self):
        self.snapshot = self.variant("checkpoint.json", reason="before_effect",
                                     effects={"send1": {"status": "pending"}})
        self.cli("checkpoint")
        plan = self.cli("resume")
        self.assertIsNone(plan["next_read"])
        self.assertEqual(plan["effects"], {"send1": "verify_only"})
        self.snapshot = self.variant("checkpoint.json", reason="after_effect", facts={},
                                     effects={"send1": {"status": "not_executed", "receipt": "r8"}})
        self.cli("checkpoint", base=1)
        plan = self.cli("resume")
        self.assertEqual(plan["effects"], {"send1": "new_authorization_required"})
        self.assertEqual(plan["next_read"], "main")
