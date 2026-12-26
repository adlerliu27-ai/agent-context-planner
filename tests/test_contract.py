"""Cross-check the published examples against the executable loop."""
import itertools
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from evals.grader import grade
from labs.agent import run
from labs.context import POSITIONS, STRATEGIES, decode
from labs import tools
from tests.test_planner import example, planner


class LessonContracts(unittest.TestCase):
    def test_case_strategy_and_position_grid(self):
        for case, strategy, pos in itertools.product(tools.CASES, STRATEGIES, POSITIONS):
            with self.subTest(case=case, strategy=strategy, pos=pos):
                trial = run(case, strategy, position=pos)
                problems = grade(case, trial["answer"], trial["calls"])
                expect_loss = strategy == "truncate" and pos != "end"
                self.assertEqual(bool(problems), expect_loss, problems)
                if expect_loss:
                    self.assertIn("main", trial["frames"][-1]["omitted"])

    def test_focus_matches_planned_evidence_and_avoids_reading_history(self):
        brief = example()
        planner.validate(brief)
        plan = planner.select(brief)
        with patch.object(tools, "_load", wraps=tools._load) as read:
            trial = run(strategy="focus")
        self.assertEqual([c.args[0] for c in read.call_args_list],
                         [f"audit/{source}.json" for source in plan["now"]])
        _, visible = decode(trial["frames"][-1]["input"])
        self.assertEqual(plan["now"], list(visible))
        self.assertEqual(plan["later"], ["history"])
        self.assertFalse(plan["blocked"])
        for src in brief["sources"]:
            name, pointer = src["locator"].split("#")
            data = json.loads((Path(__file__).resolve().parents[1] / name)
                              .read_text(encoding="utf-8"))
            self.assertEqual(src["revision"], data["revision"])
            self.assertEqual(src["id"], data["id"])
            fragment = data
            for key in pointer.strip("/").split("/"):
                fragment = fragment[int(key)] if isinstance(fragment, list) else fragment[key]
            if src["id"] in visible:
                self.assertEqual(visible[src["id"]]["rows"][0], fragment)

    def test_the_course_measurements_can_be_reproduced(self):
        expected = {"full": (4311, 16189), "truncate": (1791, 7193), "focus": (631, 2018)}
        for name, measured in expected.items():
            trial = run(strategy=name)
            actual = trial["peak_bytes"], trial["cumulative_bytes"]
            self.assertEqual(actual, measured, "Input changed. Recheck lessons and report.")
