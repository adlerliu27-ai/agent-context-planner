"""Retrieval, revision checks and grading for the exhibition exercise."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from labs import transfer


class TransferTests(unittest.TestCase):
    def test_direct_reads_one_paper_and_reacts_to_new_count(self):
        path = transfer.ROOT / "catalog.md"
        changed = path.read_bytes().replace(b"36", b"42")
        with patch.object(Path, "read_bytes", autospec=True, return_value=changed) as read:
            trial = transfer.run("count", "direct")
        read.assert_called_once_with(path)
        self.assertEqual(trial["answer"], {"status": "ok", "selected": 42,
                                          "refs": ["catalog.md#L4@v1"]})
        self.assertEqual(trial["metrics"], {"reads": 1, "bytes": len(changed)})

    def test_both_routes_reconcile_old_and_new_with_real_reads(self):
        for mode, files in [
            ("search", ["catalog.md", "hall.md", "guests.md", "correction.md"]),
            ("index_search", ["index.md", "catalog.md", "hall.md", "correction.md"]),
        ]:
            with self.subTest(mode=mode), patch.object(
                Path, "read_bytes", autospec=True, side_effect=Path.read_bytes
            ) as read:
                trial = transfer.run("display", mode)
                self.assertEqual([c.args[0].name for c in read.call_args_list], files)
                size = sum((transfer.ROOT / name).stat().st_size for name in files)
                self.assertEqual(trial["metrics"], {"reads": 4, "bytes": size})
                self.assertEqual(trial["answer"], {
                    "status": "ok", "selected": 36, "old_frames": 28, "frames": 30,
                    "per_frame": 1, "off_wall": 6,
                    "refs": ["catalog.md#L4@v1", "hall.md#L3@v1", "correction.md#L3@v2"]})

    def test_index_is_only_a_hint_and_a_mismatched_correction_blocks(self):
        read = Path.read_bytes

        def changed(path):
            if path.name == "index.md":
                return read(path).replace(b"hall.md", b"guests.md")
            if path.name == "correction.md":
                return read(path).replace(b"28", b"27")
            return read(path)

        with patch.object(Path, "read_bytes", autospec=True, side_effect=changed):
            trial = transfer.run("display", "index_search")
        self.assertEqual([r["file"] for r in trial["reads"]],
                         ["index.md", "catalog.md", "guests.md", "hall.md", "correction.md"])
        self.assertEqual(trial["answer"]["status"], "conflict")
        self.assertNotIn("off_wall", trial["answer"])
        self.assertIn("correction.md#L3@v2", trial["answer"]["refs"])

    def test_invitation_count_does_not_establish_attendance(self):
        for mode, reads in [("search", 4), ("index_search", 5)]:
            with self.subTest(mode=mode):
                trial = transfer.run("attendance", mode)
                self.assertEqual(trial["metrics"]["reads"], reads)
                self.assertEqual(trial["answer"], {
                    "status": "insufficient", "invitations": 80, "missing": "attendance",
                    "refs": ["guests.md#L3@v1", "guests.md#L5@v1"]})

    def test_an_actual_headcount_changes_the_conclusion(self):
        read = Path.read_bytes

        def changed(path):
            if path.name == "guests.md":
                return read(path).split("当天".encode())[0] + "首日实际到场 63 人。".encode()
            return read(path)

        with patch.object(Path, "read_bytes", autospec=True, side_effect=changed):
            answer = transfer.run("attendance", "index_search")["answer"]
        self.assertEqual(answer["attendance"], 63)
        self.assertEqual(answer["status"], "ok")

    def test_missing_correction_and_invalid_mode_are_input_errors(self):
        read = Path.read_bytes

        def changed(path):
            if path.name == "correction.md":
                return b"# Notice v2\n"
            return read(path)

        with patch.object(Path, "read_bytes", autospec=True, side_effect=changed):
            with self.assertRaisesRegex(ValueError, "correction"):
                transfer.run("display", "index_search")
        for question, mode in [("count", "search"), ("display", "direct"), ("x", "x")]:
            with self.assertRaises(ValueError):
                transfer.run(question, mode)

    def test_grader_rejects_stale_numbers_missing_refs_and_fabrication(self):
        display = transfer.run("display", "search")["answer"]
        for change in [{"off_wall": 8}, {"refs": display["refs"][:-1]}, {"per_frame": True}]:
            self.assertFalse(transfer.grade("display", display | change))
        guests = transfer.run("attendance", "search")["answer"]
        self.assertFalse(transfer.grade("attendance", guests | {"attendance": 80}))

    def test_cli_reports_both_sides_of_index_tradeoff(self):
        cmd = [sys.executable, "-B", "-S", "-X", "utf8", "-m", "labs.transfer"]
        for args in [[], ["--json"]]:
            result = subprocess.run(cmd + args, cwd=transfer.ROOT.parents[1],
                                    capture_output=True, encoding="utf-8", timeout=8)
            self.assertEqual(result.returncode, 0, result.stderr)
            if not args:
                self.assertIn("规则模拟", result.stdout)
                self.assertIn("不能", result.stdout)
                continue
            data = json.loads(result.stdout)
            self.assertEqual(data["simulation"], "offline_rules")
            self.assertEqual([row["metrics"]["bytes"] for row in data["trials"]],
                             [203, 937, 671, 937, 1034])
            self.assertTrue(all(row["passed"] for row in data["trials"]))

    def test_correction_itself_must_be_newer_than_the_hall_record(self):
        read = Path.read_bytes

        def changed(path):
            if path.name == "correction.md":
                return read(path).replace(b"v2", b"v1")
            return read(path)

        with patch.object(Path, "read_bytes", autospec=True, side_effect=changed):
            answer = transfer.run("display", "search")["answer"]
        self.assertEqual(answer["status"], "conflict")
        self.assertNotIn("off_wall", answer)
        self.assertIn("correction.md#L3@v1", answer["refs"])
