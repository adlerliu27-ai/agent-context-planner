# 03 · What can you leave out of a long history?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

The [log](../../cases/audit/history.json) repeats an archive confirmation many times. The [outcomes file](../../cases/audit/outcomes.json) says just once that plan B completed eight tasks. If the next turn needs to compute cost per success, which line would you keep? How would you find it again?

Imagine stopping halfway through the audit. You have checked the main calls and summary charges. Retrieval charges and outcomes are still unknown. Write a four-line note for a colleague with read access. Include the acceptance condition that B's success rate must hold steady or improve.

## Compare two requests with the same limit

Run each command from the project root with Python 3.12+. No external packages or network access are needed. First, put the bill in the middle of the log and keep the newest observations. Expect `FAIL` and exit code 1.

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position middle --trace
```

Now change only the strategy. `focus` asks for selected fields and keeps a pointer to the log without reading the log itself.

```sh
python3 -B lab.py run --case audit --strategy focus --budget 1800 --position middle --trace
```

Check the final turn first. Are all three charges and the success counts visible under `可见`? Add `--json` to inspect `answer.evidence` and the source references in the last `input`. Verify A and B by hand before comparing sizes.

```sh
python3 -B lab.py demo
```

The demo includes `full` as an unlimited reference. It exits with code 0 when it reproduces the expected failure and the fix.

<details>
<summary>Compare the five decision turns</summary>

| Strategy | Largest request, bytes | Sum of requests, bytes | Tool calls | Result |
| --- | ---: | ---: | ---: | --- |
| `full` | 4,311 | 16,189 | 4 | A 100, B 120 |
| `truncate` | 1,791 | 7,193 | 4 | Missing `main` |
| `focus` | 631 | 2,018 | 4 | A 100, B 120 |

The five `focus` inputs contain 158, 300, 408, 521 and 631 UTF-8 bytes. The 1,800-byte limit applies to each request. The cumulative count includes every time the same evidence appears. All three strategies make four tool calls, even though they read different amounts of material.

A pause in the `missing` case passes because the export itself is empty. Here the original bill is complete. Losing a required row during assembly fails the audit.

</details>

## Edit your note

1. **Select fields.** Keep the record ID, revision, plan labels and amounts. A bare `140` loses the link to [B's summary charge](../../cases/audit/summary.json).
2. **Keep a path back.** Leave long output in its file and keep enough detail to locate it within the current permissions.
3. **Remove repetition carefully.** Hide finished work that adds nothing to this decision. Preserve unresolved errors and conflicting claims.
4. **Shorten prose last.** Check each number against its source. Keep the goal, access limits, open questions and next step.

The lab combines several choices in `focus`. It does not isolate the effect of each one or call a model to summarize text. The 140 points belong to B's bill. The lab measures input bytes and calls separately.

## Check yourself

1. Can a colleague reconstruct the first two charges from your note?
2. What would happen if you deduplicated [these rows](../../cases/variants/conflict.json) by record ID and revision alone?
3. Reduce just B's main charge. Should the team adopt B now?

```sh
python3 -B lab.py run --case better --strategy focus --budget 1800 --position middle --json
```

<details>
<summary>A sample note and answers</summary>

> Read only. Compare cost per success for the same ten tasks. Success rate must hold steady or improve.<br>
> Checked `cases/audit/main.json` v1. A 1,000 and B 760.<br>
> Checked `cases/audit/summary.json` v1. A 0 and B 140.<br>
> Read `retrieval.json` and `outcomes.json` in that directory next. Withhold a recommendation until both are verified.

The conflicting rows report 8 and 9 successes for B. Keeping just one would silently choose a denominator.

With [the revised bill](../../cases/variants/better.json), B costs `(500 + 140 + 60) / 8 = 87.5` per success. A costs 100. Although `answer.lower_cost` is now `B`, the success rate still falls from 10/10 to 8/10. Reject B under the stated rule.

</details>

Try the [Skill guide](../../skills/agent-context-planner/references/guide.en.md) on a read-only task of your own. Ask which source is needed next and what can wait. Check whether the shorter input still supports your calculation.

[Previous · Inspect the context window](../02-context-window/README.en.md) · [Next · Resume after an interruption](../04-recovery/README.en.md)
