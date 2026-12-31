"""Local, deterministic Agent Context by Example lab."""
import argparse
import json
from pathlib import Path
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

from evals.grader import grade
from labs.agent import run
from labs.context import POSITIONS, STRATEGIES, decode
from labs.tools import CASES

STOPS = {
    "insufficient": "缺少必要证据，暂停结论",
    "conflict": "证据冲突，等待核对版本",
    "no_success": "存在零成功组，单位成功成本不可比较",
    "step_limit": "已达工具调用次数上限",
    "budget_exceeded": "必要信息放不下，未提交超预算输入",
    "tool_error": "读取重试仍失败",
}


def check(**kwargs):
    result = run(**kwargs)
    result["errors"] = grade(result["case"], result["answer"], result["calls"])
    return result


def explain(result):
    answer = result["answer"]
    if answer["status"] != "ok":
        print(STOPS[answer["status"]], " ".join(answer.get("issues", [])))
        return
    _, cells = decode(result["frames"][-1]["input"])
    print("方案   主调用   摘要   回查    总额   成功数   每成功任务成本")
    for p in "AB":
        main, summary, retrieval, count = (cells[k]["rows"][0][p] for k in
                                          ("main", "summary", "retrieval", "outcomes"))
        print(f" {p}   {main:>7} {summary:>6} {retrieval:>6} {answer['total'][p]:>7}"
              f"   {count:>2}/10    {answer['per_success'][p]:>8g}")
    pct = answer["change_pct"]
    def show(key):
        return "不可计算" if pct[key] is None else f"{pct[key]:+g}%"
    print(f"B 相对 A   主调用 {show('main')}   总成本 {show('total')}"
          f"   每成功任务成本 {show('per_success')}")
    print("单位成功成本较低的方案", answer["lower_cost"])
    counts = cells["outcomes"]["rows"][0]
    if counts["B"] < counts["A"]:
        print("独立约束检查   B 成功率下降，按成功率不得降低的要求，不推荐 B。")
    else:
        print("独立约束检查   B 的成功率满足要求。")
    print("证据 ", "  ".join(f"{k}@{v}" for k, v in answer["evidence"].items()))


def demo():
    print("Agent Context by Example   /   M0 + M1   /   确定性离线教学")
    print("旧简报说压缩节省 24%。计入额外费用和失败任务，结论还成立吗？\n")
    results = [check(strategy=s) for s in ("full", "truncate", "focus")]
    print("策略          峰值 B    累计 B   评分     最终窗口遗漏")
    for item in results:
        lost = item["frames"][-1]["omitted"] if item["frames"] else []
        mark = "FAIL" if item["errors"] else "PASS"
        print(f"{item['strategy']:<12} {item['peak_bytes']:>6} {item['cumulative_bytes']:>9}"
              f"    {mark}     {', '.join(lost) or '—'}")
    print("全量组不设上限。另两组每次最多 1800 UTF-8 字节。字节数不代表 token 或费用。")
    full, cut, focus = results
    if (full["errors"] or focus["errors"] or full["answer"] != focus["answer"]
            or not cut["errors"] or cut["answer"].get("issues") != ["main"]):
        print("演示偏离预期，请运行单元测试核对案例。")
        return 1
    print("\n预期失败   截断保留了读取凭据，却丢失 main 的数值，无法完成核验。")
    print("修正方法   只读取账单字段，长日志留在原文件。以下为虚构成本点。\n")
    explain(focus)
    print("\n再试一次   python3 -B lab.py run --strategy truncate --position end --trace")
    return 0


def trace(result):
    for step, frame in enumerate(result["frames"], 1):
        visible = ",".join(frame["visible"]) or "—"
        lost = ",".join(frame["omitted"]) or "—"
        print(f"{step:02}  {frame['bytes']:>5} B   可见 {visible}   遗漏 {lost}")
        if frame["action"].startswith("read"):
            call = result["calls"][step - 1]
            print(f"             #{call['call_id']} {frame['action']} → {call['result']['status']}")
        else:
            print(f"             {frame['action']}")


def load_submission(path):
    def unique(items):
        out = dict(items)
        if len(items) != len(out):
            raise ValueError("重复 JSON 字段")
        return out
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict) or "answer" not in data or "calls" not in data:
        raise ValueError("需要包含 answer 和 calls 的 JSON 对象")
    return data


def main():
    parser = argparse.ArgumentParser(description="Agent Context by Example · 离线实验，默认运行 demo")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("demo", help="演示一次证据丢失和修正")
    lab = commands.add_parser("run", help="运行单组实验")
    lab.add_argument("--strategy", choices=STRATEGIES, default="focus")
    lab.add_argument("--position", choices=POSITIONS, default="middle",
                     help="主调用账单在长日志中的位置")
    lab.add_argument("--budget", type=int, default=1800, help="每次输入的 UTF-8 字节上限，全量组除外")
    lab.add_argument("--max-steps", type=int, default=8, help="工具调用次数上限，含失败和重试")
    lab.add_argument("--trace", action="store_true", help="逐步查看可见证据，搭配 --json 查看完整输入")
    grader = commands.add_parser("grade", help="独立评分，不执行提交文件")
    grader.add_argument("--submission", type=Path, required=True)
    for sub in (lab, grader):
        sub.add_argument("--case", choices=CASES, default="audit")
        sub.add_argument("--json", action="store_true", help="机器可读输出")
    args = parser.parse_args()
    if args.command in (None, "demo"):
        return demo()
    try:
        if args.command == "grade":
            data = load_submission(args.submission)
            result = {"case": args.case, "errors": grade(args.case, data["answer"], data["calls"])}
        else:
            result = check(case=args.case, strategy=args.strategy, position=args.position,
                           budget=args.budget, max_steps=args.max_steps)
            if args.json and not args.trace:
                for frame in result["frames"]:
                    del frame["input"]
    except (OSError, KeyError, ValueError, RecursionError) as exc:
        parser.error(f"输入不可用，{exc}")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        if args.command == "run":
            print(f"{args.case} / {args.strategy} / {args.position}   ·   确定性回放")
            if args.trace:
                trace(result)
            print(f"峰值 {result['peak_bytes']} B   累计 {result['cumulative_bytes']} B"
                  f"   工具调用 {len(result['calls'])} 次")
            explain(result)
        print("FAIL" if result["errors"] else "PASS")
        for error in result["errors"]:
            print("  -", error)
    return int(bool(result["errors"]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
