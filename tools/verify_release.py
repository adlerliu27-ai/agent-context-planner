"""Compare two release ZIPs against a local Git commit or a frozen directory."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import zipfile
import zlib
import sys

if sys.version_info < (3, 12):
    raise SystemExit('Python 3.12+ required')

PROJECT = "agent-context-by-example"
SKILL = "agent-context-planner"
PREFIX = "skills/" + SKILL + "/"


class Invalid(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid("invalid arguments")


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def digest(data):
    return sha256(data).hexdigest()


def describe(tree):
    serialized = json.dumps(tree, sort_keys=True, separators=(",", ":")).encode()
    return {"files": len(tree), "tree_sha256": digest(serialized)}


def validate(tree):
    require(tree, "empty tree")
    seen = {}
    for name in tree:
        parts = name.split("/")
        for i, part in enumerate(parts):
            require(part not in ("", ".", "..") and part.lower() != ".git" and
                    part.isascii() and part.isprintable() and part == part.rstrip(". ") and
                    not any(c in part for c in '\\:*?"<>|') and
                    not re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", part, re.I),
                    "unsafe path")
            path = "/".join(parts[:i + 1])
            kind = (path, i == len(parts) - 1)
            require(seen.setdefault(path.lower(), kind) == kind, "ambiguous paths")
    return tree


def skill_tree(tree):
    return {name[len(PREFIX):]: value for name, value in tree.items() if name.startswith(PREFIX)}


def check_path(path, directory=False):
    info = path.lstat()
    require(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            and (stat.S_ISDIR(info.st_mode) if directory else
                 stat.S_ISREG(info.st_mode) and info.st_nlink == 1), "unsafe input type")


def frozen_tree(root):
    tree = {}

    def visit(folder):
        check_path(folder, directory=True)
        for path in folder.iterdir():
            require(path.name.lower() != ".git", "use --repo for Git")
            if stat.S_ISDIR(path.lstat().st_mode):
                visit(path)
            else:
                check_path(path)
                tree[path.relative_to(root).as_posix()] = digest(path.read_bytes())

    visit(root)
    return validate(tree)


def git_tree(repo, commit, tag):
    require(commit and re.fullmatch("[0-9a-f]{40}", commit), "full commit ID required")
    check_path(repo, directory=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CEILING_DIRECTORIES=str(repo.resolve().parent))

    def git(*args, data=b""):
        result = subprocess.run(["git", "--no-replace-objects", *args], cwd=repo, env=env,
                                input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        require(result.returncode == 0, "local Git read failed")
        return result.stdout

    require(git("cat-file", "-t", commit).strip() == b"commit", "commit required")
    if tag is not None:
        require(re.fullmatch(r"v[0-9]+(?:\.[0-9]+){2}(?:-[a-z0-9.-]+)?", tag), "invalid tag")
        resolved = git("rev-parse", "--verify", "refs/tags/" + tag + "^{commit}").strip()
        require(resolved == commit.encode(), "tag differs from commit")
    blobs = {}
    for row in git("ls-tree", "--full-tree", "-r", "-z", commit).split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, kind, oid = header.split()
        require(kind == b"blob" and mode in (b"100644", b"100755"), "non-regular Git entry")
        path = name.decode("ascii")
        require(path not in blobs, "duplicate Git path")
        blobs[path] = oid
    validate(blobs)
    stream = io.BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid in blobs.values())))
    tree = {}
    for path, oid in blobs.items():
        actual, kind, size = stream.readline().split()
        require(actual == oid and kind == b"blob" and size.isdigit(), "unexpected Git object")
        raw = stream.read(int(size))
        require(len(raw) == int(size) and stream.read(1) == b"\n", "truncated Git object")
        tree[path] = digest(raw)
    require(not stream.read(1), "unexpected Git batch output")
    return tree


def archive(path, root):
    check_path(path)
    require(path.stat().st_size <= 20 * 1024 * 1024, "unexpected archive size")
    data = path.read_bytes()
    tree = {}
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        entries = package.infolist()
        require(0 < len(entries) <= 512 and sum(m.file_size for m in entries) <= 16 * 1024 * 1024,
                "unexpected member count or size")
        for member in entries:
            require(member.file_size <= 4 * 1024 * 1024 and
                    member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    "unexpected member size or encoding")
            require(member.orig_filename == member.filename and member.filename.startswith(root + "/"),
                    "unexpected ZIP path")
            name = member.filename[len(root) + 1:]
            require(name not in tree, "duplicate ZIP entry")
            require(not member.is_dir() and not member.flag_bits & 1 and
                    not member.external_attr & (stat.FILE_ATTRIBUTE_DIRECTORY | stat.FILE_ATTRIBUTE_REPARSE_POINT)
                    and stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG)
                    and not member.extra, "unexpected ZIP member type or metadata")
            tree[name] = digest(package.read(member))
    return validate(tree), digest(data)


def compare(expected, actual):
    return [{"path": path, "expected_sha256": expected.get(path), "actual_sha256": actual.get(path)}
            for path in sorted(expected.keys() | actual.keys()) if expected.get(path) != actual.get(path)]


def verify():
    parser = Parser(allow_abbrev=False, description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--repo", type=Path)
    source.add_argument("--source", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--tag")
    parser.add_argument("--project-zip", type=Path, required=True)
    parser.add_argument("--skill-zip", type=Path, required=True)
    args = parser.parse_args()
    if args.repo is None:
        require(args.commit is None and args.tag is None, "Git arguments require --repo")
        tree = frozen_tree(args.source)
        reference = {"kind": "directory"}
    else:
        tree = git_tree(args.repo, args.commit, args.tag)
        reference = {"kind": "git", "commit": args.commit, "tag": args.tag}
    expected = validate(skill_tree(tree))
    require("SKILL.md" in expected and len(tree) > len(expected), "incomplete reference")
    project, project_sha = archive(args.project_zip, PROJECT)
    skill, skill_sha = archive(args.skill_zip, SKILL)
    embedded = skill_tree(project)
    differences = {"project": compare(tree, project), "skill": compare(expected, skill),
                   "embedded_vs_skill": compare(embedded, skill)}
    return {"ok": not any(differences.values()), "differences": differences,
            "reference": dict(reference, **describe(tree), skill=describe(expected)),
            "project": dict(describe(project), zip_sha256=project_sha, skill=describe(embedded)),
            "skill": dict(describe(skill), zip_sha256=skill_sha)}


def main():
    try:
        report = verify()
        code = 0 if report["ok"] else 1
    except (Invalid, OSError, ValueError, zipfile.BadZipFile, EOFError, RuntimeError,
            zlib.error, OverflowError) as exc:
        report = {"ok": False, "error": str(exc) if isinstance(exc, Invalid) else "unreadable input"}
        code = 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
