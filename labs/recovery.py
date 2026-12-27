"""Run the synthetic audit across actual process boundaries, without any API."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from .billing import SOURCES, decide
from .tools import OVERRIDES, ROOT, read

PROJECT = ROOT.parent
sys.path.insert(0, str(PROJECT / "skills/agent-context-planner/scripts"))
import continuity as journal


def manifest(case):
    sources = {}
    for key in SOURCES:
        replaced = key == OVERRIDES.get(case)
        sources[key] = {"path": f"variants/{case}.json" if replaced else f"audit/{key}.json",
                        "revision": "v2" if replaced else "v1"}
    return dict(project="teaching", task="audit", goal="只读复核同批每成功任务成本",
                sources=sources, read=list(SOURCES))


def execute(store, case="audit", budget=8):
    """One budget unit per extraction. Keep the last unit for the handover."""
    if budget < 1 or case not in ("audit", *OVERRIDES):
        raise ValueError("预算至少为 1，案例必须来自内置账单")
    current = manifest(case)
    plan = journal.resume(store, ROOT, current, allow_empty=True)
    if plan is not None:
        if plan["effects"] or plan["blocked"]:
            raise ValueError("教学任务不应有外部操作或不可读来源，请先核实状态")
        base, facts, changed = plan["generation"], plan["reusable"], plan["changed"]
    else:
        base, facts, changed = 0, {}, {}
    retained = list(facts)
    queue = [key for key in SOURCES if key not in facts]
    processed = []

    def commit(reason):
        remaining = [key for key in SOURCES if key not in facts]
        data = {"facts": facts, "effects": {}, "reason": reason, "questions": [],
                "next": "核对 " + remaining[0] if remaining else "依四份已核记录复算并检查分母"}
        return journal.checkpoint(store, ROOT, current, data, base)

    if queue and budget == 1:
        base = commit("quota")
    for key in queue[:budget-1]:
        source = current["sources"][key]
        digest = journal.fingerprint(ROOT, source["path"])
        receipt, cells = read(case, key, len(processed)+1, retry=False,
                              compact=True, position="middle")
        if receipt["revision"] != source["revision"]:
            raise ValueError("版本不符，请复核实验清单")
        facts[key] = {"note": json.dumps(cells[0]["rows"], separators=(",", ":")),
                      "sha256": digest}
        processed.append(key)
        if len(facts) == len(SOURCES):
            reason = "complete"  # Collection finished. A substantive conflict can still remain.
        else:
            reason = "quota" if len(processed) == budget-1 else "milestone"
        base = commit(reason)

    remaining = [key for key in SOURCES if key not in facts]
    result = dict(state="paused", generation=base, retained=retained, changed=changed,
                  processed=processed, pending=remaining, case=case)
    if not remaining:
        records = {k: {"revision": current["sources"][k]["revision"],
                       "rows": json.loads(facts[k]["note"])} for k in SOURCES}
        result["answer"] = decide(records)
        result["state"] = "complete" if result["answer"]["status"] == "ok" else "needs_review"
    return result


def _interrupted_child(store):
    """Test fault injected inside the demo child, never the caller's process."""
    import os
    from unittest.mock import patch
    link = os.link

    def interrupt_third(src, dest):
        if Path(dest).name == "00000003.json":
            os._exit(75)  # After file flush and before the atomic publication.
        return link(src, dest)

    with patch.object(os, "link", interrupt_third):
        execute(Path(store))


def demo():
    with tempfile.TemporaryDirectory(prefix="m2-") as temp:
        scratch = Path(temp).resolve()

        def run_child(key, *extra):
            proc = subprocess.run([sys.executable, "-X", "utf8", "-B", "-m", "labs.recovery", "run", "--store",
                                   str(scratch / key), "--json", *extra],
                                  cwd=PROJECT, capture_output=True, encoding="utf-8", timeout=20)
            if proc.returncode:
                raise RuntimeError(proc.stderr)
            return json.loads(proc.stdout)

        first = run_child("planned", "--budget", "3")
        resumed = run_child("planned")
        changed = run_child("planned", "--case", "better")
        crash = scratch / "abrupt"
        proc = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c",
                               "from labs.recovery import _interrupted_child; import sys; "
                               "_interrupted_child(sys.argv[1])", str(crash)], cwd=PROJECT, timeout=20)
        folder = journal._directory(crash, manifest("audit"))
        interrupted = {"committed": len(list(folder.glob("*.json"))),
                       "unpublished": len(list(folder.glob(".pending-*.tmp")))}
        if proc.returncode != 75 or interrupted != {"committed": 2, "unpublished": 1}:
            raise RuntimeError("未能复现指定中断位置")
        recovered = run_child("abrupt")
        if (first["pending"] != ["retrieval", "outcomes"] or recovered != resumed
                or resumed["processed"] != first["pending"] or changed["processed"] != ["main"]
                or resumed["answer"]["per_success"] != {"A": 100, "B": 120}
                or changed["answer"]["per_success"]["B"] != 87.5):
            raise RuntimeError("恢复结果偏离独立手算值或重复提取范围不符")
        return dict(paused=first, resumed=resumed, changed=changed,
                    crash_exit=proc.returncode, interrupted=interrupted, recovered=recovered)


def describe(record):
    def names(key):
        return ", ".join(record[key]) or "—"

    print(f"  第 {record['generation']} 代 · {record['state']}   复用 {names('retained')}"
          f"   本轮提取 {names('processed')}   尚缺 {names('pending')}")
    if "answer" in record:
        answer = record["answer"]
        if "per_success" in answer:
            costs = answer["per_success"]
            print(f"  每成功任务成本 A {costs['A']:g}，B {costs['B']:g}。B 成功率下降，不推荐 B。")
        else:
            print("  暂停比较", answer["status"])


def main():
    parser = argparse.ArgumentParser(description="跨进程恢复实验，预算为教学单位")
    sub = parser.add_subparsers(dest="mode")
    show = sub.add_parser("demo", help="创建临时任务并在子进程复现两类中断")
    run = sub.add_parser("run", help="仅在指定的本地教学目录中持续保存")
    run.add_argument("--store", type=Path, required=True)
    run.add_argument("--case", choices=["audit", *OVERRIDES], default="audit")
    run.add_argument("--budget", type=int, default=8, help="每份资料消耗 1 单位，另预留 1 单位")
    for cmd in (run, show):
        cmd.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.mode == "run":
            data = execute(args.store, args.case, args.budget)
        else:
            data = demo()
    except journal.StateConflict as exc:
        print(json.dumps(exc.report), file=sys.stderr)
        raise SystemExit(3) from None
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    if args.mode and args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif args.mode == "run":
        describe(data)
    else:
        print("01  主动暂停 · 三个教学单位，留一个用于交接")
        describe(data["paused"])
        print("02  新进程按原口径继续")
        describe(data["resumed"])
        print("03  另一组在第三次提交前强制退出 · 只认两份已提交的快照")
        describe(data["recovered"])
        print("04  主调用账单更新 · 仅重新提取 main")
        describe(data["changed"])
        print("PASS  复用前会读取文件核对指纹。演示未查询真实额度。")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
