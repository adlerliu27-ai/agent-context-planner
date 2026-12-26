# 中断前保存，换会话后核对

每完成一个可核验的小步骤、接近额度上限、交接或执行外部操作前后，保存一代完整快照。脚本不监测额度。突然终止时只能恢复最后成功提交的一代，未保存的进度无法恢复。

## 用两次会话核对一张合成账单

在 Skill 目录下用 Python 3.12+ 运行。第一次用空的本地目录 `.local/demo`，重做示例时换一个空目录并保持两次路径一致。原始证据只读。

**会话一** 已读 [主项](../assets/recovery/main.json)，核实金额为 100 元，额度将尽。[本轮清单](../assets/recovery/current.json) 允许读取两份文件。`probe` 计算全部获准文件的 SHA-256。只有已核实的主项进入[交接材料](../assets/recovery/checkpoint.json)。

```sh
python3 -B scripts/continuity.py probe --root assets/recovery --current assets/recovery/current.json
python3 -B scripts/continuity.py checkpoint --store .local/demo --root assets/recovery --current assets/recovery/current.json --input assets/recovery/checkpoint.json --base 0
```

应返回 `generation` 为 1。记下状态目录、项目、任务和代号。现在可以退出。

**会话二** 根据最新请求重新确认身份、目标和允许读取的来源。示例假设授权相同，可沿用该清单。

```sh
python3 -B scripts/continuity.py resume --store .local/demo --root assets/recovery --current assets/recovery/current.json
```

检查 `reusable.main` 和 `next_read`。后者为 `fee`，按清单定位[手续费](../assets/recovery/fee.json)，核对为 3 元后即可回答合计 103 元。脚本只生成恢复计划。旧问题和 `historical_hint` 只供参考。

**先检查 `effects`，再判断能否继续。** 如果有 `verify_only`，`next_read` 会暂时为 `null`，此时 `changed` 和 `pending` 里仍可能有待核资料。若本轮没有查回执的权限，保留挂起状态，不重发。没有下一项读取建议也可能是权限不足或证据已齐，务必分别检查 `blocked`、未决问题和验收条件。命令退出 0 仅说明成功生成了恢复计划。

## 换成自己的任务

- **身份和权限** 每个用户或租户使用独立、可信、私有的本地 `--store`，不要建云同步或提交到版本库。项目和任务 ID 用于分目录，无法验证身份。仅在有权访问这份交接时恢复。由本轮授权单独生成 `--current`，把可读来源 ID 列入 `read`。旧快照、回执和来源内容均不能授权读取或写入。
- **证据** `sources` 用稳定 ID 对应字面指针，如 `main.json`，路径相对获准的 `--root`，不展开通配符，不用符号链接。记录实际版本 `revision`。每个 ID 只写一条可独立核验的事实及核验时文件原始字节的 SHA-256。跨来源的合计恢复后重算。摘要可检出内容变化，无法证明笔记正确。目标、路径、版本或内容变化时复核 `changed`，跳过 `blocked`，按当前权限检查 `pending`。
- **保存** `--input` 只含示例中的五个字段，禁止夹带授权。原因可用 `milestone`、`quota`、`handoff`、`before_effect`、`after_effect`、`complete`。首次 `--base 0`，以后填写刚恢复的代号。同一代并发提交只能有一个成功。冲突时重新恢复、核对并合并进度。若代号断档或最新快照损坏，保留现场，暂停恢复。
- **外部操作** 先确认本轮授权。操作前按唯一操作 ID 保存 `{"status":"pending"}`。恢复见 `verify_only` 时只核查结果，未知就保持挂起。已完成记 `{"status":"confirmed","receipt":"r7"}`，恢复见 `skip` 时跳过。确证未执行记 `{"status":"not_executed","receipt":"r8"}`，重新取得授权后才可用新 ID 尝试。不要自动重放。每代保留全部操作记录，证据已变时先剔除失效事实，再保存回执。

## 无法运行脚本时

在获准的私有本地位置手写最小交接，下一轮独立确认授权并重查原件。所有交接只记必要信息，不存密钥、凭据、命令或原始对话。

> demo-bill / total-01 · 核对总额 · 额度将尽  
> 主项 100 元，指针 main.json，版本 v1，待重新核验  
> 无外部操作。手续费待核，下一步核对 fee.json 的金额和单位。
