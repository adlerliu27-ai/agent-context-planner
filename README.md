# Agent Context Planner

[简体中文](README.zh-CN.md) · [Install](skills/agent-context-planner/references/install.md) · [Upgrade from v0.1.0](docs/UPGRADE.md) · [Eight hands-on lessons](#agent-context-by-example) · [MIT](LICENSE)

**You last confirmed generation 3. Today the agent sees only generation 2. Should it continue?** Stop and check first. Agent Context Planner is a Codex Skill for choosing evidence, saving progress and resuming in a new session without repeating a submission.

**v0.2.0** · [Open the Skill](skills/agent-context-planner/SKILL.md) · [Find release assets and checksums](https://github.com/adlerliu27-ai/agent-context-planner/releases)

| Goal | Choose one archive | Start here |
| --- | --- | --- |
| Use the Skill on your project | `agent-context-planner-0.2.0.zip` | Open `agent-context-planner/` and try the example before installing. |
| Learn how an agent resumes | `agent-context-by-example-0.2.0.zip` | In `agent-context-by-example/`, run `python3 -B -S -m labs.migration`. Includes the same Skill. |

Match the asset name and `SHA256SUMS.txt` to the same release. If you have v0.1.0, follow its bundled instructions. Upgrades leave old checkpoints untouched.

## Try the Skill without installing it

A fictional bill claims a workflow cut costs by 24%. You have room for four short records. **Which four would you keep to check the claim?**

Open the folder containing [`SKILL.md`](skills/agent-context-planner/SKILL.md). In the standalone ZIP, open `agent-context-planner/`. In the full project, open `skills/agent-context-planner/`. Paste this into a file-aware assistant there.

```text
Read SKILL.md and use Focus on assets/audit.json.
Which records do we need to compare cost per successful task?
Defer anything unnecessary. Say when you would stop for missing evidence.
Only plan the lookup. Do not open the billing records or write files.
```

To check the selection offline, run this from the same folder with Python 3.12+ and the standard library. No model, API key or extra packages are needed.

**Windows** · Check `python --version` for Python 3.12+. Replace `python3 -B` throughout with `python -X utf8 -B`. In `--current` JSON, write each `sources.*.path` relative to `--root` with forward slashes, for example `records/main.json`.

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

Look for `main`, `summary`, `retrieval` and `outcomes` under `本轮` (now). The long `history` log stays under `稍后` (later). The plan leaves 40 estimated characters free. It only reads the brief. **Without the success count, the agent should withhold the unit cost.**

[Check the result in the lab](#first-experiment) · [Try a two-session checkpoint](skills/agent-context-planner/references/guide.en.md#checkpoint) · [Read the Skill guide](skills/agent-context-planner/references/guide.en.md)

## Use it on your own task

Follow the [project installation guide](skills/agent-context-planner/references/install.md) to preview, install and verify a copy in one trusted project. Then try these as **separate requests in Codex**. Fill in your own paths and use a private local folder outside version control and cloud sync.

In Antigravity, open the target workspace and ask in plain language, for example, “Read `.agents/skills/agent-context-planner/SKILL.md` and use Checkpoint.” The `$agent-context-planner` syntax below is for Codex. The installer only sets up the selected project.

```text
$agent-context-planner Checkpoint
Save verified progress in <private folder>. Include unresolved actions.
Read back the save. Give me the project ID, task ID, folder, generation,
exact goal text (including punctuation) and next step for the next session.
```

```text
$agent-context-planner Resume
Resume <project ID / task ID> from <private folder>. I last confirmed generation <N>.
Check that number and my current permissions first. Stop on a generation mismatch.
Compare my current goal with the exact text from the handoff.
Show changed evidence and unresolved actions. Do not repeat a submission.
```

Save at milestones. The Skill cannot monitor quota or recover unsaved work. **Keep the last confirmed generation outside the store.** Supply it with `resume --expected N` and on subsequent saves. Snapshots and receipts can still agree after both roll back together.

**Research and evaluation** · A metrics file can still be marked `reusable` after its test set or evaluation script changes. Check the dependencies before relying on a result. v0.2.0 checks individual files. [Recovery guide](skills/agent-context-planner/references/guide.en.md#resume) · [Privacy and storage](PRIVACY.md)

## First experiment

**Does the 24% saving survive the audit?** In the full project, switch to the directory containing `lab.py`. The lab runs independently of the Skill and uses the same four records you selected.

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

The companion course starts with the decisions you just made. Choose a question below or follow all eight lessons in order.

| Skill action | Experiment | Lessons |
| --- | --- | --- |
| Design | When is a formula enough? What should an agent retry? | [00 · Choosing a workflow](learn/00-why-agents/README.en.md) · [01 · Agent loop](learn/01-agent-loop/README.en.md) |
| Focus | Move a record, reproduce the failure and keep the evidence. | [02 · Context window](learn/02-context-window/README.en.md) · [03 · Filtering](learn/03-context-management/README.en.md) |
| Checkpoint | Stop a process during a save. Which work survives? | [04 · Recovery](learn/04-recovery/README.en.md) |
| Resume | Check changed evidence and avoid repeating an action. | [04 · Recovery](learn/04-recovery/README.en.md) · [05 · Handoffs](learn/05-handoff/README.en.md) |
| Evaluate | Does a shorter prompt help when you count failed tasks? | [06 · Evaluation](learn/06-evaluation/README.en.md) |
| Upgrade and resume | What if both files disappear? Can you roll back after a new save? | [07 · Migration and rollback](learn/07-migration/README.en.md) |

From the full project root, run `python3 -B -S -m labs.migration`. The fictional bill reaches generation 3 with a total of 103 CNY. Withhold the receipt to see `receipt_missing`. Withhold the snapshot too and the independent generation catches `generation_mismatch`. The lesson uses temporary copies.

## Reproduce the results

From the course root, run the offline checks. Expect eight PASS lines. Some data and terminal messages are in Chinese. The [English reproduction guide](docs/REPRODUCE.md) explains the output.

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
