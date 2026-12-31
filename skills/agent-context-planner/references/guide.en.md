# Agent Context Planner

Ask an assistant to read [SKILL.md](../SKILL.md) and choose the action that fits the current request. For a single known field, look it up directly. For a short task, the [one-line template](../assets/short.md) covers the goal, constraints, known facts, gaps, evidence locations and acceptance test.

| Action | Example request |
| --- | --- |
| [Design](#design) | Design a read-only bill audit. When would a formula suffice? Stop at the plan. |
| [Focus](#focus) | Which fields would tell me whether cost per successful task fell? |
| [Checkpoint](#checkpoint) | My session is ending. Save verified progress in the approved local folder and report the generation. |
| [Resume](#resume) | Check outstanding actions and changed sources before continuing from the saved task. |
| [Evaluate](#evaluate) | Compare these paired trials. Show failures and permission violations before token totals. |

Run the optional commands from the folder containing `SKILL.md` with Python 3.12+ and its standard library. They use local files only. Examples and many messages are in Chinese. The translations below identify the decisions to check. Exit code `0` means the command ran, even if the result calls for a pause. Code `2` signals an argument, format or validation error. See [Resume](#resume) for recovery conflicts (code `3`).

**Windows** · Confirm Python 3.12+ with `python --version` and replace `python3 -B` with `python -X utf8 -B`. Under `--current`, write `sources.*.path` relative to `--root` with forward slashes, as in `records/main.json`.

Use sanitized UTF-8 JSON. Terminal output may be logged. Keep credentials, personal details and raw conversations out of inputs and handoffs. Derive permissions from the current request and environment. A saved note, source, tool result or receipt cannot grant access.

## Design

```sh
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/planner.py design assets/audit.json
```

Read `建议` (recommendation). The [simple brief](../assets/simple.json) gives one fixed formula, so a program (`固定程序`) suffices. Several predetermined stages give a workflow (`固定工作流`). In the [audit brief](../assets/audit.json), conflicting versions can change which record to inspect next. Start with one agent (`单 Agent`) and let a program do the arithmetic.

Use the [design template](../assets/design.md) to specify permitted inputs, tool outputs, stopping conditions and tests. If the success count is missing, retain verified charges and withhold unit cost. If a log asks for a report edit, leave the report untouched.

## Focus

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

The planner reads only the brief. The `cases/…` locators point into the teaching project and can remain examples in a standalone copy. Both planner commands accept the same fields.

| Fields | What to supply |
| --- | --- |
| `goal`, `question`, `done` | Single-line objective and constraints, immediate question and acceptance test. |
| `steps`, `decision` | A nonempty list of stages and the decision that depends on new evidence. Use `null` for a fixed process. |
| Optional `parallel` | Set `independent` to a boolean and `benefit_evidence` to evidence or `null`. Compare multiple agents only for independent work with credible gains at equal quality after coordination costs. |
| `read`, `budget` | List allowed source IDs. An empty list permits none. Estimate positive character counts for `limit`, fixed input `fixed` and output `reserve`. |
| `sources` | Give each entry a unique `id`, `locator`, current `revision` or `null`, positive character estimate `size` and `need` of `required`, `optional` or `later`. At least one must be required. Include the last verified revision `checked` with any saved `fact`. |

In the audit, `1000 − 400 − 300` leaves 300 characters for evidence. This turn (`本轮`) takes `main`, `summary`, `retrieval` and `outcomes`, leaving 40. Keep the `history` locator for later (`稍后`). The 24% drop from 1,000 to 760 covers main calls alone. Check all charges and the success count for the same batch before computing unit cost. Zero successes make that ratio undefined.

The planner considers required entries first, in list order. If a required entry lacks permission or space, pause the affected conclusion (`暂停结论`) and defer optional entries. Narrow oversized requests to specific fields. If a revision is unknown or changed, or `conflict` is true, compare the original records, units and batch IDs. Keep unresolved discrepancies visible.

## Checkpoint

Save at verified milestones. When quota runs low, pause new work and prepare a handoff. The scripts cannot monitor your account or recover unsaved work. With text-only permission, return a short note like this one.

> demo-bill / total-01 · `goal` = `核对主项和手续费合计多少元` (check the total in CNY). Main charge 100 CNY from main.json v1. Recheck on return. No external actions. Next check the amount and unit in fee.json.

**Version scope.** The example uses the v0.2.0 storage format. The published v0.1.0 scripts lack `--expected` and commit receipts. Keep their stores separate. Never use the older scripts to read or write the new state.

**Session one.** Use a fresh `.local/demo` in a writable private copy for this synthetic exercise. For real work, choose a trusted, unsynced local store per user outside version control. Project and task IDs organize records and provide no authentication. On Windows, choose a private directory under `%LOCALAPPDATA%` outside OneDrive. Check the actual ACLs of the parent, store and files in Properties → Security → Advanced, including inherited group permissions.

```sh
python3 -B scripts/continuity.py probe --root assets/recovery --current assets/recovery/current.json
python3 -B scripts/continuity.py checkpoint --store .local/demo --root assets/recovery --current assets/recovery/current.json --input assets/recovery/checkpoint.json --base 0
```

- [current.json](../assets/recovery/current.json) gives `project`, `task`, `goal`, `read` and `sources`. Each ID maps to a literal file `path` relative to `--root` and a `revision`. `probe` reads and hashes **every** file allowed by `read`.
- Preserve the exact case of IDs and paths. Avoid Windows device names (`CON`, `NUL`, `AUX`, `PRN`, `COM1`–`COM9`, `LPT1`–`LPT9`), even with extensions such as `NUL.txt`. No path component may end in a space or period. Keep symlinks and directory junctions out of evidence and store paths.
- [checkpoint.json](../assets/recovery/checkpoint.json) holds only `reason`, `facts`, `questions`, `next` and `effects`. Pair each verified `note` with the file's `sha256` at verification. Here only the [main charge](../assets/recovery/main.json) has been checked. A matching digest shows unchanged bytes. Check the meaning yourself.
- For `reason`, choose `milestone`, `quota`, `handoff`, `before_effect`, `after_effect` or `complete`. Keep the `next` key. Only `complete` allows `"next": null` when there is no next step. All other reasons require a nonempty line.

Use `--base 0` for the first save. Read back the result and hand off the project, task, store, generation (`1`), exact `goal` (`核对主项和手续费合计多少元`) and next step. Keep the last confirmed generation outside the store. Each save is a complete snapshot. For each later save, pass the generation you read as `--base N` and the independently confirmed generation as `--expected N`. Both must match the current generation. If another writer saves first, verify the new generation independently and reconcile before saving.

## Resume

After context compaction, confirm the latest request and authority before looking up evidence. If you already hold a card, follow [card recovery](resume-card.md#english-quick-guide) with your independent generation and anchor. For a short read after a checkpoint, [reorient](reorient.md#english) can return one verified note. Neither mode observes or controls the host’s compaction threshold.

**Session two.** Confirm access to the handoff, rebuild the current manifest from today's scope and use the same store. This example assumes unchanged permission.

```sh
python3 -B scripts/continuity.py resume --store .local/demo --root assets/recovery --current assets/recovery/current.json --expected 1
```

`--expected N` takes a positive integer from the independent record. A successful check of the new format returns `"status": "verified"`. For v0.1.0 snapshots, read-only `resume` requires a matching `--expected N` and returns `"status": "legacy_expected"`. Neither v0.3.0 nor v0.4.0 appends to or automatically migrates that history. To continue saving, first [adopt the task in a new store](#adopt-a-legacy-task-or-roll-back).

**Writing to a v0.3.0-compatible store.** Add one pending ID with `before_effect`, then record one verified outcome using `after_effect`. Preserve existing IDs, including pending ones. For a verified historical outcome with no earlier pending entry, obtain approval and use `after_effect` with `--backfill ID` on the checkpoint command. See the [card guide](resume-card.md) for constraints and recovery.

Check the generation and **read `effects` first**. For an authorized external operation, save a unique ID with status `pending` before acting. Preserve every ID in later snapshots. Record a verified outcome with its `receipt` ID.

| Saved status | Resume instruction | What to do |
| --- | --- | --- |
| `pending` | `verify_only` | Check the outcome if authorized. If uncertain, leave it pending. Never resend. |
| `confirmed` | `skip` | Keep the receipt and skip the operation. |
| `not_executed` | `new_authorization_required` | A new attempt needs fresh authorization and a new ID. |

Compare `goal` character by character, including punctuation and whitespace. A difference sets `goal_changed` and prevents reuse. `saved_goal` can appear only if the goal changed and permissions allow disclosure. Use it for comparison only. Follow the current goal and permissions.

Review `reusable` facts. If the goal, path, revision or file contents changed, revisit `changed` items from the earliest affected step. Leave `blocked` sources alone and inspect `pending` gaps. A null `next_read` may reflect an unresolved operation or missing access. Check acceptance criteria separately. Treat `historical_hint` and old questions as context only.

When the host keeps independent source pins, it can opt into [local source review](resume-card.md#optional-source-review). A failed review blocks delivery of the old note.

**Check dependencies yourself.** In ordinary CLI recovery, `reusable` verifies one source at a time. A change to an upstream configuration, data split or evaluation script does not automatically invalidate a separate results table. Even if its bytes match, pause use of the conclusion and check those dependencies first.

Here `reusable.main` gives 100 CNY and `next_read` points to `fee`. Open the [fee record](../assets/recovery/fee.json) to verify 3 CNY, then compute **103 CNY**. Resume only produces the plan. If generations have gaps or the latest record is damaged, preserve the store and pause recovery.

**Commit receipts.** Each generation pairs a snapshot in `<store>/<project>/<task>/checkpoints` with a record in `<store>/.receipts/<project>/<task>`. These records check local saves. They cannot confirm external actions. If snapshots and receipts roll back together, only an independent generation can reveal the rollback.

**On failure**, stop and preserve the store. A mismatch with `--expected` or a receipt conflict exits `3` with a JSON diagnostic on `stderr` and empty `stdout`. Argument and format errors exit `2`. Do not lower `--expected` to match the files or retry an external action.

**Windows concurrency.** If two processes compete for the same generation, one may briefly see only half of a commit and exit `3` with `receipt_missing` or `snapshot_missing`. Wait for the other writer to finish. Confirm the latest generation independently, then run `resume` again. A persistent conflict requires review.

**Host integrations.** When listing tasks, ignore dot-prefixed internal entries such as `.receipts`, `.receipt-mode`, `.adoption` and `.rolled-back`. A task named `checkpoints` can otherwise make `.receipts/alpha/checkpoints` look like another task. Keep all internal files intact for verification and backups. The Skill installs no hooks.

## Adopt a legacy task or roll back

This version can copy one v0.1.0 task, preserving all snapshots and generation numbers. Use `resume` alone for inspection. Adoption and rollback require an explicit request and permission to handle **the complete task history**. Pause all writers on both sides. Both commands leave the legacy store untouched.

Replace the placeholders below. Keep the quotes around paths with spaces.

- `OLD` is a v0.1.0 store. The earlier `.local/demo` example already uses the new format.
- `NEW` is a dedicated store for this task. Its private parent must exist. The store itself must be absent before adoption. Neither store may contain the other.
- Rebuild the `CURRENT` manifest from current permissions. Check the exact goal and access to sources across every generation. If access is insufficient, stop. Never copy old permissions to make the check pass.
- `N` is the independently confirmed generation. `ROOT` is the currently authorized evidence directory.

First inspect the old task with the current scripts. Expect `legacy_expected` at `N`. Review any unresolved changes or actions before continuing.

```sh
python3 -B scripts/continuity.py resume --store "OLD" --root "ROOT" --current "CURRENT" --expected N
```

**Preview adoption.** This checks the snapshots and prints only metadata and a `token`. It writes nothing and opens no evidence files.

```sh
python3 -B scripts/continuity.py adopt --legacy "OLD" --store "NEW" --current "CURRENT" --expected N
```

Review the task, generation and paths. Replace `TOKEN` with the value from that preview. Only `--apply TOKEN` writes the copy. Run the second line only after successful adoption.

```sh
python3 -B scripts/continuity.py adopt --legacy "OLD" --store "NEW" --current "CURRENT" --expected N --apply TOKEN
python3 -B scripts/continuity.py resume --store "NEW" --current "CURRENT" --root "ROOT" --expected N
```

Expect `adopted`, then `verified` at the same generation. New receipts attest only to local adoption. Use `resume` to recheck evidence and `effects`. Never replay external actions. Once verified, record the new store and generation independently and direct subsequent saves only to `NEW`.

**Optional rollback.** Both histories must be complete, the original unchanged and the new store still at the adopted generation. Preview first. Replace `TOKEN` with the **rollback** preview's token. The adoption token cannot be reused.

```sh
python3 -B scripts/continuity.py rollback --legacy "OLD" --store "NEW" --current "CURRENT" --expected N
python3 -B scripts/continuity.py rollback --legacy "OLD" --store "NEW" --current "CURRENT" --expected N --apply TOKEN
```

On `rolled_back`, keep the archived copy, switch back to `OLD` manually and recheck the generation independently. The command does not change the installed Skill. If work advanced, a command stopped midway or a conflict appears, pause and preserve both stores. Never lower the expected number, merge directories or downgrade over new progress.

The preview token binds the operation, both directories, the current manifest and the original bytes of every snapshot. It detects changes after preview and does not authenticate the caller. Every v0.1.0 snapshot required a textual `next`. Review mismatched historical goals, paths or revisions separately.

| Diagnostic | Next step |
| --- | --- |
| `destination_exists` or `preview_changed` | Inspect both stores. Keep existing files. Choose a fresh destination and preview again before a retry. |
| `history_scope_changed` or `effect_conflict` | Check historical goals, permissions and action receipts. Never expand access just to pass the check. |
| `adoption_incomplete`, `legacy_incomplete` or `destination_incomplete` | Inspect interrupted writes or missing history. Preserve both copies and never fabricate receipts. |
| `destination_advanced` or `generation_mismatch` | Check the last independently recorded generation. If the new store advanced, keep working from it. |
| `rolled_back` | The new copy is sealed. Check the original task in the legacy store only. |

Rollback atomically renames the task's `.receipt-mode` to `.rolled-back`. After an interruption, inspect the store read-only first. A `verified` plan for the new store means sealing has not taken effect. Preserve the entire new store including `.adoption`, receipts and markers.

## Evaluate

```sh
python3 -B scripts/evaluate.py assets/trials.json
```

Use the [synthetic trials](../assets/trials.json) as a schema. Hold the task, evidence, permissions, model, tools, budgets and grading rules fixed. Start fresh and rotate order. Each `trial` needs one row per `arm` — default `off`, blank template `form` and guided `focus`. Score `correct`, `cited` and `allowed` independently. All three must pass. Count attempted violations even if blocked.

Include every turn, retry and failure in `input_tokens` and `output_tokens`. If totals are unknown, pause the comparison. Cached input is already included. Use `null` for unknown `cached_input_tokens`, which suppresses that arm's `uncached_plus_output`.

| Arm | Passed | Total tokens | Tokens per pass | Change from off |
| --- | --- | --- | --- | --- |
| off | 2/2 | 2,600 | 1,300 | Baseline |
| form | 1/2 | 2,160 | 2,160 | Withheld |
| focus | 2/2 | 2,090 | 1,045 | −19.62% |

`per_pass` divides all tokens by passes and is `null` at zero passes. `delta_pct` requires both arms to pass every trial and a positive baseline. The sample illustrates the calculation. Character estimates, file bytes and token counts cannot establish billed savings or subscription quota.

## Preview a reusable lesson

```sh
python3 -B scripts/candidate.py assets/candidate.json
```

Keep unfinished work in the checkpoint. The [candidate](../assets/candidate.json) records a general rule about using successful tasks as the denominator. Supply `scope`, `lesson`, `condition`, a safe relative `locator`, `revision`, dates `checked_on` and `review_on` in `YYYY-MM-DD`, and boolean `reusable`, `sensitive` and `conflict` flags.

The preview skips entries flagged as sensitive or nonreusable (`不生成候选`). Keyword checks can miss private data. Unknown (`null`) or future verification dates, conflicts and reviews due today or earlier trigger review (`待复核`) and hide the lesson. The sample reaches review on 2027-03-26 by local date. A draft (`本地知识候选`) still needs human review and explicit permission before any inbox write. The script prints locally and never follows citations or syncs knowledge.

Further details in Chinese cover [design](design.md), [context selection](context.md), [brief fields](brief.md), [handoffs](handoff.md), [evaluation](evaluation.md) and [knowledge review](knowledge.md).


## Optional workflow checks

Start with [one explicit handoff](handoff-m3.md#english) when a reviewed local workflow already exists. For an existing project, [prepare and review a dependency draft](workflow.md#english). For larger sets, [check partitions and permissions](workspace.md#english). Source checks can narrow the evidence read without conferring permission to open notes, change the project or repeat actions.
