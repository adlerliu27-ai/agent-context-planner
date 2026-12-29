# SPDX-License-Identifier: MIT
"""Offline checks for the synthetic recovery lab."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab


class Demonstration(unittest.TestCase):
    def test_before(self):
        self.assertEqual(lab.run("before"), dict(
            case="before", worker_exit=41, decision="seek_authorization"))

    def test_after(self):
        self.assertEqual(lab.run("after"), dict(
            case="after", worker_exit=42, decision="skip", clone_added=0))

    def test_unknown(self):
        self.assertEqual(lab.run("unknown"), dict(
            case="unknown", worker_exit=42, decision="verify_only"))

    def test_lost_card(self):
        self.assertEqual(lab.run("lost-card"), dict(
            case="lost-card", worker_exit=42, decision="skip",
            card_exit=43, reissued_generation=2))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.pin = lab.setup(self.root)
        self.db = self.root / "queue.db"

    def test_wrong_pin(self):
        lab.enqueue(self.root, "normal")
        self.assertEqual(lab.inspect(self.root, "wrong"), "verify_only")

    def test_changed_intent(self):
        lab.enqueue(self.root, "normal")
        (self.root / "intent.json").write_bytes(b"changed")
        self.assertEqual(lab.inspect(self.root, self.pin), "verify_only")

    def test_same_ticket_different_request(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("INSERT INTO queue VALUES (?,?)", (lab.TICKET, "Other request"))
            db.commit()
        self.assertEqual(lab.inspect(self.root, self.pin), "verify_only")
        with self.assertRaises(RuntimeError):
            lab.enqueue(self.root, "normal")

    def test_no_confirmation_without_receipt(self):
        with self.assertRaises(RuntimeError):
            lab.save_confirmation(self.root, self.pin)
        self.assertFalse((self.root / "saved.json").exists())

    def test_reissue_requires_verified_checkpoint(self):
        lab.enqueue(self.root, "normal")
        confirmed = lab.save_confirmation(self.root, self.pin)
        (self.root / "saved.json").write_bytes(b"incorrect")
        with self.assertRaises(RuntimeError):
            lab.issue_card(self.root, self.pin, confirmed)

    def test_read_only_on_invalid_database(self):
        self.db.write_bytes(b"damaged")
        self.assertEqual(lab.inspect(self.root, self.pin), "verify_only")
        self.assertEqual(self.db.read_bytes(), b"damaged")


if __name__ == "__main__":
    unittest.main(verbosity=2)
