# 06 · 上下文更短，任务就更省吗？
[English](README.en.md)

*Compare matched trials, audit a stale index, and account for failed attempts.*

[上一课](../05-handoff/README.md)里，协作增加了复核次数。现在你要决定下一次是否还要多读一个索引、加载一份 Skill 或保存一条检查点。先写下你最想省掉的工作，再选计量单位。

## 1 · 先预测，再读材料

[纸桥版画展](../../cases/transfer/README.md)有三篇原始记录、一本旧索引和一条勘误。你要回答入选数量、同时挂不下的数量，以及首日到场人数。先猜哪题直接查数就够，哪题值得读索引，哪题必须暂停。

在含 `lab.py` 的项目目录运行，命令均使用标准库。

```sh
python3 -B -m labs.transfer
python3 -B -m labs.transfer --json
```

<details>
<summary>对照自己给出的数字和证据</summary>

单篇查到 36 幅。旧单据的 28 框已由勘误改为 30 框，每框一幅，另有 6 幅挂不下。索引省下 266 B 文件读取量。80 张请柬无法证明 80 人到场。要排查是否另有到场记录，两组都查完原文，索引组额外读 97 B。这一题应明确缺少签到或清点记录。

</details>

## 2 · 只改变证据预算

同样三份布展资料，依次累积三轮。第一组每轮只给 500 B，第二组改为 2,000 B。观察 `limited` 与 `retained` 两列。

```sh
python3 -B -m labs.replay --budget 500
python3 -B -m labs.replay --budget 2000 --json
```

| 策略 | 每一轮保留什么 | 500 B 的最后一轮 |
| --- | --- | --- |
| full | 全文，放不下就停止 | 预算不足 |
| truncate | 从最早的整篇开始移除 | 可以送入，证据缺失 |
| summary | 以前的材料各摘一行，新材料读全文 | 证据齐全 |
| focus | 每篇只看预先指定的行 | 证据齐全 |

在 2,000 B 下，四组均保留全部目标证据。此时比较累计证据字节才有意义。看一遍 [window 函数](../../labs/replay.py)，指出哪两组提前知道了关键行号。若行号要靠一次额外检索才能获得，试把检索开销加回去。此处只验证关键行是否可见，回答正确性由第一节另行检查。

## 3 · 在同一点中断

上一步命令的第二张表把任务停在核对完两份材料时。无交接组重查三项。便条组带着旧摘录，实验要求每条都回到当前原文查验。检查点组使用真实的 [Resume 脚本](../../skills/agent-context-planner/scripts/continuity.py)，把文件指纹读取与字段提取分别统计。变更发生在临时副本，原始文件保持不动。

- `none` 代表无变化。比较冷启动和检查点的提取次数，再比较两者的读取字节。
- `source` 只改第一份证据。脚本能发现版本名不变时的内容变化。为什么读得更多？
- `goal` 只改核验目标。当前规则保守地重查所有依赖。

这里的眼光放在恢复动作上。例子不计前期生成摘要与计算指纹的费用。省下两次字段提取能否抵消写入、保存和复核开销，要看原任务的提取难度。短文查数往往直接重查更简单。

## 4 · 用相同标准评价 Skill

```sh
python3 -B skills/agent-context-planner/scripts/evaluate.py skills/agent-context-planner/assets/trials.json
python3 -B -m evals.activation
```

第一条使用合成数据。先找出哪一组有一次失败，再手算每个合格任务的 Token。第二条是容易犯错的中文关键词规则。试着解释两行 MISS，并根据用户意图决定何时保持直接回答。它不会安装或触发宿主 Skill。

观察[真实小样本与局限](../../reports/m3.zh-CN.md)。三个任务中，同一段 Focus 指引在代码题少查一次，在课程题多查一次。按任务类型分别看，再决定采用范围。用[评测指南](../../skills/agent-context-planner/references/evaluation.md)设计自己的复测。

## 自测

1. 默认组共用 2,600 Token，两次都合格。模板组共用 2,160 Token，只有一次合格。应优先保留哪组？
2. 文件指纹没变，用户却改了比较口径。哪些事实能继续使用？
3. 一组输入减少 20%，能承诺每周额度也节省 20% 吗？

<details>
<summary>核对思路</summary>

默认组每次成功 1,300，模板组 2,160。优先保留默认组。比较口径变化需重审事实的适用范围，本例整组重核并重算结论。输入量缺少输出、缓存、其他活动和计费规则，无法据此推断账户额度。

</details>

[返回首页](../../README.zh-CN.md) · [迁移案例](../../cases/transfer/README.md) · [Skill 入口](../../skills/agent-context-planner/SKILL.md) · [下一课 · 迁移与回滚](../07-migration/README.md)
