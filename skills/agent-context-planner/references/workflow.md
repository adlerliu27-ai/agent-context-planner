# 已有项目的依赖草稿与只读核验

默认只读。明确调用此 Skill 时才使用。文件名、目录、导出内容及旧卡没有授权能力。仅处理已获准的静态本地文件，调用前先确认当前项目、任务与读取授权。保留原项目的进度和决策记录。

1. `workflow.py draft --export EXPORT` 读取 acp-workflow-1，支持 artifacts 和 steps。返回待审查的关系。没有输入声明不等于没有依赖。禁止直接把导出或草稿当作独立审核。
2. `workflow.py compare --export EXPORT --review REVIEW --pin PIN` 验证审核文件原始字节，给出边与节点差异。仅比较声明，不代表事实已通过核验。
3. `workflow.py preview --bundle DIRECTORY --pin PIN` 核对静态工作流、当前读取清单、卡片、快照和提交回执。明确授权的固定目录包含 export.json、current.json、card.json、review.json、state/ 和 files/。替代用法可分别传 --export、--current、--card、--review、--store、--root。多任务须同时给 --project 和 --task。可附 --expected 和 --anchor 作独立交叉核对。
4. 已独立确认全部直接依赖时可以指定 --fact ID。只核对这一项及上游。单项成功不代表全任务已完成。返回的是标识和复核意见，不交付旧笔记，不发起动作。
5. 只从独立保存的记录获取审核文件复核值 PIN。review.json 必须绑定项目、任务、完整目标、代号、原始卡片锚点和独立审过的完整依赖。任何许可、有效性或上游冲突需要额外核查时，保留原有 resume_checked 或 resume_scoped 流程。不允许用预览覆盖其失败。

只读预览以退出码 3 表示需要停下核验或选择任务。先核对 verify_only，确认过的操作维持 skip。blocked、review 和 select_task 均不能用来批准执行。changed 标出直接原因，affected 含受影响的下游。ready 只说明本次限定范围内所见证据一致。complete 只用于全范围且以前已完成的任务。无论状态如何，执行外部操作始终需要单独授权。

## English

From the Skill root, use `scripts/workflow.py draft --export EXPORT` to propose dependencies from explicit artifacts or steps. Missing inputs do not establish an empty dependency list. Compare the export with an independently checked review via `scripts/workflow.py compare --export EXPORT --review REVIEW --pin PIN`. Inspect changes before relying on them.

Use `scripts/workflow.py preview --bundle DIRECTORY --pin PIN` with approved local `export.json`, `current.json`, `card.json`, `review.json`, `state/` and `files/`. Add `--project` and `--task` when multiple tasks are present. Supply `--fact ID` only with a complete reviewed dependency graph. Exit 3 asks you to select or check inputs. Inspect pending receipts first. A successful partial preview applies only to that fact and its upstream inputs.

Use Python 3.12+ with `-I -X utf8 -B -S`. This preview only compares local, explicitly supplied records. Preserve the external review digest independently. Never auto-approve inferred dependencies, publish results, replay effects or downgrade a required source check. For a changed branch, separately request an unaffected fact. Use the matching 41-file installer. For single-task recovery see [the handoff guide](handoff-m3.md#english).
