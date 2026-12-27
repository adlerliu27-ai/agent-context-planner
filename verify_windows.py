"""Offline local check. Extract to a short, private NTFS path. Run python -X utf8 -B verify_windows.py"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent
SKILL = BASE / "skills/agent-context-planner"
NATIVE = ("test_ntfs_junctions_refuse_cli_reads_and_writes",
          "test_ntfs_junctions_refuse_installation",
          "test_ntfs_junctions_refuse_adoption")
SYMLINK_TESTS = {"test_links_in_receipt_chain_are_not_followed", "test_redirected_parent_rejected",
                 "test_refuse_symlink_source", "test_reject_link_destination"}
if sys.version_info < (3, 12):
    raise SystemExit("Requires Python 3.12+")


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)


def run(args, mode, tmp, *, tests=False, cwd=BASE):
    codec = "cp936" if mode == "0" else "utf-8"
    env = dict(os.environ, PYTHONUTF8=mode, PYTHONIOENCODING=codec + ":strict",
               PYTHONDONTWRITEBYTECODE="1", TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp))
    cmd = [sys.executable, "-B", "-S"] + (["-X", "utf8"] if mode == "1" else []) + args
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=300)
    if p.returncode:
        sys.stderr.write(p.stderr.decode(codec if tests else "utf-8", errors="replace"))
        raise SystemExit("FAIL " + str(args[0]) + " exit " + str(p.returncode))
    return p.stderr.decode(codec, errors="replace") if tests else p.stdout.decode("utf-8")


def check_report(log, *, windows):
    count = re.search(r"^Ran (\d+) tests", log, re.M)
    require(count and int(count[1]) >= 183, "regression suite")
    for name in NATIVE:
        line = next((row for row in log.splitlines() if row.startswith(name + " ")), "")
        require(line.endswith(" ... ok") if windows else " ... skipped" in line, name)
    skipped = [line for line in log.splitlines() if " ... skipped" in line]
    names = {line.split()[0] for line in skipped}
    require(len(names) == len(skipped), "duplicate skip")
    for line in skipped:
        name = line.split()[0]
        if not windows and name in NATIVE:
            continue
        require(name in SYMLINK_TESTS and line.endswith(" ... skipped 'symlink creation unavailable'"),
                "unexpected skip " + name)
    summary = f"OK (skipped={len(skipped)})" if skipped else "OK"
    require(log.rstrip().splitlines()[-1] == summary, "regression summary")
    return int(count[1]), skipped


def suite(mode, tmp):
    log = run(["-m", "unittest", "discover", "-s", "tests", "-v"], mode, tmp, tests=True)
    total, skipped = check_report(log, windows=os.name == "nt")
    text = run(["reproduce.py"], mode, tmp)
    data = json.loads(run(["reproduce.py", "--json"], mode, tmp))
    passed = [s.split(" ", 2) for s in text.splitlines() if s.startswith("PASS ")]
    require(len(passed) == len(data) == 8 and {k:json.loads(v) for _,k,v in passed} == data, "8 checks")
    print("PASS", "cp936" if mode == "0" else "utf-8", "tests", total - len(skipped),
          "skipped", len(skipped), "reproduce 8/8 text + JSON", flush=True)
    for line in skipped:
        print("SKIP", line.split()[0])
    return data


def install(tmp):
    project = tmp / "本地 demo"
    project.mkdir()
    args = [SKILL / "scripts/install.py", "--project", project]
    for options, word in [([], "PREVIEW"), (["--apply"], "INSTALLED"), (["--check"], "VERIFIED")]:
        require(run(args + options, "0", tmp).startswith(word + " 27 "), word)
        if not options:
            require(not any(project.iterdir()), "clean preview")
    dest = project / ".agents/skills/agent-context-planner"
    files = [p.relative_to(dest) for p in dest.rglob("*") if p.is_file()]
    require(len(files)==27 and all((dest/f).read_bytes()==(SKILL/f).read_bytes() for f in files),
            "installed payload")
    parts = ["--root", "assets/recovery", "--current", "assets/recovery/current.json",
             "--store", tmp / "session"]
    cli = "scripts/continuity.py"
    result = run([cli,"checkpoint",*parts,"--input","assets/recovery/checkpoint.json","--base","0"],
                 "0", tmp, cwd=dest)
    require(json.loads(result)=={"generation":1}, "checkpoint")
    plan = json.loads(run([cli, "resume", *parts, "--expected", "1"], "1", tmp, cwd=dest))
    require(plan["status"]=="verified" and plan["next_read"]=="fee", "standalone resume")
    print("PASS temporary project preview/apply/check, 27 files, standalone checkpoint + resume")


if __name__ == "__main__":
    print("Python", sys.version.split()[0], sys.platform, flush=True)
    with TemporaryDirectory(prefix="check-") as temp:
        tmp = Path(temp).resolve()
        require(suite("0",tmp)==suite("1",tmp), "encoding consistency")
        install(tmp)
    print("PASS native Windows junction" if os.name == "nt" else "NOT RUN native Windows junction")
