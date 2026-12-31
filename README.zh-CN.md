# Agent Context Planner

[English](README.md) · [项目级安装](skills/agent-context-planner/references/install.zh-CN.md) · [升级与回滚](docs/UPGRADE.zh-CN.md) · [九节实践课](#agent-context-by-example) · [MIT](LICENSE)

**长任务中断或上下文压缩后，从上次核实的进度继续。** 显式调用这个 Codex Skill，在本机保存检查点，核对证据变化，先查清哪些操作可能已经生效。上次确认到第 3 代、现在只剩第 2 代时，程序会暂停，避免照着旧笔记继续。

[免安装试用恢复卡片](skills/agent-context-planner/references/install.zh-CN.md#试用恢复卡片) · [练习挑选审计证据](#先免安装试一次) · [体验提交后丢失回复](labs/interrupted_actions/README.zh-CN.md)

**[下载 v0.4.0](https://github.com/adlerliu27-ai/agent-context-planner/releases/tag/v0.4.0)** · [核对 Codex、DeepSeek Harness 与 Antigravity 的副本](skills/agent-context-planner/references/install.zh-CN.md#只读核对不同宿主的副本) · [打开 Skill](skills/agent-context-planner/SKILL.md) · [接续与缺卡处理](skills/agent-context-planner/references/handoff-m3.md) · [大型工作区](skills/agent-context-planner/references/workspace.md)

**先试一个问题。** 一份原始材料被撤回，哪些结论还能继续用？在完整项目根目录运行 `python3 -B -S -m labs.workspace`。观察受影响的结论停止复用，再检查独立分支。只想用 Skill 时，选择下面的独立包，先做[免安装卡片实验](skills/agent-context-planner/references/install.zh-CN.md#试用恢复卡片)。

| 你的目标 | 使用哪一份 | 第一步 |
| --- | --- | --- |
| 在自己的项目里用 Skill | [`agent-context-planner-v0.4.0.zip`](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-planner-v0.4.0.zip) | 进入 `agent-context-planner/`，先免安装试用。 |
| 用代码学习 Agent 的工作原理 | [`agent-context-by-example-v0.4.0.zip`](https://github.com/adlerliu27-ai/agent-context-planner/releases/download/v0.4.0/agent-context-by-example-v0.4.0.zip) | 进入 `agent-context-by-example/`，运行 `python3 -B -S -m labs.migration`。内含同一份 Skill。 |

选择其中一份，向可信来源核对同版本 `SHA256SUMS.txt` 中的文件名和摘要。两份压缩包中的 Skill 均为相同的 41 个文件。**v0.3.0 和 v0.2.0 的检查点无需转换。** v0.1.0 历史请先按[旧任务指南](docs/UPGRADE.zh-CN.md#只读核对旧任务)只读核验。

## 先免安装试一次

一份虚构账单声称新流程节省了 24%。如果上下文只放得下四条短记录，**你会留下哪四条来核实这个结论？**

打开包含 [`SKILL.md`](skills/agent-context-planner/SKILL.md) 的目录。独立包解压后进入 `agent-context-planner/`，完整项目进入 `skills/agent-context-planner/`。在这里打开能读取本地文件的助手，发送下面这段话。

```text
请读 SKILL.md，用 Focus 分析 assets/audit.json。
为了比较每个成功任务的成本，列出本轮必需的记录、可以稍后再看的内容，
以及缺少什么证据时应该暂停判断。只规划，不打开账单原件，不写文件。
```

想离线核对选择，在同一目录运行下面的命令。只需要 Python 3.12+ 标准库，无需模型、API Key 或额外依赖。

**Windows** 用户先用 `python --version` 确认 Python 3.12+，把全文示例中的 `python3 -B` 换成 `python -X utf8 -B`。`--current` 的 JSON 中，`sources.*.path` 相对 `--root`，统一用正斜杠 `/`，如 `records/main.json`。

```sh
python3 -B scripts/planner.py focus assets/audit.json
```

“本轮”应出现主调用 `main`、摘要费 `summary`、回查费 `retrieval` 和成功数 `outcomes`。长日志 `history` 留到“稍后”，估算还剩 40 个字符。脚本只读取任务说明。**如果缺少成功数，就应该暂停计算单位成本。**

[用同一道题验证选择](#十分钟试例题) · [体验两次会话间的恢复](skills/agent-context-planner/references/handoff.md) · [查看 Skill 五种用法](skills/agent-context-planner/SKILL.md)

## 在自己的项目中使用

**同一台电脑上使用多个 Agent 时**，先[只读核对各宿主实际加载的副本](skills/agent-context-planner/references/install.zh-CN.md#只读核对不同宿主的副本)。即使摘要相同，也应保留其他宿主的副本。更换测试执行者时，每个状态库的指定写入者保持不变。

按[项目级安装指南](skills/agent-context-planner/references/install.zh-CN.md)预览、安装并核验副本。随后把下面两段话分别发给 Codex。请替换括号里的信息，选用不参与云同步和版本控制的私有本地目录。

下文的 `$agent-context-planner` 是 Codex 的调用写法。安装脚本只面向指定项目。在 Antigravity 中打开目标工作区，可用自然语言点名，例如“请读 `.agents/skills/agent-context-planner/SKILL.md`，用 Checkpoint 保存进度”。

```text
$agent-context-planner Checkpoint
把已核实的进度和新恢复卡片保存到【私有目录】，记录尚未确认结果的操作。
回读后给我项目 ID、任务 ID、目录、读取清单、卡片路径、代号、复核值、goal 原文（含标点）和下一步。
```

```text
$agent-context-planner Resume
从【私有目录】恢复【项目 ID / 任务 ID】，我最后确认的是第【N】代。
读取【清单】和【卡片】，我独立留存的复核值是【完整值】。
先只读核对代号、复核值和本轮权限，不一致就暂停。把本轮目标与交接中的 goal 原文逐字核对。
列出变化的证据和待核操作，避免重复提交。
```

在里程碑主动保存。Skill 无法监测额度，也无法恢复从未保存的工作。**在状态目录和卡片之外，独立保留代号、目标原文与复核值。** 整个目录一起退回旧版时，仅靠其中的卡片无法识别。保存后丢失输出先核对实际状态。已确认的代号可以补发卡片，待核操作仍须另查回执。

**压缩后恢复**　重新确认最新请求及权限。用[恢复卡片](skills/agent-context-planner/references/resume-card.md)和独立记录进行核验，或对已知来源做[轻量查询](skills/agent-context-planner/references/reorient.md)。脚本不改变宿主上下文窗口，也不会自动保存。

**科研与评测**　即使指标表仍显示 `reusable`，测试集或评测脚本发生变化后也要复查指标。可信宿主可接入[可选的 Python 来源复核](skills/agent-context-planner/references/resume-card.md#可选来源复核)。只有独立核准某一条笔记的依赖范围后，才使用限定范围的检查。[恢复指南](skills/agent-context-planner/references/handoff.md) · [隐私与存储](PRIVACY.md)

## 十分钟试例题

**核算后还能省下 24% 吗？** 回到完整项目中含 `lab.py` 的根目录。实验独立运行，核查的正是刚才选出的四项证据。

```sh
python3 -B lab.py demo
```

三组结果应为 **PASS → FAIL → PASS**。中间的失败是有意设计的。截断组留下了读过 `main` 的凭据，却丢掉了金额。主调用从 1,000 降到 760，计入额外费用和两次失败后，**每成功一次的成本却从 100 升到了 120**。

把主调用记录移到日志末尾，同一种截断策略这次能通过吗？

```sh
python3 -B lab.py run --strategy truncate --position end --trace
```

## Agent Context by Example

配套课程从刚才的决策讲起。你可以跟着 Skill 的动作选课，也可以从第 00 课依次完成九节实验。

| Skill 动作 | 亲手验证 | 对应课程 |
| --- | --- | --- |
| Design | 哪些事用公式就能完成？什么时候值得重试？ | [00 选择方案](learn/00-why-agents/README.md) · [01 Agent 循环](learn/01-agent-loop/README.md) |
| Focus | 改变证据位置，复现遗漏，再缩小读取范围。 | [02 上下文窗口](learn/02-context-window/README.md) · [03 上下文管理](learn/03-context-management/README.md) |
| Checkpoint | 保存时让进程退出，观察哪些工作还在。 | [04 中断恢复](learn/04-recovery/README.md) |
| Resume | 核对变更和已完成的操作，避免交接后重复提交。 | [04 中断恢复](learn/04-recovery/README.md) · [05 交接与协作](learn/05-handoff/README.md) |
| Evaluate | 把失败的任务也算进去，短提示还省吗？ | [06 评测与取舍](learn/06-evaluation/README.md) |
| 升级与恢复 | 只丢回执和整代消失有什么不同？第 3 代还能回滚吗？ | [07 迁移与回滚](learn/07-migration/README.md) |
| 证据复核 | 上游变动后，能否保留独立结论？旧历史读了多少次？ | [08 大型工作区与恢复成本](learn/08-workspace/README.md) |

在完整项目根目录运行 `python3 -B -S -m labs.migration`。合成账单从第 2 代续写到第 3 代，合计 103 元。只移走回执时出现 `receipt_missing`。再移走对应快照，独立代号会触发 `generation_mismatch`。练习只操作临时副本。

> **规划于 2026 年 12 月，仅供现阶段学习与实践。** 随着模型和运行环境演进，未来某些任务可能不再需要手动管理上下文。升级后先复测默认行为，移除无助于当前任务的步骤。

### 加练 · 一次任务，两种结果

在完整项目根目录运行 `python3 -B -S labs/interrupted_actions/lab.py`。望远镜图像可能已进入复核队列，但工作进程还没回复就退出了。对比提交前后退出会留下哪些证据。[四种场景](labs/interrupted_actions/README.zh-CN.md)也涵盖证据丢失和恢复卡片丢失。

## 复现实验

在完整项目根目录运行 `python3 -B reproduce.py`。下列对照中，默认每轮保留末尾的截断组预期退出 1。单独运行 `run` 或 `grade` 时，0 表示评分通过，1 表示未通过，2 表示参数或输入错误。

| 第一次复现 | 只改变的条件 | 观察 |
| --- | --- | --- |
| `python3 -B lab.py run --strategy truncate --trace` | 保留窗口末尾，预算 1,800 字节 | 已读到 `main`，最后一轮却找不到它，预期退出 1 |
| `python3 -B lab.py run --strategy truncate --position end --trace` | 把主调用记录从长日志中间移到末尾 | 同样的截断方法这次能答对 |
| `python3 -B lab.py run --strategy focus --trace` | 回到中间位置，换成按需读取 | 将长日志留在原文件，保留四份记录和引用 |
| `python3 -B lab.py run --strategy full --trace` | 完整保留历史，不施加输入上限 | 建立不缺证据的参照 |

**先分清两本账。** 例题里的 A 和 B 是正在核验的两份虚构账单。实验中的 `full`、`truncate` 和 `focus` 是查验这两份账单的方法。前者用成本点计量，后者记录每轮实际组装的 UTF-8 字节和工具调用次数。两者都不能直接换算成模型费用。

复现入口预期打印八行 PASS，逐项结果见[复现指南](docs/REPRODUCE.zh-CN.md)。离线脚本不会启动模型，也不会修改真实账户。两种语言的教程和报告都已提供，命令提示与合成数据保留中文。

## 比较策略 · 哪些工作值得省？

先在[第 06 课](learn/06-evaluation/README.md)比较同一批证据的四种组合方式，再到[案例 B](cases/transfer/README.md)检查索引为什么有时反而增加读取。下面的命令离线运行。九次独立模型试用的结果与边界见[实测报告](reports/m3.zh-CN.md)。

```sh
python3 -B -m labs.transfer
python3 -B -m labs.replay --budget 500
python3 -B skills/agent-context-planner/scripts/evaluate.py skills/agent-context-planner/assets/trials.json
```

## 中断实验 · 换个进程继续工作

在含 `lab.py` 的项目根目录执行。演示用临时目录，独立进程复现主动暂停、第三次保存时意外退出、恢复和证据变更。不会结束你的终端或 Codex 会话。

```sh
python3 -B -m labs.recovery demo
python3 -B -m labs.team
```

想关掉终端自己试一次？首次运行下面第一行。下次回到同一项目根目录，再运行第二行。使用独立的本地练习目录。如果该目录已经使用过，换一个新名字。预算是教学单位，每份资料算一项，保留一项交接。

```sh
python3 -B -m labs.recovery run --store .local/my-first-run --budget 3
python3 -B -m labs.recovery run --store .local/my-first-run
```

预期先保存第 2 代，恢复时核对来源后只补回查费和成功数，到第 4 代。第三次原样运行不新增记录。每次会核对文件指纹，复用能省去重新提取和分析的工作，仍需读文件。详细步骤见[第 04 课](learn/04-recovery/README.md)。

## 查看每轮输入

两个有用的参数是 `--trace` 和 `--json`。一起使用时，`frames[].input` 是每一步交给决策规则的完整字符串。只用 `--json` 时省略这些原文，仍保留调用、结果、可见来源和字节计数。

```sh
python3 -B lab.py run --case retry --trace
python3 -B lab.py run --case missing --trace
python3 -B lab.py run --case conflict --trace
python3 -B lab.py run --case zero --trace
python3 -B lab.py run --case better --trace
```

后三类值得留心。冲突要保留两条记录。零成功时不能把单位成本写成 0。B 即使每成功任务成本更低，仍可能违反成功率不得下降的要求。案例与答案见[设计稿和手算记录](cases/README.md)，可疑提交见[评分器练习](evals/README.md)。

## 规划自己的任务

[免安装试用与项目级安装](skills/agent-context-planner/references/install.zh-CN.md) · [一行模板](skills/agent-context-planner/assets/short.md) · [配对评测](skills/agent-context-planner/references/evaluation.md)

只需要 Skill 时，可单独复制 [agent-context-planner](skills/agent-context-planner/) 整个目录，保留其中的相对路径。当前版本没有改动宿主配置。支持读本地文件的助手可先读取 [SKILL.md](skills/agent-context-planner/SKILL.md)，按意图打开 Design、Focus、Checkpoint、Resume 或 Evaluate 参考。以下请求可以直接在项目目录中尝试。

> 请读取 `skills/agent-context-planner/SKILL.md`，用 Design 设计一套只读核验成本报告的流程。比较表格齐全和证据版本冲突两种情况。只交付设计。
>
> 请使用同一 Skill 的 Focus。我已经核对主调用金额，下一步只想确认摘要费。列出现在需要的字段、暂缓项、回查条件和停止条件。

> 请读取 `skills/agent-context-planner/SKILL.md`，用 Checkpoint 保存本轮已核实的结果。额度将尽，先停止新分支。在我授权的本地任务目录保存，告诉我项目、任务、目录、代号、`goal` 原文和下一步。没有写权限时仅给最短便条。
>
> 请按同一个 Skill 的 Resume 恢复这项任务。根据我本轮的目标、可读来源与上次返回的状态目录，列出能复用、已变化和必须暂停的内容。先确认可能已生效的操作。不要自动重发或写入云端。

> 请用 Evaluate 检查三组试次。先报告合格数、引证和权限问题，再比较每个合格任务的用量，说明哪些结论还缺证据。

查看[两次会话的独立样例](skills/agent-context-planner/references/handoff.md)。规则脚本可保存和核对检查点，真实任务需要宿主或用户主动调用。会话已被关闭时，无法补存从未落盘的进度。

也可以执行配套的标准库脚本。脚本读取一份结构化说明，使用可检查的规则输出方案，不会打开说明中的证据路径。

```sh
python3 -B skills/agent-context-planner/scripts/planner.py design skills/agent-context-planner/assets/simple.json
python3 -B skills/agent-context-planner/scripts/planner.py design skills/agent-context-planner/assets/audit.json
python3 -B skills/agent-context-planner/scripts/planner.py focus skills/agent-context-planner/assets/audit.json
```

第一份说明只需固定程序。第二份假设出现无法预先枚举的版本判断，因此先考虑单 Agent。Focus 根据填写的字符估算保留四项必要来源，把历史日志放到稍后。你可以按[输入说明](skills/agent-context-planner/references/brief.md)另建自己的 JSON 进行试验。输出中的预算是**任务说明给定的估算字符数**，与实验测量的 UTF-8 字节数是两个指标。

## 自己验证

```sh
python3 -B -m unittest discover -s tests -v
python3 -B lab.py grade --case audit --submission evals/submissions/correct.json
```

阅读源码时，从 [Agent 循环](labs/agent.py) 进入 [工具](labs/tools.py) 和 [上下文组装](labs/context.py)，最后看[确定性计算](labs/billing.py)。[评分器](evals/grader.py)使用独立的手算值，不向决策规则提供标准答案。

运行中的任务状态保留在私有本地目录，不提交到仓库。能跨任务使用的经验可按[知识候选指南](skills/agent-context-planner/references/knowledge.md)在终端预览。正式知识库由既有维护者核对，不自动同步。项目脚本不调用模型、不做后台整理、不监控账户额度。无脚本时可用[手工交接示例](cases/README.md#手工交接示例)。

## 分发前检查

[版本记录](CHANGELOG.md) · [隐私与文件边界](PRIVACY.md) · [引用与许可范围](SOURCES.md) · [完整复现步骤](docs/REPRODUCE.zh-CN.md)

项目原创内容统一采用 MIT。请保留版权及许可声明。只分享检查过的发行文件，不要把日常使用的工作目录整体上传。

## 继续阅读

[Anthropic 的 Agent 记忆研究](https://www.anthropic.com/research/components-of-agent-memory)讨论了跨会话记忆与整理。[CS 2680 的 Agent Harness 练习](https://cs2680.com/assignments/assignment2)、[成本分析](https://cs2680.com/notes/cost-effective-agents)和[评测方法](https://cs2680.com/notes/agent-evaluation)提供了学习线索。本项目的账单、题目与代码独立编写，不需要课程账号或私人知识库。

[M0/M1 验证](reports/m0-m1.zh-CN.md) · [M2 验证](reports/m2.zh-CN.md) · [M3 对照实验](reports/m3.zh-CN.md)

## 联系与反馈

有疑问或建议，欢迎通过 <mingjial@smu.edu> 联系 Mingjia Liu，或在 [GitHub Issues](https://github.com/adlerliu27-ai/agent-context-planner/issues) 反馈。报告问题时请附版本、操作系统和最小复现步骤，去除私人路径、敏感文本和凭据。

原创内容按 [MIT 许可](LICENSE) 开放学习、修改、再分发和商业使用，无需另行申请。分发副本或实质部分时请保留版权及许可声明。
