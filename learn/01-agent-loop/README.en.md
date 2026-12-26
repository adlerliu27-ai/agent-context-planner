# 01 · Who decides to retry a failed read?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

You are checking two bills. You need three charges and a success count for each plan. The first request for the summary charge fails. Would you enter zero, try again or stop?

Assume the error lasts for one request and the tool can only read. Sketch the next two actions. Leave space beside each one for the evidence it returns.

## Follow one request

Run this from the project root with Python 3.12+. The lab uses local files and standard library code. The `focus` strategy keeps the fields you need and a reference to each source.

```sh
python3 -B lab.py run --strategy focus --case audit --max-steps 8 --trace
```

Find `#2 read(summary) → ok`. The trace shows visible records under `可见` and omitted records under `遗漏`. Look at the turn **after** the call. That is the first time the rule can use the new amount.

| Step | What to check |
| --- | --- |
| Assemble context | Which records and receipts are visible at the start of the turn? |
| Choose an action | Which source does the rule request next? |
| Run the tool | Did the runtime read an allowed source? |
| Receive an observation | Did it return a row, an empty result or an error? |
| Decide again | Can the rule answer, or does it need another call? |

That sequence is the agent loop. Here [choose](../../labs/agent.py) is a deterministic rule. The [read tool](../../labs/tools.py) handles file access. You can inspect the input to each decision without calling a model.

## Make the second call fail

Keep the same strategy and tool limit. Change only the case.

```sh
python3 -B lab.py run --strategy focus --case retry --max-steps 8 --trace --json
```

Match each `calls[].call_id` with its `result.call_id`. Compare the two calls whose `source` is `summary`. Then search `frames[3].input` for `140`. Array indexes start at zero. Which call first supports the claim that B spent 140 points?

<details>
<summary>Compare the trace with the successful run</summary>

| Case | Summary calls | Tool calls | Decision turns |
| --- | --- | ---: | ---: |
| `audit` | #2 returns `ok` | 4 | 5 |
| `retry` | #2 returns `retryable`, #3 returns `ok` | 5 | 6 |

Only call #3 supplies the [summary charge](../../cases/audit/summary.json) in the retry case. Reading the bill again adds one tool call. Count the charge once. The final turn answers without using a tool, so it falls outside `--max-steps`.

</details>

## Test two reasons to stop

Run these commands separately. The first deliberately limits the lab to one tool call. Expect exit code 1 because the audit is incomplete.

```sh
python3 -B lab.py run --strategy focus --case retry --max-steps 1 --json
```

For the second, restore the original limit and use a [file with conflicting counts](../../cases/variants/conflict.json).

```sh
python3 -B lab.py run --strategy focus --case conflict --max-steps 8 --json
```

You should see `step_limit` in the first answer and `conflict` in the second. Reporting a genuine conflict passes the grader. Repeating a read helps when a temporary error clears. For an empty file, look for another authorized source. For conflicting rows, keep both and check which applies.

## Check yourself

1. Which files did the one-call run prove were missing?
2. Would doubling the call limit settle the conflict?
3. If a request to send a report timed out, would the same retry rule be safe?

<details>
<summary>Answers</summary>

1. None. Only `main` was read. The loop stopped before it could even encounter the temporary error. `summary`, `retrieval` and `outcomes` are unchecked.
2. No. B has both 8 and 9 successes in the same export. You need evidence of scope or precedence to choose a count.
3. The report may already have gone out. Check the receipt or current state within your permissions. Leave the action pending if you cannot establish what happened. A timeout alone cannot justify a second send.

</details>

[Previous · Choose an approach](../00-why-agents/README.en.md) · [Next · Inspect the context window](../02-context-window/README.en.md)
