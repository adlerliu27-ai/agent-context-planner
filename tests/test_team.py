"""Handoff costs, source checks, and effects on the in-memory ledger."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from labs import team, tools

ROOT = Path(__file__).resolve().parents[1]


class TeamTests(unittest.TestCase):
    def test_single_reader_needs_no_handoff(self):
        with patch.object(tools, "_load", wraps=tools._load) as load:
            trial = team.run("solo")
        self.assertEqual([call.args[0] for call in load.call_args_list],
                         ["audit/main.json", "audit/summary.json",
                          "audit/retrieval.json", "audit/outcomes.json"])
        self.assertEqual(trial["answer"]["per_success"], {"A": 100, "B": 120})
        self.assertEqual(trial["metrics"], {"reads": 4, "rereads": 0, "handoffs": 0})

    def test_owner_checks_two_separate_findings_against_sources(self):
        with patch.object(tools, "_load", wraps=tools._load) as load:
            trial = team.run("split")
        self.assertEqual(load.call_count, 8)
        self.assertEqual(trial["metrics"], {"reads": 8, "rereads": 4, "handoffs": 2})
        self.assertEqual(trial["answer"], team.run("solo")["answer"])
        self.assertEqual([r["actor"] for r in trial["reads"]],
                         ["charges"] * 3 + ["outcomes"] + ["owner"] * 4)
        first, second = trial["handoffs"]
        self.assertEqual(set(first["findings"]), {"main", "summary", "retrieval"})
        self.assertEqual(set(second["findings"]), {"outcomes"})
        self.assertEqual(first["findings"]["main"],
                         {"id": "main", "ref": "cases/audit/main.json", "revision": "v1",
                          "rows": [{"A": 1000, "B": 760}]})
        self.assertEqual([first["status"], second["status"]], ["merged", "merged"])

    def test_changed_amount_at_same_version_blocks_entire_packet(self):
        real_load = tools._load

        def changed(path):
            data = real_load(path)
            if path == "audit/retrieval.json" and load.call_count > 4:
                data["rows"][0]["B"] = 61
            return data

        with patch.object(tools, "_load", side_effect=changed) as load:
            trial = team.run("split")
        self.assertEqual(trial["handoffs"][0]["status"], "conflict")
        self.assertEqual(trial["answer"]["status"], "conflict")
        self.assertEqual(trial["answer"]["issues"], ["retrieval"])
        self.assertNotIn("main", trial["answer"]["evidence"])
        self.assertNotIn("per_success", trial["answer"])

    def test_replacing_shared_state_loses_the_other_workers_findings(self):
        bad = team.run("overwrite")
        self.assertEqual(bad["reads"], team.run("split")["reads"])
        self.assertEqual(bad["metrics"], team.run("split")["metrics"])
        self.assertEqual(bad["answer"]["status"], "insufficient")
        self.assertEqual(bad["answer"]["evidence"], {"outcomes": "v1"})
        self.assertEqual(bad["answer"]["issues"], ["main", "summary", "retrieval"])
        self.assertEqual([r["status"] for r in bad["handoffs"]], ["replaced"] * 2)

    def test_replay_of_a_committed_operation_only_adds_one_delivery(self):
        normal = team.run("split")
        trial = team.run("replay")
        self.assertEqual(trial["metrics"], {"reads": 8, "rereads": 4, "handoffs": 3})
        self.assertEqual(trial["reads"], normal["reads"])
        self.assertEqual(trial["answer"], normal["answer"])
        first, replay, last = trial["handoffs"]
        self.assertEqual(replay, dict(first, status="already_applied"))
        self.assertEqual(last["status"], "merged")

    def test_same_operation_with_different_contents_is_not_a_replay(self):
        trial = team.run("collision")
        self.assertEqual(trial["metrics"], {"reads": 7, "rereads": 3, "handoffs": 2})
        second = trial["handoffs"][1]
        self.assertEqual(second["findings"]["main"]["rows"][0]["B"], 761)
        self.assertEqual(second["checked"]["main"]["rows"][0]["B"], 760)
        self.assertEqual([r["status"] for r in trial["handoffs"]], ["merged", "conflict"])
        self.assertEqual(trial["answer"]["status"], "conflict")
        self.assertEqual(trial["answer"]["issues"], ["main"])
        self.assertEqual(trial["answer"]["evidence"]["main"], "v1")
        self.assertNotIn("per_success", trial["answer"])

    def test_stale_version_keeps_both_revisions_and_stops(self):
        trial = team.run("stale")
        self.assertEqual(trial["answer"], {"status": "conflict", "issues": ["main"],
                                           "evidence": {}})
        self.assertEqual(trial["handoffs"][0]["findings"]["main"]["revision"], "v0")
        self.assertEqual(trial["handoffs"][0]["checked"]["main"]["revision"], "v1")
        self.assertEqual(trial["metrics"], {"reads": 7, "rereads": 3, "handoffs": 1})

    def test_missing_authority_stops_before_merging(self):
        trial = team.run("denied")
        self.assertEqual(trial["answer"], {"status": "denied", "evidence": {}})
        self.assertEqual(trial["metrics"], {"reads": 4, "rereads": 0, "handoffs": 0})
        with self.assertRaises(ValueError):
            team.run("unknown")

    def test_cli_prints_simulation_label_and_replayable_json(self):
        cmd = [sys.executable, "-B", "-S", "-X", "utf8", "-m", "labs.team"]
        plain = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding="utf-8", timeout=8)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn("规则模拟", plain.stdout)
        self.assertIn("already_applied", plain.stdout)
        output = subprocess.run([*cmd, "--json"], cwd=ROOT, capture_output=True,
                                encoding="utf-8", timeout=8)
        self.assertEqual(output.returncode, 0, output.stderr)
        result = json.loads(output.stdout)
        self.assertEqual(result["simulation"], "offline_rules")
        self.assertEqual(result["scenarios"], {mode: team.run(mode) for mode in team.MODES})
