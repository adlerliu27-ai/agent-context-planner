# 03 · 历史太长，先拿掉什么？
[English](README.en.md)

*Compare two ways to fit the same evidence into a byte budget. Check whether the decision is still justified.*

[历史日志](../../cases/audit/history.json)反复提到“归档队列已确认接收”。[验收记录](../../cases/audit/outcomes.json)只写了一次 B 成功 8 次。如果只能留一条，你会保留哪条？如果用户随后要求举证，你还能指回原文吗？

## 先预测

把自己当成下一轮的决策者。你只获准读取资料，已经确认主调用和摘要费用，还缺回查费用与成功数。先写一份不超过四行的便条，让接手的人知道下一步怎么做。稍后用实验检查它缺了什么。

## 读证据 · 先留最新的观察

从仓库根目录复现上一课的中间位置。这里的退出码 1 表示核验失败，正是要观察的现象。记下最后一步能看到哪些记录，是否有重复读取，以及是否有足够依据算出单位成本。

```sh
python3 -B lab.py run --case audit --strategy truncate --budget 1800 --position middle --trace
```

## 只改一项 · 选择相关字段

现在只把策略换成 `focus`。两组预算都是 1,800 个 UTF-8 字节， `--position` 相同。`focus` 直接取所需字段，长日志本身不会读入。

```sh
python3 -B lab.py run --case audit --strategy focus --budget 1800 --position middle --trace
```

先检查最后一步是否同时支持三笔费用与成功数，再检查 A 为 100、B 为 120 的计算。最后比较调用次数与输入字节。遇到缺依据却给出确定答案的运行，先记作核验失败。

| 我会核对 | 为什么值得看 |
| --- | --- |
| 最终证据及其版本 | 结果能否回到原文复算 |
| 峰值输入字节 | 最长的一轮要装下多少内容 |
| 各轮输入字节之和 | 计入重复送入的历史后，共处理了多少输入 |
| 工具调用与重读 | 节省输入是否换来了额外取证 |

再执行 `python3 -B lab.py demo` 查看三种策略。把不受上限限制的 `full` 当作完整证据对照。比较同一预算下的表现时，用上面两条显式指定位置和预算的命令。

<details>
<summary>核对这个案例的观测值</summary>

下表使用固定的 `audit` 数据和 `middle` 位置，单位为实际组装输入的 UTF-8 字节。

| 策略 | 峰值 | 五轮累计 | 读取次数 | 最终结果 |
| --- | --- | --- | --- | --- |
| `full` | 4,311 | 16,189 | 4 | 证据齐全，未施加上限 |
| `truncate` | 1,791 | 7,193 | 4 | 缺少 `main`，停止比较 |
| `focus` | 631 | 2,018 | 4 | 证据齐全，A 为 100，B 为 120 |

第 00 课的 `missing` 也停止了比较，却获得 `PASS`。区别在于，本次 `audit` 的原始证据齐全，被截断后才缺失，因而未达核验目标。

以 `focus` 为例，逐轮输入为 158、300、408、521、631 字节。上限约束每一轮，五轮相加可以超过 1,800。

</details>

## 解释 · 逐项判断什么可以省

1. **按字段读（projection）**。从 [摘要费用](../../cases/audit/summary.json) 取记录名、版本和金额。只取“140”会丢掉对应方案、费用类型与版本。
2. **原文留在文件里（offloading）**。重复日志可以留在 `history.json`。保留必要的引用和定位信息，需要时按权限回查，避免每轮重复塞入所有原文。
3. **去重与遮蔽（deduplication / masking）**。同一条确认消息可只显示一次。已结束的长输出可以从本轮输入省去，未解决的错误和互相矛盾的记录必须保留。
4. **最后考虑摘要（summarization）**。若上面几步仍放不下，再尝试缩写说明文字。保留目标、权限、版本、未决问题和回查位置，把摘要中的关键数字逐个对回原文。

`focus` 把多项筛选措施组合在一起。这组对照只能说明整体效果。第 4 步是纸上练习，实验没有调用模型生成摘要。[账单中的 140 点](../../cases/audit/summary.json)属于被核验的方案 B。实验自身的字节数和工具调用另计，无法直接换算成 API 账单。

## 练习

1. 拿出开头的便条。若接手的人只看到它，能否知道能做什么、先读哪份资料、哪些数字能复查？
2. 打开 [冲突样例](../../cases/variants/conflict.json)。同一版本有两行看起来很像的记录。若只按记录名和版本去重，会丢掉什么？
3. 以 `focus` 为基准，只换到 `better` 案例。哪一项结论要改，哪一项约束仍未满足？

```sh
python3 -B lab.py run --case better --strategy focus --budget 1800 --position middle --trace
```

<details>
<summary>自测答案和一份便条示例</summary>

1. 下面这份便条对应题设的中途状态。实际运行中，如果还有读取错误，也要写明哪一项尚未确认。

   > 只读核验每成功任务成本，成功率不得下降。<br>
   > 已查 `cases/audit/main.json` v1，A 为 1,000，B 为 760。<br>
   > 已查 `cases/audit/summary.json` v1，A 为 0，B 为 140。<br>
   > 接着读同目录的 `retrieval.json` 和 `outcomes.json`，两项未齐前暂缓结论。

2. B 的成功数有 8 和 9 两种取值。它们代表冲突的事实主张。合并后只留一行，会让人误以为已有唯一可信的分母。
3. [新主调用记录](../../cases/variants/better.json)把 B 改为 500 点，故 `(500 + 140 + 60) / 8 = 87.5`。B 的每成功任务成本低于 A 的 100 点，程序的 `lower_cost` 应当是 B。成功率仍为 8/10，低于 A 的 10/10，未满足采用条件。

</details>

接下来，把自己的一个只读任务交给 [agent-context-planner](../../skills/agent-context-planner/SKILL.md) 的 Design 或 Focus。请它列出下一步必读的证据和可以暂缓的材料，再按本课的标准检查能否复算和回查。

[上一课 · 上下文窗口](../02-context-window/README.md) · [下一课 · 中断与恢复](../04-recovery/README.md) · [返回中文首页](../../README.zh-CN.md)
