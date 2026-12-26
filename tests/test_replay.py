import unittest

from labs.replay import exhibition, restart, window


class Replay(unittest.TestCase):
    def test_same_cap_different_outcomes(self):
        rows = {r["mode"]: r for r in window(exhibition(), 500)}
        self.assertTrue(rows["full"]["limited"])
        self.assertFalse(rows["truncate"]["retained"])
        self.assertTrue(rows["focus"]["retained"])
        for row in rows.values():
            self.assertLessEqual(row["peak"], 500)

    def test_large_budget_and_no_impossible_fit(self):
        self.assertTrue(all(r["retained"] for r in window(exhibition(), 2000)))
        self.assertTrue(all(r["limited"] for r in window(exhibition(), 1)))

    def test_handoff_costs_and_reuse(self):
        for change, reused in [("none", 2), ("source", 1), ("goal", 0)]:
            rows = {r["mode"]: r for r in restart(exhibition(), change)}
            self.assertTrue(all(r["matches"] for r in rows.values()))
            self.assertEqual(rows["checkpoint"]["reuse"], reused)
            self.assertEqual(rows["checkpoint"]["extract"], 3 - reused)
            self.assertEqual(rows["checkpoint"]["hash_reads"], 2 if change != "goal" else 0)
            self.assertEqual(rows["cold"]["extract"], 3)
            self.assertEqual(rows["note"]["extract"], 3)
            self.assertGreater(rows["checkpoint"]["stored_bytes"], rows["note"]["stored_bytes"])

    def test_goal_or_source_change_in_isolation(self):
        for change, expected in [("none", {}), ("source", {"a":"content"}),
                                 ("goal", {"a":"goal", "b":"goal"})]:
            self.assertEqual(restart(exhibition(), change)[-1]["changed"], expected)
