"""Build or compare a pair of local release archives from a reviewed tree."""
import argparse
import ast
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import stat
import zipfile
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

ROOT = Path(__file__).resolve().parents[1]
PROJECT, SKILL = "agent-context-by-example", "agent-context-planner"
PREFIX = "skills/" + SKILL + "/"
VERSION = "v0.4.0"
MANIFEST = "distribution.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def collect(root):
    files = {}

    def visit(folder):
        for path in folder.iterdir():
            if folder == root and path.name == ".git":
                continue
            info = path.lstat()
            require(not path.is_symlink() and not path.is_junction() and
                    not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                    "linked entry")
            if stat.S_ISDIR(info.st_mode):
                visit(path)
                continue
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unexpected file type")
            name = path.relative_to(root).as_posix()
            require(name.isascii() and "\\" not in name and ":" not in name, "non-portable name")
            files[name] = path.read_bytes()

    visit(root)
    require(len({name.casefold() for name in files}) == len(files), "case collision")
    return files


def hashes(files):
    return {name: digest(data) for name, data in files.items()}


def describe(files):
    skill = {name[len(PREFIX):]: raw for name, raw in files.items() if name.startswith(PREFIX)}
    source = ast.parse(skill["scripts/install.py"])
    assignment, = [row for row in source.body if isinstance(row, ast.Assign) and
                   isinstance(row.targets[0], ast.Name) and row.targets[0].id == "FILES"]
    allowed = ast.literal_eval(assignment.value.func.value).split()
    require(len(allowed) == len(skill) == 41 and set(allowed) == set(skill), "installer list")
    require(files["LICENSE"] == skill["LICENSE"], "license mismatch")
    require(skill["agents/openai.yaml"].endswith(b"policy:\n  allow_implicit_invocation: false\n"),
            "invocation policy")
    canonical = json.dumps(hashes(skill), sort_keys=True, separators=(",", ":")).encode()
    manifest = dict(version=VERSION, files=hashes(files), skill_sha256=digest(canonical))
    return skill, manifest


def bundle(label, files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(files):
            item = zipfile.ZipInfo(label + "/" + name, date_time=(2026, 12, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(item, files[name])
    with zipfile.ZipFile(out) as check:
        require(len(check.namelist()) == len(files) and check.testzip() is None, "invalid ZIP")
        require(all(check.read(label + "/" + name) == raw for name, raw in files.items()), "readback")
    return out.getvalue()


def artifacts():
    files = collect(ROOT)
    raw = files.pop(MANIFEST)
    skill, manifest = describe(files)
    require(raw == (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(), "manifest drift")
    files[MANIFEST] = raw
    result = {f"{label}-{VERSION}.zip": bundle(label, payload)
              for label, payload in [(PROJECT, files), (SKILL, skill)]}
    result["SHA256SUMS.txt"] = "".join(f"{digest(raw)}  {name}\n" for name, raw in result.items()).encode()
    result["SKILL-TREE-SHA256.txt"] = (manifest["skill_sha256"] + "\n").encode()
    return result


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="compare existing output without writing")
    options = parser.parse_args()
    path = options.out.absolute()
    require(not path.is_symlink() and not path.is_junction(), "output link")
    path = path.resolve()
    require(not path.is_relative_to(ROOT), "use a separate output directory")
    result = artifacts()
    if not options.check:
        path.mkdir(exist_ok=True)
        require(not any(path.iterdir()), "use an empty directory")
        for name, raw in result.items():
            with (path / name).open("xb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
    require({f.name for f in path.iterdir()} == set(result) and collect(path) == result, "output mismatch")
    print(result["SHA256SUMS.txt"].decode(), end="")
    print("Skill SHA256", result["SKILL-TREE-SHA256.txt"].decode().strip())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, SyntaxError, OSError, KeyError, AttributeError) as exc:
        raise SystemExit("STOP " + str(exc))
