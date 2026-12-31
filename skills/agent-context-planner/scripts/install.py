"""Install one project Skill or inspect explicitly selected Skill roots read-only."""
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import tempfile


SOURCE = Path(__file__).absolute().parents[1]
# Only these release files are read. A working copy may include private notes.
FILES = """
LICENSE
SKILL.md
agents/openai.yaml
assets/audit.json
assets/candidate.json
assets/design.md
assets/recovery/checkpoint.json
assets/recovery/current.json
assets/recovery/fee.json
assets/recovery/main.json
assets/short.md
assets/simple.json
assets/trials.json
references/brief.md
references/context.md
references/design.md
references/evaluation.md
references/guide.en.md
references/handoff-m3.md
references/handoff.md
references/install.md
references/install.zh-CN.md
references/knowledge.md
references/reorient.md
references/resume-card.md
references/workflow.md
references/workspace.md
scripts/candidate.py
scripts/card_recovery.py
scripts/continuity.py
scripts/evaluate.py
scripts/handoff.py
scripts/install.py
scripts/partition_graph.py
scripts/planner.py
scripts/reorient.py
scripts/resume_card.py
scripts/save_advice.py
scripts/workflow.py
scripts/workflow_graph.py
scripts/workspace.py
""".split()
ENTRY = "SKILL.md"


def no_link(path):
    if path.is_symlink() or path.is_junction():
        raise ValueError("Linked entries are unsupported. 请使用普通目录与文件。")
    if os.name == "nt":
        try:
            attributes = path.lstat().st_file_attributes
        except FileNotFoundError:
            return path
        if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Reparse point. 请使用本地普通目录。")
    return path


def real_directory(path):
    path = path.absolute()
    if ".." in path.parts:
        raise ValueError("Use a direct directory path. 请直接指定目录。")
    for part in reversed(path.parents):
        no_link(part)
    if not no_link(path).is_dir():
        raise ValueError("Choose an existing directory. 请指定已有目录。")
    return path


def child(base, name):
    path = base
    for part in Path(name).parts:
        path = no_link(path / part)
    return path


def plain_bytes(file):
    before = file.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Expected a single regular file. 文件类型或链接数量异常。")
    with file.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise ValueError("File replaced. 文件已被替换。")
        data = stream.read()
    after = file.lstat()
    if (not os.path.samestat(before, after) or after.st_nlink != 1 or
            before.st_size != len(data) or after.st_size != len(data) or
            before.st_mtime_ns != after.st_mtime_ns or before.st_ctime_ns != after.st_ctime_ns):
        raise ValueError("File changed during inspection. 检查时文件发生变化。")
    return data


def payload(directory):
    directory = real_directory(directory)
    return {rel: plain_bytes(child(directory, rel)) for rel in FILES}


def tree_digest(files):
    hashes = {rel: sha256(data).hexdigest() for rel, data in files.items()}
    canonical = json.dumps(hashes, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(canonical.encode("utf-8")).hexdigest()


def exact_copy(directory, expected):
    # Verify all names, including empty extra directories, before reading files.
    directory = real_directory(directory)
    children = {}
    for rel in expected:
        path = Path(rel)
        while path.name:
            children.setdefault(path.parent, set()).add(path.name)
            path = path.parent
    for parent, names in children.items():
        if {item.name for item in child(directory, parent).iterdir()} != names:
            return False
    return all(plain_bytes(child(directory, rel)) == data for rel, data in expected.items())


def inspect_roots(roots, digest):
    # Root numbers record caller order only. Never list the parent, search other
    # locations or interpret these results as the host's discovery precedence.
    try:
        expected = payload(SOURCE)
    except (OSError, ValueError, RuntimeError):
        return {"error": "source_unavailable"}, 2
    if digest is not None and digest != tree_digest(expected):
        return {"error": "digest_mismatch"}, 2

    rows, seen = [], {}
    for number, value in enumerate(roots, 1):
        row = {"root": number, "status": "blocked", "same_as": None}
        rows.append(row)
        try:
            root = real_directory(Path(value))
            dest = no_link(root / "agent-context-planner")
            try:
                info = dest.lstat()
            except FileNotFoundError:
                info = real_directory(root).lstat()
                dest = None
            if not stat.S_ISDIR(info.st_mode) or not info.st_ino:
                continue
            key = (dest is None, info.st_dev, info.st_ino)
            if key in seen:
                first = seen[key]
                row.update(status=first["status"], same_as=first["root"])
                continue
            if dest is None:
                row["status"] = "absent"
            else:
                match = exact_copy(dest, expected)
                if not os.path.samestat(info, real_directory(dest).lstat()):
                    continue
                row["status"] = "match" if match else "different"
            seen[key] = row
        except (OSError, ValueError, RuntimeError):
            # Never include a path or an OS error in this report.
            continue
    copies = sum(item["status"] in ("match", "different") for item in seen.values())
    blocked = any(item["status"] == "blocked" for item in rows)
    return {"roots": rows, "copies": copies, "multiple": copies > 1}, 2 if blocked else 0


def install(dest, expected):
    # The exclusive directory claims the installation. Leave any interruption
    # evidence for review. Never replace an existing or incomplete installation.
    dest.mkdir(parents=True, exist_ok=False)
    identity = real_directory(dest).stat()
    for rel, data in expected.items():
        if rel == ENTRY:
            continue
        out = child(dest, rel)
        out.parent.mkdir(exist_ok=True, parents=True)
        if not os.path.samestat(real_directory(dest).stat(), identity):
            raise ValueError("Destination changed. 目标目录发生变化。")
        with child(dest, rel).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())

    # Only publish a complete, verified payload. A crash immediately after the
    # exclusive link can leave a second name. --check must report this residue.
    fd, pending = tempfile.mkstemp(prefix=".entry-", suffix=".tmp", dir=real_directory(dest))
    pending = Path(pending)
    owned = os.fstat(fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(expected[ENTRY])
            stream.flush()
            os.fsync(stream.fileno())
        staged = dict(expected)
        staged[pending.name] = staged.pop(ENTRY)
        if (not exact_copy(dest, staged) or payload(SOURCE) != expected or
                not os.path.samestat(real_directory(dest).stat(), identity) or
                not os.path.samestat(pending.lstat(), owned)):
            raise ValueError("Changed before activation. 请检查源包和暂存目录。")
        os.link(pending, child(dest, ENTRY))
    finally:
        if (os.path.samestat(real_directory(dest).stat(), identity) and
                os.path.samestat(pending.lstat(), owned)):
            pending.unlink()
    if not exact_copy(dest, expected):
        raise ValueError("Installation incomplete. 请检查目标目录。")


def run(project, apply, check, digest=None):
    project = real_directory(project.expanduser()).resolve(strict=True)
    home = Path.home().resolve()
    if project == project.parent or project == home or (home.exists() and home.samefile(project)):
        raise ValueError("Refusing user-wide or root install. 本工具只用于项目级安装。")
    dest = child(project, ".agents/skills/agent-context-planner")
    expected = payload(SOURCE)
    actual = tree_digest(expected)
    if digest is not None and digest != actual:
        raise ValueError("Unexpected Skill tree digest. 文件树摘要不符。")
    if check:
        if not exact_copy(dest, expected):
            raise ValueError("Files differ. 文件不一致，请先检查本地改动。")
        print("VERIFIED", len(expected), dest, "SHA256", actual)
        return
    if dest.exists():
        raise ValueError("Target exists. 保留已有版本，先从源包运行 --check。")
    if not apply:
        print("PREVIEW", len(expected), "files,", sum(map(len, expected.values())),
              "bytes", dest, "SHA256", actual)
        return
    install(dest, expected)
    print("INSTALLED", len(expected), dest, "SHA256", actual)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    flags = [option.split("=", 1)[0] for option in sys.argv[1:] if option.startswith("--")]

    class Parser(argparse.ArgumentParser):
        def error(self, message):
            if "--inspect-root" in flags:
                print(json.dumps({"error": "invalid_arguments"}))
                self.exit(2)
            super().error(message)

    cli = Parser(description=__doc__, allow_abbrev=False)
    scope = cli.add_mutually_exclusive_group(required=True)
    scope.add_argument("--project", type=Path)
    scope.add_argument("--inspect-root", action="append", metavar="DIR",
                       help="Read only the fixed Skill under an existing directory. Repeat up to 8 times.")
    cli.add_argument("--digest", help="Independently retained lowercase SHA-256 of the Skill file tree")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    single = [flag for flag in flags if flag != "--inspect-root"]
    if len(set(single)) != len(single):
        cli.error("Duplicate argument. 参数重复。")
    options = cli.parse_args()
    if options.inspect_root:
        if options.apply or options.check or len(options.inspect_root) > 8 or not all(options.inspect_root):
            cli.error("Choose one to eight explicit roots without install flags.")
        report, status = inspect_roots(options.inspect_root, options.digest)
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(status)
    try:
        run(options.project, options.apply, options.check, options.digest)
    except (OSError, ValueError, RuntimeError) as error:
        cli.error(str(error))
