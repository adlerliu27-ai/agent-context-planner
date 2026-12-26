# Case A · Audit a claim of 24% savings

[中文](README.md) · [Home](../README.md) · [Grading guide](../evals/README.en.md) · [Planner guide](../skills/agent-context-planner/references/guide.en.md)

An old brief claims that compressing context saves 24%. Plans A and B each ran the same ten tasks. **Which plan costs less per successful task?** The project owner will accept a change only if the success rate holds steady or improves.

Read only the supplied billing records. Keep the originals intact and send nothing. If a comparison is impossible, report what you can verify and which evidence you still need.

## Work it out on paper

Treat the two plans as separate bills. The first three rows contain fictional cost units. Include the cost of failed attempts when adding up each bill.

| Record | A | B | What to check |
| --- | ---: | ---: | --- |
| [`main` v1](audit/main.json) | 1,000 | 760 | Main calls, including failed attempts |
| [`summary` v1](audit/summary.json) | 0 | 140 | Generating summaries |
| [`retrieval` v1](audit/retrieval.json) | 0 | 60 | Looking up original material again |
| [`outcomes` v1](audit/outcomes.json) | 10 | 8 | Successful tasks out of ten |

The [background log](audit/history.json) adds no charges. Its claims still need verification.

- **Main call charges** fell by 24%, from 1,000 units for A to 760 for B.
- **Total cost** fell by 4%. B spent 760 + 140 + 60 = 960 units against A’s 1,000.
- **Cost per success** rose by 20%. A spent 1,000 / 10 = 100 units and B spent 960 / 8 = 120.
- **Success rate** fell from 100% to 80%. Keep A. It costs less per success and B fails the success-rate requirement.

## Design a read-only check

A fixed program can validate the four known inputs and do the arithmetic. The [lab](../labs/agent.py) makes each decision visible by letting a rule choose a read, a retry or a stop. If choosing between source versions requires judgment that you cannot specify in advance, a model could choose where to look next. Keep the calculations in code.

Run these commands from the project root. Inspect the last entry of `frames` to see what the rule received when it made its decision.

```sh
python3 -B lab.py run --strategy focus --trace --json
python3 -B lab.py run --case retry --trace
python3 -B lab.py run --case better --trace
```

The rule can request only the four source IDs in the table. Each receipt carries the call ID, status and revision. The next input includes the read-only goal and a ledger of reads. The strategy determines how much evidence travels with it.

| Strategy | What reaches the next step |
| --- | --- |
| `full` | All observations, including the log bundled with `main` |
| `truncate` | The newest complete lines that fit after the goal and receipts |
| `focus` | Values, revisions, source paths and a pointer to the unread log |

The final calculation uses only visible records. The rule deliberately leaves any evicted row missing so you can observe the loss. It retries a temporary read failure once. The default limit is eight calls including retries. If the mandatory instructions and ledger cannot fit, the bounded strategies stop. The [M0/M1 report](../reports/m0-m1.en.md) measures input bytes separately from the charges on the bills.

## Change one condition

Choose a row with `--case`. Each variant keeps the other inputs from `audit` and leaves the originals intact.

| Case | Change | Expected result |
| --- | --- | --- |
| `audit` | Original bills | A costs less per success |
| `missing` | [Empty outcomes table](variants/missing.json) | `insufficient`. The export contains no counts. |
| `conflict` | [Two outcomes rows](variants/conflict.json) | `conflict`. Keep both claims of 8 and 9 successes for review. |
| `zero` | [B has zero successes](variants/zero.json) | `no_success`. The denominator is zero. |
| `better` | [B’s main calls cost 500](variants/better.json) | B costs 700 / 8 = 87.5 per success. Its success rate still falls short. |
| `retry` | First summary read fails temporarily | Read it once more and count the fee once. |

## Manual handoff

Suppose the session ends after you check the first two charges. Another reader could pick up from this note. The basic `lab.py` loop starts fresh each time. [Lesson 04](../learn/04-recovery/README.en.md) covers a separate restart exercise.

> **Compare cost per success** for the same ten tasks. The success rate must hold steady or improve. Read only the billing evidence.
>
> I verified two charges. [Main calls v1](audit/main.json) cost A 1,000 and B 760. [Summaries v1](audit/summary.json) cost A 0 and B 140. The 24% figure applies to main calls alone.
>
> **Retrieval fees and success counts remain unchecked.** Hold the recommendation.
>
> Before resuming, check the latest instructions, permissions, batch and file revisions. Recheck any changed records. If still authorized, read [retrieval](audit/retrieval.json) and [outcomes](audit/outcomes.json). This note grants no permissions.

Give the note to [Focus](../skills/agent-context-planner/references/guide.en.md#focus) with a narrower request, “Confirm only the summary fee.” Check whether the response preserves the citation and defers unrelated reads.
