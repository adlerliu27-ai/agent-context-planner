# Did the agent queue the job?

[中文实验手册](README.zh-CN.md) · [Program](lab.py) · [Tests](test_lab.py)

A research assistant should put **one** request to inspect telescope frame F42 in a local queue. The worker disappears before it can reply. Should a second agent enqueue another job?

Predict what happens if the worker stops just before a database commit. Then move the stop to just after that commit. Both workers leave an empty conversation. The next agent needs evidence that distinguishes the two histories.

## Run the lab

From a fresh copy of this directory, use CPython 3.12+ with the standard library including SQLite. Choose your Python executable. On Windows use `py -3` in place of `python3`. The exercise runs offline, uses a fresh temporary directory per case and removes it afterwards. No install, account, model or real queue is needed.

```sh
python3 -I -X utf8 -B -S lab.py --case before
python3 -I -X utf8 -B -S lab.py --case after
python3 -I -X utf8 -B -S lab.py --case unknown
python3 -I -X utf8 -B -S lab.py --case lost-card
python3 -I -X utf8 -B -S test_lab.py
```

Omit `--case` to run all four cases in order. The parent exits with 0 on success. The numbered exits below are deliberate stops inside child processes. Each printed line is one JSON object. Tests should report 10 passed.

## Compare your predictions

| Case | Stop point | Fresh reader | Interpretation |
|---|---|---|---|
| `before` | 41 after insertion and before commit | `seek_authorization` | The known, exclusive fixture has no job. Stop for authorization before a new attempt. |
| `after` | 42 after commit and before reply | `skip` | Both ticket and request match. A deliberate duplicate on a disposable clone adds 0 rows. |
| `unknown` | 42 and the supervisor hides the database | `verify_only` | No authoritative answer is available. The reader does not create a replacement database. |
| `lost-card` | 42, then 43 while emitting the recovery card | `skip` | The effect and generation 2 are already durable. Reissue the card from the verified checkpoint. Generation stays 2. |

The last three cases share the same worker exit. **An exit code alone cannot choose the next action.** In the unknown case the student knows the job committed. The recovering process has less evidence and correctly abstains.

## Trace one request

1. **Record intent.** `setup` stores a pending ticket before launch. A supervisor remembers its digest. This lets the next process compare the intended request with what it finds.
2. **Inject the failure.** `enqueue` inserts into a SQLite table with a unique ticket. The harness starts a fresh interpreter for each worker and calls `os._exit` at the selected boundary. A successful insert alone leaves the transaction unfinished.
3. **Inspect the effect.** `inspect` opens SQLite in read-only mode. It checks both the request and the ticket. A missing store, changed intent or contradictory row causes a safe stop. Only `after` deliberately probes the unique constraint on a separate clone.
4. **Separate progress from a card.** In `lost-card`, the supervisor first confirms the durable job and records the digest of a second checkpoint. A separate child exits before returning a card. A fresh child checks both records, then returns a card without saving a new checkpoint.

The card format here is a teaching example. The supervisor's memory represents an independent record that survives worker failure. A complete supervisor restart would require a separately retained generation, digest and current permission.

## Practice

**A.** Why is `seek_authorization` justified only in this fixture? Name a plausible reason a production system could show an empty table after a successful action.

**B.** Change the test for a reused ticket to use a different payload. Should a matching key alone lead to `skip`? Locate both safeguards.

**C.** Suppose a service sends a message outside SQLite and crashes before recording its receipt. Which action should the next agent take?

<details>
<summary>Answer key</summary>

A. The supervisor created one isolated queue and waited for its only writer to stop. A rolled-back database or stale replica can show an empty table. In production, verify the store and independent receipts first.

B. Conflicting evidence requires review. `inspect` checks the exact tuple. `enqueue` checks the stored request after a uniqueness conflict and raises on a mismatch.

C. Keep the operation pending. Query the service or an independent receipt before any further attempt. A local transaction cannot guarantee exactly-once effects in an unrelated remote service.

</details>

This lab models a process exit with a live supervisor and a single SQLite queue. It does not test power loss, identity authentication, remote transactions or whole-store rollback.
