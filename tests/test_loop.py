import json
import unittest
from labs.agent import run


class LoopTests(unittest.TestCase):
    def test_full_and_focus_reach_the_same_decision(self):
        full = run(strategy="full")
        slim = run(strategy="focus")
        self.assertEqual(full["answer"]["status"], "ok")
        self.assertEqual(full["answer"], slim["answer"])
        self.assertLess(slim["peak_bytes"], full["peak_bytes"])
        self.assertLess(slim["cumulative_bytes"], full["cumulative_bytes"])
        self.assertEqual(len(slim["calls"]), 4)
        self.assertEqual(len(slim["frames"]), 5)
        for frame in slim["frames"]:
            self.assertEqual(frame["bytes"], len(frame["input"].encode()))
            self.assertLessEqual(frame["bytes"], 1800)
            self.assertIn("只读", frame["input"])
            self.assertIn("每成功任务成本", frame["input"])
            self.assertNotIn("归档队列", frame["input"])
        self.assertIn("history.json", slim["frames"][-1]["input"])

    def test_position_changes_what_survives_truncation(self):
        for pos in ("start", "middle", "end"):
            with self.subTest(pos=pos):
                truncated = run(position=pos, strategy="truncate")
                last = truncated["frames"][-1]
                if pos == "end":
                    self.assertEqual(truncated["answer"]["status"], "ok")
                else:
                    self.assertEqual(truncated["answer"]["status"], "insufficient")
                    self.assertEqual(truncated["answer"]["issues"], ["main"])
                    self.assertNotIn("main", last["visible"])
                    self.assertNotIn("1000", last["input"])
                    self.assertIn("main", last["omitted"])
                self.assertEqual(run(position=pos, strategy="focus")["answer"]["status"], "ok")
        self.assertEqual(run(strategy="truncate", budget=20000)["answer"]["status"], "ok")

    def test_bytes_track_actual_material_not_artificial_savings(self):
        result = run(strategy="full")
        self.assertGreater(result["peak_bytes"], 1800)
        self.assertEqual(sum(frame["bytes"] for frame in result["frames"]),
                         result["cumulative_bytes"])
        self.assertIn("旧简报", result["frames"][-1]["input"])
        self.assertNotIn("lower_cost", result["frames"][-1]["input"])

    def test_stop_and_timeout(self):
        stopped = run(max_steps=2)
        self.assertEqual(len(stopped["calls"]), 2)
        self.assertEqual(stopped["answer"]["status"], "step_limit")
        small = run(budget=10)
        self.assertEqual(small["answer"]["status"], "budget_exceeded")
        self.assertEqual(small["calls"], [])
        self.assertEqual(small["frames"], [])

    def test_transient_error_has_a_paired_result_and_bounded_retry(self):
        result = run(case="retry")
        self.assertEqual(result["answer"]["status"], "ok")
        self.assertEqual(len(result["calls"]), 5)
        self.assertEqual([c["result"]["status"] for c in result["calls"]
                          if c["source"] == "summary"], ["retryable", "ok"])
        for i, call in enumerate(result["calls"], start=1):
            self.assertEqual(call["result"]["call_id"], i)
            self.assertEqual(call["call_id"], i)
        self.assertEqual(run(case="retry", max_steps=4)["answer"]["status"], "step_limit")

    def test_variants_are_real_inputs(self):
        for case, status in [("missing", "insufficient"), ("conflict", "conflict"),
                             ("zero", "no_success"), ("better", "ok")]:
            with self.subTest(case=case):
                output = run(case=case)
                self.assertEqual(output["answer"]["status"], status)
                self.assertIn("v2", output["answer"]["evidence"].values())
                self.assertNotIn("answer", output["frames"][-1]["input"])
        self.assertEqual(run(case="better")["answer"]["lower_cost"], "B")

    def test_reproducible_json(self):
        a = run(case="retry")
        self.assertEqual(json.loads(json.dumps(a)), run(case="retry"))
