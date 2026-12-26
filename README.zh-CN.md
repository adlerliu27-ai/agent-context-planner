# Agent Context by Example

[English](README.md) · [十分钟试例题](#十分钟试例题) · [从第 00 课开始](learn/00-why-agents/README.md) · [只用 Skill](skills/agent-context-planner/references/install.zh-CN.md)

> **规划于 2026 年 12 月，仅供现阶段学习与实践。** 随着模型和运行环境演进，未来某些任务可能不再需要手动管理上下文。升级后先复测默认行为，移除无助于当前任务的步骤。

一份简报说“压缩上下文节省 24%”。你找到了原始账单，还需要什么证据，才能回答**每成功完成一个任务究竟要花多少**？

当前为 [v0.1.0](https://github.com/adlerliu27-ai/agent-context-by-example/releases/tag/v0.1.0)，使用 Python 3.12+ 和 [MIT 许可](LICENSE)。你将亲手让一条重要记录从输入中消失，再用更短的输入恢复可核查的答案。之后还可以让进程中途退出，换一个新进程接手。实验以规则模拟 Agent 的下一步决策，真实读取本地合成数据。无需 API Key、网络、外部包或全局安装。已在 Python 3.12 和 3.14 测试。

[完整课程与 Skill](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/agent-context-by-example-0.1.0.zip) · [仅下载 Skill](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/agent-context-planner-0.1.0.zip) · [SHA-256 校验值](https://github.com/adlerliu27-ai/agent-context-by-example/releases/download/v0.1.0/SHA256SUMS.txt)

## 十分钟试例题

解压完整项目，在包含 `lab.py` 的目录打开终端。十分钟是体验目标，按自己的速度完成即可。

```sh
python3 --version
python3 -B lab.py demo
python3 -B reproduce.py
```

中间一行的 **FAIL 是预期现象**。三组读过相同的账单，只有截断组在给出答案时已经看不见主调用的金额。若三组表现符合预期，整段演示返回 0。对单独的 `run` 或 `grade` 命令，0 表示评分通过，1 表示评分未通过，2 表示参数或输入错误。

| 第一次复现 | 只改变的条件 | 观察 |
| --- | --- | --- |
| `python3 -B lab.py run --strategy truncate --trace` | 保留窗口末尾，预算 1,800 字节 | 已读到 `main`，最后一轮却找不到它，预期退出 1 |
| `python3 -B lab.py run --strategy truncate --position end --trace` | 把主调用记录从长日志中间移到末尾 | 同样的截断方法这次能答对 |
| `python3 -B lab.py run --strategy focus --trace` | 回到中间位置，换成按需读取 | 将长日志留在原文件，保留四份记录和引用 |
| `python3 -B lab.py run --strategy full --trace` | 完整保留历史，不施加输入上限 | 建立不缺证据的参照 |

**先分清两本账。** 例题里的 A 和 B 是正在核验的两份虚构账单。实验中的 `full`、`truncate` 和 `focus` 是查验这两份账单的方法。前者用成本点计量，后者记录每轮实际组装的 UTF-8 字节和工具调用次数。两者都不能直接换算成模型费用。

复现入口预期打印七行 PASS，逐项结果见[复现指南](docs/REPRODUCE.zh-CN.md)。离线脚本不会启动模型，也不会修改真实账户。两种语言的教程和报告都已提供，命令提示与合成数据保留中文。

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

## 路线 A · 看懂每一轮

| 单元 | 问题 | 动手做什么 |
| --- | --- | --- |
| [00 选择方案](learn/00-why-agents/README.md) | 这件事需要 Agent 吗？ | 手算分母，拿掉成功数，观察何时应该暂停 |
| [01 Agent 循环](learn/01-agent-loop/README.md) | 谁决定下一步？ | 制造一次暂时错误，配对请求和返回，限制重试 |
| [02 上下文窗口](learn/02-context-window/README.md) | 工具明明读到了，为什么还会漏？ | 移动证据位置，查看最后一轮真实输入 |
| [03 上下文管理](learn/03-context-management/README.md) | 哪些信息可以移出窗口？ | 比较输入峰值、累计用量和遗漏，写一份可回查的便条 |
| [04 中断与跨会话记忆](learn/04-recovery/README.md) | 最后一步真的保存了吗？ | 预留额度、终止子进程、恢复已提交进度并重算受影响结论 |
| [05 交接与协作](learn/05-handoff/README.md) | 什么情况下值得分工？ | 比较重读与协调成本，处理重复投递、覆盖和权限变化 |
| [06 评测与取舍](learn/06-evaluation/README.md) | 如何证明值得多读一步？ | 比较检索、恢复与三种 Skill 使用方式，识别不可推断的额度差异 |

两个有用的参数是 `--trace` 和 `--json`。一起使用时，`frames[].input` 是每一步交给决策规则的完整字符串。只用 `--json` 时省略这些原文，仍保留调用、结果、可见来源和字节计数。

```sh
python3 -B lab.py run --case retry --trace
python3 -B lab.py run --case missing --trace
python3 -B lab.py run --case conflict --trace
python3 -B lab.py run --case zero --trace
python3 -B lab.py run --case better --trace
```

后三类值得留心。冲突要保留两条记录。零成功时不能把单位成本写成 0。B 即使每成功任务成本更低，仍可能违反成功率不得下降的要求。案例与答案见[设计稿和手算记录](cases/README.md)，可疑提交见[评分器练习](evals/README.md)。

## 路线 B · 规划自己的任务

[免安装试用与项目级安装](skills/agent-context-planner/references/install.zh-CN.md) · [一行模板](skills/agent-context-planner/assets/short.md) · [配对评测](skills/agent-context-planner/references/evaluation.md)

只需要 Skill 时，可单独复制 [agent-context-planner](skills/agent-context-planner/) 整个目录，保留其中的相对路径。当前版本没有改动宿主配置。支持读本地文件的助手可先读取 [SKILL.md](skills/agent-context-planner/SKILL.md)，按意图打开 Design、Focus、Checkpoint、Resume 或 Evaluate 参考。以下请求可以直接在项目目录中尝试。

> 请读取 `skills/agent-context-planner/SKILL.md`，用 Design 设计一套只读核验成本报告的流程。比较表格齐全和证据版本冲突两种情况。只交付设计。
>
> 请使用同一 Skill 的 Focus。我已经核对主调用金额，下一步只想确认摘要费。列出现在需要的字段、暂缓项、回查条件和停止条件。

> 请读取 `skills/agent-context-planner/SKILL.md`，用 Checkpoint 保存本轮已核实的结果。额度将尽，先停止新分支。在我授权的本地任务目录保存，告诉我项目、任务、目录、代号和下一步。没有写权限时仅给最短便条。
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

有疑问或建议，欢迎通过 <mingjial@smu.edu> 联系 Mingjia Liu，或在 [GitHub Issues](https://github.com/adlerliu27-ai/agent-context-by-example/issues) 反馈。报告问题时请附版本、操作系统和最小复现步骤，去除私人路径、敏感文本和凭据。

原创内容按 [MIT 许可](LICENSE) 开放学习、修改、再分发和商业使用，无需另行申请。分发副本或实质部分时请保留版权及许可声明。
