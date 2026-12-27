"""Exercise explicit v1 adoption, crash boundaries and non-destructive rollback."""
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from tests.test_commit_receipts import digest
from tests.test_generation_guard import ASSETS, CLI, StoreCase, journal


class MigrationTests(StoreCase):
    def setUp(self):
        super().setUp()
        self.old = self.work / "旧状态"
        self.source = self.old / self.folder.relative_to(self.store)
        self.source.mkdir(parents=True)
        for n, effect in enumerate(({"status": "pending"},
                                    {"status": "confirmed", "receipt": "ref-01"}), 1):
            self.write(n, effects={"publish": effect})
        self.before = self.originals()

    def write(self, n, **changes):
        doc = self.current | self.data | changes
        record = dict(generation=n, snapshot=doc, checksum=digest([n, doc]))
        # Preserve even different JSON layouts and Windows newlines.
        raw = json.dumps(record, ensure_ascii=False, indent=n).replace("\n", "\r\n")
        (self.source / f"{n:08}.json").write_bytes(raw.encode("utf-8"))

    def originals(self):
        return {p.relative_to(self.old): p.read_bytes() for p in self.old.rglob("*") if p.is_file()}

    def command(self, action="adopt", token=None, expected=2):
        args = [sys.executable, "-B", "-S", CLI, action, "--legacy", self.old,
                "--store", self.store, "--current", ASSETS / "current.json", "--expected", str(expected)]
        if token:
            args.extend(["--apply", token])
        return args

    def run_cli(self, *args, code=0, **kwargs):
        p = subprocess.run(self.command(*args, **kwargs), capture_output=True, timeout=15)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertEqual(p.stdout if code else p.stderr, b"")
        return json.loads(p.stderr if code else p.stdout)

    def adopt(self):
        preview = self.run_cli()
        self.assertFalse(self.store.exists())
        self.assertEqual(preview["generation"], 2)
        self.assertEqual(self.run_cli("adopt", preview["token"])["status"], "adopted")
        self.assertEqual(self.before, self.originals())
        for path in self.source.glob("*.json"):
            self.assertEqual((self.folder / path.name).read_bytes(), path.read_bytes())

    def test_migration_then_recheck_evidence_and_continue_without_replaying(self):
        self.adopt()
        self.assertEqual(len(list(self.receipts.glob("*.json"))), 2)
        plan = journal.resume(self.store, ASSETS, self.current, expected=2)
        self.assertEqual((plan["status"], plan["effects"]), ("verified", {"publish": "skip"}))
        root = self.work / "other"
        root.mkdir()
        (root / "main.json").write_bytes(b"changed")
        self.assertEqual(journal.resume(self.store, root, self.current)["changed"], {"main": "content"})
        data = self.data | {"effects": {"publish": {"status": "confirmed", "receipt": "ref-01"}}}
        self.assertEqual(journal.checkpoint(self.store, ASSETS, self.current, data, 2, expected=2), 3)
        self.assertEqual(json.loads(self.cli("resume", "--expected", "3").stdout)["generation"], 3)
        self.assertEqual(self.originals(), self.before)

    def test_rollback_seals_new_store_and_keeps_legacy_readable(self):
        self.adopt()
        token = self.run_cli("rollback")["token"]
        self.assertEqual(self.run_cli("rollback", token)["status"], "rolled_back")
        self.assertEqual(self.originals(), self.before)
        self.assertEqual(journal.resume(self.old, ASSETS, self.current, expected=2)["status"],
                         "legacy_expected")
        self.assertEqual(len(list(self.folder.glob("*.json"))), 2)
        self.assertEqual(len(list(self.receipts.glob("*.json"))), 2)
        for action, args in (("resume", []), ("checkpoint", ["--base", "2"])):
            p = self.cli(action, *args, "--expected", "2")
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertEqual(json.loads(p.stderr)["status"], "rolled_back")
        self.run_cli("rollback", token, code=3)

    def test_rollback_cannot_discard_a_new_generation(self):
        self.adopt()
        token = self.run_cli("rollback")["token"]
        self.save(2, effects={"publish": {"status": "confirmed", "receipt": "ref-01"}})
        before = self.files()
        self.run_cli("rollback", token, code=3)
        self.run_cli("rollback", expected=3, code=3)
        self.assertEqual(self.files(), before)

    def test_effect_history_and_earlier_permissions_checked_before_adoption(self):
        for changes in ({"effects": {"lost": {"status": "pending"}}},
                        {"effects": {"publish": {"status": "confirmed", "receipt": "other"}}},
                        {"sources": self.current["sources"] | {"fee": dict(path="x", revision="v1")}}):
            with self.subTest(change=next(iter(changes))):
                self.write(1, **changes)
                self.run_cli(code=3)
                self.assertFalse(self.store.exists())

    def test_missing_or_modified_adoption_manifest_blocks_read_write_and_rollback(self):
        self.adopt()
        claim = self.store / ".adoption"
        claim.write_bytes(b'{}')
        for _ in range(2):
            self.assertEqual(self.cli("resume").returncode, 3)
            self.assertEqual(self.cli("checkpoint", "--base", "2").returncode, 3)
            self.run_cli("rollback", code=3)
            claim.unlink(missing_ok=True)

    def test_pending_external_action_survives_with_no_automatic_next_read(self):
        self.write(2, effects={"publish": {"status": "pending"}})
        self.before = self.originals()
        self.adopt()
        plan = journal.resume(self.store, ASSETS, self.current, expected=2)
        self.assertEqual(plan["effects"], {"publish": "verify_only"})
        self.assertIsNone(plan["next_read"])

    def test_racing_adoptions_cannot_replace_an_existing_store(self):
        args = self.command(token=self.run_cli()["token"])
        children = [subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    for _ in range(2)]
        results = [p.communicate(timeout=20) for p in children]
        self.assertEqual(sorted(p.returncode for p in children), [0, 3], results)
        self.assertEqual(self.originals(), self.before)
        self.assertEqual(journal.resume(self.store, ASSETS, self.current)["generation"], 2)

    def test_interrupted_after_first_receipt_never_exposes_a_partial_history(self):
        cmd = self.command(token=self.run_cli()["token"])
        child = """
import os, runpy, sys
link = os.link
def interrupt(tmp, dst):
    link(tmp, dst)
    if '.receipts' in str(dst):
        os._exit(75)
os.link = interrupt
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        p = subprocess.run(cmd[:3] + ["-c", child] + cmd[3:], capture_output=True, timeout=15)
        self.assertEqual(p.returncode, 75, p.stderr)
        self.assertEqual(p.stdout, b"")
        self.assertEqual(self.originals(), self.before)
        self.assertEqual(self.cli("resume").returncode, 3)
        self.assertEqual(self.cli("checkpoint", "--base", "1").returncode, 3)
        self.run_cli(code=3)
        self.run_cli("rollback", code=3)

    def test_source_change_during_copy_prevents_publication(self):
        token = self.run_cli()["token"]
        original = journal._publish

        def publish(path, record):
            original(path, record)
            if Path(path).parent == self.receipts and path.name == "00000002.json":
                self.write(3)

        with patch.object(journal, "_publish", publish), self.assertRaises(journal.StateConflict):
            journal.migrate("adopt", self.old, self.store, self.current, 2, token)
        self.assertTrue(self.store.exists())
        self.assertEqual(self.cli("resume").returncode, 3)

    def test_replacement_with_valid_pair_from_another_import_is_rejected(self):
        self.adopt()
        self.write(2, effects={"publish": {"status": "pending"}})
        other = self.work / "other"
        plan = journal.migrate("adopt", self.old, other, self.current, 2)
        journal.migrate("adopt", self.old, other, self.current, 2, plan["token"])
        for parent in (self.folder, self.receipts):
            path = parent / "00000002.json"
            path.write_bytes((other / path.relative_to(self.store)).read_bytes())
        for command, args in (("resume", []), ("checkpoint", ["--base", "2"])):
            p = self.cli(command, *args, "--expected", "2")
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertEqual(p.stdout, "")

    def test_rollback_preserves_evidence_of_an_interrupted_new_save(self):
        self.adopt()
        token = self.run_cli("rollback")["token"]
        (self.folder / ".pending-write.tmp").write_bytes(b"incomplete")
        before = self.files()
        self.run_cli("rollback", token, code=3)
        self.assertEqual(self.files(), before)

    def test_legacy_directory_alias_cannot_be_the_parent_of_the_new_store(self):
        alias = self.work / "Legacy"
        self.old.rename(self.work / "legacy")
        self.old = self.work / "legacy"
        # On a case-sensitive host use the real parent to cover the same invariant.
        if not alias.exists():
            alias = self.old
        with self.assertRaises(ValueError):
            journal.migrate("adopt", self.old, alias / "new", self.current, 2)
        self.assertFalse((self.old / "new").exists())

    def test_only_v1_shapes_can_be_adopted(self):
        # v1 required textual next, even for a completed task.
        self.write(2, reason="complete", next=None, effects={"publish": {"status": "pending"}})
        self.run_cli(code=3)
        self.assertFalse(self.store.exists())

    def test_preview_names_the_task_and_does_not_copy_unrelated_material(self):
        unrelated = self.old / "unrelated"
        unrelated.mkdir()
        (unrelated / "local.txt").write_bytes(b"private")
        self.before = self.originals()
        p = self.run_cli()
        self.assertEqual((p["project"], p["task"]), ("demo-bill", "total-01"))
        self.assertNotIn("sources", p)
        self.adopt()
        self.assertFalse((self.store / "unrelated").exists())
        other = self.current | {"task": "different"}
        before = self.files()
        with self.assertRaises(journal.StateConflict):
            journal.checkpoint(self.store, ASSETS, other, self.data, 0)
        self.assertEqual(self.files(), before)

    def test_busy_marker_prevents_seal_until_rechecked(self):
        self.adopt()
        token = self.run_cli("rollback")["token"]
        cmd = self.command("rollback", token)
        before = self.files()
        if sys.platform == "win32":
            # A separate process attempts to rename the marker while it is open.
            with (self.folder.parent / ".receipt-mode").open("rb"):
                result = subprocess.run(cmd, capture_output=True, timeout=15)
        else:
            # POSIX permits that rename. Inject the equivalent failure at the CLI boundary.
            child = """
import os, runpy, sys
rename = os.rename
def busy(src, dst, *args, **kwargs):
    if str(dst).endswith('.rolled-back'):
        raise PermissionError(13, 'busy marker')
    return rename(src, dst, *args, **kwargs)
os.rename = busy
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
            result = subprocess.run(cmd[:3] + ["-c", child] + cmd[3:], capture_output=True, timeout=15)
            self.assertIn(b"busy marker", result.stderr)
        self.assertEqual((result.returncode, result.stdout), (2, b""), result.stderr)
        self.assertEqual(self.files(), before)
        self.assertEqual(self.originals(), self.before)
        self.assertEqual(json.loads(self.cli("resume", "--expected", "2").stdout)["status"], "verified")
        self.assertEqual(self.run_cli("rollback")["token"], token)
        self.assertEqual(self.run_cli("rollback", token)["status"], "rolled_back")
        self.assertEqual(self.originals(), self.before)

    def test_rollback_crash_before_and_after_seal_has_unambiguous_outcome(self):
        self.adopt()
        cmd = self.command("rollback", self.run_cli("rollback")["token"])
        child = """
import os, runpy, sys
when = sys.argv.pop(1)
rename = os.rename
def stop(src, dst, *args, **kwargs):
    if str(dst).endswith('.rolled-back'):
        if when == 'after':
            rename(src, dst, *args, **kwargs)
        os._exit(75)
    return rename(src, dst, *args, **kwargs)
os.rename = stop
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        for when, expected in (("before", 0), ("after", 3)):
            p = subprocess.run(cmd[:3] + ["-c", child, when] + cmd[3:], capture_output=True, timeout=15)
            self.assertEqual((p.returncode, p.stdout), (75, b""), p.stderr)
            self.assertEqual(self.cli("resume", "--expected", "2").returncode, expected)
            self.assertEqual(self.originals(), self.before)
