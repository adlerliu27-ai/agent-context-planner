"""Local checkpoint log. Facts are user-checked notes, never executable instructions."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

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


# These names are interpreted as devices even with a normal file extension.
_DEVICE = re.compile(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]", re.I)


def _portable(name):
    need(not name.endswith((".", " ")) and not _DEVICE.fullmatch(name.split(".")[0].rstrip(" ")),
         "文件名或任务 ID 不得使用 Windows 保留设备名、尾点或尾空格")


def _relative_parts(path):
    text(path)
    parts = PurePosixPath(path).parts
    need(parts and not path.startswith("/") and ":" not in path and "\\" not in path
         and ".." not in parts and str(PurePosixPath(path)) == path,
         "证据必须是根目录内的相对路径，Windows 也请使用正斜杠 /")
    for part in parts:
        _portable(part)
    return parts


def validate(doc, *, saved=False):
    need(isinstance(doc, dict) and set(doc) == (CURRENT | EXTRA if saved else CURRENT),
         "检查任务说明的必填字段，请勿附带旧权限或额外数据")
    identifier(doc["project"])
    identifier(doc["task"])
    _portable(doc["project"])
    _portable(doc["task"])
    text(doc["goal"])
    sources = doc["sources"]
    need(isinstance(sources, dict) and len(sources) <= 100, "sources 应为最多 100 项的对象")
    for key, src in sources.items():
        identifier(key)
        need(isinstance(src, dict) and set(src) == {"path", "revision"}, "来源需要 path 和 revision")
        identifier(src["revision"])
        _relative_parts(src["path"])
    reads = doc["read"]
    need(isinstance(reads, list) and all(isinstance(k, str) and k in sources for k in reads)
         and len(set(reads)) == len(reads), "读取权限必须是已登记且不重复的 ID 数组")
    if not saved:
        return
    need(doc["reason"] in REASONS, "未知的保存原因")
    if doc["reason"] != "complete" or doc["next"] is not None:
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


class UnsafePath(ValueError):
    """A redirected path is invalid input, distinct from unavailable evidence."""


def _no_link(path):
    if path.is_symlink() or path.is_junction():
        raise UnsafePath("拒绝符号链接或 Windows 目录联接，请使用真实路径")
    return path


def _checked_base(path):
    path = Path(path).absolute()
    for parent in reversed(path.parents):
        _no_link(parent)
    return _no_link(path)


def fingerprint(root, rel):
    """Only called with a path from the caller's current read allowlist."""
    parts = _relative_parts(rel)
    root = _checked_base(root).resolve(strict=True)
    path = root
    for part in parts:
        path = _no_link(path / part)
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise UnsafePath("证据超出允许的根目录")
    need(resolved.is_file(), "证据文件不存在或不是普通文件")
    with resolved.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _pairs(items):
    obj = dict(items)
    need(len(items) == len(obj), "JSON 有重复字段")
    return obj


def read_doc(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_pairs)


def _state_dir(store, *parts):
    path = _checked_base(store)
    for part in parts:
        # Preserve exact historical IDs and refuse aliases before opening a journal.
        if path.is_dir():
            for child in path.iterdir():
                if child.name.casefold() == part.casefold() and child.name != part:
                    raise ValueError("状态目录大小写冲突，请使用原始拼写或独立的任务 ID")
        path = _no_link(path / part)
    return path


def _directory(store, doc):
    return _state_dir(store, doc["project"], doc["task"], "checkpoints")


def _receipt_dir(store, doc):
    return _state_dir(store, ".receipts", doc["project"], doc["task"])


def _digest(doc):
    raw = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


class StateConflict(ValueError):
    """Exit 3 reports metadata only. Never include unverified notes or paths."""

    def __init__(self, status, **counts):
        super().__init__(status)
        self.report = dict(status=status, recovery_allowed=False, **counts)


def _check_expected(expected, observed):
    if expected is None:
        return
    need(type(expected) is int and expected > 0, "请提供已独立确认的正整数代号")
    if observed != expected:
        raise StateConflict("generation_mismatch", expected_generation=expected,
                            observed_generation=observed)


def _files(folder):
    try:
        return sorted(p for p in folder.iterdir() if p.suffix.casefold() == ".json")
    except FileNotFoundError:
        return []


def _snapshot(path, task, generation):
    need(_no_link(path).is_file(), "检查点路径异常")
    raw = path.read_bytes()
    envelope = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    need(isinstance(envelope, dict) and set(envelope) == {"generation", "snapshot", "checksum"}
         and type(envelope["generation"]) is int and envelope["generation"] == generation,
         "检查点序号错误")
    doc = envelope["snapshot"]
    need(_digest([generation, doc]) == envelope["checksum"], "检查点内容已损坏，拒绝使用")
    validate(doc, saved=True)
    need(all(doc[k] == task[k] for k in ("project", "task")), "检查点不属于当前任务")
    return raw, envelope


def _receipt(task, envelope, previous):
    return dict(schema=1, project=task["project"], task=task["task"],
                generation=envelope["generation"], snapshot_checksum=envelope["checksum"],
                previous_receipt_checksum=previous)


def _verify_record(path, expected):
    """Canonical JSON comparison distinguishes booleans from integer fields."""
    _no_link(path)
    try:
        need(path.is_file(), "回执路径异常")
        need(_digest(read_doc(path)) == _digest(expected), "回执与快照不一致")
    except (OSError, ValueError, RecursionError) as exc:
        raise StateConflict("checksum_mismatch") from exc


def _adoption(folder, task):
    """An adopted store is dedicated to one task. Its mode marker commits the import."""
    if _no_link(folder.parent / ".rolled-back").exists():
        raise StateConflict("rolled_back")
    path = _no_link(folder.parents[2] / ".adoption")
    if not path.exists():
        return None
    try:
        need(path.is_file(), "invalid adoption")
        claim = read_doc(path)
        need(isinstance(claim, dict) and set(claim) ==
             {"schema", "project", "task", "generation", "origin", "history"}, "invalid adoption")
        need(type(claim["schema"]) is int and claim["schema"] == 1
             and type(claim["generation"]) is int and claim["generation"] > 0, "invalid adoption")
        need(all(claim[k] == task[k] for k in ("project", "task")), "wrong task")
    except (OSError, ValueError, RecursionError) as exc:
        raise StateConflict("adoption_conflict") from exc
    return claim


def _mode(claim):
    return {"schema": 2, "adoption": _digest(claim)} if claim else {"schema": 1}


def _head(folder, receipts, task, expected, *, writing=False, history=None):
    """Validate local metadata before hashing any evidence or exposing an old plan."""
    claim = _adoption(folder, task)
    files, records = _files(folder), _files(receipts)
    n = len(files)
    need(all(p.name == f"{i:08}.json" for i, p in enumerate(files, 1)), "检查点编号不连续，暂停恢复")
    _check_expected(expected, n)
    if len(records) > n:
        raise StateConflict("snapshot_missing", observed_generation=n)
    # A separate marker prevents even total loss of receipts from looking like v0.1.
    marker = _no_link(folder.parent / ".receipt-mode")
    marked = marker.exists()
    if claim and (not marked or n < claim["generation"]):
        raise StateConflict("adoption_incomplete")
    if marked:
        _verify_record(marker, _mode(claim))
    if not n:
        if marked:
            raise StateConflict("snapshot_missing", observed_generation=0)
        return 0, None, None
    # Reserve the receipt directory before the first snapshot. If that first
    # save dies before the marker, it must not look like a legacy task.
    legacy = not marked and not receipts.exists()
    if legacy:
        if writing or expected is None:
            raise StateConflict("legacy_unverified", observed_generation=n)
    elif not marked or [p.name for p in records] != [p.name for p in files]:
        raise StateConflict("receipt_missing", observed_generation=n)

    previous = None
    imported = []
    for i, path in enumerate(files, 1):
        raw, envelope = _snapshot(path, task, i)
        if history is not None:
            history.append((raw, envelope))
        if claim and i <= claim["generation"]:
            imported.append(hashlib.sha256(raw).hexdigest())
            if i == claim["generation"] and _digest(imported) != claim["history"]:
                raise StateConflict("imported_history_changed")
        if not legacy:
            record = _receipt(task, envelope, previous)
            _verify_record(records[i-1], record)
            previous = _digest(record)
    return n, envelope["snapshot"], previous


def _sync_dir(folder):
    if os.name == "posix":
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _mkdir(folder):
    """Sync newly created directory entries as well as the files inside."""
    if not folder.exists():
        _mkdir(folder.parent)
        folder.mkdir(mode=0o700, exist_ok=True)
        _sync_dir(folder.parent)


@contextmanager
def _task_lock(folder, *, writing):
    """Coordinate local POSIX peers across the two links. No persistent lock file."""
    if os.name == "nt" and writing and folder.parent.exists():
        # Serialize rollback with new commits. A byte beyond EOF leaves the claim intact.
        claim = _no_link(folder.parents[2] / ".adoption")
        if claim.is_file():
            import msvcrt
            with claim.open("r+b") as handle:
                handle.seek(1 << 20)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                yield True
            return
    if os.name != "posix" or not folder.parent.exists():
        yield False
        return
    import fcntl
    fd = os.open(folder.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
        yield True
    finally:
        os.close(fd)


def _publish(final, record):
    """Durable, exclusive publication of one JSON file. Never overwrite a peer."""
    _mkdir(final.parent)
    fd, tmp = tempfile.mkstemp(prefix=".pending-", suffix=".tmp", dir=final.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            if isinstance(record, bytes):
                handle.write(record)  # Never reserialize an imported snapshot.
            else:
                handle.write((json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, final)
        except FileExistsError as exc:
            raise ValueError("其他写入者已先提交，先恢复最新一代") from exc
        _sync_dir(final.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _verify_effects(data, last):
    if last:
        for op, original in last["effects"].items():
            new = data["effects"].get(op)
            need(new and (original["status"] == "pending" or original == new),
                 "不能遗失操作记录或回退已确认的操作")


def _verify_progress(root, data, last):
    _verify_effects(data, last)
    for key, fact in data["facts"].items():
        digest = fingerprint(root, data["sources"][key]["path"])
        need(digest == fact["sha256"], f"{key} 自核验后有变化，先复核再交接")


def effect_transition(data, last, backfill=None):
    """Validate a new write only. Never reinterpret an old snapshot as a new action."""
    _verify_effects(data, last)
    prior = last["effects"] if last else {}
    effects = data["effects"]
    added = effects.keys() - prior.keys()
    waiting = {key for key, item in prior.items() if item["status"] == "pending"}
    pending = {key for key, item in effects.items() if item["status"] == "pending"}
    resolved = waiting - pending
    why = data["reason"]
    if added and waiting:
        raise StateConflict("verify_prior_effect")
    if len(added) + len(resolved) > 1:
        raise StateConflict("one_effect_at_a_time")
    if added - pending:
        if backfill not in added:
            raise StateConflict("backfill_required")
    elif backfill is not None:
        raise StateConflict("unexpected_backfill")
    if (resolved or added - pending) and why != "after_effect":
        raise StateConflict("record_after_effect")
    if added & pending and why != "before_effect":
        raise StateConflict("record_before_effect")
    if why == "complete" and (pending or data["questions"]):
        raise StateConflict("unfinished")
    if why == "before_effect" and not pending:
        raise StateConflict("missing_pending_effect")
    if why == "after_effect" and not (resolved or added - pending):
        # An unchanged after_effect packet can be reused by the card entry point.
        if not last or data != last or list(data["sources"]) != list(last["sources"]):
            raise StateConflict("missing_outcome")
    if added - pending:
        action = "backfill"
    elif resolved:
        action = "record_outcome"
    elif added & pending:
        action = "before_effect"
    else:
        action = "checkpoint"
    return action, bool(pending)


def checkpoint(store, root, current, data, base, *, expected=None, backfill=None):
    validate(current)
    need(isinstance(data, dict) and set(data) == EXTRA, "交接材料禁止自带授权或路径清单")
    data = {**current, **data}
    validate(data, saved=True)
    folder, receipts = _directory(store, current), _receipt_dir(store, current)
    if not folder.parent.exists():
        if _adoption(folder, current):
            raise StateConflict("adoption_incomplete")
        # Do not recreate a deleted task that still has independent receipts.
        if _files(receipts) and not folder.parent.exists():
            raise StateConflict("snapshot_missing", observed_generation=0)
        _check_expected(expected, 0)
        need(type(base) is int and base == 0, "基线过期，请先恢复最新一代")
        effect_transition(data, None, backfill)
        _mkdir(folder.parent)
    with _task_lock(folder, writing=True):
        n, last, previous = _head(folder, receipts, current, expected, writing=True)
        need(type(base) is int and n == base, "基线过期，请先恢复最新一代")
        effect_transition(data, last, backfill)
        _verify_progress(root, data, last)
        generation = n + 1
        name = f"{generation:08}.json"
        envelope = dict(generation=generation, snapshot=data, checksum=_digest([generation, data]))
        record = _receipt(current, envelope, previous)
        _mkdir(receipts)
        _publish(folder / name, envelope)
        marker = folder.parent / ".receipt-mode"
        if n == 0:
            _publish(marker, {"schema": 1})
        _publish(receipts / name, record)
        # Only an independently readable pair and a durable mode marker count.
        _verify_record(marker, _mode(_adoption(folder, current)))
        _verify_record(folder / name, envelope)
        _verify_record(receipts / name, record)
        return generation


def resume(store, root, current, *, expected=None, allow_empty=False, include_scope=False, with_anchor=False,
           source_hashes=None):
    """Plan only. Old paths, instructions and receipts never grant capabilities."""
    validate(current)
    if source_hashes is not None:
        need(with_anchor and not allow_empty, "source hashes require a verified card")
    folder, receipts = _directory(store, current), _receipt_dir(store, current)
    with _task_lock(folder, writing=False) as locked:
        n, old, latest = _head(folder, receipts, current, expected)
        if old is None and allow_empty:
            return None
        need(old is not None, "当前项目与任务没有已提交检查点")
        if with_anchor and (not latest or expected is None):
            raise StateConflict("verified_generation_required")
        seen = {} if with_anchor else None
        plan = _plan(n, old, latest, root, current, seen=seen)
        if with_anchor:
            # Bind the verified receipt chain, the caller's current scope, and exact
            # file bytes, including yet-unread sources on that explicit allowlist.
            for key in current["read"]:
                if key not in seen:
                    try:
                        seen[key] = fingerprint(root, current["sources"][key]["path"])
                    except (OSError, ValueError) as error:
                        raise StateConflict("anchor_source_unavailable") from error
            # Bind caller-approved bytes to this exact read, including pending IDs.
            if source_hashes is not None and source_hashes != seen:
                raise StateConflict("source_binding_mismatch")
            plan["anchor"] = _digest(["reorient-1", latest, current, list(current["sources"]), seen])
        if include_scope:
            # Compare IDs inside the same verified read, without accessing removed data.
            plan["question_count"] = len(old["questions"])
            plan["scope_reduced"] = bool(old["sources"].keys() - current["sources"].keys()
                                         or set(old["read"]) - set(current["read"]))
        # Where there is no shared lock, reject a plan superseded during I/O.
        if not locked and _head(folder, receipts, current, expected) != (n, old, latest):
            raise StateConflict("concurrent_update")
        return plan


def _plan(n, old, latest, root, current, *, seen=None):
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
                if seen is not None:
                    seen[key] = digest
            except UnsafePath:
                raise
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
    plan = {"status": "verified" if latest else "legacy_expected",
            "generation": n, "reason": old["reason"], "goal_changed": changed_goal,
            "reusable": reusable, "changed": changed, "blocked": blocked,
            "pending": pending, "effects": effects,
            "next_read": None if unresolved or not outstanding else outstanding[0],
            "questions": old["questions"] if stable else [],
            "historical_hint": old["next"] if stable else None}
    if (changed_goal and not blocked and not unresolved and old["sources"] == current["sources"]
            and old["read"] == current["read"]):
        plan["saved_goal"] = old["goal"]
    return plan


def _legacy_history(legacy, current, expected):
    folder, receipts = _directory(legacy, current), _receipt_dir(legacy, current)
    history = []
    _, _, chain = _head(folder, receipts, current, expected, history=history)
    if chain is not None:
        raise StateConflict("not_legacy")
    if any(p.name.startswith(".pending-") for p in folder.iterdir()):
        raise StateConflict("legacy_incomplete")
    last = None
    for _, envelope in history:
        doc = envelope["snapshot"]
        if doc["next"] is None:  # Only v2 permits this on completed tasks.
            raise StateConflict("not_legacy")
        if (doc["goal"] != current["goal"] or not set(doc["read"]) <= set(current["read"])
                or not doc["sources"].items() <= current["sources"].items()):
            raise StateConflict("history_scope_changed")
        try:
            _verify_effects(doc, last)
        except ValueError as exc:
            raise StateConflict("effect_conflict") from exc
        last = doc
    return history


def _history_digest(history):
    return _digest([hashlib.sha256(raw).hexdigest() for raw, _ in history])


def _import_history(store, current, claim, history):
    # Reserve without replacing an existing directory, even if it is empty.
    try:
        store.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise StateConflict("destination_exists") from exc
    _sync_dir(store.parent)
    _publish(store / ".adoption", claim)
    folder, receipts = _directory(store, current), _receipt_dir(store, current)
    _mkdir(receipts)
    previous = None
    for raw, envelope in history:
        name = f'{envelope["generation"]:08}.json'
        record = _receipt(current, envelope, previous)
        _publish(folder / name, raw)
        _publish(receipts / name, record)
        previous = _digest(record)
        _verify_record(receipts / name, record)
        if _no_link(folder / name).read_bytes() != raw:
            raise StateConflict("copy_mismatch")


def _check_import(store, current, claim):
    folder, receipts = _directory(store, current), _receipt_dir(store, current)
    n, _, chain = _head(folder, receipts, current, None)
    if n > claim["generation"]:
        raise StateConflict("destination_advanced", observed_generation=n)
    if not chain or _adoption(folder, current) != claim:
        raise StateConflict("adoption_conflict")
    if any(p.name.startswith(".pending-") for d in (folder, receipts) for p in d.iterdir()):
        raise StateConflict("destination_incomplete")


def _contains(directory, path):
    # Different spellings can denote the same directory on a case-insensitive volume.
    return path.is_relative_to(directory) or any(directory.samefile(p) for p in path.parents)


def migrate(action, legacy, store, current, expected, apply=None):
    """Explicit single-task copy or seal. No evidence I/O or changes to the source."""
    validate(current)
    need(action in ("adopt", "rollback") and type(expected) is int and expected > 0,
         "请提供迁移操作及独立确认的代号")
    legacy = _checked_base(legacy).resolve(strict=True)
    target = _checked_base(store)
    need(target.name not in ("", ".", ".."), "请使用独立目录")
    _portable(target.name)
    store = target.parent.resolve(strict=True) / target.name
    need(legacy.is_dir() and store.parent.is_dir() and not _contains(legacy, store)
         and not (store.exists() and (legacy.samefile(store) or _contains(store, legacy))),
         "新旧目录不得相同或嵌套")
    if action == "adopt" and store.exists():
        raise StateConflict("destination_exists")
    if action == "rollback" and not store.is_dir():
        raise StateConflict("adoption_missing")

    history = _legacy_history(legacy, current, expected)
    claim = dict(schema=1, project=current["project"], task=current["task"], generation=expected,
                 origin=_digest(str(legacy)), history=_history_digest(history))
    # Bind approval to this operation, history, exact authorization and destination.
    token = _digest([action, claim, current, str(store)])
    folder = _directory(store, current)
    if action == "rollback":
        _check_import(store, current, claim)
    info = dict(action=action, generation=expected, project=current["project"], task=current["task"])
    if apply is None:
        return dict(info, status="preview", token=token)
    if apply != token:
        raise StateConflict("preview_changed")

    if action == "adopt":
        _import_history(store, current, claim, history)
    with _task_lock(folder, writing=True):
        if action == "rollback":
            _check_import(store, current, claim)
        # v1 writers don't take our lock. Require quiescence and recheck before commit.
        if _history_digest(_legacy_history(legacy, current, expected)) != claim["history"]:
            raise StateConflict("source_changed")
        marker = folder.parent / ".receipt-mode"
        if action == "adopt":
            _publish(marker, _mode(claim))
            _check_import(store, current, claim)
            return dict(info, status="adopted")
        # A sealed store retains every snapshot and receipt. No destructive downgrade.
        sealed = folder.parent / ".rolled-back"
        marker.rename(sealed)
        _sync_dir(folder.parent)
        _verify_record(sealed, _mode(claim))
        return dict(info, status="rolled_back")


def main():
    parser = argparse.ArgumentParser(description="只读核对证据、保存本地检查点或生成恢复计划")
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("probe", "checkpoint", "resume"):
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument("--root", required=True, type=Path, help="已授权的证据根目录")
        if name != "probe":
            sub.add_argument("--store", required=True, type=Path, help="私有本地状态目录")
            sub.add_argument("--expected", type=int, help="独立记录的最后确认代号，必须为正整数")
        if name == "checkpoint":
            sub.add_argument("--input", required=True, type=Path)
            sub.add_argument("--backfill", metavar="ID", action="append", help="One explicitly verified historical receipt")
            sub.add_argument("--base", required=True, type=int, help="已读取的代号，首次用 0")
        sub.add_argument("--current", required=True, type=Path, help="本次授权和证据清单")
    for name in ("adopt", "rollback"):
        sub = commands.add_parser(name, allow_abbrev=False, help="预览或确认单任务迁移 / 封存")
        sub.add_argument("--legacy", required=True, type=Path, help="只读 v0.1.0 目录")
        sub.add_argument("--store", required=True, type=Path, help="独立的新版任务目录")
        sub.add_argument("--current", required=True, type=Path, help="本轮授权清单")
        sub.add_argument("--expected", required=True, type=int, help="独立记录的正整数代号")
        sub.add_argument("--apply", metavar="TOKEN", help="显式确认本次预览，默认只读")
    args = parser.parse_args()
    if args.action == "checkpoint" and args.backfill and len(args.backfill) != 1:
        parser.error("Use --backfill once for one receipt")
    try:
        if args.action in ("adopt", "rollback"):
            result = migrate(args.action, args.legacy, args.store, read_doc(args.current),
                             args.expected, args.apply)
        elif args.action == "checkpoint":
            result = {"generation": checkpoint(args.store, args.root, read_doc(args.current),
                                               read_doc(args.input), args.base, expected=args.expected,
                                               backfill=args.backfill[0] if args.backfill else None)}
        else:
            current = read_doc(args.current)
            validate(current)
            if args.action == "probe":
                result = {k: fingerprint(args.root, current["sources"][k]["path"]) for k in current["read"]}
            else:
                result = resume(args.store, args.root, current, expected=args.expected)
    except StateConflict as exc:
        print(json.dumps(exc.report), file=sys.stderr)
        raise SystemExit(3) from None
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(f"未能确认状态，请保留现场并复核。{exc}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
