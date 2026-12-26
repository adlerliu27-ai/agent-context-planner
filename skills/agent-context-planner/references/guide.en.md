# Agent Context Planner

Ask an assistant to read [SKILL.md](../SKILL.md) and choose the action that fits the current request. For a single known field, look it up directly. For a short task, the [one-line template](../assets/short.md) covers the goal, constraints, known facts, gaps, evidence locations and acceptance test.

| Action | Example request |
| --- | --- |
| [Design](#design) | Design a read-only bill audit. When would a formula suffice? Stop at the plan. |
| [Focus](#focus) | Which fields would tell me whether cost per successful task fell? |
| [Checkpoint](#checkpoint) | My session is ending. Save verified progress in the approved local folder and report the generation. |
| [Resume](#resume) | Check outstanding actions and changed sources before continuing from the saved task. |
| [Evaluate](#evaluate) | Compare these paired trials. Show failures and permission violations before token totals. |

Run the optional commands from the folder containing `SKILL.md` with Python 3.12+ and its standard library. They use local files only. Examples and many messages are in Chinese. The translations below identify the decisions to check. Exit code `0` means the command ran, even if the result calls for a pause. Code `2` signals an input or state error.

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

> demo-bill / total-01 · Check the total in CNY. Main charge 100 CNY from main.json v1. Recheck on return. No external actions. Next check the amount and unit in fee.json.

**Session one.** Use a fresh `.local/demo` in a writable private copy for this synthetic exercise. For real work, choose a trusted, unsynced local store per user outside version control. Project and task IDs organize records and provide no authentication.

```sh
python3 -B scripts/continuity.py probe --root assets/recovery --current assets/recovery/current.json
python3 -B scripts/continuity.py checkpoint --store .local/demo --root assets/recovery --current assets/recovery/current.json --input assets/recovery/checkpoint.json --base 0
```

- [current.json](../assets/recovery/current.json) gives `project`, `task`, `goal`, `read` and `sources`. Each ID maps to a literal file `path` relative to `--root` and a `revision`. Avoid symlinks. `probe` reads and hashes **every** file allowed by `read`.
- [checkpoint.json](../assets/recovery/checkpoint.json) holds only `reason`, `facts`, `questions`, `next` and `effects`. Pair each verified `note` with the file's `sha256` at verification. Here only the [main charge](../assets/recovery/main.json) has been checked. A matching digest shows unchanged bytes. Check the meaning yourself.
- For `reason`, choose `milestone`, `quota`, `handoff`, `before_effect`, `after_effect` or `complete`. Record the store, project, task and returned `generation` of `1`. Use `--base 0` for the first save and the latest verified generation thereafter. Each save is a complete snapshot. If another writer saves first, resume and reconcile before saving again.

## Resume

**Session two.** Confirm access to the handoff, rebuild the current manifest from today's scope and use the same store. This example assumes unchanged permission.

```sh
python3 -B scripts/continuity.py resume --store .local/demo --root assets/recovery --current assets/recovery/current.json
```

Check the generation and **read `effects` first**. For an authorized external operation, save a unique ID with status `pending` before acting. Preserve every ID in later snapshots. Record a verified outcome with its `receipt` ID.

| Saved status | Resume instruction | What to do |
| --- | --- | --- |
| `pending` | `verify_only` | Check the outcome if authorized. If uncertain, leave it pending. Never resend. |
| `confirmed` | `skip` | Keep the receipt and skip the operation. |
| `not_executed` | `new_authorization_required` | A new attempt needs fresh authorization and a new ID. |

Review `reusable` facts. If the goal, path, revision or file contents changed, revisit `changed` items from the earliest affected step. Leave `blocked` sources alone and inspect `pending` gaps. A null `next_read` may reflect an unresolved operation or missing access. Check acceptance criteria separately. Treat `historical_hint` and old questions as context only.

Here `reusable.main` gives 100 CNY and `next_read` points to `fee`. Open the [fee record](../assets/recovery/fee.json) to verify 3 CNY, then compute **103 CNY**. Resume only produces the plan. If generations have gaps or the latest record is damaged, preserve the store and pause recovery.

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
