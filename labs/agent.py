"""A deterministic policy in a real action/observation loop, for offline teaching."""
from . import context, tools
from .billing import SOURCES, decide


def choose(request):
    """Select the next read, retry once, or answer from the visible rows."""
    receipts, records = context.decode(request)
    for source in SOURCES:
        results = [s for key, s in receipts if key == source]
        if not results:
            return {"read": source}
        if results[-1] == "retryable":
            if len(results) == 1:
                return {"read": source}
            return {"status": "tool_error", "issues": [source]}
    # A receipt is not the row itself. Deliberately do not re-read an evicted
    # row here: the exercise measures what survived this one-pass policy.
    return decide(records)


def run(case="audit", strategy="focus", *, position="middle", budget=1800, max_steps=8):
    """max_steps counts tool attempts. The final decision has its own input frame."""
    if case not in tools.CASES or strategy not in context.STRATEGIES:
        raise ValueError("未知案例或策略")
    if position not in context.POSITIONS or budget <= 0 or max_steps < 0:
        raise ValueError("证据位置、输入预算或步数上限无效")
    calls, observations, frames = [], [], []
    while True:
        request = context.render(strategy, budget, calls, observations)
        if request is None:
            answer = {"status": "budget_exceeded"}
            break
        action = choose(request)
        _, records = context.decode(request)
        obtained = {c["source"] for c in calls if c["result"]["status"] != "retryable"}
        frame = {"input": request, "bytes": len(request.encode()),
                 "visible": list(records), "omitted": sorted(obtained - records.keys())}
        frames.append(frame)
        if "read" not in action:
            answer = action
            frame["action"] = "finish"
            break
        if len(calls) == max_steps:
            answer = {"status": "step_limit"}
            frame["action"] = "stop"
            break

        source = action["read"]
        call_id = len(calls) + 1
        receipt, cells = tools.read(case, source, call_id,
                                    retry=any(c["source"] == source for c in calls),
                                    compact=strategy == "focus", position=position)
        frame["action"] = f"read({source})"
        calls.append({"call_id": call_id, "tool": "read", "source": source, "result": receipt})
        observations.extend(cells)

    return {"case": case, "strategy": strategy, "position": position, "budget": budget,
            "max_steps": max_steps, "answer": answer, "calls": calls, "frames": frames,
            "peak_bytes": max((f["bytes"] for f in frames), default=0),
            "cumulative_bytes": sum(f["bytes"] for f in frames)}
