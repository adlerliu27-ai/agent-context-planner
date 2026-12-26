# 可选 CLI · 复跑只读计划

在 Skill 目录使用 Python 3.12+ 标准库。复制 [audit.json](../assets/audit.json) 或 [simple.json](../assets/simple.json) 修改任务说明。两种动作共用一份 UTF-8 JSON。

```sh
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/planner.py design assets/audit.json
python3 -B scripts/planner.py focus assets/audit.json
```

脚本仅读指定的 JSON，结果写到标准输出。无法解析或输入无效时退出码为 2。成功生成计划返回 0，即使计划中有待解决的阻断。它不调用 LLM、不打开证据、不测算实际 token。示例路径相对教学仓库，单独复制 Skill 后仍能演示。

| 字段 | 填法 |
| --- | --- |
| `goal`、`question`、`done` | 单行文字，分别写受众与约束、本轮问题、完成条件 |
| `steps` | 非空字符串数组，每项代表一个有独立输入输出的阶段 |
| `decision` | 无开放判断填 `null`，一个阶段推荐程序，多阶段推荐固定工作流。否则写出依赖新证据的判断，推荐单 Agent |
| `parallel` | 可省略。若填写，含布尔值 `independent` 和 `benefit_evidence`。后者为同等质量下计入协调成本仍获益的依据或 `null`。独立且提供依据才提示比较，依据仍须人工复核 |
| `read` | 本次允许读取的来源 ID 数组，空数组代表无权限。只填已确认的范围 |
| `budget` | `limit`、`fixed`、`reserve` 分别为上限、固定输入和输出预留，均为正整数字符估算。固定输入含约束及定位信息 |
| `sources` | 来源对象数组，至少一项为本轮必需 |

每个来源必填唯一 `id`、可回查的 `locator`、本次版本 `revision`（未知填 `null`）、所需片段字符估算 `size`（正整数）和优先级 `need`。可加 `checked` 表示上次核对版本。填写旧事实 `fact` 必须配套 `checked`。有争议的标记 `"conflict": true`。旧版本、未知版本和冲突事实都不直接复用。

`required` 优先，同级按输入顺序选取。必需项未获授权或超预算时暂停结论，并推迟 `optional`。其余情况下依次选取放得下的可选项。`later` 仅留回查位置。脚本依赖填写者对权限、优先级和估算的判断。只输入可展示的文字，避免把敏感资料放进任务说明。
