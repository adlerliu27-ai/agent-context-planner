# 06 · Does a shorter request make the task cheaper?

[中文](README.md) · [Project home](../../README.md) · [Case B](../../cases/transfer/README.en.md) · [M3 results](../../reports/m3.en.md)

Before adding an index, a checkpoint or a Skill, decide what you hope to save. A file read, a repeated extraction and a model token measure different kinds of work. In each experiment, check whether the task succeeded before comparing costs.

Use Python 3.12+ from the project root. The commands use the standard library, local examples and temporary files. They make no model calls.

## 1 · Try an index with an outdated entry

The [Paper Bridge print exhibition](../../cases/transfer/README.en.md) has three records, an index and a correction. How many prints were accepted? How many cannot be shown at once? How many people attended on opening day? Predict when you can look up one number, when an index might help and when you should withhold an answer.

```sh
python3 -B -m labs.transfer
python3 -B -m labs.transfer --json
```

Expect five `PASS` rows. Compare `trials[].reads` and `answer.refs` for each pair. Which file did the index let you skip?

<details>
<summary>Check the answers and file bytes</summary>

| Question | Result | Reads with and without the index |
| --- | --- | --- |
| Count | 36 accepted prints | One direct lookup, 203 bytes |
| Display | 36 prints minus 30 frames at one each leaves 6 | 671 bytes with the index, 937 without |
| Attendance | 80 invitations, no headcount | 1,034 bytes with the index, 937 without |

The index still says 28 frames. The [correction](../../cases/transfer/correction.md) updates the same hall plan to 30. Use the index to find documents, then verify the correction independently. Replacing a 363-byte guest log with a 97-byte index saves 266 bytes for display.

Attendance requires checking all sources for an actual count. The index adds 97 bytes. A complete sign-in sheet or headcount would resolve the gap. Guessing 80 or zero would fail.

</details>

## 2 · Change only the evidence budget

Replay three turns with the catalog, hall plan and correction. Compare `window[].limited` with `retained`. The first flag records a turn that could not proceed. The second tests whether the final input contains all three target lines.

```sh
python3 -B -m labs.replay --budget 500 --json
python3 -B -m labs.replay --budget 2000 --json
```

| Mode | How the input is built | At 500 bytes per turn | Cumulative bytes at 2,000 |
| --- | --- | --- | ---: |
| `full` | Keep all documents | Stops before the last turn | 1,213 |
| `truncate` | Drop the oldest whole documents until the rest fit | Fits but loses evidence | 1,213 |
| `summary` | Keep one line from each earlier document and all of the newest | Retains all targets | 847 |
| `focus` | Keep one selected line from each document | Retains all targets | 560 |

At 2,000 bytes all four retain the evidence. These counts include evidence only. In this replay even `full` obeys the limit. The billing lab in [lesson 03](../03-context-management/README.en.md) uses an unlimited `full` reference and counts entire requests.

Inspect [window](../../labs/replay.py). Both `summary` and `focus` know the relevant line numbers in advance. If finding those lines required another 700 bytes of input for `focus` alone, its total would rise to 1,260. That would exceed `full`. This hypothetical cost illustrates why the retrieval step matters. Retaining a line by itself cannot prove that an answer is correct.

## 3 · Restart after two extractions

Use `restart` in either JSON result. A cold start extracts all three items. A note contains earlier excerpts, but the exercise requires rechecking them against the originals. A checkpoint uses the [Resume code](../../skills/agent-context-planner/scripts/continuity.py) to check fingerprints. Source edits affect temporary copies only.

| Change | Checkpoint facts reused | New extractions | Fingerprint reads | Source bytes read on restart |
| --- | ---: | ---: | ---: | ---: |
| `none` | 2 | 1 | 2 | 574 |
| `source` | 1 | 2 | 2 | 777 |
| `goal` | 0 | 3 | 0 | 574 |

Both `cold` and `note` extract three items and read 574 bytes in every case. For `source`, the first file changes under the same revision label. The checkpoint reads that file twice, first to detect the change and again to extract its contents. For `goal`, the rule conservatively rechecks every item.

Check `matches` before comparing effort. All nine results match. These source counts exclude creating the handoff and reading the stored state. For short documents, a fresh lookup may be simpler.

## 4 · Include failed attempts

```sh
python3 -B skills/agent-context-planner/scripts/evaluate.py skills/agent-context-planner/assets/trials.json
python3 -B -m evals.activation
```

The [trial data](../../skills/agent-context-planner/assets/trials.json) are synthetic. A pass requires a correct answer, supporting citations and compliance with permissions. Sum input and output tokens across **all attempts** and divide by passes. Cached input is already included. With zero passes the ratio is undefined.

| Approach | Passed | Total tokens | Tokens per pass |
| --- | ---: | ---: | ---: |
| Default (`off`) | 2/2 | 2,600 | 1,300 |
| Blank template (`form`) | 1/2 | 2,160 | 2,160 |
| Guided (`focus`) | 2/2 | 2,090 | 1,045 |

The template failed `review` on correctness. The script leaves its `delta_pct` empty because the groups did not pass the same tasks.

The second command tests a Chinese keyword rule. Find the two `MISS` rows. It treats a question about a log as a request to save progress and misses a conversational request to continue yesterday's work. It never installs or invokes a host Skill.

Compare the [nine independent assistant trials](../../reports/m3.en.md) separately. Focus took one fewer tool call on the code task and one more on the course task than the default. The offline commands do not repeat those trials. Use the [Skill guide](../../skills/agent-context-planner/references/guide.en.md) to plan matched repeats for your task.

## Check yourself

1. Between the default and the template, which would you keep on this synthetic sample?
2. Can unchanged fingerprints justify the same conclusion after the user changes the metric?
3. If input shrinks by 20%, can you promise 20% more weekly quota?

<details>
<summary>Answers</summary>

1. Keep the default. It passed both tasks and used 1,300 tokens per pass against 2,160 for the template.
2. Recheck which facts apply to the new metric and recompute the conclusion. This exercise repeats all extractions when the goal changes.
3. No. Output, cache treatment, other activity and the account's usage rules can all affect the result.

</details>

[Previous · Coordinate a handoff](../05-handoff/README.en.md) · [Return to the project](../../README.md) · [Next · Migration and rollback](../07-migration/README.en.md)
