"""Move a fictional bill between checkpoint formats, then challenge the new history."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SKILL = Path(__file__).resolve().parents[1] / "skills/agent-context-planner"
CLI = SKILL / "scripts/continuity.py"
BILL = SKILL / "assets/recovery"
CURRENT = BILL / "current.json"
TASK = Path("demo-bill/total-01")
CONFIRMED = {"ack_main": {"status": "confirmed", "receipt": "demo-ack"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fact(name):
    """The two one-line bill records are small enough to keep as structured notes."""
    raw = (BILL / f"{name}.json").read_bytes()
    return {"note": raw.decode("utf-8").strip(), "sha256": hashlib.sha256(raw).hexdigest()}


def seed(legacy):
    """Encode two synthetic v0.1.0 snapshots. No old program or real action is needed."""
    folder = legacy / TASK / "checkpoints"
    folder.mkdir(parents=True)
    brief = json.loads(CURRENT.read_bytes())
    packet = json.loads((BILL / "checkpoint.json").read_bytes())
    packet["facts"] = {"main": fact("main")}
    for generation, effects in enumerate(({"ack_main": {"status": "pending"}}, CONFIRMED), 1):
        snapshot = brief | packet | {"effects": effects}
        data = json.dumps([generation, snapshot], ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
        record = dict(generation=generation, snapshot=snapshot,
                      checksum=hashlib.sha256(data.encode("utf-8")).hexdigest())
        (folder / f"{generation:08}.json").write_text(json.dumps(record), encoding="utf-8")


def run(action, store, *args, conflict=False):
    """Each call starts a new interpreter. A conflict must return no recovery plan."""
    cmd = [sys.executable, "-X", "utf8", "-B", "-S", CLI, action,
           "--store", store, "--current", CURRENT, *args]
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=15)
    if conflict:
        require(result.returncode == 3 and not result.stdout, f"{action} should have stopped")
        report = json.loads(result.stderr)
        require(report["recovery_allowed"] is False, "unsafe recovery")
        return report["status"]
    require(result.returncode == 0 and not result.stderr, f"{action} exited {result.returncode}")
    return json.loads(result.stdout)


def transition(action, legacy, store):
    # Approval here covers just the disposable bill. Real migrations require user review.
    args = ["--legacy", legacy, "--expected", "2"]
    preview = run(action, store, *args)
    require(preview["status"] == "preview" and preview["generation"] == 2, "preview")
    return run(action, store, *args, "--apply", preview["token"])


def lose_files(work, store):
    """Withhold the receipt, then its matching snapshot, in a disposable third copy."""
    damaged = work / "damaged"
    shutil.copytree(store, damaged)
    (damaged / ".receipts" / TASK / "00000003.json").rename(work / "receipt")
    single = run("resume", damaged, "--root", BILL, "--expected", "3", conflict=True)
    (damaged / TASK / "checkpoints/00000003.json").rename(work / "snapshot")
    # Teaching control only. Never lower or drop a known generation in real work.
    apparent = run("resume", damaged, "--root", BILL)
    require(apparent["generation"] == 2 and apparent["status"] == "verified", "control")
    pair = run("resume", damaged, "--root", BILL, "--expected", "3", conflict=True)
    return single, pair


def demo():
    with tempfile.TemporaryDirectory(prefix="migration-") as tmp:
        work = Path(tmp).resolve()
        legacy, trial, active = work / "old", work / "trial", work / "active"
        seed(legacy)
        old = run("resume", legacy, "--root", BILL, "--expected", "2")

        # Branch A. No new progress exists, so the copy can be sealed.
        transition("adopt", legacy, trial)
        rollback = transition("rollback", legacy, trial)
        sealed = run("resume", trial, "--root", BILL, "--expected", "2", conflict=True)
        require(rollback["status"] == sealed == "rolled_back", "rollback")

        # Branch B. Respect the action state before selecting the next evidence.
        start = transition("adopt", legacy, active)
        plan = run("resume", active, "--root", BILL, "--expected", "2")
        require(plan == dict(old, status="verified") and start["status"] == "adopted", "adoption")
        require(plan["effects"]["ack_main"] == "skip" and plan["next_read"] == "fee", "handoff")
        facts = {"main": plan["reusable"]["main"], "fee": fact("fee")}
        rows = [json.loads(item["note"]) for item in facts.values()]
        require(all(row["unit"] == "CNY" for row in rows), "inconsistent currency")
        total = sum(row["amount"] for row in rows)
        packet = dict(reason="complete", next=None, facts=facts, effects=CONFIRMED, questions=[])
        path = work / "packet.json"
        path.write_text(json.dumps(packet), encoding="utf-8")
        end = run("checkpoint", active, "--root", BILL, "--expected", "2", "--base", "2",
                  "--input", path)
        latest = run("resume", active, "--root", BILL, "--expected", "3")
        require(latest["reusable"] == facts and latest["reason"] == "complete", "commit")
        advanced = run("rollback", active, "--legacy", legacy, "--expected", "2", conflict=True)
        single, pair = lose_files(work, active)
        return dict(generations=[start["generation"], end["generation"]], legacy=old["status"],
                    effect=plan["effects"]["ack_main"], next_read=plan["next_read"],
                    total_cny=total, receipt_loss=single, pair_loss=pair, rollback=sealed,
                    advanced=advanced)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = demo()
    except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
        return
    print("Legacy / 旧版", result["legacy"])
    print("A  Roll back now / 立即回滚", result["rollback"])
    print("B  Action / 已确认操作", result["effect"], "  Next / 下一项", result["next_read"])
    print("   Total / 合计", result["total_cny"], "CNY   Generations / 代号", *result["generations"])
    print("   Roll back later / 续写后回滚", result["advanced"])
    print("   Missing receipt / 回执缺失", result["receipt_loss"])
    print("   Missing pair / 整代缺失", result["pair_loss"])


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
