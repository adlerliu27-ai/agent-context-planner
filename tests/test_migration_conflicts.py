"""Migration conflicts must preserve both stores, including uncommitted local files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from tests.test_commit_receipts import digest
from tests.test_generation_guard import CLI, StoreCase, journal


class MigrationConflicts(StoreCase):
    def setUp(self):
        super().setUp()
        self.legacy = self.work / "legacy"
        self.history = self.legacy / self.folder.relative_to(self.store)
        self.history.mkdir(parents=True)
        self.write_generation(1)
        self.write_generation(2)
        self.manifest = self.work / "current.json"
        self.manifest.write_text(json.dumps(self.current), encoding="utf-8")

    def write_generation(self, n, **updates):
        doc = self.current | self.data | updates
        envelope = dict(generation=n, snapshot=doc, checksum=digest([n, doc]))
        (self.history / f"{n:08}.json").write_text(json.dumps(envelope), encoding="utf-8")

    def tree(self):
        return {p: p.read_bytes() if p.is_file() else None for p in self.work.rglob("*")}

    def command(self, action="adopt", *, source=None, dest=None, expected=2, apply=None,
                reject=False, invalid=False):
        args = [sys.executable, "-X", "utf8", "-B", "-S", CLI, action,
                "--legacy", source or self.legacy, "--store", dest or self.store,
                "--current", self.manifest, "--expected", str(expected)]
        if apply is not None:
            args += ["--apply", apply]
        before = self.tree()
        proc = subprocess.run(args, capture_output=True, encoding="utf-8", timeout=15)
        if reject or apply is None:
            self.assertEqual(self.tree(), before)
        for private in (self.data["next"], self.data["facts"]["main"]["note"], self.current["goal"]):
            self.assertNotIn(private, proc.stdout + proc.stderr)
        if reject:
            self.assertEqual(proc.stdout, "")
            self.assertNotIn("invalid choice", proc.stderr)
            self.assertIn(proc.returncode, (2, 3) if invalid else (3,), proc.stderr)
            if proc.returncode == 3:
                self.assertFalse(json.loads(proc.stderr)["recovery_allowed"])
            return proc.returncode
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_existing_destination_before_or_after_preview_is_never_overwritten(self):
        token = self.command()["token"]
        self.store.mkdir()
        for occupied in (False, True):
            if occupied:
                (self.store / "unrelated").write_text("keep", encoding="utf-8")
            with self.subTest(occupied=occupied):
                self.command(reject=True, invalid=True)
                self.command(apply=token, reject=True, invalid=True)

    def test_nested_destination_rejected(self):
        self.command(dest=self.legacy / "new", reject=True, invalid=True)

    def test_redirected_parent_rejected(self):
        alias = self.work / "alias"
        try:
            alias.symlink_to(self.legacy, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.command(dest=alias / "new", reject=True, invalid=True)

    def test_junctions_block_adoption_before_read_or_write(self):
        dest = self.work / "parent" / "new"
        dest.parent.mkdir()
        token = journal.migrate("adopt", self.legacy, dest, self.current, 2)["token"]
        before = self.tree()
        for link in (self.legacy, dest.parent, self.history):
            for apply in (None, token):
                with self.subTest(link=link, applying=apply is not None), \
                        patch.object(Path, "is_junction", lambda p: p == link), \
                        patch.object(Path, "open", side_effect=AssertionError("opened file")), \
                        patch.object(journal, "_import_history", side_effect=AssertionError("import")):
                    with self.assertRaises(journal.UnsafePath):
                        journal.migrate("adopt", self.legacy, dest, self.current, 2, apply)
                self.assertEqual(self.tree(), before)

    @unittest.skipUnless(os.name == "nt", "requires Windows directory junctions")
    def test_ntfs_junctions_refuse_adoption(self):
        import _winapi

        dest = self.work / "parent" / "new"
        dest.parent.mkdir()
        token = self.command(dest=dest)["token"]
        before = self.tree()
        for link in (self.legacy, dest.parent, self.history):
            outside = self.work / "outside"
            link.rename(outside)
            try:
                _winapi.CreateJunction(str(outside), str(link))
                self.assertTrue(link.is_junction())
                self.assertFalse(link.is_symlink())
                for apply in (None, token):
                    with self.subTest(link=link, applying=apply is not None):
                        rc = self.command(dest=dest, apply=apply, reject=True, invalid=True)
                        self.assertEqual(rc, 2)
                        self.assertFalse(dest.exists())
            finally:
                if link.is_junction():
                    link.rmdir()
                outside.rename(link)
            self.assertEqual(self.tree(), before)

    def test_wrong_expected_generation(self):
        for n in (1, 3):
            with self.subTest(expected=n):
                self.command(expected=n, reject=True)

    def test_new_format_or_lost_receipts_cannot_be_adopted_as_legacy(self):
        self.save(0)
        for missing in (False, True):
            if missing:
                self.receipts.rename(self.work / "held")
            with self.subTest(missing=missing):
                self.command(source=self.store, dest=self.work / "other", expected=1, reject=True)

    def test_corrupt_or_missing_predecessor_rejected(self):
        first = self.history / "00000001.json"
        first.write_text("{}", encoding="utf-8")
        self.command(reject=True, invalid=True)
        first.unlink()
        self.command(reject=True, invalid=True)

    def test_narrower_permissions_or_changed_goal(self):
        for update in ({"read": ["fee"]}, {"goal": self.current["goal"] + "。"}):
            with self.subTest(field=next(iter(update))):
                self.manifest.write_text(json.dumps(self.current | update), encoding="utf-8")
                self.command(reject=True)

    def test_preview_binds_destination_and_every_generation(self):
        token = self.command()["token"]
        self.command(apply=token, dest=self.work / "other", reject=True)
        self.write_generation(1, next="same generation, different valid snapshot")
        self.command(apply=token, reject=True)

    def test_rollback_needs_its_own_confirmation_and_unchanged_source(self):
        adopt = self.command()["token"]
        self.command(apply=adopt)
        rollback = self.command("rollback")["token"]
        self.command("rollback", apply=adopt, reject=True)
        self.write_generation(2, next="source changed after approval")
        self.command("rollback", apply=rollback, reject=True)
        self.command("rollback", reject=True)
