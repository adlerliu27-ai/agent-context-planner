# 实验复现指南

[English](REPRODUCE.md) · [项目首页](../README.zh-CN.md) · [仅使用 Skill](../skills/agent-context-planner/references/install.zh-CN.md)

使用完整项目包，保留 UTF-8 编码和 LF 换行，在含 `lab.py` 的目录运行。需要 Python 3.12 或更高版本。v0.2.0 完整项目在 macOS 的 Python 3.12.14 和 3.14.6 下验证。示例按 POSIX 终端编写。恢复实验需要可用的临时目录及同目录硬链接支持。无需联网、第三方 Python 包或模型账号。

**Windows PowerShell** 下先用 `python --version` 确认 Python 3.12+，全文示例中的 `python3 -B` 换成 `python -X utf8 -B`。使用 Skill 恢复时，`--current` 的 JSON 中 `sources.*.path` 相对 `--root`，使用正斜杠 `/`，如 `records/main.json`。

## 一次复核

v0.1.0 只有 7 项离线检查，不能使用新版迁移命令。旧任务请先看[升级指南](UPGRADE.zh-CN.md)。Windows 上请把完整包解压到私有、未同步、路径较短的本地 NTFS 目录，确认系统临时目录也支持硬链接和目录联接。在含 `lab.py` 的目录运行 `python -X utf8 -B -S verify_windows.py`，脚本会分别检查 CP936 和 UTF-8 管道，核对八组结果，并试装到临时项目。

本版共 183 项测试。Windows 必须通过检查点读写、迁移与安装三项原生目录联接测试。只有四项指定的符号链接测试允许因无法创建链接而跳过，请逐条查看 `SKIP`。其他系统跳过三项原生测试，并模拟回滚时重命名受阻的情形。写入失败后，先看[Windows 排查说明](UPGRADE.zh-CN.md)再处理。

```sh
python3 -B -S reproduce.py
python3 -B -S reproduce.py --json
python3 -B -S -m unittest discover -s tests
```

复现入口启动本地子进程，正常打印八行 PASS。核验不通过时退出 2。单元测试另查缺证、撤权、重复操作、并发及强制退出，并在临时目录验证安装行为。可以完全跳过真实安装。

| 输出字段 | 预期结果 | 检查内容 |
| --- | --- | --- |
| context_bytes | full 4311 / 16189，truncate 1791 / 7193，focus 631 / 2018 | 峰值和累计 UTF-8 输入字节。此处 full 无上限。 |
| recovery | 2、4、5 | 主动暂停、恢复、单一来源变化。子进程强制退出 75 会被演示程序捕获。 |
| team_reads | 4、8 | 单人和分工的读取次数，共七个场景。 |
| transfer | 5 | 版画展五次判断通过，包含正确暂停。 |
| retained | 2、4 | 在 500 和 2000 字节预算下分别有几种策略保住三份证据。 |
| synthetic_per_pass | 1300、2160、1045 | 合成样例中各组每个合格任务的用量。 |
| pilot_arithmetic | −10.71%、+0.34% | 历史小样本中模板和 Focus 相对默认组的总 Token 变化。 |
| migration | 2 → 3，103 元 | [第 07 课](../learn/07-migration/README.md)区分单侧回执缺失、整代回退和续写后禁止降级。 |

## 拆开查看

```sh
python3 -B lab.py run --strategy focus --trace --json
python3 -B -m labs.recovery demo --json
python3 -B -S -m labs.migration --json
python3 -B -m labs.team --json
python3 -B -m labs.transfer --json
python3 -B -m labs.replay --budget 500 --json
python3 -B -m evals.activation
```

关键词练习故意留两条 MISS。它只测试教学规则，无法衡量宿主自动选择 Skill 的准确率。回放实验提前指定了证据位置，现实中还要算上检索、建索引和摘要成本。

下列两行请分别执行。第一行故意遗漏主费用，按评分约定退出 **1**。观察遗漏项中的 `main`。第二行只改变证据位置，预期通过。

```sh
python3 -B lab.py run --strategy truncate --trace
python3 -B lab.py run --strategy truncate --position end --trace
```

手动中断实验见[第 04 课](../learn/04-recovery/README.md)，每轮独立练习使用新的状态目录，复用旧目录会改变起始代号。强制退出和迁移演示在系统临时目录中创建并清理练习副本。自己指定的状态会以明文保留。

## 复现范围

离线入口复跑虚构案例、跨进程恢复和合成计量示例，并从[中文报告](../reports/m3.zh-CN.md)与[英文报告](../reports/m3.en.md)交叉复算公开表格中的合计、工具次数、单位用量和变化百分比。不会重新执行历史模型试用或读取私人会话。代码题扣除缓存后的差额无法只靠公开汇总表复算。

若另行开展真实试验，应先确认授权与预算。固定任务、资料、评分、宿主、模型和上限，每次新开上下文，轮换顺序并按题重复多次。保留失败消耗，最后按[配对评测指南](../skills/agent-context-planner/references/evaluation.md)核算。不从 Token 差额直接推算账户余额或费用。

若找不到 `labs`，检查当前目录。若字节计数不符，核对素材版本及换行。若硬链接不可用，换到可信、支持硬链接的本地存储。中文显示异常时检查终端 UTF-8 配置。分享前请阅读[隐私检查说明](../PRIVACY.md)。
