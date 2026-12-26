# Agent Context Planner

[简体中文](README.zh-CN.md) · [Install in Codex](skills/agent-context-planner/references/install.md) · [Seven hands-on lessons](#agent-context-by-example) · [v0.1.0](https://github.com/adlerliu27-ai/agent-context-planner/releases/tag/v0.1.0) · [MIT](LICENSE)

**Which files does your agent need now? What can it reuse after a session ends?** Agent Context Planner is a Codex Skill for choosing evidence, saving verified progress and checking what changed before you resume.

**[Download the Skill](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.1.0/agent-context-planner-0.1.0.zip)** · [Get the Skill + course](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.1.0/agent-context-by-example-0.1.0.zip) · [SHA-256](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.1.0/SHA256SUMS.txt)

## Try the Skill without installing it

A report says a new workflow cut costs by 24%. You have room for four short records. **Which four would you keep to check the claim?**

Open the folder containing [`SKILL.md`](skills/agent-context-planner/SKILL.md). In the standalone ZIP, open `agent-context-planner/`. In the full project, open `skills/agent-context-planner/`. Paste this into a file-aware assistant there.

```text
Read SKILL.md and use Focus on assets/audit.json.
Which records do we need to compare cost per successful task?
Defer anything unnecessary. Say when you would stop for missing evidence.
Only plan the lookup. Do not open the billing records or write files.
```

To check the selection offline, run this from the same folder with Python 3.12+ and the standard library. No model, API key or extra packages are needed.

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

Look for `main`, `summary`, `retrieval` and `outcomes` under `本轮` (now). The long `history` log stays under `稍后` (later). The plan leaves 40 estimated characters free. It only reads the brief. **Without the success count, the agent should withhold the unit cost.**

[Check the result in the lab](#first-experiment) · [Try a two-session checkpoint](skills/agent-context-planner/references/guide.en.md#checkpoint) · [Read the Skill guide](skills/agent-context-planner/references/guide.en.md)

## Use it on your own task

Follow the [project installation guide](skills/agent-context-planner/references/install.md) to preview, install and verify a copy in one trusted project. Then try these as **separate requests in Codex**. Fill in your own paths and use a private local folder outside version control and cloud sync.

```text
$agent-context-planner Checkpoint
Save verified progress in <private folder>. Include unresolved actions.
Give me the project ID, task ID, folder and generation for the next session.
```

```text
$agent-context-planner Resume
Resume <project ID / task ID> from <private folder>. I last confirmed generation <N>.
Check that number and my current permissions first. Stop on a mismatch.
Show changed evidence and unresolved actions. Do not repeat a submission.
```

Save at milestones. The Skill cannot monitor quota or recover unsaved work. **Keep the last confirmed generation separately.** In v0.1.0, losing the newest snapshot can leave an older sequence that still looks valid. Compare the number yourself before continuing. [Private data and storage](PRIVACY.md)

## First experiment

**Does the 24% saving survive the audit?** In the [full project](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.1.0/agent-context-by-example-0.1.0.zip), switch to the directory containing `lab.py`. The lab runs independently of the Skill and uses the same four records you selected.

```sh
python3 -B lab.py demo
```

| Strategy | Result | What the agent sees at the end |
| --- | --- | --- |
| Full history | PASS | All charges and success counts |
| Truncated history | FAIL | A receipt for reading `main`, but no amount |
| Focused evidence | PASS | The four records with their values and sources |

The middle failure is deliberate. The main charge fell from 1,000 to 760, but after extra fees and two failed tasks, **cost per success rose from 100 to 120**. Try moving the main charge to the end of the log. Can truncation pass this time?

```sh
python3 -B lab.py run --strategy truncate --position end --trace
```

## Agent Context by Example

The companion course starts with the decisions you just made. Choose a question below or follow all seven lessons in order.

| Skill action | Experiment | Lessons |
| --- | --- | --- |
| Design | When is a formula enough? What should an agent retry? | [00 · Choosing a workflow](learn/00-why-agents/README.en.md) · [01 · Agent loop](learn/01-agent-loop/README.en.md) |
| Focus | Move a record, reproduce the failure and keep the evidence. | [02 · Context window](learn/02-context-window/README.en.md) · [03 · Filtering](learn/03-context-management/README.en.md) |
| Checkpoint | Stop a process during a save. Which work survives? | [04 · Recovery](learn/04-recovery/README.en.md) |
| Resume | Check changed evidence and avoid repeating an action. | [04 · Recovery](learn/04-recovery/README.en.md) · [05 · Handoffs](learn/05-handoff/README.en.md) |
| Evaluate | Does a shorter prompt help when you count failed tasks? | [06 · Evaluation](learn/06-evaluation/README.en.md) |

## Reproduce the results

From the course root, run the offline checks. Expect seven PASS lines. Some data and terminal messages are in Chinese. The [English reproduction guide](docs/REPRODUCE.md) explains the output.

```sh
python3 -B reproduce.py
python3 -B -m unittest discover -s tests
```

Work through [the bill](cases/README.en.md), [the exhibition](cases/transfer/README.en.md) and [the grader](evals/README.en.md). The deterministic exercises use fictional data. Separate reports document [the original comparison](reports/m0-m1.en.md), [process recovery](reports/m2.en.md) and [nine independent model trials](reports/m3.en.md). In that small pilot a blank template used fewer total tokens overall than either alternative. It cannot predict subscription savings.

> **Planned in December 2026 for current models and tools.** Future systems may handle context automatically. Retest the defaults after upgrades and retire steps that no longer help.

## Before sharing

Read [privacy and distribution](PRIVACY.md) and [sources and licensing](SOURCES.md). Keep working state, personal examples and trial logs private. [Version history](CHANGELOG.md) distinguishes the planning date, historical experiments and publication date.

## Questions and feedback

Contact Mingjia Liu at <mingjial@smu.edu> or [open an issue](https://github.com/adlerliu27-ai/agent-context-planner/issues). For a bug report, include the version, operating system and a minimal example. Remove personal paths, private text and credentials before sharing.

The [MIT license](LICENSE) permits commercial use of the original materials. Keep the copyright and permission notices when redistributing copies or substantial portions. No separate approval is required.
