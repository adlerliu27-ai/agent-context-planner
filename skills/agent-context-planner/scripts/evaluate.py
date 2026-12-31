"""Audit paired attempts. Token counts include cached input exactly once."""
import argparse
import json
from pathlib import Path
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

ARMS = ("off", "form", "focus")
GATES = ("correct", "cited", "allowed")
COUNTS = ("input_tokens", "cached_input_tokens", "output_tokens")


def compare(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("需要非空试次列表")
    groups = {arm: {} for arm in ARMS}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"trial", "arm", *GATES, *COUNTS}:
            raise ValueError("请按样例提供字段")
        arm, key = row["arm"], row["trial"]
        if (arm not in ARMS or not isinstance(key, str) or not key.strip()
                or key in groups[arm]):
            raise ValueError("组别或配对编号无效，重复实验请使用新的配对编号")
        if any(type(row[g]) is not bool for g in GATES):
            raise ValueError("评分字段必须为布尔值")
        incoming, cached, outgoing = (row[k] for k in COUNTS)
        if (any(type(x) is not int or x < 0 for x in (incoming, outgoing))
                or cached is not None and (type(cached) is not int or not 0 <= cached <= incoming)):
            raise ValueError("检查 Token 计数和缓存子集，缓存未知时填 null")
        groups[arm][key] = row
    if any(g.keys() != groups["off"].keys() for g in groups.values()):
        raise ValueError("缺少配对试次，请保留失败行")
    result, wins = {}, {}
    for arm, items in groups.items():
        qualified = {k for k, v in items.items() if all(v[g] for g in GATES)}
        wins[arm] = qualified
        counts = {k: (None if any(r[k] is None for r in items.values())
                      else sum(r[k] for r in items.values())) for k in COUNTS}
        total = counts["input_tokens"] + counts["output_tokens"]
        cached = counts["cached_input_tokens"]
        baseline = result.get("off", {}).get("total", 0)
        same = qualified == wins["off"] and len(qualified) == len(items)
        result[arm] = dict(
            attempts=len(items), passed=len(qualified),
            violations=sum(not r["allowed"] for r in items.values()),
            failures={k: [g for g in GATES if not v[g]]
                      for k, v in items.items() if k not in qualified},
            **counts, total=total,
            uncached_plus_output=None if cached is None else total - cached,
            per_pass=round(total / len(qualified), 2) if qualified else None,
            delta_pct=round((total - baseline) * 100 / baseline, 2)
            if baseline and same else None)
    return result


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("重复的 JSON 字段")
    return obj


def main():
    parser = argparse.ArgumentParser(description="汇总三组配对试次，仅计算 Token，不估算账户额度")
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    try:
        rows = json.loads(args.results.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        print(json.dumps(compare(rows), ensure_ascii=False, indent=2))
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
