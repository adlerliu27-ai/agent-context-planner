# Upgrade to v0.4.0

[中文版](UPGRADE.zh-CN.md) · [Home](../README.md) · [Install](../skills/agent-context-planner/references/install.md) · [Privacy](../PRIVACY.md)

**Try the new Skill without changing your installation or moving any checkpoints.** Decide separately which code to run and how to handle each task's history.

| What you need | What to do |
| --- | --- |
| Learn the procedure | Run [lesson 07](../learn/07-migration/README.en.md) with fictional data. |
| Start a new task | Use v0.4.0 with a fresh private store. Leave old tasks alone. |
| Resume a v0.3.0 task | [Check both copies against the same card](#check-a-v030-task) and preserve the existing store. |
| Resume an existing v0.2.0 task | [Verify it in place](#resume-a-v020-task). Skip adoption. |
| Inspect a v0.1.0 task | Run [read-only recovery](#inspect-the-old-task). No migration required. |
| Continue saving a v0.1.0 task | [Adopt one task](#adopt-one-task) into its own new store. |
| Revert before the first new save | [Seal the copy](#roll-back-before-new-work) and return to the original. |

## Check a v0.3.0 task

**Before any switch or rollback**, [inspect the selected roots](../skills/agent-context-planner/references/install.md#inspect-copies-across-hosts) and confirm the loaded path in each affected host. Record the approved target and verify a restorable backup. If the path is shared, linked or its owner is unclear, leave it in place and rehearse in an isolated project. Check each host’s loaded path again after the switch. Preserve other hosts’ files, settings, links and stores throughout.

For a project upgrade from the 31-file v0.3.0 copy to the 41-file v0.4.0 release, stop the host and writers. Preserve the entire old installation, original archive and settings outside discovery. Back up the latest state including hidden receipts separately, keeping the independent anchor. Move only the approved project installation aside before previewing, installing and checking the new copy. `--apply` refuses an occupied target. Never merge two versions in one directory.

Run this read-only command from the new Skill root. Supply the authorized source root, latest store, current manifest, independently confirmed generation, exact goal, card and independent anchor. Verify pending effects against original receipts. Preserve the scene if a card is missing, authorization changed or an anchor disagrees.

```sh
python3 -I -X utf8 -B -S scripts/resume_card.py resume --root "$ROOT" --store "$STORE" --current "$CURRENT" --expected "$N" --goal "$GOAL" --card "$CARD" --anchor "$ANCHOR"
```

Check for `verified`, the same generation and the expected effect states. If interrupted, use `--check` from the source. Skip reinstalling a valid copy. Preserve a partial target outside discovery. Restore the original backup and check for `VERIFIED 31` with the old source before reading the newest state. Never replace newer work with an older store. v0.3.0 cannot validate large workspace evidence. Do not downgrade to bypass a failed source or withdrawal check.

## Choose a copy

Compare the ZIP's SHA-256 against its entry in the accompanying checksum list. Check the source of that list separately. Extract to a new directory. Use **one** of the following copies.

| ZIP | Directory containing `SKILL.md` |
| --- | --- |
| `agent-context-by-example-v0.4.0.zip` | `agent-context-by-example/skills/agent-context-planner/` |
| `agent-context-planner-v0.4.0.zip` | `agent-context-planner/` |

With the full project, run `python3 -B -S -m labs.migration` from the directory containing `lab.py` to rehearse. The lesson uses disposable stores. The standalone Skill includes the [command reference](../skills/agent-context-planner/references/guide.en.md#adopt-a-legacy-task-or-roll-back).

Run the remaining commands from the **newly extracted Skill directory** with Python 3.12+ and the standard library. On Windows PowerShell, check `python --version` and replace every `python3 -B` with `python -X utf8 -B`. Run one command at a time. If a check fails, stop and keep both copies.

## Switch the Skill

Skip this section to keep using the extracted copy. For a **project installation**, first rehearse the [preview, apply and check sequence](../skills/agent-context-planner/references/install.md#optional-codex-project-setup) in an empty, private project. Expect `VERIFIED 41`. Use local storage with hard links. An interrupted install can leave files behind. Run `--check` from the trusted source before deciding how to proceed.

Choose a project path free of symlinks and directory junctions, including every parent directory. The installer checks the project itself and the destination path inside it. Check the ancestors separately before installation.

1. Pause the host and any writers. Locate the active installation and any same-name copies. Keep local settings, work files and all stores private. Save your local `agents/openai.yaml` separately. v0.4.0 includes `allow_implicit_invocation: false` under `policy` for explicit invocation.
2. Back up the previous Skill outside discovery paths. Move only that Skill out of the target project's `.agents/skills/`. The installer refuses an existing target. A user-wide installation is outside this installer's scope.
3. Repeat the installation sequence in the intended project. Verify the unmodified copy first. Review local settings separately and restore approved changes only. The installer does not merge policies. A custom policy will differ from the stock copy in later `--check` runs.
4. Reopen the project and confirm which copy the host uses. Test an explicit request without reading private material. Keep the old code paired with its old store. Never use v0.1.0 to open a v0.2.0, v0.3.0 or v0.4.0 store, even a sealed one.

If the code switch fails, move the partial installation outside discovery paths and restore the prior installation. Check the state of each task before resuming work. Installing or restoring code does not move records.

**Host task lists.** Skip dot-prefixed entries such as `.receipts` when enumerating projects and tasks. Keep all internal files for verification and backups. Sealed tasks still have a `checkpoints` directory. Once a task is selected and authorized, check it with `resume --expected N` using the independently confirmed generation. Never resume a `rolled_back` task.

## Resume a v0.2.0 task

The checkpoint and receipt format stays the same. **Use the latest verified store directly.** Pause other writers. Back up the entire store, including hidden entries, separately from the installation. Review permissions, project, task and exact goal. Set `STORE` to the current store, `ROOT` to the authorized evidence directory, `CURRENT` to your fresh manifest and `N` to the independently confirmed generation. Variable syntax appears in the next section.

```sh
python3 -B scripts/continuity.py resume --store "$STORE" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

Expect `verified`. Check `effects` first. Skip confirmed actions and check any outstanding receipts one at a time. Resolve scope, goal and evidence changes before trusting old notes. For the first card, use [issue](../skills/agent-context-planner/references/resume-card.md#english-quick-guide) only after verifying the generation, evidence and present authority. This leaves the generation unchanged. Preserve the full card and record the anchor independently.

**Changing code back.** Stop writers. Preserve any partial installation outside discovery, restore the exact old copy and check it from the matching old source. Recheck the latest generation before continuing. Keep the newest store intact. v0.2.0 lacks the new card, action and dependency checks. Do not use an older reader to bypass a failed check. The remaining adoption and rollback instructions apply only to v0.1.0 history.

## Inspect the old task

Use one authorized task at a time. Pause writers on both sides. Verify the latest generation **outside the store**, for example in the last confirmed handoff. A missing last generation can leave a perfectly consecutive older sequence. If the independent number is unknown, stop.

Replace the sample values. The directory `NEW` must **not exist**, even as an empty folder. Its private parent must exist. Keep the two stores separate, outside cloud sync and version control. Avoid symlinks and junctions. Use a filesystem supporting hard links. On Windows [check inherited permissions](../PRIVACY.md#windows-checkpoint-storage) on the parent, especially on a separate data drive.

**macOS or Linux**

```sh
OLD="$HOME/private-task/state-v1"
NEW="$HOME/private-task/state-v2"
CURRENT="$HOME/private-task/current.json"
ROOT="$HOME/private-task/evidence"
N=2
```

**Windows PowerShell**

```powershell
$OLD = "$env:LOCALAPPDATA/private-task/state-v1"
$NEW = "$env:LOCALAPPDATA/private-task/state-v2"
$CURRENT = "$env:LOCALAPPDATA/private-task/current.json"
$ROOT = "$env:LOCALAPPDATA/private-task/evidence"
$N = 2
```

Build `CURRENT` from today's authorization using the [manifest shape](../skills/agent-context-planner/assets/recovery/current.json). Check the exact project, task and goal. Source paths use `/` relative to `ROOT`. Access to the old handoff is required. Recovery can read permitted evidence and print private facts. Keep its output local.

```sh
python3 -B scripts/continuity.py resume --store "$OLD" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

Expect `legacy_expected` and generation `N`. Review `effects`, `changed`, `blocked`, `pending` and `goal_changed`. Stop here for inspection only. A matching number does not create missing evidence or grant permissions.

## Adopt one task

Proceed only with explicit approval to copy the **entire history**, including previous notes and action records. Every generation must match the exact goal. Historical reads must still be allowed and each historical source ID must map to the same path and revision. If scope changed, leave the history in place and review separately.

**Preview** checks the snapshots without opening the underlying evidence or writing files.

```sh
python3 -B scripts/continuity.py adopt --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N"
```

Check the command's paths and the returned project, task and generation. The preview `token` binds the operation, directories, manifest and raw history. It cannot authorize a change. After approval replace `ADOPT_TOKEN` with that exact value. Keep command history private.

```sh
python3 -B scripts/continuity.py adopt --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N" --apply "ADOPT_TOKEN"
```

Expect `adopted`. **Verify in a fresh process** with the same paths and independently confirmed generation.

```sh
python3 -B scripts/continuity.py resume --store "$NEW" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

Expect `verified` at `N`. Compare the plan with the old one. A local receipt confirms a save only. For an action marked `verify_only`, verify its outcome before doing anything else. Skip actions marked `skip`. A new attempt under `new_authorization_required` needs fresh permission and a new operation ID.

When ready, record `NEW` and `N` outside the store. Save only to `NEW` with `--base N --expected N`, substituting the confirmed number and supplying the [complete checkpoint inputs](../skills/agent-context-planner/references/guide.en.md#checkpoint). **The first later generation closes the rollback window.** Read back the new generation and update the independent record.

## Roll back before new work

Only proceed if the original is unchanged and both histories are complete at the adopted generation. Pause all writers. Preview a separate rollback.

```sh
python3 -B scripts/continuity.py rollback --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N"
```

Review the preview. With explicit approval, replace `ROLLBACK_TOKEN` with the **rollback** token.

```sh
python3 -B scripts/continuity.py rollback --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N" --apply "ROLLBACK_TOKEN"
```

Expect `rolled_back`. Keep the sealed copy intact. Verify `OLD` again with the v0.4.0 read-only command before switching paths. Restore the old Skill separately if needed. If a new generation exists, keep using the new store and its matching code. There is no automatic merge or reverse conversion.

## If interrupted

| Observation | Safe next step |
| --- | --- |
| Exit 2 | Review the command, paths, format and permissions. Preserve all files. |
| Exit 3 | Read the JSON diagnostic on stderr. Never lower the generation or blindly repeat a write. |
| No reply after applying | Pause writers and inspect `NEW` with read-only recovery. `verified` confirms an unsealed copy with a valid receipt chain. Check the plan for changed or blocked sources and pending actions before continuing. `rolled_back` indicates a sealed copy. |
| Incomplete copy, changed history or unresolved action | Keep both stores. Determine what committed before choosing a fresh destination or a new preview. Never fabricate a receipt. |

See the [diagnostic table](../skills/agent-context-planner/references/guide.en.md#adopt-a-legacy-task-or-roll-back) for individual conflicts.

### Windows troubleshooting

**Rollback exits 2.** Read the error first. If another process has `.receipt-mode` open, Windows may block the rename to `.rolled-back`. Leave both markers alone. Pause writers, wait for the handle to close and check both stores with the read-only commands above. If `NEW` reports `rolled_back`, stop. Only preview rollback again if `OLD` is unchanged and `NEW` is `verified` at the adopted generation. Review the preview and confirm approval before retrying.

**Concurrent saves.** In an adopted store, a byte lock on `.adoption` coordinates saves and rollback. A store created directly by v0.2.0, v0.3.0 or v0.4.0 uses exclusive hard-link creation for each file. A competing writer may exit 2 or 3. Wait for writes to finish, confirm the latest generation independently and run `resume --expected N` before planning another save.
