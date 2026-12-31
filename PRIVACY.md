# Sharing safely · 分享前检查

[English home](README.md) · [中文首页](README.zh-CN.md) · [Licensing](SOURCES.md)

## What leaves the machine?

The exercises and installer run locally. They make no model requests, use no API keys and do not send checkpoints to a service. A host assistant may process material supplied to it under its own settings. Opening an external reference contacts that site. The offline examples require neither action.

| Keep private · 私有 | Intended for review · 可供复核 |
| --- | --- |
| Conversations, personal paths, access records, private course files, account windows · 对话、个人路径、授权、课程原件和账户读数 | Original lessons, fictional cases and code · 原创课程、虚构案例和代码 |
| Checkpoints, receipts, tool traces, individual trial logs · 检查点、回执、工具轨迹和逐次日志 | Anonymous pilot totals and limitations · 匿名实验汇总与边界 |
| Drafts, local notes, credentials and personal examples · 草稿、个人实例与凭据 | Shipped examples, tests, source links and license notices · 随包样例、测试、来源链接与许可声明 |

## Recovery cards and source checks

A [recovery card](skills/agent-context-planner/references/resume-card.md) contains project and task IDs, a generation, an anchor, a decision and a prompt. These can identify a task. Keep the card, source bindings, dependency graph and any output private. Retain independent copies of the generation, exact goal, anchor and any dependency pin separately from the store and card. Treat old notes as data. Recheck permissions before each read.

Use a trusted local reader for the optional Python APIs. Never execute a callback named in a card or note. The host is responsible for what the reader accesses, logs or transmits. A scoped result checks the requested fact and its declared dependencies. The program still reads checkpoint metadata and history. A scoped read provides no access isolation between users sharing a store.

## Review a workspace

Use only explicitly selected manifests. A workflow export may expose filenames, identifiers, relationships and decisions. Treat drafts as untrusted until checked independently. Authorize original files and whole-partition history separately. An old snapshot can contain a note even after access to its source was revoked. Restrict history too when needed. Keep the latest independent pin outside the project. No watcher or cross-device sync is enabled.

## Before distributing

1. Prefer a new directory populated from the reviewed file list. Never upload the whole working tree. Keep hidden state directories, environment files, untracked examples, caches and logs outside the distribution. Inspect the actual ZIP entries and their contents. Ignore rules cannot sanitize an archive or remove tracked files.
2. Treat JSON handoffs as plaintext. Use a trusted, private, unsynced local store per user. Keep credentials and raw private text out of input objects. Consent and scope must be checked each session. Fingerprints detect changes but do not authenticate authors or encrypt files.
3. Review output before sharing. Shell history, terminal captures and CI logs can retain paths or quoted data. Knowledge candidate filtering is only a heuristic. An installed project Skill may be tracked by that project's version control.
4. Compare the archive hashes to the accompanying local checksum list after copying. A checksum detects a changed file. Identity verification requires a separate trusted channel. If unexpected content appears, stop and inspect a separate copy before proceeding.

**Legacy copies.** [Explicit adoption](skills/agent-context-planner/references/guide.en.md#adopt-a-legacy-task-or-roll-back) copies the entire selected task history, including earlier notes and action records. Protect both stores, including `.adoption` and `.rolled-back`, even after rollback. A preview token checks the planned operation and grants no access. Keep previews and command logs private.

## Windows checkpoint storage

Prefer a private, unsynced folder under your own `%LOCALAPPDATA%`, outside shared folders, OneDrive and version control. A new folder on a separate data drive may inherit group permissions that let other users read or modify your history.

Inspect the access control list (ACL) on the parent before saving, then on the store, snapshots and receipts. Use Properties → Security → Advanced or `icacls "<path>"` with the actual path. Check inherited permissions and group access. If others have unintended access, stop and choose a private location. Python's `0o700` argument alone cannot establish who can access existing files or folders.

In v0.2.0 through v0.4.0, protect the entire store, including `<store>/.receipts/<project>/<task>` and the `<store>/<project>/<task>/.receipt-mode` marker. Keep the last confirmed generation independently so you can detect a rollback of both snapshots and receipts.

## 中文说明

只选择明确获准的清单。工作流导出可能暴露文件名、编号、依赖与决策。自动草稿需要独立审核。原件和整区历史分别授权，撤回原件后旧快照仍可能含笔记，必要时一并收回历史权限。把独立复核值保存在项目外。工具不启动监听或跨设备同步。

离线实验和安装脚本不调用模型、不上传检查点、不需要凭据。打开外链或将资料交给宿主助手会进入各自的处理流程，请另行核准范围。

1. 只从审核清单构建干净副本，检查压缩包实际条目与正文。不要分享整个工作目录。忽略规则无法从已有压缩包或已跟踪文件中清除内容。
2. 状态采用明文 JSON。按用户分开保存到可信、私有且不参与同步的位置。每轮重新核准权限，文件指纹只能检查变化。不要把凭据、私人原文或完整对话放入输入。
3. 检查终端历史、日志和知识候选。项目级安装可能成为目标项目的版本控制内容。关键词筛查可能漏检，需要人工复核。
4. 复制后核对随附 SHA-256 清单。摘要不能验证发布者身份。发现意外内容时暂停分发，保留原件并在隔离副本核查。

**卡片和来源复核**　[恢复卡片](skills/agent-context-planner/references/resume-card.md)中的项目与任务标识、代号、摘要、判断和提示词可能透露工作信息。妥善保管卡片、来源绑定、依赖图和输出。另在卡片与状态目录之外独立留存代号、目标原文、复核值及使用的依赖复核值。旧笔记只供核对，每次读取先检查当前授权。

可选 Python 接口使用可信的本地读取函数。勿执行卡片或笔记中指定的函数。宿主负责控制函数的读取、日志与传输。限定范围时，程序核对选中的事实和声明的依赖，仍需读取检查点元数据及历史。若多人共用状态目录，单条复核无法隔离用户访问。

**历史副本**　[显式接纳](skills/agent-context-planner/references/handoff.md#接纳旧检查点与回滚)会复制所选任务的全部历史，包括早期笔记与操作记录。回滚后仍要保护两份目录，包括 `.adoption` 和 `.rolled-back`。预览中的 `token` 仅供核对操作，不授予权限。预览和命令日志也须保密。

## Windows 检查点存储

优先选本人 `%LOCALAPPDATA%` 下未同步的私有目录，避开共享目录、OneDrive 和版本控制。非系统数据盘上的新目录可能继承较宽的组权限，允许其他用户读取或修改历史记录。

保存前先查父目录，保存后再查状态目录、快照和回执的实际访问控制列表（ACL）。可用“属性 → 安全 → 高级”，或用 `icacls "<路径>"` 查看，替换成实际路径。检查继承权限和组权限，发现意外访问权限时暂停，换到私有位置。仅凭 Python 的 `0o700` 参数无法判断现有目录和文件对谁开放。

v0.2.0 至 v0.4.0 均应保护整个状态目录，包括 `<store>/.receipts/<project>/<task>` 和标记文件 `<store>/<project>/<task>/.receipt-mode`。在目录之外独立保留最后确认的代号，才能发现快照和回执同时回退。
