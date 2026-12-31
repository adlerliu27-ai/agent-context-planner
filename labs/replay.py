"""An offline experiment on evidence retention. No model or account access."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .recovery import journal


@dataclass(frozen=True)
class Document:
    body: str
    line: int
    start: int = 0
    stop: int | None = None

    def extract(self, raw):
        return raw.splitlines()[self.line - 1][self.start:self.stop].strip()


def exhibition():
    root = Path(__file__).resolve().parents[1] / "cases/transfer"
    return [Document((root / (name + ".md")).read_text(encoding="utf-8"), line)
            for name, line in [("catalog", 4), ("hall", 3), ("correction", 3)]]


def size(text):
    return len(text.encode("utf-8"))


def window(docs, budget):
    """Three fixed reads. The unit is evidence bytes, excluding common instructions."""
    if budget < 1 or len(docs) != 3:
        raise ValueError("需要三份资料和正数预算")
    raw = [d.body for d in docs]
    lines = [d.extract(d.body) for d in docs]
    if not all(lines):
        raise ValueError("缺少定位的证据")
    results = []
    for mode in ("full", "truncate", "summary", "focus"):
        sizes, frame, limited, required = [], [], False, 0
        for end in range(1, 4):
            frame = raw[:end]
            if mode == "summary":
                frame = lines[:end-1] + [raw[end-1]]
            elif mode == "focus":
                frame = lines[:end]
            elif mode == "truncate":
                while frame and size("\n".join(frame)) > budget:
                    frame.pop(0)
            required = size("\n".join(frame))
            if required > budget or not frame:
                limited = True
                break
            sizes.append(required)
        retained = not limited and len(frame) == 3 and all(
            text in part for text, part in zip(lines, frame))
        results.append(dict(mode=mode, limited=limited, retained=retained,
                            frames=sizes, peak=max(sizes, default=0), cumulative=sum(sizes)))
    return results


def restart(docs, change="none"):
    """Resume after two extractions. Mutations affect disposable material only."""
    if change not in ("none", "source", "goal") or len(docs) != 3:
        raise ValueError("检查变更类型与资料数")
    keys = "abc"
    current = dict(project="study", task="extract", goal="核对三条资料",
                   read=list(keys), sources={k: dict(path=k+".txt", revision="v1") for k in keys})
    with TemporaryDirectory() as tmp:
        # A system temp parent may be a link. Resolve only this freshly created directory.
        root = Path(tmp).resolve(strict=True)
        store = root / "store"
        files = {k: root / (k+".txt") for k in keys}
        for k, doc in zip(keys, docs):
            files[k].write_bytes(doc.body.encode())
        facts = {k: dict(note=doc.extract(doc.body), sha256=journal.fingerprint(root, k+".txt"))
                 for k, doc in zip("ab", docs)}
        packet = dict(facts=facts, effects={}, reason="quota", questions=[], next="核对第三项")
        journal.checkpoint(store, root, current, packet, 0)
        checkpoint_size = sum(p.stat().st_size for p in store.rglob("*.json"))
        note = "已读 a 和 b，待核 c。" + " ".join(f["note"] for f in facts.values())
        if change == "source":
            # Simulate one same-version edit inside the first cited span.
            original = facts["a"]["note"]
            before = docs[0].body.splitlines(keepends=True)
            line = docs[0].line - 1
            start = before[line].index(original, docs[0].start)
            before[line] = before[line][:start] + "※" + before[line][start+1:]
            files["a"].write_bytes("".join(before).encode())
        if change == "goal":
            current["goal"] = "按新口径重新核对三项"

        # This oracle is only used by the grader, outside the measured policy.
        expected = {k: d.extract(files[k].read_text(encoding="utf-8")) for k, d in zip(keys, docs)}
        results = []
        for mode in ("cold", "note", "checkpoint"):
            retained, changed, hashed, stored = {}, {}, [], 0
            if mode == "checkpoint":
                plan = journal.resume(store, root, current)
                if plan["blocked"] or plan["effects"]:
                    raise ValueError("先核实授权和操作状态")
                retained = {k: v["note"] for k, v in plan["reusable"].items()}
                changed = plan["changed"]
                hashed = list(retained) + [k for k, v in changed.items() if v == "content"]
                stored = checkpoint_size
            elif mode == "note":
                # The note provides a lead. This task requires a fresh source check.
                stored = size(note)
            answer = dict(retained)
            opened = []
            for k, doc in zip(keys, docs):
                if k not in answer:
                    answer[k] = doc.extract(files[k].read_text(encoding="utf-8"))
                    opened.append(k)
            results.append(dict(mode=mode, reuse=len(retained), extract=len(opened),
                                hash_reads=len(hashed), changed=changed, stored_bytes=stored,
                                read_bytes=sum(files[k].stat().st_size for k in hashed + opened),
                                matches=answer == expected))
        return results


def main():
    cli = argparse.ArgumentParser(description="相同证据预算下的保留率与恢复开销")
    cli.add_argument("--budget", type=int, default=500)
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    docs = exhibition()
    if args.budget <= 0:
        cli.error("预算须为正数")
    data = dict(budget=args.budget, window=window(docs, args.budget),
                restart={k: restart(docs, k) for k in ("none", "source", "goal")})
    if args.json:
        print(json.dumps(data, indent=2))
        return
    print("模式         证据齐全  预算受限  已送入的证据字节合计")
    for row in data["window"]:
        print(f"{row['mode']:12} {str(row['retained']):8} {str(row['limited']):8} {row['cumulative']}")
    print("变更     交接方式     复用  提取  指纹读取  恢复读取 B  留存 B   内容一致")
    for change, rows in data["restart"].items():
        for r in rows:
            print(f"{change:8} {r['mode']:12} {r['reuse']:2} {r['extract']:5} {r['hash_reads']:7}"
                  f" {r['read_bytes']:10} {r['stored_bytes']:8}    {r['matches']}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
