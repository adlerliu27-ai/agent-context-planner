"""Search the fictional exhibition papers. The answer key is used only for grading."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / "cases" / "transfer"
PAPERS = ("catalog.md", "hall.md", "guests.md")
MODES = {"count": ("direct",), "display": ("search", "index_search"),
         "attendance": ("search", "index_search")}
TOPICS = {"display": "布展", "attendance": "到场"}
PATTERNS = {
    "invitations": r"首日发出 (\d+) 张请柬",
    "unrecorded": r"没人统计实际到场人数",
    "attendance": r"首日实际到场 (\d+) 人",
    "selected": r"本次入选 (\d+) 幅",
    "frames": r"展厅有 (\d+) 个可用展框，每框限挂一幅",
    "correction": r"更正《布展单》(v\d+)。展框数由 (\d+) 改为 (\d+)",
}


@dataclass(frozen=True)
class Hit:
    ref: str
    revision: str
    values: tuple[str, ...]


def retrieve(question, mode, reads):
    def read(name):
        raw = (ROOT / name).read_bytes()
        lines = raw.decode("utf-8").splitlines()
        if not lines or not re.search(r" v\d+$", lines[0]):
            raise ValueError(f"{name} 缺少版本")
        reads.append({"file": name, "revision": lines[0].split()[-1], "bytes": len(raw)})
        return lines, reads[-1]["revision"]

    hits = {}

    def scan(name):
        lines, version = read(name)
        for n, line in enumerate(lines, 1):
            for key, pattern in PATTERNS.items():
                if match := re.search(pattern, line):
                    if key in hits:
                        raise ValueError(f"{key} 有重复记录")
                    hits[key] = Hit(f"{name}#L{n}@{version}", version, match.groups())

    if mode == "direct":
        scan("catalog.md")
        return hits

    candidates = []
    if mode == "index_search":
        lines, _ = read("index.md")
        for line in lines:
            if line.startswith(TOPICS[question] + " |"):
                for name in line.split("|")[1].split():
                    if name in PAPERS and name not in candidates:
                        candidates.append(name)
                        scan(name)
    if question == "attendance" or not {"selected", "frames"} <= hits.keys():
        for name in PAPERS:
            if name not in candidates:
                scan(name)
    scan("correction.md")  # This source is mandatory even if absent from the index.
    return hits


def decide(question, hits):
    required = {"count": ("selected",), "display": ("selected", "frames", "correction"),
                "attendance": ("invitations", "unrecorded")}[question]
    if question == "attendance" and "attendance" in hits:
        required = ("attendance",)
    for key in required:
        if key not in hits:
            raise ValueError(f"缺少可核对的字段 {key}")
    refs = [hits[key].ref for key in required]
    if question == "attendance":
        if "attendance" in hits:
            return {"status": "ok", "attendance": int(hits["attendance"].values[0]), "refs": refs}
        return {"status": "insufficient", "invitations": int(hits["invitations"].values[0]),
                "missing": "attendance", "refs": refs}

    selected = int(hits["selected"].values[0])
    if question == "count":
        return {"status": "ok", "selected": selected, "refs": refs}
    prior = int(hits["frames"].values[0])
    revision, old, new = hits["correction"].values
    if (int(old) != prior or hits["frames"].revision != revision
            or int(hits["correction"].revision[1:]) <= int(revision[1:])):
        return {"status": "conflict", "refs": refs}
    return {"status": "ok", "selected": selected, "old_frames": prior,
            "frames": int(new), "per_frame": 1, "off_wall": max(0, selected - int(new)),
            "refs": refs}


def run(question, mode):
    if mode not in MODES.get(question, ()):
        raise ValueError("题目或读取方式不匹配")
    reads = []
    answer = decide(question, retrieve(question, mode, reads))
    metrics = {"reads": len(reads), "bytes": sum(r["bytes"] for r in reads)}
    return {"answer": answer, "metrics": metrics, "reads": reads}


def grade(question, answer):
    """Compare against manual solutions after retrieval. Keep bool distinct from int."""
    key = json.loads((ROOT / "key.json").read_text(encoding="utf-8"))
    if not isinstance(key, dict) or question not in key:
        raise ValueError("评分文件缺题")
    return json.dumps(answer, sort_keys=True) == json.dumps(key[question], sort_keys=True)


def explain(answer):
    if answer["status"] == "conflict":
        return "勘误与原件不匹配，暂停计算"
    if "off_wall" in answer:
        return ("入选 {selected} 幅，展框从 {old_frames} 更正为 {frames}，"
                "每框限挂一幅，{off_wall} 幅不能同场展出").format(**answer)
    if "invitations" in answer:
        return "发出 {invitations} 张请柬，不能据此推断到场人数".format(**answer)
    if "attendance" in answer:
        return "到场 {attendance} 人".format(**answer)
    return "入选 {selected} 幅".format(**answer)


def main():
    parser = argparse.ArgumentParser(description="纸桥版画展 · 比较三道题的资料读取量")
    parser.add_argument("--json", action="store_true", help="包含逐份资料的读取记录")
    args = parser.parse_args()
    trials = []
    try:
        for question, modes in MODES.items():
            for mode in modes:
                trial = run(question, mode)
                trials.append(dict(trial, question=question, mode=mode,
                                   passed=grade(question, trial["answer"])))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps({"simulation": "offline_rules", "trials": trials},
                         ensure_ascii=False, indent=2))
    else:
        print("本地规则模拟 · 按实读文件计 UTF-8 字节，不含评分。")
        for row in trials:
            mark = "PASS" if row["passed"] else "FAIL"
            print(f"{mark} {row['question']} / {row['mode']}  "
                  "读取 {reads} 次，{bytes} B".format(**row["metrics"]))
            print(" ", explain(row["answer"]), " · ".join(row["answer"]["refs"]))
    return 0 if all(row["passed"] for row in trials) else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    raise SystemExit(main())
