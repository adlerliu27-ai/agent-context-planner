# 安装与使用 Agent Context Planner

[English](install.md) · [五种用法](../SKILL.md) · [MIT 许可](../LICENSE)

**先免安装试用。** 完整项目中进入 `skills/agent-context-planner`，独立包解压后进入 `agent-context-planner`。下列命令都从能看到 [SKILL.md](../SKILL.md) 的目录运行，使用 POSIX 终端和 Python 3.12 以上版本。直接让助手按路径读说明也可以。脚本只用标准库，无需 API Key、包管理器或后台服务。

**Windows PowerShell** 下先用 `python --version` 确认 Python 3.12+。后续命令中的 `python3 -B` 统一换成 `python -X utf8 -B`。恢复用的 `--current` 清单中，`sources.*.path` 相对 `--root`，用正斜杠 `/`，如 `records/main.json`。

```sh
python3 --version
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/evaluate.py assets/trials.json
```

第一条示例应建议“固定程序”。第二条用合成计数输出 off、form、focus 三组，form 有一道题失败，因此不报告该组的节省比例。

## 试用恢复卡片

在解压出的 Skill 目录运行 `python3 -I -X utf8 -B -S`，Windows 使用 `python -I -X utf8 -B -S`。将下段代码粘贴到 Python 提示符。每条脚本命令独立启动一个进程。练习在支持硬链接的临时目录里保存第 1 代合成账单，任何一步失败都先停止。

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

只读预览应显示 `recommendation` 为 `checkpoint`、`writes` 为 0。下一条命令执行保存。先在卡片与状态目录之外单独记下最后打印的 64 位复核值。用它替换下面的 `PASTE_YOUR_ANCHOR_HERE`，在同一个 Python 窗口中继续执行。成功后仅清理本次练习的临时目录。

```python
pin = "PASTE_YOUR_ANCHOR_HERE"
with (demo/"card.json").open("xb") as out:
    out.write(card)

resume = ["resume"] + common + ["--expected", "1", "--card", str(demo/"card.json"), "--anchor", pin]
print(json.loads(subprocess.check_output(cli + resume)))
work.cleanup()
```

应得到 `status=verified`、`generation=1`、`decision=review`，仍有一个待核问题。100 元的主项已核实，手续费还需要复查。卡片一致说明进度可追溯，不能直接给出费用总额。用 `sys.exit()` 退出 Python。

处理真实任务时，在 Skill 外的私有持久目录保存状态和卡片，另行独立记录代号、目标原文与复核值。详见[卡片指南](resume-card.md)与[完整恢复](handoff.md)。

## 可选的 Codex 项目级安装

随包的 `agents/openai.yaml` 设有 `policy.allow_implicit_invocation: false`，请显式点名调用。先检查来源与代码。发现范围见 [OpenAI 官方说明](https://developers.openai.com/codex/skills/)。将首行替换为自己有权写入的现有项目绝对路径，保留双引号。解压的源包与目标项目分开放置。选择支持硬链接的本地私有文件系统，先检查项目和各级父目录是否存在符号链接或目录联接。以下各行均在源包的 Skill 目录执行。

PowerShell 下将首行改为 `$project = 'C:/work/my project'`，换成自己的现有项目路径。其余命令保留 `"$project"`，按上文替换 Python 命令。

```sh
project="/absolute/path/to/your project"
python3 -B scripts/install.py --project "$project"
python3 -B scripts/install.py --project "$project" --apply
python3 -B scripts/install.py --project "$project" --check
```

1. **PREVIEW** 只显示目标位置、文件数量与预计体积。核实位置后再进行下一步。
2. **INSTALLED** 在目标项目下新建 `.agents/skills/agent-context-planner/`，按清单复制含 MIT 许可的发行文件。目标已存在、发现链接或缺件时拒绝继续。不做用户级安装，不改宿主设置。安装器最后准备 `SKILL.md`，通过独占创建硬链接使完整入口可见。中断后即使看到 `SKILL.md`，也先从可信源包运行 `--check`。校验通过则跳过重装。若未通过，先核对并将残留副本保留在发现路径之外。
3. **VERIFIED** 从源包核对预期文件内容。目标目录内的额外条目也会导致校验失败，请保留并单独检查。退出码 2 表示需要检查。不要在已安装副本上对自身做验证。比对不能证明发布者身份或宿主已经启用。

在目标项目中打开 Codex。若列表没有刷新，重新启动 Codex。在对话中输入下面这句话，无需在终端执行。

> 请用 $agent-context-planner 判断一个公式固定、输入齐全的求和任务是否需要 Agent。只给方案，不写文件。

预期建议直接使用固定程序。若未发现 Skill，检查 SKILL.md 上方是否多套一层目录、打开的项目范围与同名 Skill。也可直接让助手按路径读取 SKILL.md。独立脚本不依赖宿主发现。

## Antigravity 与其他宿主

安装脚本只写入所选项目的 `.agents/skills/`，不会安装到用户级 `~/.agents/skills/`，也不配置 hooks。请直接打开目标项目作为工作区。单独打开一个仓库时，宿主可能找不到上级目录里的 Skill。在 Antigravity 中可以用自然语言点名。

> 请读 `.agents/skills/agent-context-planner/SKILL.md`，用 Focus 列出本次审计需要的记录。只规划，不读取账单原件。

若使用解压副本，请替换为 `SKILL.md` 的实际路径。自动发现和用户级作用域取决于各宿主设置。v0.1.0 的 Antigravity 宿主测试中，hook 的 `initialNumSteps` 统计内部步骤，包含工具调用。一轮对话可能对应很多步，不能按对话轮数设提醒。

## 更新和卸载

**从 v0.2.0 或 v0.1.0 升级。** 先在独立项目中试用 v0.3.0。切换 Skill 和迁移任务可分开决定。安装器不会转换已有状态。

1. **演练。** 单独解压新副本，选一个空的私有项目，按上面的[项目安装流程](#可选的-codex-项目级安装)操作，核对 `VERIFIED 31`。
2. **保留本地定制。** 暂停宿主和所有写入进程。确认正在使用的 Skill、其他同名副本、策略改动和私有工作文件。在宿主发现范围与版本控制之外，分别备份旧版安装和状态，原始状态目录保持不动。
3. **切换项目副本。** 仅将项目下的旧版 `.agents/skills/agent-context-planner/` 移出发现范围。从新源包对目标项目重做预览、安装和校验。先核对原包文件，再恢复已获准的本地设置，例如 `agents/openai.yaml` 的 `policy` 下仅显式调用的 `allow_implicit_invocation: false`。安装器不会合并偏好。恢复定制策略后，再与原包做 `--check` 会报告差异。
4. **确认作用域。** 重开宿主，显式点名并确认生效的副本。切换失败时，另存不完整副本再还原旧版安装。该安装器不能替换用户级 Skill。
5. **逐项决定。** 新任务使用全新目录。v0.2.0 的历史沿用原目录，以独立确认的代号[只读核验](handoff.md)，无需接纳。首次制卡时，先核对现有进度、原件和权限，再用 `resume_card.py issue` 为同一代制卡。只查阅 v0.1.0 历史时，用 `resume` 加独立确认的 `--expected N`。若需继续保存，按[接纳、核验与回滚指南](handoff.md#接纳旧检查点与回滚)操作。仅在历史不变且尚未续写时可回滚。不要用 v0.1.0 打开新版或已封存的目录。

**还原代码。** 暂停写入，将新版 Skill 移出发现路径并恢复原始备份。用旧版对应的源包检查还原的文件，独立核对最新代号后再继续。切勿以旧备份覆盖更新的进度。v0.2.0 可以核对同格式的检查点，但不支持卡片和来源复核。任务需要这些检查时，暂停交付直至用对应工具完成核验。`continuity.py rollback` 只处理 v0.1.0 历史的接纳回滚。

**卸载。** 将已安装的 Skill 目录移出发现范围，单独保留私有状态和本地修改。必要时重启宿主。分享项目前请先检查版本控制中的改动。

检查点为明文 JSON，应保存在安装目录之外、可信且不参与同步的私有位置。文件系统须支持硬链接。脚本无法监测订阅余额或恢复从未保存的进度。详见[保存与恢复](handoff.md)。
