# 大型项目的证据复核 · Workspace evidence

显式调用，限已授权的本地静态工作区。先核对用户当前任务、授权、独立保留的最新复核值与禁区。原工具保留唯一任务状态、专业判断、操作回执和进度。此入口只回答证据能否复用，`execute=false`，不生成授权，不执行外部操作或改动项目。真实主任务的待核操作继续用[显式接续](handoff-m3.md)复核。不能用本地结果替代必需的外部来源检查。

## 快速使用

Python 3.12+。`WS` 指向Skill 的 `scripts/workspace.py`。`LOCAL` 为获准读取的工作区。下面的 PIN 从工作区以外的可信记录取得，不能从待核文件临时计算后当作独立证明。

```sh
python3 -I -X utf8 -B -S "$WS" draft --bundle "$LOCAL"
python3 -I -X utf8 -B -S "$WS" draft --bundle "$LOCAL" --prior-pin "$CATALOG_PIN"
python3 -I -X utf8 -B -S "$WS" resume --bundle "$LOCAL" --pin "$PERMIT_PIN" --epoch 2 --fact summary
```

工作目录已选定时省略 `--bundle`。初次草稿只读取 `export.json`。复用已有分区时提供审核文件的独立摘要 `--prior-pin`，默认仅返回规模、保留的分配数、未知数和变化计数。需要交给适配器时显式加 `--assignments` 才输出完整 ID 映射。草稿不能证明所有上游已登记。`resume` 的 PIN 绑定另一份文件 `permit.json`。`--epoch` 可额外交叉核对本轮独立代号。省略 `--fact` 时按整个工作区核验。

## 静态输入

所有文件限 UTF-8 JSON，控制文件分别最多 8 MiB。拒绝重复字段。ID 采用原检查点的英文标识规则，不能只用大小写区分。文件名使用 `/` 分隔的相对路径。拒绝目录外路径、链接和规范化后重名。以下均为结构示例，摘要占位符无法用于真实核验。

**原项目导出 export.json**　一个短 ID 始终代表同一逻辑资料。版本改变时更新 `revision`。同一资料的不同版本需要同时使用时，给两份材料不同的稳定 ID。填写直接输入，明确无输入写 `[]`，遗漏或 null 视为未知。

```json
{
  "schema": "acp-inventory-1",
  "project": "lab",
  "task": "paper",
  "goal": "Check the summary.",
  "sources": {
    "raw": {"path":"data/source.txt","revision":"v1","requires":[]},
    "summary": {"path":"notes/summary.txt","revision":"v1","requires":["raw"]}
  }
}
```

**独立审核 review.json**　使用相同项目、任务和目标。每个记录附已确认分区。每区包含独立核实的原代号与 v0.3 卡片锚点，审核图必须完整、无环。示例中的原始资料现已从 `source.txt` 迁移，旧路径只作对照。

```json
{
  "schema":"acp-catalog-1",
  "project":"lab",
  "task":"paper",
  "goal":"Check the summary.",
  "parts":{"p001":{"generation":1,"anchor":"<independent anchor>"}},
  "sources":{
    "raw":{"path":"source.txt","revision":"v1","requires":[],"part":"p001"},
    "summary":{"path":"notes/summary.txt","revision":"v1","requires":["raw"],"part":"p001"}
  }
}
```

**现行读取授权 permit.json**　由可信宿主或审核人确认后独立保留其原始字节 SHA-256 和 `epoch`。该记录绑定本次导出和已审图的原始字节。任一文件改动都要重新确认，不能为通过检查而接受待恢复目录中的旧摘要。下例授权一次路径迁移，不允许替换内容。

```json
{
  "schema":"acp-access-1",
  "epoch":2,
  "review_sha256":"<review.json SHA-256>",
  "export_sha256":"<export.json SHA-256>",
  "read":["raw","summary"],
  "history":["p001"],
  "withdrawn":[],
  "moves":{"raw":"data/source.txt"}
}
```

- `files/` 保存获准的来源。`read` 是可读取原件的 ID 名单。`withdrawn` 指失效或已更正而撤回的旧 ID，不能同时在 `read` 中。撤回的旧知识不因文件仍在而恢复可用。重新审核整个受影响分支后才能用新版本。
- `history` 独立授权读取整个分区的检查点、提交回执和模式标记，历史中可能含该区其他资料的旧笔记。若收回权限也涉及旧笔记，请移除对应分区的历史授权。没有控制文件、所选分区历史或相关父目录名称的读取许可时停止。工具不能发现宿主未声明的权限变更。
- `moves` 只接受逻辑 ID 到已确认新路径的精确映射。不得把另一个 ID 的历史路径给本 ID。迁移后还要核对版本、内容、依赖和授权。整棵目录移动且相对路径不变时，明确选定新目录再复核。
- 每区的日志根为 `state/<工作区任务 ID>/`，使用 v0.3 格式，`project` 保持原项目，`task` 使用 `p001` 等分区名，`goal` 与目录审核一致。只允许证据型分区。当前快照必须具备完整事实、无操作、无待核问题。单区最多 100 项，最多 100 区、10,000 项、100,000 条边。限制用于控制本地扫描和内存开销。
- `ready` 仅说明选中范围的证据通过，之后仍要确认主任务状态。`review` 表示来源、权限或依赖需核对。`blocked` 表示输入或历史不能可信核验。后两项退出码 3。若整项目受阻，可单独复核许可范围内的独立结论。不得用单项成功代替整项目验收。

## 对接已有工具

在宿主的本地适配器里调用 `merge_workflow(workflow_bytes, current_shards)`，传入 `acp-workflow-1` 的 `steps` 或 `artifacts` 与一组同项目、同任务、同目标的 v0.3 格式清单原始字节。每份清单最多 100 个不重复 ID。函数只在内存中组合导出，不打开来源，也不继承旧读取权限。未列出的产物输入保留未知。只转换证据关系，原系统的回执依旧要单独核对。

`draft(home, prior_pin)` 返回建议映射。`partition_inputs(export_bytes, assignments)` 按分区返回 v0.3 清单草稿，`read` 全部为空。由可信宿主逐项确认后，使用原保存流程在各分区独立记录已核实的事实，留存代号与锚点。再由审核人结合完整依赖形成审核与许可。助手不会自动把草稿变成许可。已有单任务若未接入分区，保持旧入口，无需迁移。

## 长历史与故障

单任务 `handoff.py resume` 在正常 POSIX 路径对完整提交链做首尾检查，并保留两轮来源内容核验。长链复核后再检查现行权限和证据元数据。检查点、模式标记或回执存在额外硬链接，或保存残留临时名时，保留现场并停止。不要删除残留或自动重试。v0.3 原 CLI 仍保留原行为。

仅在单轮读取内复用目录名称索引。没有持久可信索引、后台扫描或云同步。复核结果只覆盖观察时刻，文件系统没有跨文件和跨主机的联合事务。工作区和独立记录一起回退时，仅靠本地数据无法区分合法的旧副本。重要操作前另行核对最新授权和外部记录。

This explicit preview checks evidence. It conveys no execution rights. Keep current grants and the latest pin independent. Use the primary workflow for pending effects. Never infer approval from filenames, timestamps, drafts or old grants.

## English

Use the three JSON structures above with a trusted local host. `export.json` lists logical IDs, relative paths, revisions and direct inputs. An empty list declares no upstream inputs. Omitted inputs remain unknown. `review.json` records the approved graph, partition membership and original generation and anchor of each evidence-only journal. `permit.json` binds the exact raw digests of both documents, a current epoch, authorized source IDs, separately authorized partition histories, withdrawn IDs and explicit path moves.

1. Keep the original project as the task owner. An adapter can call `merge_workflow(workflow_bytes, current_shards)` on static step or artifact records. Run `workspace.py draft --bundle DIR`. To retain assignments, pass `--prior-pin REVIEW_SHA256`. Request `--assignments` only when you need the complete ID mapping. The optional `partition_inputs` helper returns current drafts with empty read grants.
2. Review the graph and scope independently. Keep original inputs under `files/` and each partition journal under `state/<workspace task>/` with the same project, exact goal and a partition task such as `p001`. The preview accepts at most 100 sources per partition, 100 partitions and 100,000 directed edges. Journals must have complete facts and no actions or unresolved questions. Their entire history and the relevant directory names must be readable with permission.
3. With the trusted SHA-256 of the current permit, run `python3 -I -X utf8 -B -S scripts/workspace.py resume --bundle DIR --pin PIN --epoch N --fact ID`. Omit `--fact` to check the entire workspace. A move needs independent permission, the same logical ID, valid upstream inputs and unchanged content. A withdrawal blocks downstream reuse. An unaffected branch can be checked separately.
4. `ready` covers only the checked evidence. Confirm the underlying task and effects separately. `review` and `blocked` both exit 3. Recheck grants before consequential work. A fully rolled-back workspace and independent record can look like a legitimate older copy. With no trusted current pin, pause.
