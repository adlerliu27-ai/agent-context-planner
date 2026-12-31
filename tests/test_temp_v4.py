"""A redirected temp parent is valid only for scratch created by the lab."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from labs import recovery, replay


class TempBoundaries(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve(strict=True)
        self.target, self.alias = self.base / "real", self.base / "alias"
        self.target.mkdir()
        if os.name == "nt":
            # A local NTFS junction does not require symbolic-link privileges.
            import _winapi
            _winapi.CreateJunction(str(self.target), str(self.alias))
            self.addCleanup(self.alias.rmdir)
            self.assertTrue(self.alias.is_junction())
        else:
            self.alias.symlink_to(self.target, target_is_directory=True)
            self.addCleanup(self.alias.unlink)
            self.assertTrue(self.alias.is_symlink())
        self.assertTrue(self.alias.samefile(self.target))

    def test_lab_owned_scratch_under_redirected_temp(self):
        with patch.object(tempfile, "tempdir", str(self.alias)):
            self.assertEqual(Path(tempfile.gettempdir()), self.alias)
            for change, reuse in (("none", 2), ("source", 1), ("goal", 0)):
                with self.subTest(change=change):
                    rows = replay.restart(replay.exhibition(), change)
                    self.assertTrue(all(row["matches"] for row in rows))
                    self.assertEqual(rows[-1]["reuse"], reuse)
                    self.assertEqual(list(self.target.iterdir()), [])

    def test_caller_store_still_rejects_redirected_parent(self):
        with self.assertRaises(recovery.journal.UnsafePath):
            recovery.execute(self.alias / "store")
        self.assertEqual(list(self.target.iterdir()), [])

    def test_caller_evidence_still_rejects_redirected_paths(self):
        source = self.target / "sample.txt"
        source.write_bytes(b"sample")
        for root, name in ((self.alias, source.name), (self.base, "alias/sample.txt")):
            with self.subTest(name=name), self.assertRaises(recovery.journal.UnsafePath):
                recovery.journal.fingerprint(root, name)
        self.assertEqual(source.read_bytes(), b"sample")
