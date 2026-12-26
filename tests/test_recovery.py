import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from labs.recovery import execute


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Path(temp.name) / "本地 状态"

    def test_quota_reserve_and_no_duplicate_work(self):
        first = execute(self.store, budget=3)
        self.assertEqual(first["state"], "paused")
        self.assertEqual(first["processed"], ["main", "summary"])
        self.assertEqual(first["generation"], 2)
        self.assertNotIn("answer", first)
        second = execute(self.store)
        self.assertEqual(second["state"], "complete")
        self.assertEqual(second["processed"], ["retrieval", "outcomes"])
        self.assertEqual(second["answer"]["per_success"], {"A": 100, "B": 120})
        third = execute(self.store)
        self.assertEqual(third["processed"], [])
        self.assertEqual(third["generation"], 4)
        self.assertEqual(second["answer"], third["answer"])

    def test_only_changed_item_reprocessed(self):
        execute(self.store)
        changed = execute(self.store, case="better")
        self.assertEqual(changed["processed"], ["main"])
        self.assertEqual(changed["answer"]["per_success"]["B"], 87.5)
        conflict = execute(self.store, case="conflict")
        self.assertEqual(conflict["processed"], ["main", "outcomes"])
        self.assertEqual(conflict["state"], "needs_review")
        self.assertNotIn("per_success", conflict["answer"])

    def test_real_crash_and_two_process_resumption(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, "-B", "-m", "labs.recovery", "demo", "--json"],
                                cwd=root, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        demo = json.loads(result.stdout)
        self.assertEqual(demo["crash_exit"], 75)
        self.assertEqual(demo["interrupted"]["committed"], 2)
        self.assertEqual(demo["recovered"]["processed"], ["retrieval", "outcomes"])
        self.assertEqual(demo["recovered"]["answer"], demo["resumed"]["answer"])

    def test_no_progress_when_only_the_reserve_remains(self):
        paused = execute(self.store, budget=1)
        self.assertEqual(paused["processed"], [])
        self.assertEqual(paused["state"], "paused")
        self.assertEqual(execute(self.store)["answer"]["lower_cost"], "A")
