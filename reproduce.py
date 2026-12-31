"""Run documented CLI experiments offline and recheck the published pilot table."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

ROOT = Path(__file__).resolve().parent


def require(condition, what):
    if not condition:
        raise ValueError(what)


def pilot(text):
    """Recalculate the six numeric rows common to both Markdown reports."""
    rows = []
    for line in text.splitlines():
        cells = [s.strip().replace(",", "").replace("−", "-") for s in line.split("|")]
        if len(cells) == 7 and re.fullmatch(r"\d+(?:\.\d+)?(?: \(\d+\))?", cells[2]):
            rows.append(cells[2:6])
    require(len(rows) == 6, "pilot table shape")
    counts, calls = [], []
    for row in rows[:4]:
        parsed = [re.fullmatch(r"(\d+) \((\d+)\)", item) for item in row[:3]]
        require(all(parsed), "pilot counts")
        counts.append([int(m[1]) for m in parsed])
        calls.append([int(m[2]) for m in parsed])
    for group in (counts, calls):
        require([sum(x) for x in zip(*group[:3])] == group[3], "pilot totals")
    totals = counts[3]
    require([round(t / 3, 2) for t in totals] == list(map(float, rows[4][:3])), "pilot per pass")
    def relative(numbers):
        require(numbers[0] > 0, "missing baseline")
        return [round((n / numbers[0] - 1) * 100, 2) for n in numbers[1:]]
    uncached = list(map(int, rows[5][:3]))
    for values, row in zip(counts + [uncached], rows[:4] + [rows[5]]):
        require(f"{relative(values)[1]:+.2f}%" == row[3], "pilot percentage")
    return dict(totals=totals, calls=calls[3], relative_pct=relative(totals),
                uncached_plus_output_pct=relative(uncached))


def cli(*args, code=0):
    p = subprocess.run([sys.executable, "-B", "-S", "-X", "utf8", *args], cwd=ROOT,
                       capture_output=True, encoding="utf-8", timeout=30)
    require(p.returncode == code, " ".join(args) + " " + p.stderr[:250])
    return json.loads(p.stdout)


def reproduce():
    frames = {}
    for mode, expected in [("full", 0), ("truncate", 1), ("focus", 0)]:
        row = cli("lab.py", "run", "--strategy", mode, "--json", code=expected)
        require(bool(row["errors"]) == bool(expected), mode)
        if expected:
            require("main" in row["frames"][-1]["omitted"], "missing expected omission")
        else:
            require(row["answer"]["per_success"] == {"A": 100, "B": 120}, "audit")
        frames[mode] = [row["peak_bytes"], row["cumulative_bytes"]]
    crash = cli("-m", "labs.recovery", "demo", "--json")
    generations = [crash[k]["generation"] for k in ("paused", "resumed", "changed")]
    require(generations == [2, 4, 5] and crash["crash_exit"] == 75 and
            crash["recovered"] == crash["resumed"], "restart")
    team = cli("-m", "labs.team", "--json")["scenarios"]
    reads = [team[x]["metrics"]["reads"] for x in ("solo", "split")]
    require(len(team) == 7 and reads == [4, 8], "handoff")
    transfer = cli("-m", "labs.transfer", "--json")["trials"]
    require(len(transfer) == 5 and all(t["passed"] for t in transfer), "transfer")
    retained = []
    for cap in ("500", "2000"):
        run = cli("-m", "labs.replay", "--budget", cap, "--json")
        retained.append(sum(r["retained"] for r in run["window"]))
        require(all(r["matches"] for group in run["restart"].values() for r in group), "snapshot")
    require(retained == [2, 4], "retention")
    skill = "skills/agent-context-planner/"
    groups = cli(skill + "scripts/evaluate.py", skill + "assets/trials.json")
    sample = [groups[k]["per_pass"] for k in ("off", "form", "focus")]
    require(sample == [1300, 2160, 1045], "synthetic attempts")
    reports = [pilot((ROOT / "reports" / f"m3.{lang}.md").read_text(encoding="utf-8"))
               for lang in ("en", "zh-CN")]
    require(reports[0] == reports[1], "reports disagree")
    migration = cli("-m", "labs.migration", "--json")
    require(migration == dict(generations=[2, 3], legacy="legacy_expected", effect="skip",
                              next_read="fee", total_cny=103, receipt_loss="receipt_missing",
                              pair_loss="generation_mismatch", rollback="rolled_back",
                              advanced="destination_advanced"), "migration")
    return dict(context_bytes=frames, recovery=generations, team_reads=reads,
                transfer=len(transfer), retained=retained, synthetic_per_pass=sample,
                pilot_arithmetic=reports[0], migration=migration)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    try:
        result = reproduce()
    except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
    if options.json:
        print(json.dumps(result, indent=2))
    else:
        for name, value in result.items():
            print("PASS", name, json.dumps(value))
        print("Offline checks complete. Pilot arithmetic only. No model calls.")
