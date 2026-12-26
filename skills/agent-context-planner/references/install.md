# Install Agent Context Planner

[中文版](install.zh-CN.md) · [Usage and five actions](guide.en.md) · [MIT](../LICENSE)

**Try it without installing.** Use an extracted copy of the Skill. Start in the directory containing [SKILL.md](../SKILL.md), either `skills/agent-context-planner` in the full project or `agent-context-planner` in the standalone archive. Commands below use a POSIX shell and Python 3.12+ with the standard library. The assistant can read the guide directly. Python runs the optional scripts. No API key, package manager or background service is required.

```sh
python3 --version
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/evaluate.py assets/trials.json
```

Expect a fixed-program recommendation (`固定程序`) and three groups named off, form and focus. The synthetic form group passes one of two trials. Most command messages are in Chinese. See the [English field guide](guide.en.md).

## Optional Codex project setup

Read the source first. For scope and discovery see [OpenAI's skills guide](https://developers.openai.com/codex/skills/). Choose a trusted, existing target project where you can create files. Change the first line to that project's path. Keep the extracted source separate. Run each line from the source Skill directory.

```sh
project="/absolute/path/to/your project"
python3 -B scripts/install.py --project "$project"
python3 -B scripts/install.py --project "$project" --apply
python3 -B scripts/install.py --project "$project" --check
```

1. **PREVIEW** prints the intended location, number of files and copy size. Verify them first. No arguments other than the path are needed to preview.
2. **INSTALLED** creates `.agents/skills/agent-context-planner/` in that project. It copies only the named distribution files, including MIT. It refuses an existing destination and linked entries. It does not change host settings or register a user-wide Skill. An interrupted copy may leave a partial folder. Inspect and move it outside discovery paths before retrying.
3. **VERIFIED** checks the expected files byte by byte against the extracted source. Additional local files are ignored. Exit 2 calls for inspection. Run the check from the trusted source copy. It cannot establish publisher identity or prove host activation.

Open Codex in the target project. If discovery has not refreshed, restart Codex. Try this request in the assistant, outside the terminal.

> Use $agent-context-planner to decide whether a fixed calculation needs an agent. Provide only the design. Do not write files.

Expect a direct program recommendation and no edits. If the Skill is missing, check for an extra nesting level above SKILL.md, the project scope and other Skills with the same name. You can also ask the assistant to read SKILL.md by path. The standalone commands work independently of discovery.

## Update and remove

Check for local edits and private state first. Move **only** the installed `agent-context-planner` folder to a private backup outside all Skill discovery paths. Restart the host if needed. For upgrades, preview, apply and check from a fresh source. Preserve any user data separately. Never recursively copy a working directory into a shared project. A project installation may be visible to version control. Review changes before sharing.

State uses plaintext JSON. Keep it in a trusted, private, unsynced location outside the install. Checkpoint writes require hard links on the same filesystem. No script can monitor subscription limits or recover unsaved progress. See [handoff behavior](guide.en.md#checkpoint).
