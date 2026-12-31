# Reproduce the experiments

[中文](REPRODUCE.zh-CN.md) · [Home](../README.md) · [Skill only](../skills/agent-context-planner/references/install.md)

Use the complete extracted project, with its original UTF-8 files and LF line endings. Open the directory containing `lab.py`. This guide targets a POSIX shell with Python 3.12 or later. The v0.4.0 local test matrix uses CPython 3.12.14 and 3.14.6 on macOS. An environment with temporary storage and hard-link support is required for the recovery experiments. No third-party Python packages or network access are needed.

**Windows PowerShell** · Verify Python 3.12+ with `python --version` and replace `python3 -B` with `python -X utf8 -B` throughout. For Skill recovery, write `sources.*.path` in the `--current` JSON relative to `--root` with forward slashes, for example `records/main.json`.

**Windows evidence.** On Windows 11 with CPython 3.14.7 and NTFS, the last release candidate passed 309 tests per encoding. The same five tests skipped because the account could not create symlinks. All three native junction tests passed. The released Skill scripts and test files match that run byte for byte. Verify the final ZIP files separately using the [release checks](VERIFY-RELEASE.md).

## Run the offline checks

v0.1.0 has seven offline checks and lacks the migration commands. See the [upgrade guide](UPGRADE.md) before opening an old task. On Windows, extract the full project to a short, private, unsynced NTFS path. Check that the system temporary directory also supports hard links and junctions. Run `python -X utf8 -B -S verify_windows.py` in the folder containing `lab.py`. The script checks CP936 and UTF-8 pipes, compares all eight results and tries a temporary project installation.

The main suite includes 314 tests. On macOS with symlink support, expect 311 passes and three native Windows tests skipped. Running both pipe encodings on macOS does not verify native Windows behavior. Windows must pass all three native junction tests for checkpoint access, migration and installation. Only five named symlink tests may skip when creation is unavailable. Review each `SKIP` line. Other platforms skip the three native tests and simulate a blocked rollback rename. See [Windows troubleshooting](UPGRADE.md) before retrying a failed write.

```sh
python3 -B -S reproduce.py
python3 -B -S reproduce.py --json
python3 -B -S -m unittest discover -s tests
```

The standard-library runner starts local child processes. A normal run prints eight PASS lines. It exits 2 on a failed check. The test suite covers additional cases, including refused actions, missing inputs, permission changes, concurrent writers, interrupted saves and project-local installation. No installation into a real project is necessary. Tests create disposable directories.

| Output | Expected | What you verified |
| --- | --- | --- |
| context_bytes | full 4311 / 16189, truncate 1791 / 7193, focus 631 / 2018 | Peak and cumulative UTF-8 request bytes. Full has no cap in this exercise. |
| recovery | 2, 4, 5 | A pause, a successful resume and one changed source. The abrupt child exit 75 is caught. |
| team_reads | 4, 8 | Single vs split work. Seven cases cover handoff failures. |
| transfer | 5 | All five graded exhibition queries, including a correct pause. |
| retained | 2, 4 | Strategies keeping all three evidence spans at 500 and 2000 bytes. |
| synthetic_per_pass | 1300, 2160, 1045 | Token arithmetic on the deliberately artificial example. |
| pilot_arithmetic | −10.71%, +0.34% | Total token changes for blank form and Focus versus default. |
| migration | 2 → 3, 103 CNY | [Lesson 07](../learn/07-migration/README.en.md) checks a missing receipt, a missing pair and refusal to discard a new save. |

## Two additional recovery exercises

Run these separately from the eight checks. The [interruption lab](../labs/interrupted_actions/README.md) needs SQLite in the Python standard library. Commands below run from the full project root.

```sh
python3 -B -S labs/interrupted_actions/lab.py
python3 -B -S labs/interrupted_actions/test_lab.py
python3 -B -S labs/source_review.py
```

The lab prints four JSON rows, followed by 10 tests in the second command. The worker can stop before a commit, after a commit, with the outcome hidden or during card output. A lost reply alone cannot show whether the action happened. The 10 lab tests are separate from the main suite.

The [source exercise](../labs/source_review.py) runs two passes over synthetic 4,096-byte evidence files. In the scoped run, the selected note depends on a method, which depends on labels. In the one-file case, only the note exists. The exercise also checks that revoking a required source blocks the note.

| Evidence files | Full file reads | Scoped file reads |
| ---: | ---: | ---: |
| 1 | 2 | 2 |
| 10 | 20 | 6 |
| 100 | 200 | 6 |

Counts measure calls to the evidence fingerprint function, excluding checkpoint and receipt reads. The main suite also checks the 100-file case. The scoped result covers only the selected fact. Use the [full upstream review](../skills/agent-context-planner/references/resume-card.md#optional-source-review) if dependency boundaries are uncertain. File counts do not estimate elapsed time, model tokens or quota.

## Inspect a result

```sh
python3 -B lab.py run --strategy focus --trace --json
python3 -B -m labs.recovery demo --json
python3 -B -S -m labs.migration --json
python3 -B -m labs.team --json
python3 -B -m labs.transfer --json
python3 -B -m labs.replay --budget 500 --json
python3 -B -m evals.activation
```

The keyword probe preserves two expected MISS lines. It measures a toy router. It cannot establish which Skill a host would actually select. The offline replay uses preselected evidence spans. Retrieval time, index maintenance and summary generation can change a real comparison.

Try this negative control separately. It intentionally exits **1**. Look for `main` under omitted records. Move the evidence to the end to see the same strategy pass.

```sh
python3 -B lab.py run --strategy truncate --trace
python3 -B lab.py run --strategy truncate --position end --trace
```

For manual interruption, use a new store for each experiment. See [lesson 04](../learn/04-recovery/README.en.md). An old store changes the starting generation. The crash demo and migration lesson use disposable directories in the temporary storage area. User-selected stores persist in plaintext.

## What can be repeated?

The commands check the original fictional cases, resumptions and paired example. The runner additionally verifies that both [English](../reports/m3.en.md) and [Chinese](../reports/m3.zh-CN.md) pilot tables have matching totals, tool calls and rates. It checks published arithmetic, with no reconstruction of private sessions. The code-task cache difference cannot be recovered from the aggregates alone.

A new live study requires separate consent and a budget. Freeze the task, evidence, rubric, host, model and limits. Run each condition in a new session, rotate order, repeat per task, include failed attempts, then [score the matched rows](../skills/agent-context-planner/references/evaluation.md). Do not infer monetary cost or subscription savings from token totals.

If Python cannot find `labs`, check the working directory. If counts change, confirm the fixture version and line endings. If links fail, use a private filesystem supporting same-directory hard links. A terminal showing unreadable messages may need UTF-8. Keep [local material private](../PRIVACY.md).

## Workspaces and history

Run both exercises at the project root. They are separate from the eight checks in `reproduce.py`. See [lesson 08](../learn/08-workspace/README.en.md) and [archive reproduction](PACKAGING.md).

```sh
python3 -B -S -m labs.workspace --json
python3 -B -S -m labs.history --sizes 10 100 1000 --json
```

Check 241 sources in three partitions across 13 cases. Expect 482 evidence fingerprints for the entire workspace, eight for the report and four for the glossary index. Compare corrections, access changes and withdrawals. The macOS reference reads 61,391 / 428,270 / 4,100,309 logical bytes at 10 / 100 / 1,000 generations. Inspect snapshots, receipts, marker, controls and evidence separately. The harness warms up and records three new processes and their median for each size. Other platforms may require extra chain reads. Latency depends on the machine. These measures do not estimate model tokens, account quota or physical disk traffic.
