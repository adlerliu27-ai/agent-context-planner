# 05 · Is this audit worth splitting between agents?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

One worker checks three charges. Another checks the number of successful tasks. Both start from the same empty table and each saves a complete copy. The charges arrive first. Sketch the table after the second save. Can the owner still calculate the cost per success?

Now suppose the first worker never received an acknowledgment and sends the same result twice. What should the owner check before accepting it?

## Compare the two ways to save

Run these commands from the project root with Python 3.12+. The first prints a summary. Its three counts are reads, rereads and handoffs. The second shows the underlying records, deliveries and receipts in JSON.

```sh
python3 -B -m labs.team
python3 -B -m labs.team --json
```

Compare `scenarios.split.reads` with `scenarios.overwrite.reads`. Both workers read the same sources in both runs. The owner checks their findings against the originals. Only the update rule changes.

- **Replace the table.** In `overwrite` the second save replaces all three charges. Look at `answer.evidence`. Only `outcomes` survives. The status is `insufficient`.
- **Let one owner merge.** In `split` the owner adds each verified group to the existing table. Compare `handoffs[0].findings.main` with the [main bill](../../cases/audit/main.json). Check the next delivery against the [outcomes](../../cases/audit/outcomes.json).

Calculate the result before reading `answer.per_success`. A costs `1,000 / 10 = 100` and B costs `(760 + 140 + 60) / 8 = 120`. B also fails the requirement to keep the success rate from falling.

## Replay a delivery

Inspect `scenarios.replay.handoffs`. The first two entries share the operation ID `charges`. Their contents match. The owner has already merged the first delivery, so the second gets an `already_applied` receipt. The owner proceeds to `outcomes`. Applying the same operation again leaves the result unchanged. This property is called **idempotence**.

Now inspect `scenarios.collision.handoffs[1]`. Compare `findings.main` with `checked.main`, including the revision and B's amount. Predict whether the owner can continue.

<details>
<summary>Check all seven scenarios</summary>

| Scenario | Reads | Rereads | Handoffs | Outcome |
| --- | ---: | ---: | ---: | --- |
| `solo` | 4 | 0 | 0 | A 100, B 120 |
| `split` | 8 | 4 | 2 | Owner verifies and merges both deliveries |
| `overwrite` | 8 | 4 | 2 | Three charges disappear |
| `replay` | 8 | 4 | 3 | Exact duplicate skipped |
| `stale` | 7 | 3 | 1 | Incoming main bill says v0, original says v1 |
| `collision` | 7 | 3 | 2 | Same ID and revision, B changes from 760 to 761 |
| `denied` | 4 | 0 | 0 | Workers lack permission to pool their results |

Each scenario starts from scratch. Reads include rereads. Every delivery counts as a handoff, even a duplicate. In the two conflict runs the workers have already read all four sources and the owner has rechecked three charges. The owner stops before merging the outcomes.

</details>

## Decide whether to split

For these four fixed files, one script finishes with four reads. The split doubles the reads and adds coordination. Independent investigations or a requirement for a second review may justify that effort. Measure waiting time, rework and missing evidence before promising a speedup.

[The lab](../../labs/team.py) runs the roles in order and reads real local files containing synthetic data. The inboxes, merged table and operation history live in memory. The exercise cannot establish parallel speed, token cost or how a real access control system behaves.

## Check yourself

1. Would checking the operation ID and version alone catch a changed charge?
2. Yesterday's note says a submission succeeded, but you cannot find a receipt. You have read access today. What can you do?

<details>
<summary>Answers</summary>

1. No. In `collision` both match. Compare the delivered values with the committed result. Preserve both versions of the claim and stop on a discrepancy.
2. Inspect the current result and operation history where allowed. If you still cannot verify the effect, mark it unknown and record where to check next. An old note cannot grant permission to submit or merge again.

</details>

[Previous · Resume work](../04-recovery/README.en.md) · [Next · Evaluate trade-offs](../06-evaluation/README.en.md) · [Skill guide](../../skills/agent-context-planner/references/guide.en.md)
