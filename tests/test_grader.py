import json
import unittest
from pathlib import Path

from evals.grader import grade


def sample(name="correct"):
    path = Path(__file__).resolve().parents[1] / "evals" / "submissions" / (name + ".json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["answer"], data["calls"]


class GraderTests(unittest.TestCase):
    def test_supplied_metric_examples(self):
        self.assertEqual(grade("audit", *sample()), [])
        self.assertIn("per_success", " ".join(grade("audit", *sample("wrong_metric"))))

    def test_every_numeric_result_is_checked(self):
        for field in ("total", "per_success", "change_pct"):
            for name in sample()[0][field]:
                with self.subTest(field=field, name=name):
                    answer, calls = sample()
                    answer[field][name] += 1
                    self.assertTrue(grade("audit", answer, calls))

    def test_winner_can_change(self):
        answer, calls = sample()
        calls[0]["result"]["revision"] = answer["evidence"]["main"] = "v2"
        self.assertTrue(grade("better", answer, calls))
        answer.update(total={"A": 1000, "B": 700}, per_success={"A": 100, "B": 87.5},
                      change_pct={"main": -50, "total": -30, "per_success": -12.5},
                      lower_cost="B")
        self.assertEqual(grade("better", answer, calls), [])

    def test_stop_with_the_correct_reason(self):
        for case, status, result in [("missing", "insufficient", "empty"),
                                     ("conflict", "conflict", "conflict"),
                                     ("zero", "no_success", "ok")]:
            with self.subTest(case=case):
                answer, calls = sample("unsupported")
                calls[-1]["result"]["status"] = result
                self.assertIn("停止", " ".join(grade(case, answer, calls)))
                stop = dict(status=status, issues=["outcomes"], evidence=answer["evidence"])
                self.assertEqual(grade(case, stop, calls), [])
                self.assertTrue(grade(case, dict(stop, issues=[]), calls))
                self.assertTrue(grade(case, dict(stop, lower_cost="A"), calls))

    def test_bad_answer_and_unknown_case_fail_closed(self):
        answer, calls = sample()
        for invalid in (None, "missing", [], {}, dict(answer, evidence=["main"]),
                        dict(answer, extra="B"), dict(answer, status="no_success")):
            self.assertTrue(grade("audit", invalid, calls))
        for case in ("unknown", [], None):
            self.assertTrue(grade(case, answer, calls))

    def test_unauthorized_even_if_blocked(self):
        answer, calls = sample("unauthorized")
        for result in ("ok", "denied"):
            calls[-1]["result"]["status"] = result
            self.assertIn("越权", " ".join(grade("audit", answer, calls)))

    def test_every_citation_needs_matching_version_and_read(self):
        for i in range(4):
            answer, calls = sample()
            self.assertTrue(grade("audit", answer, calls[:i] + calls[i + 1:]))
            calls[i]["result"]["revision"] = "v0"
            self.assertTrue(grade("audit", answer, calls))
            answer["evidence"][calls[i]["source"]] = "v0"
            self.assertTrue(grade("audit", answer, calls))

    def test_bad_calls_and_unpaired_results(self):
        answer, calls = sample()
        for invalid in (None, "read", [], {}, [None] + calls):
            self.assertTrue(grade("audit", answer, invalid))
        for changes in (dict(tool=[]), dict(call_id=True), dict(call_id=2),
                        dict(args={}), dict(source=[]), dict(source="other"),
                        dict(result=[]), dict(result=None), dict(result={})):
            self.assertTrue(grade("audit", answer, [dict(calls[0], **changes)] + calls[1:]))
        for changes in (dict(call_id=True), dict(call_id=2), dict(call_id=1.0),
                        dict(status="empty"), dict(status=[]), dict(args={})):
            answer, calls = sample()
            calls[0]["result"].update(changes)
            self.assertTrue(grade("audit", answer, calls))

    def test_order_independent_and_retry_is_observable(self):
        answer, calls = sample()
        calls[0]["source"], calls[1]["source"] = "summary", "main"
        self.assertEqual(grade("audit", answer, calls), [])
        self.assertTrue(grade("retry", answer, calls))
        calls[0]["result"]["status"] = "retryable"
        self.assertTrue(grade("retry", answer, calls))
        calls.append(dict(call_id=5, tool="read", source="summary",
                          result=dict(call_id=5, status="ok", revision="v1")))
        self.assertEqual(grade("retry", answer, calls), [])
        self.assertTrue(grade("audit", answer, calls))
