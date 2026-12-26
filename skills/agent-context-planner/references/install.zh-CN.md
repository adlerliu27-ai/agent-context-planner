# 安装与使用 Agent Context Planner

[English](install.md) · [五种用法](../SKILL.md) · [MIT 许可](../LICENSE)

**先免安装试用。** 完整项目中进入 `skills/agent-context-planner`，独立包解压后进入 `agent-context-planner`。下列命令都从能看到 [SKILL.md](../SKILL.md) 的目录运行，使用 POSIX 终端和 Python 3.12 以上版本。直接让助手按路径读说明也可以。脚本只用标准库，无需 API Key、包管理器或后台服务。

```sh
python3 --version
python3 -B scripts/planner.py design assets/simple.json
python3 -B scripts/evaluate.py assets/trials.json
```

第一条示例应建议“固定程序”。第二条用合成计数输出 off、form、focus 三组，form 有一道题失败，因此不报告该组的节省比例。

## 可选的 Codex 项目级安装

先检查来源与代码。发现范围见 [OpenAI 官方说明](https://developers.openai.com/codex/skills/)。将首行替换为自己有权写入的现有项目绝对路径，保留双引号。解压的源包与目标项目分开放置。以下各行均在源包的 Skill 目录执行。

```sh
project="/absolute/path/to/your project"
python3 -B scripts/install.py --project "$project"
python3 -B scripts/install.py --project "$project" --apply
python3 -B scripts/install.py --project "$project" --check
```

1. **PREVIEW** 只显示目标位置、文件数量与预计体积。核实位置后再进行下一步。
2. **INSTALLED** 在目标项目下新建 `.agents/skills/agent-context-planner/`，按清单复制含 MIT 许可的发行文件。目标已存在、发现链接或缺件时拒绝继续。不做用户级安装，不改宿主设置。若中断留下部分目录，先检查并移到发现路径之外再重试。
3. **VERIFIED** 从源包核对预期文件内容。额外文件不参与比对。退出码 2 表示需要检查。不要在已安装副本上对自身做验证。比对不能证明发布者身份或宿主已经启用。

在目标项目中打开 Codex。若列表没有刷新，重新启动 Codex。在对话中输入下面这句话，无需在终端执行。

> 请用 $agent-context-planner 判断一个公式固定、输入齐全的求和任务是否需要 Agent。只给方案，不写文件。

预期建议直接使用固定程序。若未发现 Skill，检查 SKILL.md 上方是否多套一层目录、打开的项目范围与同名 Skill。也可直接让助手按路径读取 SKILL.md。独立脚本不依赖宿主发现。

## 更新和卸载

先检查本地修改和私有状态。只将目标项目下的 `agent-context-planner` 目录移到发现范围之外的私有备份区，必要时重启宿主。升级时从新源包重新预览、安装和比对。保留个人数据，不要把日常使用的整个目录复制到共享项目。项目级安装可能进入版本控制，共享前检查文件范围。

检查点为明文 JSON，应保存在安装目录之外、可信且不参与同步的私有位置。保存依赖文件系统支持同目录硬链接。脚本不能读取订阅余额，也无法恢复从未保存的内容。详见[保存与恢复](handoff.md)。
