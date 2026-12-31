# 中断前保存，换会话后核对

每完成一个可核验的小步骤、接近额度上限、交接或执行外部操作前后，保存一代完整快照。脚本不监测额度。突然终止时只能恢复最后成功提交的一代，未保存的进度无法恢复。

## 用两次会话核对一张合成账单

以下示例使用兼容 v0.2.0 的存储格式。已发布的 v0.1.0 不支持 `--expected` 和提交回执。分开存放两版状态，不要用旧程序读写新状态。

在 Skill 目录下用 Python 3.12+ 运行。Windows 下先用 `python --version` 核对版本，将 `python3 -B` 换成 `python -X utf8 -B`。`--current` 的 JSON 中，`sources.*.path` 相对 `--root`，使用正斜杠 `/`，如 `records/main.json`。

第一次用空的本地目录 `.local/demo`，重做示例时换一个空目录并保持两次路径一致。原始证据只读。

**会话一** 已读 [主项](../assets/recovery/main.json)，核实金额为 100 元，额度将尽。[本轮清单](../assets/recovery/current.json) 允许读取两份文件。`probe` 计算全部获准文件的 SHA-256。只有已核实的主项进入[交接材料](../assets/recovery/checkpoint.json)。

```sh
python3 -B scripts/continuity.py probe --root assets/recovery --current assets/recovery/current.json
python3 -B scripts/continuity.py checkpoint --store .local/demo --root assets/recovery --current assets/recovery/current.json --input assets/recovery/checkpoint.json --base 0
```

应返回 `generation` 为 1。回读后交接项目、任务、状态目录、代号、`goal` 原文（本例为 `核对主项和手续费合计多少元`）和下一步。在状态目录外独立保留最后确认的代号。

**会话二**　若在上下文压缩后继续工作，先核对最近请求和权限。有恢复卡片时，按[卡片指南](resume-card.md)提供独立代号与复核值。需要缩短返回内容时，可用[轻量恢复](reorient.md)查看单条已核验事实。以下继续使用完整入口。根据最新请求重新确认身份、目标和允许读取的来源。示例假设授权相同，可沿用该清单。

```sh
python3 -B scripts/continuity.py resume --store .local/demo --root assets/recovery --current assets/recovery/current.json --expected 1
```

`--expected N` 填写独立记录中的正整数。新格式通过核对时返回 `"status": "verified"`。核对 v0.1.0 快照时，`resume` 需要匹配的 `--expected N`，只读返回 `"status": "legacy_expected"`。v0.3.0 和 v0.4.0 均不会直接续写或自动迁移旧记录。需要继续保存时，先[接纳到新目录](#接纳旧检查点与回滚)。

**先检查 `effects`，再判断能否继续。** 如果有 `verify_only`，`next_read` 会暂时为 `null`，此时 `changed` 和 `pending` 里仍可能有待核资料。若本轮没有查回执的权限，保留挂起状态，不重发。没有下一项读取建议也可能是权限不足或证据已齐，务必分别检查 `blocked`、未决问题和验收条件。命令退出 0 仅说明成功生成了恢复计划。

**手动核对依赖。** 常规 CLI 恢复的 `reusable` 逐项核对单个来源。上游配置、数据划分或评测脚本变化时，失效状态不会自动传播到独立的指标表。即使指标表的字节未变，也要暂停沿用结论，先人工核对这些依赖。

检查 `reusable.main` 和 `next_read`。后者为 `fee`，按清单定位[手续费](../assets/recovery/fee.json)，核对为 3 元后即可回答合计 103 元。脚本只生成恢复计划。旧问题和 `historical_hint` 只供参考。

已绑定独立来源记录的本地宿主可显式启用[可选来源复核](resume-card.md#可选来源复核)。核验未通过时停止交付旧结论。

**提交回执** 每代快照位于 `<store>/<project>/<task>/checkpoints`，对应的提交回执位于 `<store>/.receipts/<project>/<task>`。提交回执只能核对本地保存，不能证明外部操作已生效。快照与回执同时回退时，仍需依靠独立记录的代号发现问题。

**失败时** 保留现场并暂停。`--expected` 与当前代号不匹配或提交回执冲突时退出 `3`，`stderr` 输出 JSON 诊断，`stdout` 为空。参数、格式错误退出 `2`。不要调低 `--expected` 迁就现有文件，也不要重发外部操作。

**Windows 并发写入。** 两个进程同时保存同一代时，其中一个可能暂时只看到快照或回执，退出码为 `3`，诊断为 `receipt_missing` 或 `snapshot_missing`。等待另一进程结束，独立核实最新代号，再运行 `resume`。冲突持续时请暂停并复核现场。

**宿主集成。** 枚举任务时跳过以点开头的内部条目，例如 `.receipts`、`.receipt-mode`、`.adoption` 和 `.rolled-back`。否则，任务名恰好是 `checkpoints` 时，`.receipts/alpha/checkpoints` 可能被误报为另一项任务。核验和备份仍须完整保留内部文件。Skill 不安装 Hook。

## 接纳旧检查点与回滚

当前版本可将一个 v0.1.0 任务的全部快照和原代号复制到新目录。只想查阅时用上面的 `resume`，无需迁移。以下步骤要求有权处理该任务的**全部历史**，且用户明确要求迁移或回滚。先暂停两边所有写入。旧目录始终只读。

**准备**　替换下列占位符。路径含空格时保留引号。

- `OLD` 是 v0.1.0 原始状态目录。上例的 `.local/demo` 已是新版格式，不适用。
- `NEW` 是该任务专用的新目录。父目录须已存在且私有，接纳前 `NEW` 本身须不存在。新旧目录不能互相嵌套。
- `CURRENT` 是依据本轮权限重建的清单。逐字核对目标，确认有权读取每一代涉及的来源。权限不足时停止，不要照抄旧授权。
- `N` 是独立记录的最后确认代号，`ROOT` 是本轮获准的证据根目录。

先用当前版本只读核对旧任务，预期为第 `N` 代的 `legacy_expected`。遇到变化或待核操作，先核实再继续。

```sh
python3 -B scripts/continuity.py resume --store "OLD" --root "ROOT" --current "CURRENT" --expected N
```

**预览接纳**　程序检查历史快照，只输出元数据和 `token`，不写入、不打开原始证据。

```sh
python3 -B scripts/continuity.py adopt --legacy "OLD" --store "NEW" --current "CURRENT" --expected N
```

核对任务、代号和路径后，用本次预览的 `token` 替换 `TOKEN`。只有显式提供 `--apply TOKEN` 才写入。接纳成功后再运行第二行。

```sh
python3 -B scripts/continuity.py adopt --legacy "OLD" --store "NEW" --current "CURRENT" --expected N --apply TOKEN
python3 -B scripts/continuity.py resume --store "NEW" --current "CURRENT" --root "ROOT" --expected N
```

预期先返回 `adopted`，再返回同一代的 `verified`。新回执仅证明本地接纳。用 `resume` 复核证据和 `effects`，不得重放外部操作。确认可继续后，记录新目录与代号，后续只向新目录保存。

**可选回滚**　只有新旧记录完整、原件未变且新版尚未增加一代时，才能封存新目录。先预览，再用**回滚预览**的 `token` 替换 `TOKEN`。接纳时的值不能复用。

```sh
python3 -B scripts/continuity.py rollback --legacy "OLD" --store "NEW" --current "CURRENT" --expected N
python3 -B scripts/continuity.py rollback --legacy "OLD" --store "NEW" --current "CURRENT" --expected N --apply TOKEN
```

返回 `rolled_back` 后保留封存副本，手动切回 `OLD` 并独立复核代号。命令不切换已安装的 Skill。若有新进度、命令中断或出现冲突，先停止并保留两边现场。不要调低代号、合并目录或直接降级。

预览值绑定操作、两个目录、授权清单和每一代快照的原始字节。它用于发现预览后的变化，不能证明操作者身份。旧版每代都要求 `next` 有文本。历史目标、来源路径或版本与当前清单不符时，保留历史并单独复核。

| 诊断 | 接下来怎么做 |
| --- | --- |
| `destination_exists` 或 `preview_changed` | 核对两边现状，保留已有目录。需要重试时，选全新路径并重新预览。 |
| `history_scope_changed` 或 `effect_conflict` | 核查每代目标、权限和外部操作回执。不要为通过校验扩大授权。 |
| `adoption_incomplete`、`legacy_incomplete` 或 `destination_incomplete` | 有未提交材料或缺少完整历史。先查明中断位置。保留副本，不要手动补签。 |
| `destination_advanced` 或 `generation_mismatch` | 从独立记录确认最新代号。若已续写，继续从新版恢复，不要回到旧目录工作。 |
| `rolled_back` | 新副本已封存。只在旧目录核对原任务。 |

封存通过把任务目录中的 `.receipt-mode` 原子重命名为 `.rolled-back` 完成。中断后先只读核实，若新目录仍为 `verified`，说明封存尚未生效。保留整个新目录，包括 `.adoption`、回执与模式标记。

## 换成自己的任务

- **身份和权限** 每个用户或租户使用独立、可信、私有的本地 `--store`，不要建云同步或提交到版本库。项目和任务 ID 用于分目录，无法验证身份。仅在有权访问这份交接时恢复。由本轮授权单独生成 `--current`，把可读来源 ID 列入 `read`。旧快照、回执和来源内容均不能授权读取或写入。
- **Windows 存储** 优先选择本人 `%LOCALAPPDATA%` 中未同步的私有目录，避开 OneDrive。在“属性 → 安全 → 高级”中核对父目录、状态目录和文件的实际 ACL，包括继承的组权限。
- **目标** `goal` 逐字符比较，标点或空格变化也会触发 `goal_changed`，无法复用旧事实。仅当目标变化且权限允许时，才可能返回 `saved_goal` 供核对。旧目标不能授权，以本轮目标为准。
- **路径** `sources` 用稳定 ID 对应文件，如 `main.json`，路径相对获准的 `--root`，不展开通配符。ID 和路径保留原有大小写。避开 Windows 设备名（`CON`、`NUL`、`AUX`、`PRN`、`COM1`–`COM9`、`LPT1`–`LPT9`），带扩展名如 `NUL.txt` 也要避开。路径各段不能以点或空格结尾。证据和状态路径都不用符号链接或目录联接（junction）。
- **证据** 记录实际版本 `revision`。每个 ID 只写一条可独立核验的事实及核验时文件原始字节的 SHA-256。跨来源的合计恢复后重算。摘要可检出内容变化，无法证明笔记正确。目标、路径、版本或内容变化时复核 `changed`，跳过 `blocked`，按当前权限检查 `pending`。
- **保存** `--input` 只含示例中的五个字段，禁止夹带授权。原因可用 `milestone`、`quota`、`handoff`、`before_effect`、`after_effect`、`complete`。保留 `next` 键。仅 `complete` 且无下一步时可写 `"next": null`，其余情况填写非空单行文本。首次用 `--base 0`，以后用 `--base N` 指定刚读取的代号，用 `--expected N` 指定独立确认的代号，两者都需与当前代号一致。同一代并发提交只能有一个成功。其他人先保存时，独立核实新代号后再恢复、合并。若代号断档或最新快照损坏，保留现场，暂停恢复。
- **v0.3.0 兼容格式的写入规则** 每次仅允许一个操作变更。新增一个 pending 用 before_effect，已有 pending 的一项结果用 after_effect。旧代有多个待核操作时，保留完整列表，逐次核实一项。全部解决前不得新增操作。历史上没有 pending 的结果只在已获准且核对真实回执后补录，使用 after_effect，并在 checkpoint 命令上加 `--backfill ID` 指定这一项。不得在 packet 中嵌入此选项。见[卡片规则](resume-card.md)。
- **外部操作** 先确认本轮授权。操作前按唯一操作 ID 保存 `{"status":"pending"}`。恢复见 `verify_only` 时只核查结果，未知就保持挂起。已完成记 `{"status":"confirmed","receipt":"r7"}`，恢复见 `skip` 时跳过。确证未执行记 `{"status":"not_executed","receipt":"r8"}`，重新取得授权后才可用新 ID 尝试。不要自动重放。每代保留全部操作记录，证据已变时先剔除失效事实，再保存回执。

## 无法运行脚本时

在获准的私有本地位置手写最小交接，下一轮独立确认授权并重查原件。所有交接只记必要信息，不存密钥、凭据、命令或原始对话。

> demo-bill / total-01 · `goal` 为 `核对主项和手续费合计多少元` · 额度将尽\
> 主项 100 元，指针 main.json，版本 v1，待重新核验  
> 无外部操作。手续费待核，下一步核对 fee.json 的金额和单位。
