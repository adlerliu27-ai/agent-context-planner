"""Loss of one side must stop both readers and writers, even without --expected."""
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from tests.test_generation_guard import ASSETS, StoreCase, journal


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


class ReceiptCase(StoreCase):
    def blocked(self, status, base):
        before = self.files()
        with patch.object(journal, "fingerprint", side_effect=AssertionError("evidence read")):
            with self.assertRaisesRegex(ValueError, status):
                journal.resume(self.store, ASSETS, self.current)
            with self.assertRaisesRegex(ValueError, status):
                self.save(base)
        self.assertEqual(before, self.files())
        for action, args in [("resume", []), ("checkpoint", ["--base", str(base)])]:
            proc = self.cli(action, *args)
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertEqual(proc.stdout, "")
            failure = json.loads(proc.stderr)
            self.assertFalse(failure["recovery_allowed"])
            self.assertEqual(failure["status"], status)
        self.assertEqual(before, self.files())


class ReceiptTests(ReceiptCase):
    def confirmed(self):
        self.save(0, reason="before_effect", effects={"op": {"status": "pending"}})
        self.save(1, reason="after_effect", effects={"op": {"status": "confirmed", "receipt": "r7"}})

    def test_renamed_suffixes_cannot_hide_latest_pair(self):
        self.confirmed()
        for folder in (self.folder, self.receipts):
            intermediate = (folder / "00000002.json").rename(folder / "held")
            intermediate.rename(folder / "00000002.JSON")
        before = self.files()
        with self.assertRaises(ValueError):
            journal.resume(self.store, ASSETS, self.current)
        with self.assertRaises(ValueError):
            self.save(1)
        self.assertEqual(self.files(), before)

    def test_unlocked_resume_detects_a_concurrent_commit_during_evidence_read(self):
        self.save(0)
        fingerprint = journal.fingerprint

        def advance(root, path):
            self.save(1, facts={})
            return fingerprint(root, path)

        with patch.object(journal, "_task_lock", return_value=nullcontext(False)), \
                patch.object(journal, "fingerprint", side_effect=advance):
            with self.assertRaisesRegex(journal.StateConflict, "concurrent_update"):
                journal.resume(self.store, ASSETS, self.current)
        self.assertEqual(journal.resume(self.store, ASSETS, self.current)["generation"], 2)

    def test_lost_latest_generation_cannot_revive_pending_effect(self):
        self.confirmed()
        (self.folder / "00000002.json").rename(self.work / "held")
        self.blocked("snapshot_missing", 1)

    def test_multiple_lost_snapshots_and_missing_directory(self):
        for i in range(3):
            self.save(i)
        for n in (2, 3):
            (self.folder / f"{n:08}.json").unlink()
        self.blocked("snapshot_missing", 1)
        self.folder.parent.rename(self.work / "held")
        self.blocked("snapshot_missing", 0)
        self.assertFalse(self.folder.parent.exists())

    def test_receipt_gap_and_missing_head(self):
        self.save(0)
        self.save(1)
        first = self.receipts / "00000001.json"
        first.rename(self.work / "held")
        self.blocked("receipt_missing", 2)
        (self.work / "held").rename(first)
        (self.receipts / "00000002.json").unlink()
        self.blocked("receipt_missing", 2)

    def test_loss_of_all_receipts_cannot_be_treated_as_legacy(self):
        self.save(0)
        self.receipts.rename(self.work / "held")
        self.blocked("receipt_missing", 1)
        r = self.cli("resume", "--expected", "1")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(r.stdout, "")

    def test_both_sides_rolled_back_require_independent_number(self):
        self.confirmed()
        for folder in (self.folder, self.receipts):
            (folder / "00000002.json").unlink()
        # No local algorithm can know a matching pair was also rolled back.
        self.assertEqual(journal.resume(self.store, ASSETS, self.current)["generation"], 1)
        for action, args in [("resume", []), ("checkpoint", ["--base", "1"])]:
            r = self.cli(action, *args, "--expected", "2")
            self.assertEqual(r.returncode, 3)
            self.assertEqual(json.loads(r.stderr)["status"], "generation_mismatch")

    def test_metadata_only_receipts_are_bound_to_task_generation_and_previous_record(self):
        self.confirmed()
        self.assertEqual(len(list(self.receipts.glob("*.json"))), 2)
        previous = None
        for n in (1, 2):
            name = f"{n:08}.json"
            snap = journal.read_doc(self.folder / name)
            receipt = journal.read_doc(self.receipts / name)
            self.assertEqual(set(snap), {"generation", "snapshot", "checksum"})
            self.assertEqual(receipt, {
                "schema": 1, "project": "demo-bill", "task": "total-01",
                "generation": n, "snapshot_checksum": digest([n, snap["snapshot"]]),
                "previous_receipt_checksum": previous})
            previous = digest(receipt)
        self.assertEqual(journal.resume(self.store, ASSETS, self.current)["effects"], {"op": "skip"})

    def test_replaced_same_generation_snapshot_even_with_valid_inner_checksum(self):
        self.save(0)
        path = self.folder / "00000001.json"
        envelope = journal.read_doc(path)
        envelope["snapshot"]["next"] = "different valid note"
        envelope["checksum"] = digest([1, envelope["snapshot"]])
        path.write_text(json.dumps(envelope), encoding="utf-8")
        self.blocked("checksum_mismatch", 1)

    def test_altered_parent_receipt_and_broken_json(self):
        self.confirmed()
        path = self.receipts / "00000001.json"
        raw = path.read_bytes()
        for bad in (b"{", raw.replace(b"demo-bill", b"other"), raw.replace(b'"schema": 1', b'"schema": true')):
            with self.subTest(bad=bad[:15]):
                path.write_bytes(bad)
                self.blocked("checksum_mismatch", 2)

    def test_links_in_receipt_chain_are_not_followed(self):
        self.save(0)
        former = self.work / "copy"
        self.receipts.rename(former)
        try:
            self.receipts.symlink_to(former, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        for action in (lambda: self.save(1),
                       lambda: journal.resume(self.store, ASSETS, self.current)):
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(len(list(former.glob("*.json"))), 1)


class LegacyTests(StoreCase):
    def setUp(self):
        super().setUp()
        # Exact v0.1 envelope, without using the new writer or fabricating receipts.
        self.folder.mkdir(parents=True)
        for n in (1, 2):
            doc = self.current | self.data
            doc["effects"] = {"send": ({"status": "pending"} if n == 1 else
                                      {"status": "confirmed", "receipt": "r1"})}
            envelope = dict(generation=n, snapshot=doc, checksum=digest([n, doc]))
            (self.folder / f"{n:08}.json").write_text(json.dumps(envelope), encoding="utf-8")

    def test_legacy_requires_independent_confirmation_and_never_migrates(self):
        before = self.files()
        with patch.object(journal, "fingerprint", side_effect=AssertionError("source read")):
            with self.assertRaisesRegex(ValueError, "legacy_unverified"):
                journal.resume(self.store, ASSETS, self.current)
            with self.assertRaisesRegex(ValueError, "generation_mismatch"):
                journal.resume(self.store, ASSETS, self.current, expected=3)
        plan = journal.resume(self.store, ASSETS, self.current, expected=2)
        self.assertEqual(plan["effects"], {"send": "skip"})
        self.assertEqual(plan["status"], "legacy_expected")
        self.assertEqual(plan["next_read"], "fee")
        for args in ([], ["--expected", "2"]):
            p = self.cli("checkpoint", "--base", "2", *args)
            self.assertEqual(p.returncode, 3)
        self.assertEqual(before, self.files())
        self.assertFalse(self.receipts.exists())

    def test_known_generation_cannot_override_corrupt_history(self):
        (self.folder / "00000001.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            journal.resume(self.store, ASSETS, self.current, expected=2)


class PublicationBoundaryTests(ReceiptCase):
    def test_first_link_interruption_without_snapshot_can_be_retried(self):
        link = journal.os.link

        def fail_once(src, dst):
            if Path(dst).parent == self.folder:
                raise OSError("interrupted before first snapshot")
            link(src, dst)

        with patch.object(journal.os, "link", fail_once), self.assertRaises(OSError):
            self.save(0)
        self.assertFalse(any(self.folder.glob("*.json")))
        self.assertEqual(self.save(0), 1)
        self.assertEqual(self.cli("resume", "--expected", "1").returncode, 0)

    def test_first_snapshot_alone_cannot_be_misread_as_legacy(self):
        link = journal.os.link

        def fail_after(src, dst):
            link(src, dst)
            if Path(dst).parent == self.folder:
                raise OSError("first snapshot but no receipt")

        with patch.object(journal.os, "link", fail_after), self.assertRaises(OSError):
            self.save(0)
        self.blocked("receipt_missing", 1)
        self.assertEqual(self.cli("resume", "--expected", "1").returncode, 3)

    def test_missing_marker_is_detected_during_final_readback(self):
        link = journal.os.link

        def remove_marker(src, dst):
            link(src, dst)
            if Path(dst).parent == self.receipts:
                (self.folder.parent / ".receipt-mode").unlink()

        with patch.object(journal.os, "link", remove_marker), self.assertRaises(ValueError):
            self.save(0)
        self.blocked("receipt_missing", 1)

    def test_writer_does_not_acknowledge_a_failed_readback(self):
        link = journal.os.link

        def damage_new_record(src, dst):
            link(src, dst)
            if Path(dst).parent == self.receipts:
                Path(dst).write_text("{}", encoding="utf-8")

        with patch.object(journal.os, "link", damage_new_record), self.assertRaises(ValueError):
            self.save(0)
        self.blocked("checksum_mismatch", 1)
