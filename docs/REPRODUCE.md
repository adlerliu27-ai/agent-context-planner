# Reproduce the experiments

[中文](REPRODUCE.zh-CN.md) · [Home](../README.md) · [Skill only](../skills/agent-context-planner/references/install.md)

Use the complete extracted project, with its original UTF-8 files and LF line endings. Open the directory containing `lab.py`. This guide targets a POSIX shell with Python 3.12 or later. The v0.1.0 packages were checked with Python 3.12.14 and 3.14.6 on macOS. An environment with temporary storage and hard-link support is required for the recovery experiments. No third-party Python packages or network access are needed.

## Run the offline checks

```sh
python3 -B -S reproduce.py
python3 -B -S reproduce.py --json
python3 -B -S -m unittest discover -s tests
```

The standard-library runner starts local child processes. A normal run prints seven PASS lines. It exits 2 on a failed check. The test suite covers additional cases, including refused actions, missing inputs, permission changes, concurrent writers, interrupted saves and project-local installation. No installation into a real project is necessary. Tests create disposable directories.

| Output | Expected | What you verified |
| --- | --- | --- |
| context_bytes | full 4311 / 16189, truncate 1791 / 7193, focus 631 / 2018 | Peak and cumulative UTF-8 request bytes. Full has no cap in this exercise. |
| recovery | 2, 4, 5 | A pause, a successful resume and one changed source. The abrupt child exit 75 is caught. |
| team_reads | 4, 8 | Single vs split work. Seven cases cover handoff failures. |
| transfer | 5 | All five graded exhibition queries, including a correct pause. |
| retained | 2, 4 | Strategies keeping all three evidence spans at 500 and 2000 bytes. |
| synthetic_per_pass | 1300, 2160, 1045 | Token arithmetic on the deliberately artificial example. |
| pilot_arithmetic | −10.71%, +0.34% | Total token changes for blank form and Focus versus default. |

## Inspect a result

```sh
python3 -B lab.py run --strategy focus --trace --json
python3 -B -m labs.recovery demo --json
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

For manual interruption, use a new store for each experiment. See [lesson 04](../learn/04-recovery/README.en.md). An old store changes the starting generation. The crash demo writes temporary state under `.local/tmp` in the project, then removes its disposable directory. User-selected stores persist in plaintext.

## What can be repeated?

The commands check the original fictional cases, resumptions and paired example. The runner additionally verifies that both [English](../reports/m3.en.md) and [Chinese](../reports/m3.zh-CN.md) pilot tables have matching totals, tool calls and rates. It checks published arithmetic, with no reconstruction of private sessions. The code-task cache difference cannot be recovered from the aggregates alone.

A new live study requires separate consent and a budget. Freeze the task, evidence, rubric, host, model and limits. Run each condition in a new session, rotate order, repeat per task, include failed attempts, then [score the matched rows](../skills/agent-context-planner/references/evaluation.md). Do not infer monetary cost or subscription savings from token totals.

If Python cannot find `labs`, check the working directory. If counts change, confirm the fixture version and line endings. If links fail, use a private filesystem supporting same-directory hard links. A terminal showing unreadable messages may need UTF-8. Keep [local material private](../PRIVACY.md).
