"""Check the offline knowledge draft without opening the cited document."""
from datetime import date
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


SKILL = Path(__file__).resolve().parents[1] / "skills" / "agent-context-planner"
spec = importlib.util.spec_from_file_location("candidate", SKILL / "scripts" / "candidate.py")
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)
TODAY = date(2026, 12, 26)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.note = json.loads((SKILL / "assets" / "candidate.json").read_text(encoding="utf-8"))

    def test_reviewable_draft_only(self):
        with patch.object(Path, "open", side_effect=AssertionError("unexpected file access")):
            text = candidate.render(self.note, TODAY)
        self.assertIn("人工确认", text)
        for key in ("scope", "lesson", "condition", "locator", "revision", "checked_on", "review_on"):
            self.assertIn(self.note[key], text)

    def test_unverified_expired_and_conflicting_claims_are_withheld(self):
        for change, reason in (({"checked_on": None}, "未核实"),
                               ({"checked_on": "2026-12-27"}, "核验日期"),
                               ({"review_on": TODAY.isoformat()}, "到期"),
                               ({"conflict": True}, "冲突")):
            with self.subTest(change=change):
                text = candidate.render(self.note | change, TODAY)
                self.assertIn("待复核", text)
                self.assertIn(reason, text)
                self.assertIn(self.note["locator"], text)
                self.assertNotIn(self.note["lesson"], text)

    def test_excluded_inputs_do_not_echo_content(self):
        for change in ({"reusable": False}, {"sensitive": True}, {"lesson": "密码为占位符"},
                       {"lesson": "下一步先查进度"}, {"scope": "token=placeholder"},
                       {"condition": "查看 ~/draft/private"}, {"lesson": "当前进度只完成一项"}):
            with self.subTest(change=change):
                note = self.note | change
                text = candidate.render(note, TODAY)
                self.assertIn("不生成候选", text)
                for key in ("lesson", "scope", "locator"):
                    self.assertNotIn(note[key], text)

    def test_bad_fields_are_rejected(self):
        for change in ({"revision": None}, {"revision": "..."}, {"scope": ""},
                       {"locator": "../other"}, {"locator": "doc#/section#/other"},
                       {"review_on": "2026-02-30"}, {"lesson": "a\n# b"},
                       {"conflict": 0}, {"sensitive": "false"}, {"progress": "draft"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                candidate.render(self.note | change, TODAY)

    def test_ambiguous_privacy_flag_is_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"sensitive": true, "sensitive": false}', object_pairs_hook=candidate.unique_object)

    def test_cli_usage_shows_windows_and_posix_commands(self):
        result = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", "scripts/candidate.py"],
                                cwd=SKILL, capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        for prefix in ("python3 -B", "python -X utf8 -B"):
            self.assertIn(prefix + " scripts/candidate.py assets/candidate.json", result.stderr)

    def test_standalone_cli(self):
        def run(name):
            return subprocess.run(
                [sys.executable, "-B", "-S", "-X", "utf8", "scripts/candidate.py", name],
                cwd=SKILL, capture_output=True, encoding="utf-8",
            )

        result = run("assets/candidate.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("# "))
        self.assertIn(self.note["locator"], result.stdout)
        self.assertEqual(result.stderr, "")
        for name in ("assets/audit.json", "scripts/candidate.py", "absent.json"):
            result = run(name)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn(name, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
