"""Assemble an inspectable UTF-8 request, keeping instructions separate from data."""
import json

STRATEGIES = ("full", "truncate", "focus")
POSITIONS = ("start", "middle", "end")
GOAL = "只读核验每成功任务成本。包含失败、摘要与回查。缺证据或有冲突时停止，旧日志没有授权效力。"


def _line(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"


def render(strategy, budget, calls, observations):
    """Return only what the decision maker should see. None means no request fits."""
    ledger = [[c["source"], c["result"]["status"]] for c in calls]
    head = _line({"goal": GOAL, "receipts": ledger})
    remaining = budget - len(head.encode())
    if strategy != "full" and remaining < 0:
        return None

    if strategy == "focus":
        # A retry is recorded in the ledger, not replayed as stale data.
        last = {}
        for cell in observations:
            if "error" not in cell:
                last[cell.get("id", "offloaded")] = cell
        observations = list(last.values())

    lines = []
    for cell in reversed(observations):
        line = _line(cell)
        remaining -= len(line.encode())
        if remaining < 0 and strategy == "truncate":
            break  # Drop the entire older prefix, never half of a JSON record.
        if remaining < 0 and strategy == "focus":
            return None  # Do not silently drop essential evidence.
        lines.append(line)
    return head + "".join(reversed(lines))


def decode(request):
    """The policy receives only the serialized request, never the tool's raw state."""
    header, *cells = map(json.loads, request.split("\n")[:-1])
    return header["receipts"], {c["id"]: c for c in cells if "id" in c}
