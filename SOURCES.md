# Sources and licensing · 引用与许可

[English home](README.md) · [中文首页](README.zh-CN.md) · [MIT](LICENSE)

Original reference review on 2026-12-26. The MIT license covers the original code, Skill, documentation, exercises, fixtures and tests in this distribution. Keep the copyright and permission notice with copies or substantial portions. See [OSI's MIT text](https://opensource.org/license/mit). Linked works retain their own terms. This project ships no external repository source files, course materials, published article text or third-party datasets.

本项目的原创程序、Skill、教程、练习、样例与测试统一采用 MIT。分发副本或实质部分时保留版权及许可声明。以下链接供学习和追溯，外部作品沿用各自条款。本项目独立编写，不代表课程、学校或外部项目的官方实现。

## v0.4.0 · Workspace and recovery

For the Windows cross-check, see [Python file time fields](https://docs.python.org/3.14/library/os.html#os.stat_result.st_ctime_ns), [CPython 3.14.7 path queries](https://github.com/python/cpython/blob/v3.14.7/Modules/posixmodule.c#L2146-L2155) and [open handle queries](https://github.com/python/cpython/blob/v3.14.7/Python/fileutils.c#L1028-L1043). 路径查询和句柄查询可能对 `ctime` 采用不同语义。两者各自的前后值均需稳定。

The history check follows Python's [Windows metadata guidance for DirEntry.stat](https://docs.python.org/3.14/library/os.html#os.DirEntry.stat). 在 Windows 上，检查历史文件的链接数时直接调用 `os.stat`。目录枚举的缓存值可能为零。

The [commute survey](learn/08-workspace/README.en.md), handoff checks and history benchmark use original synthetic inputs. The scripts use Python's standard library. The [distribution manifest](distribution.json) lists the files to audit. Earlier repository pins below remain historical references. No implementation or data from those repositories is bundled.

[出行调查](learn/08-workspace/README.md)、接续测试和历史测量均使用原创合成输入，只依赖 Python 标准库。[分发清单](distribution.json)列出待核对文件。下表的固定提交保留为历史引用，未引入这些外部项目的代码或数据。

## v0.3.0 examples · 新增示例

The [telescope queue](labs/interrupted_actions/README.md) and [local dependency exercise](labs/source_review.py) are original simulations under the same MIT license. They use fictional records, temporary local stores and Python's standard library. The [reproduction guide](docs/REPRODUCE.md) distinguishes these examples from the historical model trial. The references below describe the earlier review. The new simulations do not require those external projects.

[望远镜任务队列](labs/interrupted_actions/README.zh-CN.md)和[本地依赖实验](labs/source_review.py)均为本项目原创合成练习，沿用 MIT。两者只使用虚构记录、临时本地存储和 Python 标准库。两项练习的文件读取量与历史模型试用分别核算，详见[复现指南](docs/REPRODUCE.zh-CN.md)。下表沿用原有参考资料复核记录。

## Research and course materials · 研究与课程

| Primary source · 一手来源 | Use · 用途 |
| --- | --- |
| [Anthropic, The components of agent memory](https://www.anthropic.com/research/components-of-agent-memory) | Evidence correction, memory representations and the Figure 10 reading exercise · 记忆纠错、知识索引和图 10 查证 |
| [CS2680, Build an agent harness](https://cs2680.com/assignments/assignment2) | Action loop, observation and stop conditions · 行动、观察与停止条件 |
| [CS2680, Cost-effective agents](https://cs2680.com/notes/cost-effective-agents) | Whole-task accounting and context costs · 全任务与上下文成本 |
| [CS2680, Agent evaluation and benchmarks](https://cs2680.com/notes/agent-evaluation) | Grading, pass@k, repeated success and failed attempts · 验收、重复试验与失败开销 |
| [OpenAI, Build skills](https://developers.openai.com/codex/skills/) | Codex discovery paths and invocation · Codex 的发现路径与调用方式 |

The nine model trials used frozen reading and code inputs. The public report contains anonymized aggregates only. The exhibition and billing cases use fictional materials created for this course. External pages may change. Recheck live pages before using exact quotations, specifications or numerical claims.

九次模型试用使用当时的固定输入，公开报告只含匿名汇总。票据和版画展均为原创虚构案例。引用外部数字、产品行为或原句时，请重新核对当时版本。

## Repository references · 仓库参考

These are the revisions checked for the M4 review. The earlier design notes cited moving branch links and did not record historical commits. These pins make this review traceable, without guessing the revisions used in earlier sessions. License checks refer to the linked root file or the indicated subdirectory. They do not extend to all nested projects or assets.

下表固定 M4 复核时实际读取的提交。早期规划仅留下分支链接，无法追溯当时的确切提交。许可栏指所链接的许可文件，不推定覆盖第三方子目录。只参考公开思路与评测方式，未安装、执行或搬运这些仓库的实现。

| Project and revision · 项目与版本 | Material · 阅读位置 | Design relevance · 设计关联 | License checked · 许可 |
| --- | --- | --- | --- |
| shareAI-lab/learn-claude-code · [448c75bb59](https://github.com/shareAI-lab/learn-claude-code/commit/448c75bb596917ad196cc1fb7558f459c5c50fdd) | [Context Compact](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/s08_context_compact/README.md) | Evidence retention · 证据保留 | [MIT](https://github.com/shareAI-lab/learn-claude-code/blob/448c75bb596917ad196cc1fb7558f459c5c50fdd/LICENSE) |
| Qin-sor/agent-context-lab · [167174966f](https://github.com/Qin-sor/agent-context-lab/commit/167174966fd348793afd432840caa22f1e2f8863) | [Compression & lost constraints](https://github.com/Qin-sor/agent-context-lab/blob/167174966fd348793afd432840caa22f1e2f8863/README.md) | Baseline comparisons · 基线对照 | Unconfirmed · 未确认 |
| muratcankoylan/Agent-Skills-for-Context-Engineering · [0129d834c3](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/commit/0129d834c3f03effb7567ab54560ab67c5aa4048) | [Context engineering / Runtime Continuity](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/blob/0129d834c3f03effb7567ab54560ab67c5aa4048/SKILL.md) · [Continuity guide](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/blob/0129d834c3f03effb7567ab54560ab67c5aa4048/skills/runtime-continuity/SKILL.md) | Continuity and pending effects · 恢复与未决操作 | [MIT](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/blob/0129d834c3f03effb7567ab54560ab67c5aa4048/LICENSE) |
| arjunprabhulal/agent-skills · [42dd24080f](https://github.com/arjunprabhulal/agent-skills/commit/42dd24080fce6d731d00e2a1134f398c3da4171b) | [Agent Design](https://github.com/arjunprabhulal/agent-skills/blob/42dd24080fce6d731d00e2a1134f398c3da4171b/skills/agent-lifecycle/agent-design/SKILL.md) | Workflow choices · 工作流取舍 | [MIT](https://github.com/arjunprabhulal/agent-skills/blob/42dd24080fce6d731d00e2a1134f398c3da4171b/LICENSE) |
| OthmanAdi/planning-with-files · [82adfce16f](https://github.com/OthmanAdi/planning-with-files/commit/82adfce16fc17cafae3b4c1d6999208fe8645a7c) | [Planning with Files](https://github.com/OthmanAdi/planning-with-files/blob/82adfce16fc17cafae3b4c1d6999208fe8645a7c/skills/planning-with-files/SKILL.md) | Separating state from findings · 状态与发现分离 | [MIT](https://github.com/OthmanAdi/planning-with-files/blob/82adfce16fc17cafae3b4c1d6999208fe8645a7c/LICENSE) |
| anthropics/claude-quickstarts · [9089c6a3c9](https://github.com/anthropics/claude-quickstarts/commit/9089c6a3c9cee90dcc882aacad5a7b79589d890d) | [Knowledge Wiki](https://github.com/anthropics/claude-quickstarts/blob/9089c6a3c9cee90dcc882aacad5a7b79589d890d/managed-agents/knowledge-wiki/README.md) | Traceable knowledge · 知识溯源 | [MIT](https://github.com/anthropics/claude-quickstarts/blob/9089c6a3c9cee90dcc882aacad5a7b79589d890d/LICENSE) |
| anthropics/skills · [719bc4d770](https://github.com/anthropics/skills/commit/719bc4d770751e89b8937629f83a2f87bcdef070) | [Skill Creator](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/SKILL.md) | Paired trials · 配对实验 | [Apache-2.0 · subdirectory](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/LICENSE.txt) |

For agent-context-lab, the review found no explicit license in the README or in the usual root files LICENSE, LICENSE.md and LICENSE.txt. It is listed for comparison only. For anthropics/skills the license link is specific to skill-creator. Runtime code uses the Python standard library. The optional authoring validator is external and is not required to run these exercises.

agent-context-lab 的 README 和常见根目录许可文件中未查到明确许可，仅列为对照阅读。anthropics/skills 以所引 Skill 子目录为准。项目运行仅需 Python 标准库，开发阶段使用的外部校验器没有打包。
