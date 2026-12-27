"""Simulate handoffs in memory. No model, network or writes to case files."""
import argparse
from copy import deepcopy
import json
import sys

from . import tools
from .billing import SOURCES, decide

MODES = ("solo", "split", "overwrite", "replay", "stale", "collision", "denied")


def _deliveries(mode, collect):
    """Each worker keeps its own results until aggregation is authorized."""
    charges = collect("charges", SOURCES[:-1])
    outcomes = collect("outcomes", ("outcomes",))
    if mode == "denied":
        return
    if mode == "stale":
        charges["main"]["revision"] = "v0"  # Alter only the simulated message.
    yield "charges", charges
    if mode in ("replay", "collision"):
        repeated = deepcopy(charges)
        if mode == "collision":
            repeated["main"]["rows"][0]["B"] += 1
        yield "charges", repeated
    yield "outcomes", outcomes


def _merge(mode, collect, handoffs):
    ledger, committed = {}, {}
    for operation, findings in _deliveries(mode, collect):
        receipt = {"operation": operation, "findings": findings}
        handoffs.append(receipt)
        if operation in committed:
            current = committed[operation]
            if current == findings:
                receipt["status"] = "already_applied"
                continue
        else:
            current = collect("owner", findings)

        conflicts = [k for k in SOURCES if current.get(k) != findings.get(k)]
        if conflicts:
            receipt.update(status="conflict", checked={k: current.get(k) for k in conflicts})
            return {"status": "conflict", "issues": conflicts,
                    "evidence": {k: v["revision"] for k, v in ledger.items()}}

        if mode == "overwrite":
            # Both workers save complete snapshots based on the same empty state.
            ledger = findings.copy()
            receipt["status"] = "replaced"
        else:
            ledger.update(current)
            committed[operation] = current
            receipt["status"] = "merged"

    if mode == "denied":
        return {"status": "denied", "evidence": {}}
    return decide(ledger)


def run(mode):
    if mode not in MODES:
        raise ValueError("未知协作场景")
    reads, handoffs = [], []

    def collect(actor, sources):
        records = {}
        for source in sources:
            _, cells = tools.read("audit", source, len(reads) + 1,
                                  retry=False, compact=True, position="middle")
            records[source] = cells[0]
            reads.append({"actor": actor, "source": source})
        return records

    if mode == "solo":
        answer = decide(collect("solo", SOURCES))
    else:
        answer = _merge(mode, collect, handoffs)
    unique = {read["source"] for read in reads}
    metrics = {"reads": len(reads), "rereads": len(reads) - len(unique),
               "handoffs": len(handoffs)}
    return {"metrics": metrics, "reads": reads, "handoffs": handoffs, "answer": answer}


def main():
    parser = argparse.ArgumentParser(description="用四份合成账单演示交接与冲突")
    parser.add_argument("--json", action="store_true", help="逐次查看读取、交接内容和回执")
    args = parser.parse_args()
    scenarios = {mode: run(mode) for mode in MODES}
    if args.json:
        print(json.dumps({"simulation": "offline_rules", "scenarios": scenarios},
                         ensure_ascii=False, indent=2))
        return

    print("本地规则模拟 · 真实读取合成账单，未调用模型。重读包含在读取总数内。")
    for mode, trial in scenarios.items():
        counts, answer = trial["metrics"], trial["answer"]
        result = answer["status"]
        if "per_success" in answer:
            result += "  每成功任务 A {A:g} / B {B:g} 点".format(**answer["per_success"])
        elif "issues" in answer:
            result += "  " + ", ".join(answer["issues"])
        steps = " → ".join(r["status"] for r in trial["handoffs"])
        print(f"{mode:10} 读取 {counts['reads']}  重读 {counts['rereads']}  "
              f"交接 {counts['handoffs']}  {result}" + (f"  [{steps}]" if steps else ""))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
