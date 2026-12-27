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

## 可选的 Codex 项目级安装

先检查来源与代码。发现范围见 [OpenAI 官方说明](https://developers.openai.com/codex/skills/)。将首行替换为自己有权写入的现有项目绝对路径，保留双引号。解压的源包与目标项目分开放置。以下各行均在源包的 Skill 目录执行。

PowerShell 下将首行改为 `$project = 'C:/work/my project'`，换成自己的现有项目路径。其余命令保留 `"$project"`，按上文替换 Python 命令。

```sh
project="/absolute/path/to/your project"
python3 -B scripts/install.py --project "$project"
python3 -B scripts/install.py --project "$project" --apply
python3 -B scripts/install.py --project "$project" --check
```

1. **PREVIEW** 只显示目标位置、文件数量与预计体积。核实位置后再进行下一步。
2. **INSTALLED** 在目标项目下新建 `.agents/skills/agent-context-planner/`，按清单复制含 MIT 许可的发行文件。目标已存在、发现链接或缺件时拒绝继续。不做用户级安装，不改宿主设置。若中断留下部分目录，先检查并移到发现路径之外再重试。
3. **VERIFIED** 从源包核对预期文件内容。额外文件不参与比对。退出码 2 表示需要检查。不要在已安装副本上对自身做验证。比对不能证明发布者身份或宿主已经启用。

在目标项目中打开 Codex。若列表没有刷新，重新启动 Codex。在对话中输入下面这句话，无需在终端执行。

> 请用 $agent-context-planner 判断一个公式固定、输入齐全的求和任务是否需要 Agent。只给方案，不写文件。

预期建议直接使用固定程序。若未发现 Skill，检查 SKILL.md 上方是否多套一层目录、打开的项目范围与同名 Skill。也可直接让助手按路径读取 SKILL.md。独立脚本不依赖宿主发现。

## Antigravity 与其他宿主

安装脚本只写入所选项目的 `.agents/skills/`，不会安装到用户级 `~/.agents/skills/`，也不配置 hooks。请直接打开目标项目作为工作区。单独打开一个仓库时，宿主可能找不到上级目录里的 Skill。在 Antigravity 中可以用自然语言点名。

> 请读 `.agents/skills/agent-context-planner/SKILL.md`，用 Focus 列出本次审计需要的记录。只规划，不读取账单原件。

若使用解压副本，请替换为 `SKILL.md` 的实际路径。自动发现和用户级作用域取决于各宿主设置。v0.1.0 的 Antigravity 宿主测试中，hook 的 `initialNumSteps` 统计内部步骤，包含工具调用。一轮对话可能对应很多步，不能按对话轮数设提醒。

## 更新和卸载

**从 v0.1.0 升级。** 先在独立项目中试用 v0.2.0。切换 Skill 和迁移任务可分开决定。安装器不会转换已有状态。

1. **演练。** 单独解压新副本，选一个空的私有项目，按上面的[项目安装流程](#可选的-codex-项目级安装)操作，核对 `VERIFIED 27`。
2. **保留本地定制。** 暂停宿主和所有写入进程。确认正在使用的 Skill、其他同名副本、策略改动和私有工作文件。在宿主发现范围与版本控制之外，分别备份旧版安装和状态，原始状态目录保持不动。
3. **切换项目副本。** 仅将项目下的旧版 `.agents/skills/agent-context-planner/` 移出发现范围。从新源包对目标项目重做预览、安装和校验。先核对原包文件，再恢复已获准的本地设置，例如 `agents/openai.yaml` 的 `policy` 下仅显式调用的 `allow_implicit_invocation: false`。安装器不会合并偏好。恢复定制策略后，再与原包做 `--check` 会报告差异。
4. **确认作用域。** 重开宿主，显式点名并确认生效的副本。切换失败时，另存不完整副本再还原旧版安装。该安装器不能替换用户级 Skill。
5. **逐项决定。** 新任务使用全新目录。只查阅 v0.1.0 历史时，用 v0.2.0 的 `resume` 加独立确认的 `--expected N`。若需继续保存，按[接纳、核验与回滚指南](handoff.md#接纳旧检查点与回滚)操作。仅在历史不变且尚未续写时可回滚。不要用 v0.1.0 打开新版或已封存的目录。

**卸载。** 将已安装的 Skill 目录移出发现范围，单独保留私有状态和本地修改。必要时重启宿主。分享项目前请先检查版本控制中的改动。

检查点为明文 JSON，应保存在安装目录之外、可信且不参与同步的私有位置。文件系统须支持硬链接。脚本无法监测订阅余额或恢复从未保存的进度。详见[保存与恢复](handoff.md)。
