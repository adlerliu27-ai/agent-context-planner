import unittest

from labs.billing import decide


def records():
    return {name: {"revision": "v1", "rows": [{"A": a, "B": b}]}
            for name, a, b in [("main", 1000, 760), ("summary", 0, 140),
                               ("retrieval", 0, 60), ("outcomes", 10, 8)]}


class BillingTests(unittest.TestCase):
    def test_count_every_charge_and_divide_by_successes(self):
        result = decide(records())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["total"], {"A": 1000, "B": 960})
        self.assertEqual(result["per_success"], {"A": 100, "B": 120})
        self.assertEqual(result["change_pct"], {"main": -24, "total": -4, "per_success": 20})
        self.assertEqual(result["lower_cost"], "A")
        self.assertEqual(result["evidence"]["outcomes"], "v1")

    def test_new_numbers_change_winner_and_round_only_once(self):
        data = records()
        data["main"]["rows"][0]["B"] = 501
        data["outcomes"]["rows"][0]["B"] = 9
        result = decide(data)
        self.assertEqual(result["lower_cost"], "B")
        self.assertEqual(result["per_success"]["B"], 77.89)
        self.assertEqual(result["change_pct"]["per_success"], -22.11)

    def test_absent_empty_conflict_and_zero_are_distinct(self):
        for rows, status in [(None, "insufficient"), ([], "insufficient"),
                             ([{"A": 10, "B": 8}, {"A": 10, "B": 9}], "conflict"),
                             ([{"A": 10, "B": 0}], "no_success")]:
            with self.subTest(status=status, rows=rows):
                data = records()
                if rows is None:
                    del data["outcomes"]
                else:
                    data["outcomes"]["rows"] = rows
                result = decide(data)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["issues"], ["outcomes"])
                self.assertNotIn("lower_cost", result)
                self.assertNotIn("per_success", result)

    def test_zero_baseline_has_no_percentage_change(self):
        data = records()
        data["main"]["rows"][0]["A"] = 0
        result = decide(data)
        self.assertEqual(result["lower_cost"], "A")
        self.assertEqual(result["change_pct"]["per_success"], None)
