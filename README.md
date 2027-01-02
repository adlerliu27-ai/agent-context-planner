# Agent Context Planner

[简体中文](README.zh-CN.md) · [Download v0.4.0](https://github.com/adlerliu27-ai/agent-context-planner/releases/tag/v0.4.0) · [Try the Skill](#try-the-skill-without-installing-it) · [Nine lessons](#agent-context-by-example) · [MIT](LICENSE)

**Resume a long AI task with a clear view of what you can still trust.** Agent Context Planner (ACP) is a local Skill you invoke explicitly. Choose what the agent needs to read, save a checkpoint and check what changed before the next session.

Suppose a report says **60% of trips were on time**. The report is untouched, but someone corrected the source from 12 of 20 trips to 10 of 20. Should the agent quote 60% again? In the [v0.4.0 workspace exercise](#can-you-still-quote-the-report), the report needs review. An independent glossary still passes its own check.

## Start here

Choose **one** archive. The full project includes the same 41 Skill files. Check the download against a trusted copy of the [release checksums](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/SHA256SUMS.txt) and extract it into a fresh directory.

| Goal | Download | Where to run commands |
| --- | --- | --- |
| Try ACP on a sample task | [agent-context-planner-v0.4.0.zip](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-planner-v0.4.0.zip) | `agent-context-planner/`, beside `SKILL.md` |
| Run the offline labs | [agent-context-by-example-v0.4.0.zip](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-by-example-v0.4.0.zip) | `agent-context-by-example/`, beside `lab.py`. For the Skill, enter `skills/agent-context-planner/`. |

The Python examples run offline with **CPython 3.12+** and the standard library. No model or API key is needed. Recovery exercises need temporary storage with hard-link support. Some terminal output is in Chinese.

**Windows PowerShell** · Check `python --version`. Replace `python3 -B` with `python -X utf8 -B` throughout, keeping any following flags. In a recovery manifest (`--current`), use forward slashes for `sources.*.path` relative to `--root`, e.g. `records/main.json`.

## Try the Skill without installing it

Someone claims that compressing the context cut costs by 24%. Which records would you check? Run this in the **Skill directory**.

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

Look for `本轮` (read now) beside `main`, `summary`, `retrieval` and `outcomes`. The long `history` goes under `稍后` (later). The estimate leaves 40 characters after reserving space for the answer. Focus reads the supplied brief and plans the lookup. It has yet to open the bills or verify the claim. Without the number of successful tasks, hold the conclusion.

To see a save and a fresh-process recovery, follow the [temporary recovery card exercise](skills/agent-context-planner/references/install.md#try-a-recovery-card). To see the bill and the answer, jump to the [offline demo](#agent-context-by-example).

## Use ACP on your own task

Choose just the [action](skills/agent-context-planner/references/guide.en.md) you need. For a short lookup or a one-off edit, you can usually skip ACP.

| When you need to… | Ask for |
| --- | --- |
| Decide whether a fixed program can do the job | **Design** · Choose a workflow and define when to stop. |
| Find a number buried in a long log | **Focus** · Identify required fields, source versions and gaps. |
| Pause at a milestone before switching sessions | **Checkpoint** · Save verified progress, open questions, actions and the next step. |
| Check for an old snapshot or a submission that may have succeeded | **Resume** · Compare the current scope and evidence with the last verified save. Check outstanding receipts first. |
| Compare two prompting strategies | **Evaluate** · Count failed attempts and measure total cost per successful task. |

### Save now and resume later

In Codex, confirm which [SKILL.md](skills/agent-context-planner/SKILL.md) loaded. The shipped policy disables implicit invocation. Replace the placeholders below with your own values. Use a private local store outside the installation, version control and synced folders. Designate one writer per store.

```text
$agent-context-planner Checkpoint
Project <ID>, task <ID>, exact goal "<goal>".
Read only <approved evidence and scope>. Save only in <private store and card location>.
Record verified facts, gaps, any pending actions and the next step.
Read back the save and report the generation and card anchor.
```

Keep the exact goal, generation and anchor **separately from the card and store**. If you confirmed generation 3 but only generation 2 remains, stop. If every copy of the record rolls back together, ACP may have no way to tell.

```text
$agent-context-planner Resume
Project <ID>, task <ID>, exact goal "<same goal>".
Use <store and card>, independent generation <N> and anchor <SHA-256>.
Current read permission covers <scope>. Verify read-only.
Report what changed, what is still usable and what needs checking. Do not write or repeat actions.
```

- **Lost reply after a submission?** Before an authorized submission, save a unique action ID as pending. On `verify_only`, check the actual destination or its receipt. An unknown result gives no permission to retry. ACP cannot authenticate an external receipt.
- **Session interrupted?** ACP has no background autosave or quota monitor. It cannot recover unsaved work. For an independently reviewed [one-task handoff](skills/agent-context-planner/references/handoff-m3.md#english), `advise` can recommend `reuse` without writing. A missing card may follow a successful save. Verify the committed generation and preview `repair` before explicitly authorizing a same-generation reissue.
- **More than one host?** [Inspect each loaded location](skills/agent-context-planner/references/install.md#inspect-copies-across-hosts). Antigravity can read a specified file. If DeepSeek Harness supports loading by name, verify the returned path. `--inspect-root` inventories selected locations only. The [optional project installer](skills/agent-context-planner/references/install.md#optional-codex-project-setup) targets `.agents/skills/agent-context-planner/`, which may be shared. Leave shared and other hosts’ copies untouched. ACP does not synchronize devices.
- **Existing tasks?** Back up the complete store, including `.receipts`. [Verify v0.3.0 and v0.2.0 in place](docs/UPGRADE.md) without conversion. Keep [v0.1.0 history read-only](docs/UPGRADE.md#inspect-the-old-task). To save again, explicitly [adopt one verified task](docs/UPGRADE.md#adopt-one-task) into a separate new store.

[What changed in v0.4.0](CHANGELOG.md) · [Recovery card reference](skills/agent-context-planner/references/resume-card.md#english-quick-guide) · [Verify the release archives](docs/VERIFY-RELEASE.md#english)

## Agent Context by Example

Run the following from the **full project root**. The labs use fictional data. Start with the question from the Focus exercise.

```sh
python3 -B lab.py demo
```

Expect `full PASS`, `truncate FAIL`, `focus PASS`. The middle failure is intentional. Truncation kept the record of reading the bill but dropped the amount. Run `python3 -B lab.py run --strategy truncate --position end --trace` to move the bill to the end. This time truncation passes.

| Same ten tasks | Main charge | Summary + retrieval | Successful tasks | Cost per success |
| --- | ---: | ---: | ---: | ---: |
| A | 1,000 | 0 + 0 | 10 | 1,000 / 10 = **100** |
| B | 760 | 140 + 60 | 8 | 960 / 8 = **120** |

The main charge fell 24%. Once you count extra costs and failed attempts, **cost per success rose 20%**. These are fictional cost units. [Inspect the bill](cases/README.en.md) or [read the scoring rules](evals/README.en.md).

### Can you still quote the report?

```sh
python3 -B -S -m labs.workspace
```

This v0.4.0 exercise follows 241 sources across three partitions. Compare `correction` and `withdrawn` with the corresponding glossary checks. Both changes put the report under `review`. The glossary returns `ready` on a separate check. ACP leaves the old report intact for review.

The [workspace checker](skills/agent-context-planner/references/workspace.md#english) needs an independently reviewed dependency graph and current permissions for sources and partition histories separately. A draft cannot approve itself. A missing dependency can hide a change. A move needs approval and matching content. `ready` applies only to the evidence checked. Verify the main task and any actions separately. Pause on `review` or `blocked`.

### Nine hands-on lessons

| Question | Start with |
| --- | --- |
| When do I need an agent? | [00 · Choosing a workflow](learn/00-why-agents/README.en.md) · [01 · Agent loop](learn/01-agent-loop/README.en.md) |
| Which evidence fits? | [02 · Context window](learn/02-context-window/README.en.md) · [03 · Filtering](learn/03-context-management/README.en.md) |
| What survives an interruption? | [04 · Recovery](learn/04-recovery/README.en.md) · [05 · Handoff](learn/05-handoff/README.en.md) |
| Did the change pay off? | [06 · Evaluation](learn/06-evaluation/README.en.md) |
| Can I trust an older copy? | [07 · Migration and rollback](learn/07-migration/README.en.md) · [08 · Workspace checks](learn/08-workspace/README.en.md) |

### More experiments

- Compare a crash just before and just after a submission with `python3 -B -S labs/interrupted_actions/lab.py`. [Four scenarios](labs/interrupted_actions/README.md) cover missing evidence and a lost card.
- Try `python3 -B -S -m labs.migration` for missing receipts and snapshots. Explore process recovery with `python3 -B -m labs.recovery demo` and handoffs with `python3 -B -m labs.team`.
- Run `python3 -B -S -m labs.history` for synthetic histories of 10, 100 and 1,000 generations. It measures logical bytes read and command time. Neither tells you how many model tokens or how much quota you used.

**What about real model calls?** In a [small pilot](reports/m3.en.md), three approaches each tried three tasks once. All nine trials passed. The blank form used the fewest tokens overall. The Focus group used a fixed version of the M2 guide. These results cannot establish quota savings for the full Skill.

### Reproduce the checks

```sh
python3 -B -S reproduce.py
python3 -B -S -m unittest discover -s tests
python3 -B lab.py grade --case audit --submission evals/submissions/correct.json
```

Expect eight PASS lines from the first command. See the [reproduction guide](docs/REPRODUCE.md), [original comparison](reports/m0-m1.en.md) and [recovery experiments](reports/m2.en.md).

## Privacy and feedback

The exercises run locally. A host assistant may process anything you share with it under its own settings. Keep checkpoints, cards and logs private. Review [privacy](PRIVACY.md), [sources](SOURCES.md) and [version history](CHANGELOG.md) before sharing. The [MIT license](LICENSE) permits commercial use of the original materials. Retain the copyright and permission notices when redistributing copies or substantial portions.

Contact Mingjia Liu at <mingjial@smu.edu> or [open an issue](https://github.com/adlerliu27-ai/agent-context-planner/issues). Include your version, operating system and a minimal example. Remove personal paths, private text and credentials.
