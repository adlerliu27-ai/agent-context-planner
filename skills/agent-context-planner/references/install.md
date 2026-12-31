# Install Agent Context Planner

[中文版](install.zh-CN.md) · [Usage and five actions](guide.en.md) · [MIT](../LICENSE)

**Try it without installing.** Use an extracted copy of the Skill. Start in the directory containing [SKILL.md](../SKILL.md), either `skills/agent-context-planner` in the full project or `agent-context-planner` in the standalone archive. Commands below use a POSIX shell and Python 3.12+ with the standard library. The assistant can read the guide directly. Python runs the optional scripts. No API key, package manager or background service is required.

**Windows PowerShell** · Check `python --version` for Python 3.12+. Use `python -X utf8 -B` in place of `python3 -B` in all examples. In the recovery manifest (`--current`), use forward slashes for `sources.*.path` relative to `--root`, for example `records/main.json`.

```sh
python3 --version
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/evaluate.py assets/trials.json
```

Expect a fixed-program recommendation (`固定程序`) and three groups named off, form and focus. The synthetic form group passes one of two trials. Most command messages are in Chinese. See the [English field guide](guide.en.md).

## Try a recovery card

Start `python3 -I -X utf8 -B -S` (Windows `python -I -X utf8 -B -S`) from the extracted Skill directory. Paste the following block into the Python prompt. Each command runs in a fresh child process. The exercise uses a temporary directory with hard-link support. It reads the supplied fictional bill and saves generation 1. Stop if any command fails.

```python
from pathlib import Path
import json, subprocess, sys, tempfile

work = tempfile.TemporaryDirectory()
demo = Path(work.name).resolve()
goal = "核对主项和手续费合计多少元"
common = ["--root", "assets/recovery", "--current", "assets/recovery/current.json", "--store", str(demo/"state"), "--goal", goal]
cli = [sys.executable, "-I", "-X", "utf8", "-B", "-S", "scripts/resume_card.py"]
first = ["--expected", "0", "--input", "assets/recovery/checkpoint.json"]
print(json.loads(subprocess.check_output(cli + ["plan"] + common + first)))
card = subprocess.check_output(cli + ["save"] + common + first)
print(json.loads(card)["anchor"])
```

Look for `recommendation` equal to `checkpoint` and `writes` equal to 0 in the read-only plan. The next command saves. Record the printed 64-character anchor **separately** before the card goes to disk. In the same Python session, replace `PASTE_YOUR_ANCHOR_HERE` with that value and paste the next block. It removes only the temporary exercise directory on success.

```python
pin = "PASTE_YOUR_ANCHOR_HERE"
with (demo/"card.json").open("xb") as out:
    out.write(card)

resume = ["resume"] + common + ["--expected", "1", "--card", str(demo/"card.json"), "--anchor", pin]
print(json.loads(subprocess.check_output(cli + resume)))
work.cleanup()
```

Expect `status=verified`, `generation=1`, `decision=review` and one open question. The main charge of 100 CNY is verified. The fee is still unresolved. A matching card tells you the state is consistent. You must still resolve the question. Exit Python with `sys.exit()`.

For real tasks, keep the store and card in persistent private locations outside the Skill. Keep a separate record of the generation, exact goal and anchor. Use the [card guide](resume-card.md#english-quick-guide) and the [full recovery example](guide.en.md#resume).

## Check all 41 files of v0.4.0

Use direct local paths without `..`. Source and installed files must be regular files with a single link. Avoid symlinks, junctions and reparse points. Pause writers during checks.

First check the ZIP against its trusted entry in `SHA256SUMS.txt`. Extract to a fresh directory. To pin the exact Skill payload, append `--digest TREE_SHA256` to each preview, install and check command. Substitute the independently confirmed 64 lowercase hex digits from `SKILL-TREE-SHA256.txt` beside the release archives. The tree digest, ZIP digest and checkpoint anchor serve different purposes. A self-generated digest cannot establish origin. Verify from a separate trusted source copy.

Existing v0.3.0 users can [check their card](resume-card.md#english-quick-guide) before and after the change using the same independently confirmed generation. [Handoff](handoff-m3.md#english) and [workspace review](workspace.md#english) are optional and require their own trusted manifests. No card reissue or store migration is needed.

## Optional Codex project setup

If another host uses this Skill, [inspect copies read-only](#inspect-copies-across-hosts) before installation, upgrades, rollback or removal.

This copy sets `policy.allow_implicit_invocation: false` in `agents/openai.yaml`. Call it explicitly. Check the source first. For scope and discovery see [OpenAI's skills guide](https://developers.openai.com/codex/skills/). Choose a trusted, existing target project where you can create files. Change the first line to that project's path. Keep the extracted source separate. Choose a private local filesystem supporting hard links. Check the project and its ancestors for symlinks or junctions before setup. Run each line from the source Skill directory.

In PowerShell, set `$project = 'C:/work/my project'` to your own existing project path instead of using the first line. Keep `"$project"` in each command and apply the Windows Python substitution above.

```sh
project="/absolute/path/to/your project"
python3 -B scripts/install.py --project "$project"
python3 -B scripts/install.py --project "$project" --apply
python3 -B scripts/install.py --project "$project" --check
```

1. **PREVIEW** prints the intended location, number of files, copy size and tree digest. Verify them first. No arguments other than the path are needed to preview.
2. **INSTALLED** creates `.agents/skills/agent-context-planner/` in that project. It copies only the named distribution files, including MIT. It refuses an existing destination and linked entries. It does not change host settings or register a user-wide Skill. The installer prepares `SKILL.md` last and uses a hard link to make the completed entry point visible without overwriting an existing one. After an interruption, run `--check` from the source, even if `SKILL.md` is visible. If the copy verifies, skip reinstallation. Otherwise inspect and preserve any partial installation outside discovery paths before retrying.
3. **VERIFIED** checks the expected files byte by byte against the extracted source. Extra entries in the target also fail verification. Preserve and inspect them separately. Exit 2 calls for inspection. Run the check from the trusted source copy. It cannot establish publisher identity or prove host activation.

Open Codex in the target project. If discovery has not refreshed, restart Codex. Try this request in the assistant, outside the terminal.

> Use $agent-context-planner to decide whether a fixed calculation needs an agent. Provide only the design. Do not write files.

Expect a direct program recommendation and no edits. If the Skill is missing, check for an extra nesting level above SKILL.md, the project scope and other Skills with the same name. You can also ask the assistant to read SKILL.md by path. The standalone commands work independently of discovery.

## Antigravity and other hosts

The installer writes only to the selected project's `.agents/skills/`. It does not install into `~/.agents/skills/`, configure hooks or guarantee automatic discovery. Open that project as your workspace. A separately opened repository may miss a Skill installed in its parent. In Antigravity, try a plain-language request in the workspace.

> Read `.agents/skills/agent-context-planner/SKILL.md` and use Focus to list the records needed for this audit. Only plan the lookup.

With an extracted copy, give the actual path to `SKILL.md`. Check each host's workspace and user settings separately. In a separate Antigravity hook test with v0.1.0, `initialNumSteps` counted internal steps, including tool activity. A single conversation turn could add many steps.

## Update and remove

**Upgrading from v0.3.0, v0.2.0 or v0.1.0.** Try v0.4.0 in a separate project first. Replacing the Skill and moving a task are separate decisions. The installer never converts a store.

1. **Rehearse.** Extract a fresh copy. Run the [project setup](#optional-codex-project-setup) above against a private, empty project. Check for `VERIFIED 41`.
2. **Preserve local choices.** Pause the host and writers. Identify the active Skill, same-name copies, policy changes and private work files. Back up the old installation and state separately outside discovery paths and version control. Keep original stores intact.
3. **Switch the project copy.** Move only the old project's `.agents/skills/agent-context-planner/` out of discovery. Repeat preview, install and verification against the target project from the new source. Check the stock files before restoring any approved local policy, such as `allow_implicit_invocation: false` under `policy` in `agents/openai.yaml`. The installer does not merge preferences. A locally edited policy will cause a later stock `--check` to report a difference.
4. **Check scope.** Reopen the host and confirm which copy handles an explicit request. If setup failed, preserve the partial copy separately and restore the previous installation. The installer cannot replace a user-wide Skill.
5. **Choose per task.** Use a fresh store for new work. Keep each v0.3.0 or v0.2.0 store and verify it with [read-only Resume](guide.en.md#resume) and your independently retained generation. No adoption is needed. For a first card on a verified task, use `resume_card.py issue` at that generation after checking the evidence and current permissions. To inspect v0.1.0 history, use `resume` with the last independently confirmed `--expected N`. To keep saving, follow [adoption, verification and rollback](guide.en.md#adopt-a-legacy-task-or-roll-back). Only an unchanged task at its adopted generation can be rolled back. Never use v0.1.0 on a new or sealed store.

**Revert the code.** Stop writers, move the new Skill outside discovery and restore the exact backup. Check the restored files with the matching old source and verify the latest store generation independently before resuming. Never replace a newer store with its earlier backup. The v0.2.0 reader understands the checkpoint format and lacks card and source review. If those checks are required, pause until you can perform them with the matching tools. `continuity.py rollback` concerns only a v0.1.0 adoption.

**Removal.** Confirm authorization for the exact project copy and verify its backup before moving that copy outside discovery. Leave shared or unidentified paths untouched. Preserve private state and local edits separately. Restart the host if needed. Check project changes before sharing.

State uses plaintext JSON. Save outside the installation in a trusted, private, unsynced directory. The filesystem must support hard links. No script can monitor subscription limits or recover unsaved progress. See [handoff behavior](guide.en.md#checkpoint).


## Inspect copies across hosts

Check the path of the `SKILL.md` loaded in this session. Invoke `$agent-context-planner` explicitly in Codex. If DeepSeek Harness supports loading by name, check the returned resource location. Antigravity can read a named file. A project copy may coexist with a user copy. Discovery in one host cannot establish discovery in another.

**An inventory grants no cleanup permission.** Another host may depend on a different path even if both copies have the same name, contents or SHA-256 digest and one loads successfully. Never use those signals to delete, move or rewrite another host’s files or directories, replace its links, or change its configuration or state. If ownership or sharing is unclear, preserve all copies. For a requested change, confirm the exact target and permitted operation, verify a restorable backup and recheck each host afterward.

Keep checkpoints outside the installation. An agent can run tests in a disposable store without becoming the designated writer for a live store. Keep one writer per store and record which agent actually ran each test.

Run from a trusted source. Choose one to eight existing physical directories, each the parent of an `agent-context-planner` folder. Only that name is inspected. The tool does not scan a profile, infer precedence, install globally or delete duplicates.

```sh
python3 -I -X utf8 -B -S scripts/install.py --inspect-root "/path/to/project/.agents/skills" --inspect-root "/path/to/approved/skills" --digest TREE_SHA256
```

`match` means byte equality with the trusted source. `different` can indicate an older, customized or partial copy. `absent` means no copy there. `same_as` refers to the first index for that location. `multiple` identifies distinct copies. A `blocked` result or exit 2 means coverage is incomplete. Even on exit 0 inspect each status. Confirm discovery, state location, authorization and backup before choosing a copy. Do not combine this command with `--project`, `--apply` or `--check`.

- Verify the actual interpreter using `python3 -I -B -S -c "import sys; print(sys.version.split()[0])"`. Select a known Python 3.12+ in the current host. Bundled runtime locations vary.
- The labs resolve their own newly created temporary directories. Supply approved physical paths for workspaces, evidence, stores and cards. On macOS, `/var` and `/tmp` can be system links. Confirm a trusted directory using `pwd -P` before choosing its actual path. Never resolve an untrusted project link automatically.
- A POSIX entry file normally remains private to the installing user at `0600`. Do not broaden permissions automatically. Check actual ACLs on Windows.
- Host prompts and `advise` can suggest a checkpoint. This package registers no automatic hook and monitors no quota. Resume from a verified commit and check uncertain effects against their receipts.
- In PowerShell, allow the child to finish before checking `$LASTEXITCODE`. Avoid early pipe termination. Decode card JSON as UTF-8. Distinguish the script location from the working directory. Use the complete `assets/recovery` fixture as the sample root.
