# 00 · Do you need an agent to check a 24% saving?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

A team ran the same ten tasks twice. Plan A kept the full history. Plan B compressed it. An [old report](../../cases/audit/history.json) claims a 24% saving. The team wants to know **how much each successful task cost** and will reject a plan if its success rate drops. You have read access to the bills.

## Name the quantity

The main calls cost 1,000 points under A and 760 under B. Predict what you can verify from those two numbers alone. Write down what you would still need before recommending B.

Run this from the project root, the directory containing `lab.py`. The exercises use Python 3.12+ and its standard library. All costs in this case are fictional points.

```sh
python3 -B -c 'print((760 - 1000) / 1000)'
```

You should see `-0.24`. Complete the sentence “B spent 24% less on ___.” Then check the four source files. Each charge appears in exactly one category.

| Record | What to count | A | B |
| --- | --- | ---: | ---: |
| [main](../../cases/audit/main.json) | Main calls, including failed attempts | 1,000 | 760 |
| [summary](../../cases/audit/summary.json) | Generating summaries | 0 | 140 |
| [retrieval](../../cases/audit/retrieval.json) | Looking up original material again | 0 | 60 |
| [outcomes](../../cases/audit/outcomes.json) | Tasks that passed out of ten assigned | 10 | 8 |

Add the three charges for each plan. Divide each total by that plan's successes. Run both commands and find the read that supplies the denominators. The `full` strategy keeps the entire history. Add `--json` to the lab command for English field names.

```sh
python3 -B -c 'print(1000 / 10, (760 + 140 + 60) / 8)'
python3 -B lab.py run --strategy full --case audit --trace
```

<details>
<summary>Check your arithmetic and recommendation</summary>

| Measure | A | B | Change from A |
| --- | ---: | ---: | ---: |
| Main calls | 1,000 | 760 | −24% |
| Total cost of all attempts | 1,000 | 960 | −4% |
| Cost per successful task | 100 | 120 | +20% |

The fourth read, `outcomes`, explains the reversal. B spread its lower total across fewer successes. Its success rate fell from 100% to 80%, a drop of 20 percentage points. Reject B under the team's rule. The field `answer.lower_cost` ranks plans by cost per success alone. Check the success rate separately.

</details>

## Remove the denominator

Predict which row of the comparison you must withdraw if the outcomes export is empty. Then compare an empty export with a confirmed count of zero.

```sh
python3 -B lab.py run --strategy full --case missing --json
python3 -B lab.py run --strategy full --case zero --json
```

In [missing](../../cases/variants/missing.json), the last read returns `empty`. The success count is unknown and `answer.status` is `insufficient`. In [zero](../../cases/variants/zero.json), the read succeeds and B has zero successes. Division by zero is undefined, so the status is `no_success`. Both runs pass the grader with `errors` equal to `[]`. You can still sum the bills by hand.

## Choose who decides the next step

| Available evidence | Start with | Work to keep |
| --- | --- | --- |
| One complete table | A script | Validate units, check denominators and calculate |
| Four files at known paths | A fixed workflow | Read in order, report gaps and flag conflicts |
| Several versions with leads that depend on earlier findings | Consider one agent | Follow leads, compare versions and decide when to stop |

This audit fits a fixed workflow. The lab uses a deterministic decision rule so you can inspect each turn. Even if a model chooses the next source, a program can still check permissions and [do the arithmetic](../../labs/billing.py).

## Check yourself

1. What would B cost per **assigned** task? Would that change the recommendation?
2. If all four exports moved into one table, which checks could you drop?

<details>
<summary>Answers</summary>

1. `960 / 10 = 96` points per assigned task. The success rate still fell.
2. Drop the search for files and the choice of tools. Keep checks for missing fields, compatible units, overlapping charges, valid denominators and the success rate.

</details>

[Next · Follow a tool call](../01-agent-loop/README.en.md)
