# Version history · 版本记录

## v0.4.0

- Check evidence across partitions, including moves, changes in access, corrections and withdrawals. Review grants for original files and historical notes separately.
- The installer now checks a 41-file payload and supports an independent tree digest. The v0.3.0 store format remains readable. [Upgrade](docs/UPGRADE.md) · [Reproduce](docs/REPRODUCE.md) · [Package](docs/PACKAGING.md)
- 显式接续可少填重复字段，按变化建议保存，核实已提交的代号后可同代补卡。依赖草稿仍需独立确认。
- 跨分区核对迁移、权限、更正与撤回。原件访问和整区历史分别授权。安装器支持 41 文件独立摘要，沿用 v0.3.0 状态格式。[升级](docs/UPGRADE.zh-CN.md) · [复现](docs/REPRODUCE.zh-CN.md) · [合成练习](learn/08-workspace/README.md)
- The workspace checker compares path and open-handle timestamps separately on Windows. File identity, creation and modification times, size, link count and both content reads remain mandatory. The two encoding runs must agree on exactly which tests were skipped.
- 工作区检查分别核验 Windows 路径和文件句柄的时间信息，保留文件身份、创建与修改时间、大小、链接数和两次内容核验。两种编码下跳过的测试名称必须一致。
- Recovery checks history files with a fresh, non-following file status query on Windows and POSIX. A missing link count in a directory entry could block a valid handoff. Hard links, reparse points and partial saves still stop recovery.
- When several agents share a computer, verify each loaded location and keep other installations intact. [Check host copies](skills/agent-context-planner/references/install.md#inspect-copies-across-hosts)
- 修复目录枚举返回零链接数时误拒正常历史的问题。复核时直接查询文件属性，继续拒绝硬链接别名、重解析点及未完成的保存。多 Agent 共用设备时先[只读核对宿主副本](skills/agent-context-planner/references/install.zh-CN.md#只读核对不同宿主的副本)，保留其他安装。
- The installer supports redirected temporary directories. This release adds a read-only copy report, an early Python version check and [archive verification against a pinned source](docs/VERIFY-RELEASE.md).
- 修复临时目录兼容性，新增只读副本检查和 Python 版本预检，并支持[逐文件核对指定提交与双包](docs/VERIFY-RELEASE.md)。
- Try explicit handoff with fewer repeated fields, advice on whether to save and recovery of a missing card for a verified generation. Review workflow dependencies independently before relying on them.

## v0.3.0

[Upgrade](docs/UPGRADE.md) · [升级](docs/UPGRADE.zh-CN.md) · [Reproduce](docs/REPRODUCE.md) · [复现](docs/REPRODUCE.zh-CN.md)

- Ask explicitly for the Skill. Save a local recovery card at a milestone. Check its generation, exact goal and independent anchor after an interruption. A verified generation can supply a missing card without another save.
- Request a compact view of one fact. A trusted caller can opt into upstream checks using `resume_checked`, or use `resume_scoped` for one fact when its complete dependency graph has been independently recorded.
- Resolve uncertain actions individually. Only backfill an already verified historical receipt when explicitly authorized. The scripts never repeat an external action.
- Keep existing v0.2.0 stores in place. The project installer stages the entry point, creates it exclusively using a hard link and checks for unexpected files. Read the [changeover guide](docs/UPGRADE.md) before switching.
- Try the [interrupted job](labs/interrupted_actions/README.md) and [source review](labs/source_review.py) with synthetic data.

- 显式调用 Skill，在里程碑保存本地恢复卡片。中断后核对代号、目标原文和独立留存的复核值。已确认的代号缺卡时可以同代补卡。
- 可精简返回一条事实。可信宿主可选用 `resume_checked` 核对上游来源。在完整依赖关系已独立留存的前提下，可用 `resume_scoped` 复核单条事实。
- 逐项核对不确定的操作。只有明确获准且已独立查证历史结果后，才补录遗漏的回执。脚本不会重发外部操作。
- v0.2.0 状态沿用原目录。项目安装器先暂存入口，再以硬链接独占创建，并校验多余条目。切换前先读[升级指南](docs/UPGRADE.zh-CN.md)。
- 用合成数据练习[中断恢复](labs/interrupted_actions/README.zh-CN.md)和[来源复核](labs/source_review.py)。

## v0.2.0

[Upgrade from v0.1.0](docs/UPGRADE.md) · [升级与回滚](docs/UPGRADE.zh-CN.md) · [Migration lab](learn/07-migration/README.en.md) · [迁移实验](learn/07-migration/README.md)

- Verify an independently recorded generation with `--expected N`. Paired local receipts help detect incomplete saves. A conflict exits 3 and withholds the plan.
- Inspect v0.1.0 histories read-only. Preview `adopt` to copy one authorized history to a new store. Preview `rollback` to seal it before any new generation. Neither operation changes the installation.
- Check Windows junctions during migration and verify recovery after a busy rollback marker. The [upgrade guide](docs/UPGRADE.md) covers file handles, concurrent saves and private storage.
- Keep exact goal text for handoffs. A completed task may set `next` to null. Windows checks cover UTF-8 output, path aliases and junctions. Try the eighth offline check with `python3 -B -S -m labs.migration`.

- 用 `--expected N` 核对独立记录的代号。逐代回执帮助发现不完整的保存。状态冲突时退出 3，不输出恢复计划。
- 旧记录默认只读。先预览 `adopt`，显式确认后将单个获准任务复制到新目录。新版首次续写前可预览并确认 `rollback` 封存副本。安装和状态迁移分开处理。
- 新增迁移目录联接和回滚标记被占用时的回归测试。[升级指南](docs/UPGRADE.zh-CN.md)补充文件占用、并发保存和目录权限排查。
- 交接保留目标原文。任务完成时允许 `next` 为 null。补齐 Windows 编码、路径别名和目录联接检查。第八项离线实验可用 `python3 -B -S -m labs.migration` 运行。

## [v0.1.0](https://github.com/adlerliu27-ai/agent-context-planner/releases/tag/v0.1.0) · 2026-12-26

First public release. Planned in December 2026. The course and the standalone Skill share one repository and one MIT license.

- Seven bilingual lessons, two case guides, experiment reports and an English Skill walkthrough.
- A preview-first project installer with copy verification and protection for existing installations.
- Offline reproduction, privacy checks, pinned references and a common MIT notice for original materials.

首个正式版本。课程与独立 Skill 共用一个仓库，提供双语教材、项目级安装与核验、离线复现、隐私检查、来源版本和统一的 MIT 许可。原有账单、评分目标及历史试用口径保持不变。

## Development record · 开发记录

| Stage | Scope | Evidence |
| --- | --- | --- |
| M0–M1 | Loop, billing and evidence selection · 循环、计费与证据筛选 | [EN](reports/m0-m1.en.md) · [中文](reports/m0-m1.zh-CN.md) |
| M2 | Recovery and handoffs · 中断恢复和角色交接 | [EN](reports/m2.en.md) · [中文](reports/m2.zh-CN.md) |
| M3 | Paired evaluation, transfer case and limits · 配对评测、迁移案例和适用边界 | [EN](reports/m3.en.md) · [中文](reports/m3.zh-CN.md) |

Historical test counts refer to each milestone. See [reproduction](docs/REPRODUCE.md) or [复现说明](docs/REPRODUCE.zh-CN.md) for this release.
