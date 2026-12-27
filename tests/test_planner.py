import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "agent-context-planner"
SCRIPT = SKILL / "scripts" / "planner.py"
spec = importlib.util.spec_from_file_location("planner", SCRIPT)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)


def example(name="audit"):
    return json.loads((SKILL / "assets" / f"{name}.json").read_text(encoding="utf-8"))


class DesignTests(unittest.TestCase):
    def test_complete_table_needs_only_a_program(self):
        brief = {"steps": ["按固定公式计算"], "decision": None}
        self.assertEqual(planner.strategy(brief), "program")

    def test_fixed_stages_do_not_require_an_agent(self):
        brief = {"steps": ["检查字段", "执行公式"], "decision": None}
        self.assertEqual(planner.strategy(brief), "workflow")

    def test_adaptive_choice_starts_single_even_if_documents_are_independent(self):
        brief = {"steps": ["定位", "核验"], "decision": "如何解决冲突？"}
        self.assertEqual(planner.strategy(brief), "single")
        brief["parallel"] = {"independent": True, "benefit_evidence": None}
        self.assertEqual(planner.strategy(brief), "single")
        brief["parallel"]["benefit_evidence"] = "同质量、计入协调开销仍省时，见试验 2"
        self.assertEqual(planner.strategy(brief), "compare")
        brief["parallel"]["independent"] = False
        self.assertEqual(planner.strategy(brief), "single")


class FocusTests(unittest.TestCase):
    def test_required_sources_first_reserve_preserved(self):
        brief = example()
        brief["sources"][0].update(need="optional", size=41)
        plan = planner.select(brief)
        self.assertEqual(plan["now"], ["main", "summary", "retrieval", "outcomes"])
        self.assertEqual(plan["later"], ["history"])
        self.assertEqual(plan["remaining"], 40)
        brief["sources"][0]["size"] = 40
        self.assertEqual(planner.select(brief)["remaining"], 0)

    def test_overflow_and_missing_permission_are_reported_separately(self):
        brief = example()
        brief["read"].remove("outcomes")
        brief["budget"]["limit"] = 830
        plan = planner.select(brief)
        self.assertEqual(plan["blocked"], {"retrieval": "budget", "outcomes": "permission"})
        self.assertEqual(plan["now"], ["main", "summary"])
        self.assertEqual(plan["remaining"], 10)
        self.assertNotIn("outcomes.json", planner.render_focus(brief))

    def test_changed_or_unknown_revision_invalidates_old_fact(self):
        brief = example()
        main = brief["sources"][1]
        self.assertIn(main["fact"], planner.render_focus(brief))
        for revision in ("v2", None):
            main["revision"] = revision
            output = planner.render_focus(brief)
            self.assertNotIn(main["fact"], output)
            self.assertIn(main["locator"], output)
            self.assertIn("复核", output)

    def test_conflict_blocks_reuse_even_at_matching_revision(self):
        brief = example()
        main = brief["sources"][1]
        main["conflict"] = True
        output = planner.render_focus(brief)
        self.assertNotIn(main["fact"], output)
        self.assertIn("冲突", output)

    def test_deny_all_does_not_leak_locations_or_facts(self):
        brief = example()
        brief["read"] = []
        for render in (planner.render_focus, planner.render_design):
            output = render(brief)
            self.assertNotIn("cases/audit/", output)
            self.assertNotIn(brief["sources"][1]["fact"], output)
            self.assertIn("暂停", output)


class InputTests(unittest.TestCase):
    def test_invalid_fields_rejected_before_planning(self):
        for field, value in (("reserve", True), ("reserve", 700), ("fixed", -1)):
            brief = example()
            brief["budget"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                planner.validate(brief)
        for update in ({"id": "summary"}, {"size": -5}, {"need": "maybe"},
                       {"revision": ""}, {"fact": "unverified"}, {"conflict": "no"}):
            brief = example()
            brief["sources"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                planner.validate(brief)

    def test_cli_accepts_both_briefs_without_access_to_referenced_data(self):
        for name, action, expected in (("simple", "design", "固定程序"),
                                       ("audit", "design", "单 Agent"),
                                       ("audit", "focus", "outcomes.json#/rows/0")):
            result = subprocess.run(
                [sys.executable, "-B", "-S", "-X", "utf8", str(SCRIPT), action,
                 f"assets/{name}.json"],
                cwd=SKILL, capture_output=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, result.stdout)

    def test_invalid_json_has_clean_diagnostic(self):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-X", "utf8", str(SCRIPT), "focus", str(SCRIPT)],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
