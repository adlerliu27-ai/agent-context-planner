# Agent Context Planner

[English](README.md) · [下载 v0.4.0](https://github.com/adlerliu27-ai/agent-context-planner/releases/tag/v0.4.0) · [免安装试用](#免安装试用) · [九节实践课](#agent-context-by-example) · [MIT](LICENSE)

**长任务换了会话，哪些结论还能沿用？** Agent Context Planner（ACP）是一个需要显式调用的本地 Skill。它帮你选出这一步要读的资料，在关键节点保存进度，恢复时先核对依据有没有变化。

比如，一份报告写着 **60% 的行程准时**。报告没改，原始记录却从 20 次里有 12 次准时，更正为只有 10 次准时。下次接手的 Agent 还能照引 60% 吗？在 [v0.4.0 工作区练习](#报告上的数字还能引用吗)里，这条结论需要复核，另一份独立的术语索引仍能单独通过检查。

## 从哪里开始

**选一个包即可。** 完整项目已包含相同的 41 个 Skill 文件。下载后用可信的[发布校验清单](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/SHA256SUMS.txt)核对摘要，再解压到新目录。

| 你的目标 | 下载 | 命令在哪运行 |
| --- | --- | --- |
| 用示例任务试试 ACP | [agent-context-planner-v0.4.0.zip](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-planner-v0.4.0.zip) | `agent-context-planner/`，与 `SKILL.md` 同级 |
| 跑离线实验、学原理 | [agent-context-by-example-v0.4.0.zip](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-by-example-v0.4.0.zip) | `agent-context-by-example/`，与 `lab.py` 同级。试用 Skill 时进入 `skills/agent-context-planner/`。 |

下文的 Python 示例用 **CPython 3.12+** 标准库即可离线运行，无需模型或 API 密钥。恢复练习需要可写的临时目录和支持硬链接的文件系统。

**Windows PowerShell** · 先用 `python --version` 确认版本。下文的 `python3 -B` 统一换成 `python -X utf8 -B`，保留后续参数。恢复清单（`--current`）中的 `sources.*.path` 相对于 `--root`，用正斜杠，例如 `records/main.json`。

## 免安装试用

有人说“压缩后成本降低了 24%”。要核实这句话，先看哪些记录？请在 **Skill 目录**运行下面的命令。

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

看输出里的两组记录。“本轮”列出主调用费 `main`、摘要费 `summary`、回查费 `retrieval` 和成功数 `outcomes`，长日志 `history` 归到“稍后”。给答案预留空间后，估算还剩 40 个字符。Focus 只读了任务简报，列出回查计划，尚未打开账单。缺了成功数，就先别判断每次成功的成本是否降低。

想看一次保存后怎样在新进程里恢复，可以做[临时恢复卡片练习](skills/agent-context-planner/references/install.zh-CN.md#试用恢复卡片)。想先看账单和答案，可以跳到[离线演示](#agent-context-by-example)。

## 用到自己的任务里

按需选用[五个动作](skills/agent-context-planner/SKILL.md)中的一个。查一个数、润色一句话，通常可以直接做。

| 眼前的问题 | 可以用的动作 |
| --- | --- |
| 一个固定程序能否解决问题？ | **Design** · 选工作流程，约定什么时候停。 |
| 关键数字埋在长日志里，下一步读什么？ | **Focus** · 列出必要字段、来源版本和证据缺口。 |
| 做完一个阶段，准备换会话了 | **Checkpoint** · 保存已核实的进度、疑点、操作记录和下一步。 |
| 拿到的可能是旧副本，上次提交也可能已经成功 | **Resume** · 对照上次确认的记录核实当前权限与证据，先查未决操作的回执。 |
| 缩短提示词到底值不值？ | **Evaluate** · 把失败尝试也算进去，比较每完成一个合格任务的平均成本。 |

### 这次保存，下次恢复

在 Codex 中先确认实际加载的 [SKILL.md](skills/agent-context-planner/SKILL.md) 路径。发布包默认关闭隐式调用。把下面的占位内容换成实际值。状态库放在私有本地目录，避开安装位置、版本库和同步目录，每个库只指定一个写入者。

```text
$agent-context-planner Checkpoint
项目 <ID>，任务 <ID>，目标原文“<完整目标>”。
只读 <获准的证据及范围>，只允许保存到 <私有状态库和卡片位置>。
记录已核实的事实、待确认项、未决操作和下一步。
保存后回读核对，返回代号和卡片锚点。
```

把目标原文、代号（已确认的版本序号）和锚点**独立保存在卡片和状态库之外**。如果你最后确认的是第 3 代，现在只剩第 2 代，应当停下。如果连独立记录也一起回退，ACP 可能无法识别。

```text
$agent-context-planner Resume
项目 <ID>，任务 <ID>，目标原文“<同一目标，逐字一致>”。
使用 <状态库和卡片>，独立记录的代号 <N>、锚点 <SHA-256>。
当前只读授权范围是 <范围>。请只读核对。
告诉我哪些内容变了、哪些还能沿用、哪些需要复查。不写入，不重复执行操作。
```

- **提交后没收到回复。** 执行获准的提交前，先用唯一 ID 记录未决操作。恢复时遇到 `verify_only`，只查目标系统的实际结果或回执。结果不明就不要重试。ACP 无法替外部系统鉴定回执真伪。
- **会话意外中断。** ACP 不在后台自动保存或监测额度，未保存的工作无法恢复。已独立审核的[单任务交接](skills/agent-context-planner/references/handoff-m3.md)可用 `advise` 只读判断是否沿用原代（`reuse`）。卡片丢失时，保存可能已经成功。先核实已提交的代号，预览 `repair`，取得明确授权后才能同代补卡。
- **同一台电脑上有多个宿主。** [逐个确认加载位置](skills/agent-context-planner/references/install.zh-CN.md#只读核对不同宿主的副本)。Antigravity 可以读取指定文件。若 DeepSeek Harness 支持按名称加载，应核对它返回的路径。`--inspect-root` 只盘点指定位置。[可选的项目安装器](skills/agent-context-planner/references/install.zh-CN.md#可选的-codex-项目级安装)面向可能共享的 `.agents/skills/agent-context-planner/`。保留共享及其他宿主的副本。ACP 不会自动跨设备同步。
- **已经有旧任务。** 先备份完整状态库，保留隐藏的 `.receipts`。[v0.3.0 和 v0.2.0](docs/UPGRADE.zh-CN.md) 可原地核验，无需转换。[v0.1.0 原历史只读](docs/UPGRADE.zh-CN.md#只读核对旧任务)。需要继续保存时，经明确授权，把[一个已核实的任务](docs/UPGRADE.zh-CN.md#接纳单个任务)接纳到独立新库。

[v0.4.0 更新记录](CHANGELOG.md) · [恢复卡片指南](skills/agent-context-planner/references/resume-card.md) · [核验发布包](docs/VERIFY-RELEASE.md#中文)

## Agent Context by Example

以下命令均从**完整项目根目录**运行。实验使用虚构资料。先回到 Focus 练习里的那张账单。

```sh
python3 -B lab.py demo
```

预期依次看到 `full PASS`、`truncate FAIL`、`focus PASS`。中间的失败是刻意设计的。截断后，Agent 还知道自己读过账单，下一轮却看不到金额。用 `python3 -B lab.py run --strategy truncate --position end --trace` 把账单放到末尾，再看每一步能看到什么。这次截断组可以通过。

| 同一批 10 个任务 | 主调用费 | 摘要费 + 回查费 | 成功数 | 每次成功的成本 |
| --- | ---: | ---: | ---: | ---: |
| A | 1,000 | 0 + 0 | 10 | 1,000 / 10 = **100** |
| B | 760 | 140 + 60 | 8 | 960 / 8 = **120** |

主调用费确实降低了 24%。把额外费用和失败尝试都算进去，**每次成功的成本反而上升了 20%**。这里用的是虚构成本点。可以查看[账单原件](cases/README.md)和[评分规则](evals/README.md)。

### 报告上的数字还能引用吗

```sh
python3 -B -S -m labs.workspace
```

这项 v0.4.0 练习把 241 项资料分到 3 个分区。对照 `correction`、`withdrawn` 和各自对应的术语索引检查。原始记录被更正或撤回，两种情况下报告都进入 `review`。单独核验术语索引仍得到 `ready`。原报告保留，等待复核。

[工作区核验](skills/agent-context-planner/references/workspace.md)依赖经过独立审核的依赖关系图，原件读取权和分区历史读取权分开确认。草稿需要审核，漏记依赖就可能漏掉变更。路径迁移需要获准且内容一致。`ready` 只覆盖已检查的证据，主任务和操作结果仍要另查。遇到 `review` 或 `blocked`，先暂停相关工作。

### 九节实践课

| 想解决的问题 | 建议从这里读 |
| --- | --- |
| 什么时候需要 Agent？ | [00 · 选择工作流](learn/00-why-agents/README.md) · [01 · Agent 循环](learn/01-agent-loop/README.md) |
| 上下文放不下，哪些证据要保留？ | [02 · 上下文窗口](learn/02-context-window/README.md) · [03 · 信息筛选](learn/03-context-management/README.md) |
| 中断以后，哪些工作保住了？ | [04 · 恢复](learn/04-recovery/README.md) · [05 · 交接](learn/05-handoff/README.md) |
| 优化有没有实际收益？ | [06 · 评测](learn/06-evaluation/README.md) |
| 旧副本还能信吗？ | [07 · 迁移与回滚](learn/07-migration/README.md) · [08 · 工作区核验](learn/08-workspace/README.md) |

### 更多离线实验

- 运行 `python3 -B -S labs/interrupted_actions/lab.py`，比较提交前后崩溃的区别。[四种情形](labs/interrupted_actions/README.zh-CN.md)还覆盖证据不足和卡片丢失。
- 用 `python3 -B -S -m labs.migration` 查看回执和快照缺失的影响。用 `python3 -B -m labs.recovery demo` 观察进程恢复，用 `python3 -B -m labs.team` 练习交接。
- 运行 `python3 -B -S -m labs.history` 比较 10、100、1,000 代合成历史。记录的是程序逻辑读取的字节数与命令耗时，无法据此推算模型 token 或账户额度。

**实际调用模型时呢？** 一项[小规模试验](reports/m3.zh-CN.md)让三种方法各做三个任务，每种组合只跑一次。九次都通过，空白表格组的总 token 最少。Focus 组使用的是固定版本的 M2 指南。仅凭这些结果，无法断言完整 Skill 能节省账户额度。

### 复现与核验

```sh
python3 -B -S reproduce.py
python3 -B -S -m unittest discover -s tests
python3 -B lab.py grade --case audit --submission evals/submissions/correct.json
```

第一条命令正常应输出八行 PASS。详见[复现指南](docs/REPRODUCE.zh-CN.md)、[最初的对照实验](reports/m0-m1.zh-CN.md)和[恢复实验](reports/m2.zh-CN.md)。

## 隐私与反馈

练习在本地运行。交给宿主助手的资料会按宿主自身设置处理。请妥善保管检查点、卡片和日志。分享前阅读[隐私说明](PRIVACY.md)、[来源说明](SOURCES.md)和[版本记录](CHANGELOG.md)。原创材料按 [MIT 许可](LICENSE)开放商业使用。分发副本或实质性部分时，保留版权与许可声明。

联系 Mingjia Liu（<mingjial@smu.edu>）或[提交 Issue](https://github.com/adlerliu27-ai/agent-context-planner/issues)。反馈问题时请附版本、操作系统和最小示例，去掉个人路径、私密内容与凭据。
