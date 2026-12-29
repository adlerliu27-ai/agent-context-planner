"""Preview, copy or verify one project-scoped Skill using only the standard library."""
import argparse
import os
import tempfile
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1]
# No recursive copy. A working Skill may contain checkpoints or personal notes.
FILES = """
LICENSE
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
references/handoff.md
references/install.md
references/install.zh-CN.md
references/knowledge.md
scripts/candidate.py
scripts/continuity.py
scripts/evaluate.py
scripts/install.py
scripts/planner.py
scripts/reorient.py
references/reorient.md
scripts/resume_card.py
references/resume-card.md
SKILL.md
""".split()


def child(base, name):
    path = base
    for part in Path(name).parts:
        path = path / part
        if path.is_symlink() or path.is_junction():
            raise ValueError("Linked entries are unsupported. 请使用普通目录与文件。")
    return path


def payload(directory):
    files = {}
    for rel in FILES:
        file = child(directory, rel)
        if not file.is_file():
            raise ValueError(f"Missing file / 缺少文件 {rel}")
        files[rel] = file.read_bytes()
    return files


def exact_copy(directory, expected):
    if payload(directory) != expected:
        return False
    # Inspect names in known directories only. Do not follow extra local entries.
    children = {}
    for rel in expected:
        path = Path(rel)
        while path.name:
            children.setdefault(path.parent, set()).add(path.name)
            path = path.parent
    return all({item.name for item in child(directory, parent).iterdir()} == names
               for parent, names in children.items())


def run(project, apply, check):
    project = project.expanduser()
    if project.is_symlink() or project.is_junction() or not project.is_dir():
        raise ValueError("Choose an existing real project directory. 请指定已有项目目录。")
    project = project.resolve(strict=True)
    if project in (Path.home().resolve(), project.parent):
        raise ValueError("Refusing user-wide or root install. 本工具只用于项目级安装。")
    dest = child(project, ".agents/skills/agent-context-planner")
    expected = payload(SOURCE)
    if check:
        if not exact_copy(dest, expected):
            raise ValueError("Files differ. 文件不一致，请先检查本地改动。")
        print("VERIFIED", len(expected), dest)
        return
    if dest.exists():
        raise ValueError("Target exists. 保留已有版本，先从源包运行 --check。")
    if not apply:
        print("PREVIEW", len(expected), "files,", sum(map(len, expected.values())), "bytes", dest)
        return
    dest.mkdir(parents=True, exist_ok=False)
    # Publish the entry point last. A partial copy has no discoverable SKILL.md.
    for rel, data in expected.items():
        if rel == "SKILL.md":
            continue
        out = child(dest, rel)
        out.parent.mkdir(exist_ok=True, parents=True)
        with out.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    # A crash must never expose a truncated entry point. Work on an existing
    # local filesystem with hard links. Refuse replacement if another writer won.
    entry = child(dest, "SKILL.md")
    fd, pending = tempfile.mkstemp(prefix=".entry-", suffix=".tmp", dir=dest)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(expected["SKILL.md"])
            stream.flush()
            os.fsync(stream.fileno())
        os.link(pending, entry)
    finally:
        Path(pending).unlink(missing_ok=True)
    if not exact_copy(dest, expected):
        raise ValueError("Installation incomplete. 请检查目标目录。")
    print("INSTALLED", len(expected), dest)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", type=Path, required=True)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    options = cli.parse_args()
    try:
        run(options.project, options.apply, options.check)
    except (OSError, ValueError) as error:
        cli.error(str(error))
