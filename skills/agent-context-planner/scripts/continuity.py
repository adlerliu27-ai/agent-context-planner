"""Local checkpoint log. Facts are user-checked notes, never executable instructions."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile

CURRENT = {"project", "task", "goal", "read", "sources"}
EXTRA = {"facts", "effects", "questions", "next", "reason"}
REASONS = ("milestone", "quota", "handoff", "before_effect", "after_effect", "complete")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    need(isinstance(value, str) and value.strip() and value.isprintable()
         and len(value) <= 500, "请使用不超过 500 字符的非空单行文本")


def identifier(value):
    need(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value),
         "标识符请使用 1 至 64 个英文字母、数字、短横线或下划线，首位为字母或数字")


def validate(doc, *, saved=False):
    need(isinstance(doc, dict) and set(doc) == (CURRENT | EXTRA if saved else CURRENT),
         "检查任务说明的必填字段，请勿附带旧权限或额外数据")
    identifier(doc["project"])
    identifier(doc["task"])
    text(doc["goal"])
    sources = doc["sources"]
    need(isinstance(sources, dict) and len(sources) <= 100, "sources 应为最多 100 项的对象")
    for key, src in sources.items():
        identifier(key)
        need(isinstance(src, dict) and set(src) == {"path", "revision"}, "来源需要 path 和 revision")
        identifier(src["revision"])
        path = src["path"]
        text(path)
        parts = PurePosixPath(path).parts
        need(parts and not path.startswith("/") and ":" not in path and "\\" not in path
             and ".." not in parts and str(PurePosixPath(path)) == path, "证据必须是根目录内的相对路径")
    reads = doc["read"]
    need(isinstance(reads, list) and all(isinstance(k, str) and k in sources for k in reads)
         and len(set(reads)) == len(reads), "读取权限必须是已登记且不重复的 ID 数组")
    if not saved:
        return
    need(doc["reason"] in REASONS, "未知的保存原因")
    text(doc["next"])
    need(isinstance(doc["questions"], list) and len(doc["questions"]) <= 20, "最多保留 20 个问题")
    for line in doc["questions"]:
        text(line)
    facts = doc["facts"]
    need(isinstance(facts, dict) and facts.keys() <= set(reads), "事实超出当前可读范围")
    for fact in facts.values():
        need(isinstance(fact, dict) and set(fact) == {"sha256", "note"}, "事实需要 note 和 sha256")
        text(fact["note"])
        need(isinstance(fact["sha256"], str) and re.fullmatch("[a-f0-9]{64}", fact["sha256"]),
             "请提供核验时的 SHA-256")
    need(isinstance(doc["effects"], dict), "effects 应为操作 ID 到状态的映射")
    for op, effect in doc["effects"].items():
        identifier(op)
        if effect == {"status": "pending"}:
            continue
        need(isinstance(effect, dict) and set(effect) == {"status", "receipt"}
             and effect["status"] in ("confirmed", "not_executed"),
             "操作必须为 pending 或带核验回执的 confirmed / not_executed")
        identifier(effect["receipt"])


def fingerprint(root, rel):
    """Only called with a path from the caller's current read allowlist."""
    root = Path(root).resolve(strict=True)
    path = root
    for part in PurePosixPath(rel).parts:
        path = path / part
        need(not path.is_symlink(), "证据路径不接受符号链接")
    need(path.is_relative_to(root) and path.is_file(), "证据文件不存在或不是普通文件")
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _pairs(items):
    obj = dict(items)
    need(len(items) == len(obj), "JSON 有重复字段")
    return obj


def read_doc(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_pairs)


def _directory(store, doc):
    path = Path(store).absolute()
    for part in ("", doc["project"], doc["task"], "checkpoints"):
        path = path / part
        need(not path.is_symlink(), "状态目录不接受符号链接")
    return path


def _digest(doc):
    raw = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def _head(folder, task):
    """The highest committed generation is the only head. Never fall back silently."""
    if not folder.exists():
        return 0, None
    files = sorted(p for p in folder.iterdir() if p.suffix == ".json")
    if not files:
        return 0, None
    n = len(files)
    need(all(p.name == f"{i:08}.json" for i, p in enumerate(files, 1)), "检查点编号不连续，暂停恢复")
    last = files[-1]
    need(not last.is_symlink() and last.is_file(), "检查点路径异常")
    envelope = read_doc(last)
    need(isinstance(envelope, dict) and set(envelope) == {"generation", "snapshot", "checksum"}
         and type(envelope["generation"]) is int and envelope["generation"] == n,
         "检查点序号错误")
    doc = envelope["snapshot"]
    need(_digest([n, doc]) == envelope["checksum"], "检查点内容已损坏，拒绝使用")
    validate(doc, saved=True)
    need(all(doc[k] == task[k] for k in ("project", "task")), "检查点不属于当前任务")
    return n, doc


def _publish(folder, generation, doc):
    """Publish a complete snapshot by atomic create-if-absent, without a persistent lock."""
    final = folder / f"{generation:08}.json"
    envelope = {"generation": generation, "snapshot": doc, "checksum": _digest([generation, doc])}
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(envelope, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, final)
        except FileExistsError as exc:
            raise ValueError("其他写入者已先提交，先恢复最新一代") from exc
        if os.name == "posix":
            directory = os.open(folder, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        Path(tmp).unlink(missing_ok=True)


def checkpoint(store, root, current, data, base):
    validate(current)
    need(isinstance(data, dict) and set(data) == EXTRA, "交接材料禁止自带授权或路径清单")
    data = {**current, **data}
    validate(data, saved=True)
    folder = _directory(store, data)
    n, last = _head(folder, data)
    need(type(base) is int and n == base, "基线过期，请先恢复最新一代")
    if last:
        for op, original in last["effects"].items():
            new = data["effects"].get(op)
            need(new and (original["status"] == "pending" or original == new),
                 "不能遗失操作记录或回退已确认的操作")
    for key, fact in data["facts"].items():
        digest = fingerprint(root, data["sources"][key]["path"])
        need(digest == fact["sha256"], f"{key} 自核验后有变化，先复核再交接")
    _publish(folder, n + 1, data)
    return n + 1


def resume(store, root, current):
    """Plan only. Old paths, instructions and receipts never grant capabilities."""
    validate(current)
    n, old = _head(_directory(store, current), current)
    need(old is not None, "当前项目与任务没有已提交检查点")
    changed_goal = old["goal"] != current["goal"]
    reusable, changed, blocked, pending = {}, {}, {}, []
    for key, source in current["sources"].items():
        if key not in current["read"]:
            blocked[key] = "permission"
        elif key not in old["facts"]:
            pending.append(key)
        elif old["sources"][key] != source:
            changed[key] = "revision" if old["sources"][key]["path"] == source["path"] else "path"
        elif changed_goal:
            changed[key] = "goal"
        else:
            try:
                digest = fingerprint(root, source["path"])
            except (ValueError, OSError):
                blocked[key] = "unavailable"
                continue
            fact = old["facts"][key]
            if digest == fact["sha256"]:
                reusable[key] = fact
            else:
                changed[key] = "content"
    actions = {"confirmed": "skip", "pending": "verify_only",
               "not_executed": "new_authorization_required"}
    effects = {k: actions[v["status"]] for k, v in old["effects"].items()}
    unresolved = "verify_only" in effects.values()
    outstanding = [k for k in current["sources"] if k in changed or k in pending]
    stable = (not changed_goal and not changed and not blocked and not unresolved
              and old["sources"] == current["sources"] and old["read"] == current["read"])
    return {"generation": n, "reason": old["reason"], "goal_changed": changed_goal,
            "reusable": reusable, "changed": changed, "blocked": blocked,
            "pending": pending, "effects": effects,
            "next_read": None if unresolved or not outstanding else outstanding[0],
            "questions": old["questions"] if stable else [],
            "historical_hint": old["next"] if stable else None}


def main():
    parser = argparse.ArgumentParser(description="只读核对证据、保存本地检查点或生成恢复计划")
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("probe", "checkpoint", "resume"):
        sub = commands.add_parser(name)
        sub.add_argument("--root", required=True, type=Path, help="已授权的证据根目录")
        if name != "probe":
            sub.add_argument("--store", required=True, type=Path, help="私有本地状态目录")
        if name == "checkpoint":
            sub.add_argument("--input", required=True, type=Path)
            sub.add_argument("--base", required=True, type=int, help="已读取的代号，首次用 0")
        sub.add_argument("--current", required=True, type=Path, help="本次授权和证据清单")
    args = parser.parse_args()
    try:
        if args.action == "checkpoint":
            result = {"generation": checkpoint(args.store, args.root, read_doc(args.current),
                                               read_doc(args.input), args.base)}
        else:
            current = read_doc(args.current)
            validate(current)
            if args.action == "probe":
                result = {k: fingerprint(args.root, current["sources"][k]["path"]) for k in current["read"]}
            else:
                result = resume(args.store, args.root, current)
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(f"未能确认状态，请保留现场并复核。{exc}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
