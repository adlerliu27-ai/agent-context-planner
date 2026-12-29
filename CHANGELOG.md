# Version history · 版本记录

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
