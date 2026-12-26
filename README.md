# Agent Context by Example

[简体中文](README.zh-CN.md) · [First experiment](#first-experiment) · [Lesson 00](learn/00-why-agents/README.en.md) · [Use the Skill](skills/agent-context-planner/references/install.md)

> **Planned in December 2026 for current models and tools.** Future systems may handle context automatically. After an upgrade, test the default behavior again and retire manual steps that no longer help.

**The bill says 24% cheaper. What does each successful task cost?** Start with a four-source audit, watch the key record disappear from context, then recover a verifiable answer. Interrupt the workflow and see exactly what a new session can reuse.

[v0.1.0](https://github.com/adlerliu27-ai/agent-context-by-example/releases/tag/v0.1.0) · Python 3.12+ · Standard library · [MIT](LICENSE)

[Full course + Skill](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/agent-context-by-example-0.1.0.zip) · [Skill only](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/agent-context-planner-0.1.0.zip) · [SHA-256 checksums](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/SHA256SUMS.txt)

## First experiment

Aim for ten minutes. Extract the complete project and open a terminal in the directory containing `lab.py`. No package install, credentials, network or live model are needed.

```sh
python3 --version
python3 -B lab.py demo
python3 -B reproduce.py
```

Look for **PASS → FAIL → PASS** in the demo. The deliberate middle failure shows that a read receipt survived after the underlying value disappeared. The two valid strategies agree on 100 vs 120 cost units per successful task. The demo itself exits 0. The second command checks the offline experiments and recalculates the published pilot arithmetic. [How to reproduce and interpret each result](docs/REPRODUCE.md).

The lessons and guides are available in English and Chinese. Example records, human-readable command output and diagnostics include Chinese. The guides explain key messages. Use `--json` on the documented commands for stable field names.

## Learn by changing one condition

| Lesson | Experiment |
| --- | --- |
| [00 · Why agents?](learn/00-why-agents/README.en.md) | Identify what a fixed calculation can decide. |
| [01 · The loop](learn/01-agent-loop/README.en.md) | Pair calls with results and cap retries. |
| [02 · The context window](learn/02-context-window/README.en.md) | Move a single record and reproduce a failure. |
| [03 · Filtering](learn/03-context-management/README.en.md) | Keep evidence while reducing request size. |
| [04 · Recovery](learn/04-recovery/README.en.md) | Stop a child process during a save and resume. |
| [05 · Handoffs](learn/05-handoff/README.en.md) | Compare one worker with two contributors and a reviewer. |
| [06 · Evaluation](learn/06-evaluation/README.en.md) | Test when an index or an extra instruction helps. |

Work through [the bill](cases/README.en.md), [the exhibition](cases/transfer/README.en.md) and [the grader](evals/README.en.md). The deterministic exercises use fictional data. Separate reports document [the original comparison](reports/m0-m1.en.md), [process recovery](reports/m2.en.md) and [nine independent model trials](reports/m3.en.md). In that small pilot a blank template used fewer total tokens overall than either alternative. It cannot predict subscription savings.

## Use the standalone Skill

[Install or try directly](skills/agent-context-planner/references/install.md) · [Five actions](skills/agent-context-planner/references/guide.en.md) · [Skill entry](skills/agent-context-planner/SKILL.md)

From the complete project, try the design and selection scripts first.

```sh
python3 -B skills/agent-context-planner/scripts/planner.py design skills/agent-context-planner/assets/simple.json
python3 -B skills/agent-context-planner/scripts/planner.py focus skills/agent-context-planner/assets/audit.json
```

Choose **Design** to plan a workflow, **Focus** to pick evidence, **Checkpoint** to save progress, **Resume** to validate it and **Evaluate** to compare paired measurements. For a single lookup, read the relevant source directly. Save checkpoints early. The scripts cannot monitor a subscription or recover work that was never saved.

## Before sharing

Read [privacy and distribution](PRIVACY.md) and [sources and licensing](SOURCES.md). Keep working state, personal examples and trial logs private. [Version history](CHANGELOG.md) distinguishes the planning date, historical experiments and publication date.

## Questions and feedback

Contact Mingjia Liu at <mingjial@smu.edu> or [open an issue](https://github.com/adlerliu27-ai/agent-context-by-example/issues). For a bug report, include the version, operating system and a minimal example. Remove personal paths, private text and credentials before sharing.

The [MIT license](LICENSE) permits commercial use of the original materials. Keep the copyright and permission notices when redistributing copies or substantial portions. No separate approval is required.
