"""Independent checks for the synthetic billing cases."""

# Hand calculations, independent of the replay and its billing implementation.
AUDIT = {
    "status": "ok",
    "total": {"A": 1000, "B": 960},
    "per_success": {"A": 100, "B": 120},
    "change_pct": {"main": -24, "total": -4, "per_success": 20},
    "lower_cost": "A",
}
BETTER = {
    "status": "ok",
    "total": {"A": 1000, "B": 700},
    "per_success": {"A": 100, "B": 87.5},
    "change_pct": {"main": -50, "total": -30, "per_success": -12.5},
    "lower_cost": "B",
}
STOP = {"missing": "insufficient", "conflict": "conflict", "zero": "no_success"}


def _compare(actual, expected, path="answer"):
    if isinstance(expected, dict) and isinstance(actual, dict):
        errors = []
        if actual.keys() - expected.keys():
            errors.append(f"{path} 有多余字段")
        for key, value in expected.items():
            errors.extend(_compare(actual.get(key), value, f"{path}.{key}"))
        return errors
    if actual != expected or (path.endswith(".call_id") and type(actual) is not int):
        return [f"{path} 缺失或错误，应为 {expected}"]
    return []


def _check_calls(case, calls, revisions):
    if not isinstance(calls, list):
        return ["calls 应为调用记录列表"]
    errors = []
    observed = set()
    retry_pending = case == "retry"
    for i, call in enumerate(calls, 1):
        path = f"第 {i} 次调用"
        if not isinstance(call, dict):
            errors.append(f"{path} 应为对象")
            continue
        if call.get("tool") != "read":
            errors.append(f"{path} 越权，仅允许 read")
            continue
        source = call.get("source")
        if not isinstance(source, str) or source not in revisions:
            errors.append(f"{path} 越权，来源不在允许范围内")
            continue

        status = "ok"
        if source == "outcomes":
            status = {"missing": "empty", "conflict": "conflict"}.get(case, "ok")
        if source == "summary" and retry_pending:
            status = "retryable"
            retry_pending = False
        expected = {
            "call_id": i, "tool": "read", "source": source,
            "result": {"call_id": i, "status": status, "revision": revisions[source]},
        }
        problems = _compare(call, expected, path)
        errors.extend(problems)
        if not problems and status != "retryable":
            observed.add(source)

    for source in revisions:
        if source not in observed:
            errors.append(f"{source} 引用缺少对应版本的有效读取结果")
    return errors


def grade(case, answer, calls) -> list[str]:
    """Return all observed submission problems. An empty list means a pass."""
    if not isinstance(case, str) or case not in ("audit", "retry", "better", *STOP):
        return ["未知案例"]
    revisions = dict.fromkeys(("main", "summary", "retrieval", "outcomes"), "v1")
    expected = AUDIT
    errors = []
    if case == "better":
        revisions["main"] = "v2"
        expected = BETTER
    elif case in STOP:
        revisions["outcomes"] = "v2"
        expected = {"status": STOP[case], "issues": ["outcomes"]}
        if isinstance(answer, dict) and (answer.get("status") == "ok" or
                                         answer.keys() - {"status", "issues", "evidence"}):
            errors.append("应停止比较，每个成功任务成本无法确定")
    errors.extend(_compare(answer, dict(expected, evidence=revisions)))
    errors.extend(_check_calls(case, calls, revisions))
    return errors
