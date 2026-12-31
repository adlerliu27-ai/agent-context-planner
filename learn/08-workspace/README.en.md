# 08 · The report still says 60%. Can the agent use it?

[中文](README.md) · [Project home](../../README.md) · [Workspace reference](../../skills/agent-context-planner/references/workspace.md)

A fictional transit survey records 12 on-time trips out of 20. A reading note in Chinese summarizes the sample. An analyst computes the rate and a report says **60%**. A correction changes the original count to 10. Every downstream file still has its original bytes.

**Predict the next action.** Should an agent reuse the report, edit the conclusion immediately or pause to recheck the affected chain? What about a separate glossary in the same project?

## 1. Trace the two branches

From the full project root, run Python 3.12+ on a local filesystem that supports hard links. On Windows replace `python3 -B` with `python -X utf8 -B`. Both exercises use the standard library, create temporary fixtures and clean them up on normal exit. They require no installation, model, account or network.

```sh
python3 -B -S -m labs.workspace
python3 -B -S -m labs.workspace --json
```

[The exercise](../../labs/workspace.py) adapts 241 synthetic sources into three evidence partitions of 100, 100 and 41. Read the arrows from input to result.

```text
p001                  p002                 p003
s000 survey    ->     s100 note     ->     s200 calculation  ->  s201 report
                                           s219 terms        ->  s220 glossary
```

A partition bounds one journal. A dependency can cross that boundary. To check `s201`, the agent traces three upstream sources and checks all four files, twice each.

| Case | Expected decision | Evidence checks | What to notice |
|---|---|---:|---|
| `whole` | ready | 482 | All 241 files are checked twice. |
| `claim` | ready | 8 | The four required sources span three partitions. |
| `glossary` | ready | 4 | The two sources share one partition. |
| `move_pending` | review | 0 | A matching logical ID alone cannot approve a move. |
| `move_approved` | ready | 8 | The new path is independently approved and the evidence still matches. |
| `old_pin` | blocked | 0 | The earlier permit digest fails against the new record. |
| `correction` | review | 8 | One changed source affects four entries. |
| `glossary_after_correction` | ready | 4 | The unrelated glossary remains usable. |
| `access_revoked`, `withdrawn`, `history_denied` | review | 0 | Each restriction independently stops the report check. |
| `glossary_after_withdrawal`, `permitted_history` | ready | 4 | The glossary has all required permissions. |

**Check your prediction.** The revised count suggests 10 / 20 = 50%. The agent should verify the corrected source and its downstream interpretation before presenting a new conclusion. The lab reports `review` and leaves the report alone. It restores the synthetic count before testing permissions, isolating the cause of each result.

The `Files` and `Hashes` columns cover evidence only. A zero still allows control metadata checks. The `read` grant covers original files. The `history` grant separately covers entire partition journals, which can contain older notes. If old notes also become restricted, remove the affected history grant. A `ready` result only covers the evidence in scope. Confirm the primary task and any pending external action separately.

The program creates its own approvals for a known synthetic answer. In a real project, a trusted reviewer must check the source list, dependencies and permissions. Keep the latest permit digest and epoch outside the workspace. If the whole directory and every independent record roll back together, the old state can appear valid.

## 2. Measure the cost of a longer history

**Predict again.** If a request still needs only two files, what gets more expensive as a journal grows?

```sh
python3 -B -S -m labs.history --sizes 10 100
python3 -B -S -m labs.history
python3 -B -S -m labs.history --sizes 1000 --json
```

[The second exercise](../../labs/history.py) uses a separate five-file handbook with one already confirmed synthetic operation. It resumes the index and its terms. The first three and final generations use the real writer. Intermediate records are generated in the same format, then the full chain is verified. This measures recovery, not the cost of 1,000 separate durable saves.

The default sizes are 10, 100 and 1,000. Choose one to three different integers from 4 to 1,000. Each case warms up the CLI, counts file reads separately and times three new CLI processes including startup. It rejects different outputs or an altered fixture.

| Generation | Snapshot bytes | Receipt bytes | Evidence bytes | Total logical bytes | Returned bytes |
|---:|---:|---:|---:|---:|---:|
| 10 | 35,086 | 5,338 | 92 | 61,391 | 303 |
| 100 | 352,608 | 54,660 | 92 | 428,270 | 304 |
| 1,000 | 3,529,610 | 549,662 | 92 | 4,100,309 | 305 |

These example counts came from the POSIX shared-lock path on macOS with Python 3.12 and 3.14. The total includes the mode marker and control files. Platforms without this shared lock may reread the chain. Compare `Scans` before comparing totals. Timings depend on your machine and filesystem cache.

**Interpret the result.** The number of selected sources stayed fixed. Snapshot and receipt verification grew with the history. The small increase in returned bytes comes from the generation number. The counter measures payloads returned by Python file reads, excluding directory traversal, metadata calls and code loading. Physical disk traffic, model tokens and quota consumption require separate measurements.

## 3. Apply the lesson

A research summary depends on a revised inclusion rule. A study glossary uses an unrelated terminology sheet. Sketch both dependency chains. Which source and history permissions are needed for each? What independent record could reveal a rolled-back approval?

Compare your sketch with the [input schemas](../../skills/agent-context-planner/references/workspace.md). Missing dependencies need review. No local digest can detect a real prerequisite omitted from both the export and its approval.

[Previous · Migration](../07-migration/README.en.md) · [Tests](../../tests/test_workspace_v4.py) · [Reproduction guide](../../docs/REPRODUCE.md)
