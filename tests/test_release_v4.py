"""Offline release comparisons using a frozen fixture and two synthetic ZIPs."""
from hashlib import sha256
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

TOOL = Path(__file__).resolve().parents[1] / "tools" / "verify_release.py"
PREFIX = "skills/agent-context-planner/"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.base / "snapshot"
        self.project = self.base / "project.zip"
        self.skill = self.base / "skill.zip"
        self.members = {"SKILL.md": b"secret\r\n", "references/install.md": b"\x00\xff"}
        self.files = {"README.md": b"manual", **{PREFIX + k: v for k, v in self.members.items()}}
        for name, data in self.files.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.pack(self.project, self.files)
        self.pack(self.skill, self.members)

    def pack(self, target, files):
        root = "agent-context-planner/" if target == self.skill else "agent-context-by-example/"
        with zipfile.ZipFile(target, "w") as archive:
            for name, value in files.items():
                archive.writestr(root + name, value)

    def verify(self, code):
        proc = subprocess.run([sys.executable, "-I", "-X", "utf8", "-B", "-S", str(TOOL),
                               "--source", str(self.source), "--project-zip", str(self.project),
                               "--skill-zip", str(self.skill)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertNotIn(self.base.name, proc.stdout)
        self.assertNotIn("secret", proc.stdout)
        result = json.loads(proc.stdout)
        self.assertEqual(result["ok"], code == 0)
        return result

    def test_raw_bytes_and_tree_digest(self):
        report = self.verify(0)
        self.assertEqual(report["reference"]["files"], 3)
        hashes = {k: sha256(v).hexdigest() for k, v in self.members.items()}
        canonical = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(report["skill"]["tree_sha256"], sha256(canonical).hexdigest())
        self.assertEqual(report["project"]["zip_sha256"], sha256(self.project.read_bytes()).hexdigest())

    def test_matching_archives_can_both_drift(self):
        self.pack(self.project, dict(self.files, **{PREFIX + "SKILL.md": b"secret\n"}))
        self.pack(self.skill, dict(self.members, **{"SKILL.md": b"secret\n"}))
        diff = self.verify(1)["differences"]
        self.assertEqual(diff["embedded_vs_skill"], [])
        self.assertEqual([d["path"] for d in diff["project"]], [PREFIX + "SKILL.md"])
        self.assertEqual([d["path"] for d in diff["skill"]], ["SKILL.md"])
        self.assertNotEqual(diff["skill"][0]["actual_sha256"], diff["skill"][0]["expected_sha256"])

    def test_missing_extra_and_changed_paths(self):
        self.pack(self.skill, {"SKILL.md": b"changed", "other/install.md": b"extra"})
        diff = self.verify(1)["differences"]
        self.assertEqual(diff["project"], [])
        self.assertEqual(diff["skill"], diff["embedded_vs_skill"])
        by_path = {row["path"]: row for row in diff["skill"]}
        self.assertEqual(set(by_path), {"SKILL.md", "other/install.md", "references/install.md"})
        self.assertIsNone(by_path["other/install.md"]["expected_sha256"])
        self.assertIsNone(by_path["references/install.md"]["actual_sha256"])

    def test_reject_ambiguous_unsafe_or_empty_input(self):
        for path in ("SKILL.md", "skill.md", "../SKILL.md", "link", "references", "badXname"):
            with self.subTest(path=path):
                self.pack(self.skill, self.members)
                entry = zipfile.ZipInfo("agent-context-planner/" + path)
                if path == "link":
                    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                with zipfile.ZipFile(self.skill, "a") as archive, warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr(entry, b"bad")
                if path == "badXname":
                    # Inject the raw separator after writing. Windows normalizes it in ZipInfo.
                    self.skill.write_bytes(self.skill.read_bytes().replace(b"badXname", b"bad\\name"))
                self.verify(2)
        self.pack(self.skill, {})
        self.verify(2)
        self.pack(self.skill, self.members)
        self.source = self.base / "empty"
        self.source.mkdir()
        self.verify(2)


if __name__ == "__main__":
    unittest.main()
