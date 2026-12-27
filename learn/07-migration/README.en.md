# 07 · Can a consistent history still lose progress?

[中文](README.md) · [Project home](../../README.md) · [Upgrade guide](../../docs/UPGRADE.md)

A bill has a [main charge](../../skills/agent-context-planner/assets/recovery/main.json) of 100 CNY. In generation 1, the agent is unsure whether an acknowledgement reached its recipient. Generation 2 records confirmation. Only the fee remains to be checked. You record **generation 2** outside the store and upgrade the Skill.

## Predict, then run

1. Should the next session send the acknowledgement again or read [the fee](../../skills/agent-context-planner/assets/recovery/fee.json)?
2. What changes if you roll back immediately after adoption versus after saving generation 3?
3. Suppose the generation 3 snapshot and commit receipt disappear together. The first two generations still match. How could the agent know it had made more progress?

From the full project root, use Python 3.12+. On Windows replace `python3 -B` with `python -X utf8 -B`.

```sh
python3 -B -S -m labs.migration
python3 -B -S -m labs.migration --json
```

[The lab](../../labs/migration.py) builds two fictional snapshots in the v0.1.0 format and calls the [current Skill](../../skills/agent-context-planner/scripts/continuity.py) in a fresh process for each command. Use local temporary storage that supports hard links. No messages are sent, no personal stores are read and no network connection is needed. Each run starts fresh.

## Follow the same history down two paths

Inspect `legacy` first. With the independent generation 2, the old store returns `legacy_expected` for read-only inspection. Both branches preview and confirm `adopt`, copying the snapshots to separate new directories.

| Path | Observation | Agent decision |
| --- | --- | --- |
| A · Roll back now | `rollback = rolled_back` | Seal the new copy. The original still holds both generations. |
| B · Continue the audit | `effect = skip`, `next_read = fee` | Recheck the main charge fingerprint and reuse the fact. Skip the confirmed send. Read the fee. |
| B · Save the result | `total_cny = 103`, `generations = [2, 3]` | Check both amounts are in CNY. Add 100 + 3, save and read back generation 3. Keep this number outside the store. |
| B · Try to roll back | `advanced = destination_advanced` | The preview detects new progress and refuses rollback. Stay on the newer copy. |

**Two receipts answer different questions.** The fictional receipt in `effects.ack_main` records the outcome of an external action. A local file under `.receipts` helps verify that a snapshot was committed. A successful save alone cannot prove message delivery. If the action is still `pending`, the plan says `verify_only`. Check its outcome within current permissions.

## Run a control

The program copies branch B and withholds two files in succession from that copy. The independent record still says 3.

| Files withheld | Expected generation | Outcome |
| --- | --- | --- |
| Generation 3 commit receipt | 3 | `receipt_loss = receipt_missing`. The snapshot lacks its receipt. |
| Also the generation 3 snapshot | Omitted for this control only | The remaining history verifies at generation 2. |
| Same missing pair | 3 | `pair_loss = generation_mismatch`. Recovery stops. |

[`lose_files`](../../labs/migration.py) checks the middle row internally. Both rejected recovery attempts exit with code 3 and provide diagnostics without a recovery plan. The lab captures these expected failures and exits with code 0 on success.

**Check yourself.** Another session hands you a complete generation 2 store. Your independent record says 3. If the main amount is correct, may you change the expected number to 2?

<details>
<summary>Compare your reasoning</summary>

Keep both records and investigate the last commit and external actions. Lowering the number would hide a missing generation and could make completed work appear pending again. A real migration also requires permission to handle the full history, a pause on writes to both stores and human review before confirmation. The lab auto-confirms only its own temporary fixtures.

</details>

[Previous · Evaluation](../06-evaluation/README.en.md) · [Review interruption recovery](../04-recovery/README.en.md) · [Migration tests](../../tests/test_migration.py)
