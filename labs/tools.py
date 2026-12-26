"""A deliberately narrow tool. No arbitrary paths, writes, model or network."""
import json
from pathlib import Path

from .billing import PLANS, SOURCES

ROOT = Path(__file__).resolve().parents[1] / "cases"
OVERRIDES = {"missing": "outcomes", "conflict": "outcomes",
             "zero": "outcomes", "better": "main"}
CASES = ("audit", *OVERRIDES, "retry")


def _load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read(case, source, call_id, *, retry, compact, position):
    """Return a receipt and atomic input lines. Only the history is optional."""
    if case not in CASES or source not in SOURCES:
        raise ValueError("只能读取本实验已登记的来源")
    path = (f"variants/{case}.json" if OVERRIDES.get(case) == source
            else f"audit/{source}.json")
    data = _load(path)
    rows = data["rows"]
    if data["id"] != source or not data["revision"] or not isinstance(rows, list):
        raise ValueError(f"来源异常 {path}")
    for row in rows:
        if (not isinstance(row, dict) or set(row) != set(PLANS) or
                any(type(n) is not int or n < 0 or (source == "outcomes" and n > 10)
                    for n in row.values())):
            raise ValueError(f"费用或成功数异常 {path}")

    status = "empty" if not rows else "conflict" if len(rows) > 1 else "ok"
    if case == "retry" and source == "summary" and not retry:
        status = "retryable"
    receipt = {"call_id": call_id, "status": status, "revision": data["revision"]}
    if status == "retryable":
        return receipt, [{"error": "temporary_unavailable", "source": source}]

    record = {"id": source, "revision": data["revision"], "rows": rows,
              "ref": f"cases/{path}"}
    if not compact:
        record["detail"] = data["detail"]
    if source != "main":
        return receipt, [record]
    if compact:
        # Keep a pointer. In this mode the raw log is never read.
        return receipt, [record, {"offloaded": "cases/audit/history.json"}]
    history = _load("audit/history.json")
    entries = [{"log": line} for line in history["detail"]]
    index = {"start": 0, "middle": len(entries) // 2, "end": len(entries)}[position]
    entries.insert(index, record)
    return receipt, entries
