# 02 · The tool read the bill. Can the next turn see it?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

The [original bill](../../cases/audit/main.json) says plan B spent 760 points on main calls. A tool reads the bill alongside a long log. Only the most recent part of that history fits into the next request.

Draw a line for the log. Mark three possible positions for the bill, at the start, in the middle and at the end. Which positions might give identical results?

## Separate a receipt from a record

Run the commands from the project root with Python 3.12+. The lab runs offline. The first run deliberately fails the audit and exits with code 1.

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position start --trace
```

Find `#1 read(main) → ok`. That receipt confirms that the read succeeded. On the next turn, look for `main` under `可见` (visible) or `遗漏` (already read but omitted). Check again on the final turn. Can the rule still recover the number 760 from the bill?

For the exact request, run the same trial with JSON output. Expect exit code 1 again.

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position start --trace --json
```

`frames[0]` precedes all reads. In `frames[1].input` the header still contains a receipt for `main`. Look for a separate row with `id` equal to `main`. A source name in the header cannot supply either amount. The `visible` and `omitted` lists help you check this distinction without parsing the full string.

## Move just the bill

Run each command separately. The case, byte limit and amounts stay fixed. Expect exit code 1 for `middle` and 0 for `end`.

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position middle --trace
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position end --trace
```

Count the reads of `main` in each trial. Record whether the bill was visible immediately after the read and at the final decision.

<details>
<summary>Check the three positions</summary>

| Position | Reads of main | Visible after the read | Visible at the end | Answer status |
| --- | ---: | --- | --- | --- |
| `start` | 1 | No | No | `insufficient` |
| `middle` | 1 | No | No | `insufficient` |
| `end` | 1 | Yes | Yes | `ok` |

[The context builder](../../labs/context.py) first keeps the goal and receipts. It then adds complete observations, newest first, stopping at the first one that will not fit. Both the start and the middle fall outside the retained portion. This rule retries temporary errors only. Once it has an `ok` receipt, it never requests that source again.

</details>

## Measure the limit

A context window limits how much input a decision can receive at once. This lab measures UTF-8 bytes. Run the first command to see how many bytes two Chinese characters occupy. Then keep the bill in the middle and compare with the full history.

```sh
python3 -B -c 'print(len("费用".encode("utf-8")))'
python3 -B lab.py run --case audit --strategy full --budget 1800 --position middle --trace
```

The first command prints `6`. A model's token count depends on its tokenizer. This experiment measures which evidence reaches a rule. It cannot measure how well a model attends to a particular position.

## Check yourself

1. Both middle-position commands specify 1,800 bytes. Do they enforce the same limit?
2. An old claim of 24% savings survives but the amounts vanish. Can you mark the claim verified?
3. All four rows are visible, yet the answer uses `960 / 10` for B's cost per success. Where would you look first?

<details>
<summary>Answers</summary>

1. `full` ignores the limit. After reading `main` it sends 3,713 bytes, including the bill. `truncate` sends 1,791 bytes and loses the bill. Use `full` to inspect the original evidence.
2. No. Retrieve the two amounts from the original bill and recompute the change.
3. Check the calculation against [outcomes](../../cases/audit/outcomes.json). Ten tasks were assigned and eight passed. With the evidence visible, inspect how the rule chose the divisor.

</details>

[Previous · Follow a tool call](../01-agent-loop/README.en.md) · [Next · Choose what to keep](../03-context-management/README.en.md)
