# 升级到 v0.4.0

[English](UPGRADE.md) · [首页](../README.zh-CN.md) · [安装](../skills/agent-context-planner/references/install.zh-CN.md) · [隐私](../PRIVACY.md)

**可以先试用新版，保留现有安装和全部旧检查点。** 先决定使用哪个版本的代码，再逐个任务决定是否迁移历史。

| 目标 | 建议操作 |
| --- | --- |
| 学习升级流程 | 用[第 07 课](../learn/07-migration/README.md)的合成数据演练。 |
| 开始新任务 | 使用 v0.4.0 和新的私有状态目录，保留旧任务。 |
| 恢复 v0.3.0 任务 | [先核对安装副本和同一代卡片](#核对-v030-任务)，保留原库。 |
| 恢复 v0.2.0 任务 | [原目录核验](#恢复-v020-任务)，跳过接纳。 |
| 查阅 v0.1.0 任务 | [只读核对旧任务](#只读核对旧任务)，无需迁移。 |
| 继续保存 v0.1.0 任务 | [接纳单个任务](#接纳单个任务)，为其创建独立的新目录。 |
| 在新版首次续写前撤销迁移 | [封存新副本](#首次续写前回滚)，切回原目录。 |

## 核对 v0.3.0 任务

**切换或回滚前**，先[只读检查指定根目录](../skills/agent-context-planner/references/install.zh-CN.md#只读核对不同宿主的副本)，逐一核对受影响宿主实际加载的路径。记录明确获准的目标，确认备份可以还原。若路径共享、经由链接或归属不明，保留原件，改用隔离项目演练。切换后再次逐一核对加载路径。全程保留其他宿主的文件、设置、链接和状态库。

从 31 文件的 v0.3.0 项目副本切换至 41 文件的 v0.4.0 版时，先暂停宿主及保存进程。将整个旧安装、原始发行包和项目配置备份到发现目录之外。另存最新状态及隐藏回执并保留独立复核值。`--apply` 不覆盖原安装。仅将获准切换的项目副本移到私有备份目录，再从新版源包预览、安装和检查。不要把新旧文件合并到同一目录。

从新安装的 Skill 根目录执行下列只读命令。变量依次对应获准的资料根、最新状态目录、当前读取清单、独立代号、原目标、恢复卡片和独立锚点。若有待核操作，先查证原始回执。缺卡、审核不符或读取授权变化时保留现场。

```sh
python3 -I -X utf8 -B -S scripts/resume_card.py resume --root "$ROOT" --store "$STORE" --current "$CURRENT" --expected "$N" --goal "$GOAL" --card "$CARD" --anchor "$ANCHOR"
```

核对 `verified`、同一代号和操作状态。若安装过程中断，先从源包 `--check`。成功则跳过重装，失败则保留残留并移到发现目录之外。还原原始备份，用旧源包 `--check` 核对 `VERIFIED 31` 后只读检查最新进度。切勿回写旧的状态备份。v0.3.0 不具备大型工作区复核能力，不能降级绕过撤回或来源检查。

## 选择使用哪份副本

将 ZIP 的 SHA-256 与随附校验清单中的对应条目比对，并独立确认清单来源。解压到新目录，选择下列一份副本即可。

| ZIP | 包含 `SKILL.md` 的目录 |
| --- | --- |
| `agent-context-by-example-v0.4.0.zip` | `agent-context-by-example/skills/agent-context-planner/` |
| `agent-context-planner-v0.4.0.zip` | `agent-context-planner/` |

完整项目可在含 `lab.py` 的目录中运行 `python3 -B -S -m labs.migration`，用临时目录演练迁移。独立 Skill 自带[命令与诊断说明](../skills/agent-context-planner/references/handoff.md#接纳旧检查点与回滚)。

后续命令均在**新解压的 Skill 目录**执行，使用 Python 3.12+ 标准库。Windows PowerShell 先用 `python --version` 确认版本，将所有 `python3 -B` 换成 `python -X utf8 -B`。每次只运行一条命令。核验失败时停止，保留两份副本。

## 切换 Skill

直接使用解压副本可跳过本节。若需**项目级安装**，先在空的私有项目中按[安装指南](../skills/agent-context-planner/references/install.zh-CN.md#可选的-codex-项目级安装)预览、安装、校验，预期最后显示 `VERIFIED 41`。选择支持硬链接的本地文件系统。若安装中断并残留文件，先从可信源包运行 `--check` 核实现场。

项目目录及其每一级父目录都应避开符号链接和目录联接。安装器检查项目目录本身和项目内的目标路径。请在安装前另行核实所有上级目录。

1. 暂停宿主和所有写入进程。确认当前生效的安装位置，检查是否存在同名副本。设置、工作文件和状态目录都要妥善保密。单独备份 `agents/openai.yaml` 的本地定制。v0.4.0 的 `policy` 中已设置 `allow_implicit_invocation: false`，要求显式调用。
2. 在宿主发现范围外私下备份旧 Skill，只移出目标项目 `.agents/skills/` 中的旧版 Skill 目录。安装器拒绝覆盖已有目标，也不处理用户级安装。
3. 在目标项目中重做安装流程。先校验未经修改的副本，再逐项复核并恢复已获准的本地设置。安装器不会合并策略。恢复定制策略后，部分文件会与原包不同，后续 `--check` 会报告差异。
4. 重新打开项目，确认宿主实际使用的副本。用不涉及隐私的请求测试显式调用。旧版代码和旧目录配套保留。不要用 v0.1.0 打开 v0.2.0、v0.3.0 或 v0.4.0 状态目录，包括已封存的目录。

切换代码失败时，先将不完整副本移出宿主发现范围，恢复旧版安装。继续工作前逐个核实任务状态。安装或还原代码不会移动检查点。

**宿主任务列表**　枚举项目和任务时，跳过 `.receipts` 等以点开头的条目。核验与备份仍须保留全部内部文件。已封存的任务仍有 `checkpoints` 目录。选定任务并获授权后，用独立确认的代号运行 `resume --expected N` 核验。状态为 `rolled_back` 时不要继续该任务。

## 恢复 v0.2.0 任务

检查点和回执沿用原有格式。**直接使用最近核实的状态目录。** 暂停其他写入进程。将整个状态目录连同隐藏条目备份，与安装文件分开存放。重新确认权限、项目、任务及目标原文。将 `STORE` 设为当前状态目录，`ROOT` 设为获准读取的证据目录，`CURRENT` 指向本轮清单，`N` 为独立确认的代号。变量写法见下一节。

```sh
python3 -B scripts/continuity.py resume --store "$STORE" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

预期为 `verified`。先看 `effects`，已确认的跳过，待核操作逐一查回执。核清范围、目标和证据变化后再使用旧笔记。若需首张卡片，先确认代号、原件与当前权限，按照[卡片指南](../skills/agent-context-planner/references/resume-card.md)使用 `issue`，代号保持不变。保留完整卡片，另行独立记录复核值。

**还原代码**　暂停写入，将残留副本保留在宿主发现范围之外，还原旧版安装并用对应旧源包检查文件。继续前核对最新代号，保留最新状态目录。v0.2.0 缺少新版卡片、操作和依赖核验，不能用旧版绕过失败检查。本页其余接纳与回滚步骤只适用于 v0.1.0 历史。

## 只读核对旧任务

每次处理一个已授权的任务，暂停两边所有写入。先在**状态目录外**核对最后确认的代号，例如上次明确交接的数字。末代丢失后，剩余文件的编号可能仍然连续。没有独立代号时请暂停。

将下列示例值替换为实际值。`NEW` 本身**必须不存在**，空目录也不行。其私有父目录必须已存在。两边目录不得互相嵌套，避开云同步、版本控制、符号链接和目录联接。文件系统需支持硬链接。Windows 上还要[检查父目录的继承权限](../PRIVACY.md#windows-检查点存储)，尤其是非系统数据盘上的目录。

**macOS 或 Linux**

```sh
OLD="$HOME/private-task/state-v1"
NEW="$HOME/private-task/state-v2"
CURRENT="$HOME/private-task/current.json"
ROOT="$HOME/private-task/evidence"
N=2
```

**Windows PowerShell**

```powershell
$OLD = "$env:LOCALAPPDATA/private-task/state-v1"
$NEW = "$env:LOCALAPPDATA/private-task/state-v2"
$CURRENT = "$env:LOCALAPPDATA/private-task/current.json"
$ROOT = "$env:LOCALAPPDATA/private-task/evidence"
$N = 2
```

按[清单结构](../skills/agent-context-planner/assets/recovery/current.json)用本轮授权重建 `CURRENT`。逐字核对项目、任务和目标。来源路径相对 `ROOT`，用正斜杠 `/`。须先有权读取旧交接。恢复时会核对获准的证据，输出可能包含私有事实，请仅在本地查看。

```sh
python3 -B scripts/continuity.py resume --store "$OLD" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

预期状态为 `legacy_expected`，代号为 `N`。核对 `effects`、`changed`、`blocked`、`pending` 与 `goal_changed`。若只查阅，到此即可。代号相符不能补齐缺失证据，也不授予权限。

## 接纳单个任务

只有明确获准复制**全部历史**，包括早期笔记和操作记录，才执行以下步骤。每一代的目标必须逐字一致。历史读取范围仍需获准，各来源 ID 对应的路径和版本必须一致。范围已变时，保留历史并单独复核。

**先预览接纳。** 程序检查快照，不打开原始证据，不写入。

```sh
python3 -B scripts/continuity.py adopt --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N"
```

核对命令中的两个路径和返回的项目、任务、代号。预览值 `token` 绑定操作、目录、清单与历史原始字节，不能授予操作权限。确认获准后，用本次预览值替换 `ADOPT_TOKEN`。注意保护命令历史。

```sh
python3 -B scripts/continuity.py adopt --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N" --apply "ADOPT_TOKEN"
```

预期为 `adopted`。**在新进程中复核**，沿用相同路径和独立确认的代号。

```sh
python3 -B scripts/continuity.py resume --store "$NEW" --root "$ROOT" --current "$CURRENT" --expected "$N"
```

预期为第 `N` 代的 `verified`。对照旧版恢复计划。提交回执仅证明本地保存成功。遇到 `verify_only`，先核实外部操作结果。遇到 `skip`，跳过该操作。`new_authorization_required` 表示再次尝试需重新授权并使用新的操作 ID。

确认无误后，在状态目录外记录 `NEW` 和 `N`。后续只向 `NEW` 保存。将 `--base N --expected N` 中的代号换成已确认的数字，并提供[完整的保存输入](../skills/agent-context-planner/references/handoff.md#换成自己的任务)。**一旦新增一代，不能再按下节回滚。** 每次保存后回读新一代并更新独立记录。

## 首次续写前回滚

仅在旧目录未变、两边历史完整且仍处于接纳时的代号时操作。暂停所有写入进程。单独预览回滚。

```sh
python3 -B scripts/continuity.py rollback --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N"
```

核对预览。明确获准后，用**回滚预览**的值替换 `ROLLBACK_TOKEN`。

```sh
python3 -B scripts/continuity.py rollback --legacy "$OLD" --store "$NEW" --current "$CURRENT" --expected "$N" --apply "ROLLBACK_TOKEN"
```

预期为 `rolled_back`。完整保留封存副本。先用 v0.4.0 的只读命令重新核对 `OLD`，再切回旧路径。需要时另行还原旧版 Skill。若新版已有新进度，继续使用新目录和对应代码。程序不会自动合并或反向转换。

## 中断后如何处理

| 现象 | 下一步 |
| --- | --- |
| 退出码 2 | 核查命令、路径、格式和权限。保留全部文件。 |
| 退出码 3 | 查看错误流中的 JSON 诊断。不要调低代号或盲目重试写入。 |
| 已执行但没有收到结果 | 暂停写入，只读核对 `NEW`。`verified` 表示副本未封存且回执链核验通过。继续前还需查看恢复计划，核对变化或受限的来源及待核操作。`rolled_back` 表示已封存。 |
| 复制不完整、历史变化或仍有待核操作 | 保留两边现场。先查明已提交的进度，再决定是否需要新目录或重新预览。不要自行补签。 |

具体冲突见[诊断表](../skills/agent-context-planner/references/handoff.md#接纳旧检查点与回滚)。

### Windows 排查

**回滚退出码为 2**　先查看错误信息。若其他进程正打开 `.receipt-mode`，Windows 可能阻止将它重命名为 `.rolled-back`。不要手动改动标记。暂停写入，等文件句柄释放后，用上文的只读命令核对两边。若 `NEW` 返回 `rolled_back`，到此为止。只有 `OLD` 未变且 `NEW` 仍在接纳时的代号并返回 `verified`，才重新预览回滚。核对预览并确认仍获授权后再重试。

**并发保存**　接纳旧任务后，程序通过 `.adoption` 上的字节锁协调保存与回滚。直接用 v0.2.0、v0.3.0 或 v0.4.0 新建的库依靠逐文件独占创建硬链接，竞争写入的进程可能以退出码 2 或 3 结束。等写入结束，独立核实最新代号，运行 `resume --expected N` 后再规划下一次保存。
