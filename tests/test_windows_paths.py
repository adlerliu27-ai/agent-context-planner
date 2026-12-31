"""Portable path rules and NTFS junction boundaries for the local journal."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from verify_windows import MINIMUM_TESTS, check_report
from tests.test_generation_guard import CLI, StoreCase, journal


class WindowsPathTests(StoreCase):
    def setUp(self):
        super().setUp()
        self.root = self.work / "inputs" / "证据 根"
        relative = "中文 目录/账单 1.md"
        self.source = self.root / relative
        self.source.parent.mkdir(parents=True)
        self.current.update(read=["main"], sources={"main": dict(path=relative, revision="v1")})
        self.source.write_bytes(b"10\n")
        self.data["facts"]["main"]["sha256"] = hashlib.sha256(b"10\n").hexdigest()

    def commit(self, base=0, current=None):
        return journal.checkpoint(self.store, self.root, current or self.current, self.data, base)

    def test_reserved_names_and_path_aliases_rejected_before_io(self):
        for field in ("project", "task"):
            for name in ("nUl", "CON", "prn", "Aux", "Com1", "LPT9"):
                with self.subTest(field=field, name=name), self.assertRaises(ValueError):
                    journal.validate(self.current | {field: name})
        for path in ("NUL.txt", "dir/AUX.log", "con.md/file", "dir/CoM9.json", "lpt1",
                     "a.md.", "a.md ", "dir./file", "dir /file", r"sub dir\file.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                journal.validate(self.current | {"sources": {"main": dict(path=path, revision="v1")}})

    def test_existing_mixed_case_ids_require_original_spelling(self):
        self.current.update(project="Demo-Bill", task="Total-01")
        self.commit()
        before = self.files()
        for field in ("project", "task"):
            other = self.current | {field: self.current[field].lower()}
            with self.subTest(field=field, action="resume"), self.assertRaisesRegex(
                    ValueError, "(?i)大小写|case"):
                journal.resume(self.store, self.root, other)
            with self.subTest(field=field, action="checkpoint"), self.assertRaisesRegex(
                    ValueError, "(?i)大小写|case"):
                self.commit(current=other)
        self.assertEqual(self.files(), before)
        self.assertEqual(journal.resume(self.store, self.root, self.current)["generation"], 1)

    def test_unicode_spaces_and_line_endings_are_byte_exact(self):
        for base, changed in enumerate((b"10\r\n", b"10\n")):
            self.commit(base)
            plan = journal.resume(self.store, self.root, self.current)
            self.assertEqual(plan["reusable"], self.data["facts"])
            self.source.write_bytes(changed)
            plan = journal.resume(self.store, self.root, self.current)
            self.assertEqual(plan["changed"], {"main": "content"})
            self.assertEqual(plan["reusable"], {})
            self.data["facts"]["main"]["sha256"] = hashlib.sha256(changed).hexdigest()

    def test_junctions_rejected_before_read_or_publication(self):
        self.commit()
        before = self.files()
        original_open = Path.open
        for link in (self.root.parent, self.root, self.source.parent, self.store.parent,
                     self.store, self.folder.parent.parent, self.folder.parent, self.folder,
                     self.folder / "00000001.json", self.folder.parent / ".receipt-mode",
                     self.store / ".receipts", self.receipts.parent, self.receipts,
                     self.receipts / "00000001.json"):
            def guarded_open(path, *args, **kwargs):
                if path.is_relative_to(link):
                    raise AssertionError("opened through junction")
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "is_junction", lambda p: p == link), \
                    patch.object(Path, "open", guarded_open), \
                    patch.object(journal, "_publish", side_effect=AssertionError("published")):
                with self.subTest(link=link, action="resume"), self.assertRaises(ValueError):
                    journal.resume(self.store, self.root, self.current)
                with self.subTest(link=link, action="checkpoint"), self.assertRaises(ValueError):
                    self.commit(1)
        self.assertEqual(self.files(), before)

    @unittest.skipUnless(os.name == "nt", "requires Windows directory junctions")
    def test_ntfs_junctions_refuse_cli_reads_and_writes(self):
        import _winapi

        self.commit()
        current, packet = self.work / "current.json", self.work / "input.json"
        current.write_text(json.dumps(self.current, ensure_ascii=False), encoding="utf-8")
        packet.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        before = self.files()
        for link in (self.source.parent, self.folder, self.receipts):
            outside = self.work / "outside"
            link.rename(outside)
            try:
                _winapi.CreateJunction(str(outside), str(link))
                self.assertTrue(link.is_junction())
                self.assertFalse(link.is_symlink())
                contents = {p.name: p.read_bytes() for p in outside.iterdir()}
                actions = ["resume", "checkpoint"]
                if link == self.source.parent:
                    actions.append("probe")
                for action in actions:
                    cmd = [sys.executable, "-X", "utf8", "-B", CLI, action,
                           "--root", self.root, "--current", current]
                    if action != "probe":
                        cmd.extend(["--store", self.store])
                    if action == "checkpoint":
                        cmd.extend(["--base", "1", "--input", packet])
                    with self.subTest(link=link, action=action):
                        proc = subprocess.run(cmd, capture_output=True, text=True,
                                              encoding="utf-8", timeout=10)
                        self.assertEqual(proc.returncode, 2, proc.stderr)
                        self.assertEqual(proc.stdout, "")
                        self.assertEqual({p.name: p.read_bytes() for p in outside.iterdir()}, contents)
            finally:
                if link.is_junction():
                    link.rmdir()
                outside.rename(link)
            self.assertEqual(self.files(), before)


class WindowsReportTests(unittest.TestCase):
    def test_require_native_migration_and_only_known_symlink_skips(self):
        native = ("test_ntfs_junctions_refuse_cli_reads_and_writes",
                  "test_ntfs_junctions_refuse_installation",
                  "test_ntfs_junctions_refuse_adoption")
        allowed = "test_redirected_parent_rejected"
        reason = "symlink creation unavailable"
        log = "\n".join(f"{name} (case) ... ok" for name in native)
        for name in ("test_source_review", "test_card_public", "test_scoped",
                    "test_install_v4", "test_handoff_v4", "test_workspace_v4",
                    "test_temp_v4", "test_host_v4", "test_scope_v4", "test_release_v4"):
            log += f"\ntest_example ({name}.Case.test_example) ... ok"
        log += f"\n{allowed} (case) ... skipped '{reason}'\nRan {MINIMUM_TESTS} tests in 1s\nOK (skipped=1)\n"
        self.assertEqual(check_report(log, windows=True)[0], MINIMUM_TESTS)
        self.assertEqual(check_report(log.replace("\n", "\r\n"), windows=True)[0], MINIMUM_TESTS)
        self.assertEqual(check_report(log.replace(allowed, "test_fail_closed_on_symlink"),
                                      windows=True)[0], MINIMUM_TESTS)
        for invalid in (log.replace(native[-1], "test_other"),
                        log.replace("test_scoped", "test_other"),
                        log.replace("test_workspace_v4", "test_other"),
                        log.replace("test_release_v4", "test_other"),
                        log.replace(allowed, "test_other"),
                        log.replace(reason, "different reason"),
                        log.replace("skipped=1", "skipped=2"),
                        log.replace(f"{MINIMUM_TESTS} tests", "183 tests")):
            with self.subTest(report=invalid), self.assertRaises(SystemExit):
                check_report(invalid, windows=True)
