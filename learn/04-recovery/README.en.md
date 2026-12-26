# 04 · Where can you resume after an interruption?

[中文](README.md) · [Project home](../../README.md) · [Case A](../../cases/README.en.md)

You are checking four records in order, `main`, `summary`, `retrieval` and `outcomes`. After each check, a program saves a numbered snapshot. A new process has access to the same files but none of the previous process's memory.

Predict which facts you can reuse after each interruption.

- **Planned pause.** You have three work units left. Each extraction takes one unit and you reserve one for handoff.
- **Sudden exit.** The program flushed the third snapshot to a temporary file. It exited just before publishing that file as generation 3.

Would you answer differently if the third action were sending a report?

## Watch two processes recover

From the project root, run the following with Python 3.12+. The demo uses temporary local storage and deliberately stops one child process. Your terminal stays open. No account or network access is involved.

```sh
python3 -B -m labs.recovery demo --json
```

Compare `resumed` and `recovered`. In each, use `retained` to find earlier work and `processed` to find new extractions.

| JSON field | Expected observation |
| --- | --- |
| `paused` | Generation 2. Retrieval and outcomes are pending. |
| `resumed` | Generation 4. Cost per success is 100 for A and 120 for B. |
| `crash_exit` and `interrupted` | Child exit code 75. Two committed snapshots and one unpublished file. |
| `recovered` | Starts from generation 2, extracts the last two records and matches `resumed`. |
| `changed` | A new main bill leads to generation 5. Only `main` is extracted again. |

The [interruption code](../../labs/recovery.py) stops the child between a file flush and publication. In [the checkpoint writer](../../skills/agent-context-planner/scripts/continuity.py), `_publish` creates a hard link in the same directory to give the finished snapshot its generation number. A second writer cannot replace an existing number this way. Use local storage that supports hard links. If publication fails, inspect the committed state before continuing.

## Try the restart yourself

Use a fresh private directory for this exercise. If `.local/lesson04` already exists, pick another name and use it for all four runs below. These commands keep your practice files and leave the original bills untouched.

```sh
python3 -B -m labs.recovery run --store .local/lesson04 --budget 3 --json
```

Open `.local/lesson04/teaching/audit/checkpoints/00000002.json`. Check `generation`, `snapshot.facts` and `snapshot.next`. You should find verified notes for `main` and `summary`. Predict the next source before starting a fresh terminal in the same project root.

```sh
python3 -B -m labs.recovery run --store .local/lesson04 --json
python3 -B -m labs.recovery run --store .local/lesson04 --json
```

The first command finishes at generation 4. The second stays there and returns `processed` equal to `[]`. The program still reads the source files to compare fingerprints. It saves the work of extracting fields again. The work units only simulate a budget.

## Change one source

```sh
python3 -B -m labs.recovery run --store .local/lesson04 --case better --json
```

The [new main bill](../../cases/variants/better.json) changes both path and revision. Expect `changed.main` to say `path`. Each stored fact depends on one file, so the program reuses the other three facts and recalculates the totals. B now costs `(500 + 140 + 60) / 8 = 87.5` per success. Its success rate remains below A's.

Try a separate, unused directory for a different failure.

```sh
python3 -B -m labs.recovery run --store .local/lesson04-conflict --case conflict --json
```

All four records are present, yet the state is `needs_review`. The outcomes file supplies two possible counts. Completing collection still leaves the denominator unresolved.

## Check yourself

1. The temporary file parses as JSON. May you promote it automatically?
2. A version label is unchanged but the file contents differ. What can you reuse?
3. A message may already have gone out. What should the next process do?
4. Can a Skill guarantee a final save before a session ends?

<details>
<summary>Answers</summary>

1. No. Publication might have failed or another writer might have committed first. Check the latest numbered snapshot. If it is corrupt or the sequence has a gap, stop and investigate.
2. Recheck the affected facts and recompute every result that depends on them. A fingerprint checks for a content change. The original reasoning still needs evidence.
3. Mark it pending. Check for a receipt within the current permissions. Skip a confirmed send and leave an uncertain send unresolved. An old note cannot authorize a resend.
4. No. The host may end the session without another call. Save at useful milestones while work is underway. A new session can recover only state it can access.

</details>

Use the [Skill guide](../../skills/agent-context-planner/references/guide.en.md) to compare a task checkpoint with reusable knowledge. The next unread file belongs in the checkpoint. A general lesson such as checking the denominator needs a source, a scope and a review date before reuse elsewhere.

[Previous · Choose what to keep](../03-context-management/README.en.md) · [Next · Coordinate a handoff](../05-handoff/README.en.md)
