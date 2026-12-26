# 02 · 工具明明读到了，为什么还会漏掉？
[English](README.en.md)

*Move the same evidence through a long history. Check what reaches the decision step.*

你在原文件里看到了 B 的主调用费用 760 点，工具也成功读取了文件。下一轮作决定时，程序还看得见这条证据吗？

## 先预测

在纸上画一条从左到右的时间线。中间铺满重复日志，再把 `main` 这条记录分别放在最左边、正中间和最右边。假如只装得下最新的一段，哪次最可能留下 `main`？另外两次是否一定不同？

## 读证据 · 从开头开始

从仓库根目录执行第一条命令，留意每一步的可见信息和字节数。

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position start --trace
```

这条命令故意触发一次核验失败，退出码 1 符合预期。把三处信息分开看。

1. 打开[主调用记录](../../cases/audit/main.json)，核对 B 的原始金额。
2. 在**工具调用记录**中，找到 `#1 read(main) → ok`。它的回执只说明曾读到过。
3. **本轮上下文**（context）是送给决策规则的输入。“可见”（`visible`）列出本轮收到的记录。“遗漏”（`omitted`）列出已经读到却没有送进去的记录。

想看确切输入，在命令末尾加 `--json`，查看 `frames[1].input`。数组从 0 开始。`frames[0]` 尚未读取任何记录，`frames[1]` 才是读取 `main` 后的第一轮。可以对照 [`render` 的实现](../../labs/context.py)检查程序把哪些内容放进了输入。

上下文窗口（context window）限制一次可以容纳多少信息。这里用 UTF-8 字节模拟上限。`1800` 表示字节数，不能当成 1,800 个 token。试试 `python3 -B -c 'print(len("费用".encode("utf-8")))'`，两个汉字占 6 个字节。真实模型的 token 数还取决于分词器。

## 只改一项 · 移动主调用记录

保持案例、策略、预算不变，依次把 `--position` 改成 `middle` 和 `end`。它改变 `main` 在长日志中的位置，金额保持不变。

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position middle --trace
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position end --trace
```

请分别运行两条命令。`middle` 这次也会以退出码 1 结束。每次都看两个时点，读完 `main` 的下一轮和最终决策。再数一数 `main` 实际读了几次。

| 位置 | 读完后可见 `main` 吗 | 后来是否回读 | 最后仍可见吗 | 依据足够吗 |
| --- | --- | --- | --- | --- |
| `start` |  |  |  |  |
| `middle` |  |  |  |  |
| `end` |  |  |  |  |

## 解释 · 从哪里开始查错

| 你能证明什么 | 优先检查什么 |
| --- | --- |
| 工具没有返回所需记录 | 查请求范围、权限、字段和读取错误 |
| 记录已返回，决策时看不见 | 查输入组装顺序、截断位置和字节上限 |
| 决策时看得见，答案仍错 | 查规则是否误用了旧结论，分子与分母是否匹配 |

`truncate` 先保留目标与读取回执，再从最新观察向前逐条加入，装不下一条完整记录就停。这里的决策规则只对临时错误重试，收到成功回执后不再回读。这样可以单独观察一次读取能保留多少证据。

如果开头和中间都落在被舍弃的范围里，两者结果可以完全一样。这个实验能说明截断影响证据可见性。它没有调用模型，无法测出模型对中间位置的注意力，也无法推断真实模型的准确率。

## 练习

1. 假设旧报告的 −24% 仍在输入，原始金额已经被截断。能否给旧结论标上“已独立核验”？
2. 固定 `middle`，只把 `--strategy truncate` 换成 `--strategy full`。比较读完 `main` 后的可见项和输入字节。两次都写了 `--budget 1800`，预算约束相同吗？
3. 假设四项记录都在最终输入里，最后仍给出 `960 / 10`。下一步先检查哪一项？

```sh
python3 -B lab.py run --case audit --strategy full --budget 1800 --position middle --trace
```

<details>
<summary>自测答案</summary>

在这批固定输入和 1,800 字节预算下，三次实验各只读 1 次 `main`。

| 位置 | 读完后可见 | 最后可见 | 最终状态 |
| --- | --- | --- | --- |
| `start` | 否 | 否 | `insufficient` |
| `middle` | 否 | 否 | `insufficient` |
| `end` | 是 | 是 | `ok` |

1. 不能。要回到 `main` 取得两个金额并复算。旧结论可作为待核查的线索。
2. 读取后 `truncate` 的输入为 1,791 字节，缺少 `main`。`full` 为 3,713 字节，包含 `main`。`full` 是不受该上限限制的全量对照。它可帮助确认完整历史里有什么，不能拿它宣称两组在相同预算下表现不同。
3. 查 `outcomes` 对应的计算规则。B 成功 8 次，10 是分配的任务数。四项已可见时，先修正分母的选择。

</details>

[上一课 · Agent 循环](../01-agent-loop/README.md) · [下一课 · 管理长上下文](../03-context-management/README.md)
