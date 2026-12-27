# 07 · 两份记录都对得上，为什么还会丢进度？

[English](README.en.md) · [返回首页](../../README.zh-CN.md) · [升级指南](../../docs/UPGRADE.zh-CN.md)

一份账单的[主项](../../skills/agent-context-planner/assets/recovery/main.json)是 100 元。第 1 代检查点里，Agent 还不确定对方是否收到了主项确认。第 2 代有了确认凭据，只差核对手续费。你把 **第 2 代** 记在状态目录之外，然后升级 Skill。

## 先预测，再运行

1. 新会话应先重发确认，还是打开[手续费](../../skills/agent-context-planner/assets/recovery/fee.json)？
2. 接纳历史后立即回滚，和核实手续费、保存第 3 代后再回滚，有什么区别？
3. 假如第 3 代的快照和提交回执同时消失，前两代仍然匹配。Agent 怎么知道有更新的进度？

在完整项目根目录使用 Python 3.12+ 运行。Windows 下把 `python3 -B` 换成 `python -X utf8 -B`。

```sh
python3 -B -S -m labs.migration
python3 -B -S -m labs.migration --json
```

[实验程序](../../labs/migration.py)在临时目录中按 v0.1.0 格式生成两代虚构记录。每条命令都用新进程调用[当前 Skill](../../skills/agent-context-planner/scripts/continuity.py)。请使用支持硬链接的本地临时目录。实验不联网、不发送消息，也不读取个人状态。每次执行都会重新开始。

## 让同一份历史走两条路

先对照 `legacy`。提供独立代号 2，旧记录返回 `legacy_expected`，可以只读核对。接下来两条路线都先预览 `adopt`，再显式确认，把快照复制到各自的新目录。

| 路线 | 观察结果 | Agent 的决定 |
| --- | --- | --- |
| A · 立即回滚 | `rollback = rolled_back` | 封存新副本。旧目录仍保留完整第 2 代。 |
| B · 接着核账 | `effect = skip`，`next_read = fee` | 核对主项指纹，复用主项事实。确认已完成，跳过重发，读取手续费。 |
| B · 保存结果 | `total_cny = 103`，`generations = [2, 3]` | 核对两项单位均为元，计算 100 + 3，再保存并回读第 3 代。把新代号记在目录之外。 |
| B · 尝试回滚 | `advanced = destination_advanced` | 程序在预览时发现新进度，拒绝回退。继续使用新版。 |

**两种回执回答不同的问题。** `effects.ack_main` 中的模拟凭据记录外部动作是否完成。本地 `.receipts` 文件帮助检查快照是否已提交。仅凭一次成功保存，无法推断消息已经送达。如果动作仍是 `pending`，新会话只能在权限内核查，恢复计划会给出 `verify_only`。

## 再做一次对照

程序复制路线 B 的目录，在副本中依次移走两个文件。此时独立记录仍是 3。

| 移走的文件 | 给出的代号 | 恢复结果 |
| --- | --- | --- |
| 第 3 代提交回执 | 3 | `receipt_loss = receipt_missing`，快照缺少配对回执。 |
| 再移走第 3 代快照 | 省略，仅作实验对照 | 只看到第 2 代，校验返回 `verified`。 |
| 保持以上缺失状态 | 3 | `pair_loss = generation_mismatch`，停止恢复。 |

中间一行由 [`lose_files`](../../labs/migration.py) 在程序内部检查。两次失败的子进程都以退出码 3 返回诊断，没有输出恢复计划。实验命令捕获这些预期结果，因此整次实验成功时退出码为 0。

**自己判断**　另一个会话交给你一份完整的第 2 代目录，而你的独立记录是 3。即使第 2 代金额正确，可以直接把代号改成 2 吗？

<details>
<summary>核对思路</summary>

保留两份记录，核实最新提交和外部操作。改小代号会隐藏丢失的一代，让已完成的步骤重新出现在待办里。真实迁移还需要获得处理全部历史的许可，暂停两边写入，人工核对预览后再确认。实验仅为自己的临时副本自动确认。

</details>

[上一课 · 评测](../06-evaluation/README.md) · [回顾中断恢复](../04-recovery/README.md) · [查看迁移测试](../../tests/test_migration.py)
