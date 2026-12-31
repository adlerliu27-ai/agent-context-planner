# Verify a release offline · 离线核对发布包

[English](#english) · [中文](#中文)

## English

Check both archives against an independently reviewed source. Two ZIPs can agree with one another and both contain the same stale instructions. Use a trusted copy of [the verifier](../tools/verify_release.py) with Python 3.12+ from the full project root. Keep the inputs on local storage, outside each other, and unchanged during verification. On Windows use `python` in place of `python3`.

### Before tagging

Use a frozen copy of the complete project, including `distribution.json`, without a Git directory, caches, logs or ZIPs. The directory must come from the reviewed source. Unpacking the release to supply its own reference defeats this check.

```sh
python3 -I -X utf8 -B -S tools/verify_release.py --source . --project-zip ../packages/agent-context-by-example-v0.4.0.zip --skill-zip ../packages/agent-context-planner-v0.4.0.zip
```

### After tagging

Use a trusted local Git repository with the commit, tag and all objects already present. Supply a separately confirmed 40-character lowercase commit ID. The example checks v0.3.0 using the current verifier. For another release update the commit, tag and both paths together.

```sh
python3 -I -X utf8 -B -S tools/verify_release.py --repo ../repo --commit 8985b6badd2f2b68f0c66eca533f942312bf0756 --tag v0.3.0 --project-zip ../download/agent-context-by-example-v0.3.0.zip --skill-zip ../download/agent-context-planner-v0.3.0.zip
```

With `--tag`, the local tag must resolve to that commit. Without it, the verifier checks the commit alone. It uses `git ls-tree` and `git cat-file` to read raw blobs, bypassing checkout filters and line-ending conversion. It refuses missing objects and disables Git transport. It never extracts ZIPs, executes their contents, changes branches or fetches data.

### Read the JSON

| Exit | Interpretation | Action |
| --- | --- | --- |
| 0 | All paths and bytes agree | Check each `zip_sha256` against your independent download record. |
| 1 | Content or path differences | Stop and inspect every entry in `differences`. |
| 2 | Invalid inputs or verification failed | Stop and correct the reported condition. |

`project` compares all project files. `skill` compares the standalone archive to `skills/agent-context-planner/` of the reference. `embedded_vs_skill` compares the two packaged copies. Each difference lists the relative path and expected and actual SHA-256. A missing side is `null`. The JSON includes file names and hashes, so review it before sharing.

The tool expects this project's small release archives with one named root per ZIP, regular files, plain portable ASCII paths and no extra member fields. It rejects empty inputs, links, duplicate names and path collisions. It hashes raw file bytes, then hashes the compact sorted JSON mapping of relative paths to file hashes. ZIP timestamps, compression and executable bits do not determine content equality. Verify the archive hashes separately for exact container identity. Local equality cannot establish publisher identity, signature validity or remote release state.

## 中文

两个压缩包可能同时装入相同的旧说明。核验时请从独立审过的来源取基准，在完整项目根目录用可信的[核验脚本](../tools/verify_release.py)运行上面的命令。需要 Python 3.12 或更新版本。Windows 可把 `python3` 换成 `python`。输入放在本地，压缩包放在基准目录外，核验期间保持静止。

**创建标签前**使用第一条命令。`--source` 指向冻结后的完整发布目录，包含 `distribution.json`，去除 Git 目录、缓存、日志和压缩包。不要用待核验的压缩包解压后充当基准。

**创建标签后**使用第二条命令。示例用当前工具核验历史 v0.3.0。换版本时一起替换独立确认的 40 位小写提交号、标签和两个包路径。`--repo` 指向可信的本地 Git 仓库，需要预先备齐对象。指定 `--tag` 时会核对标签指向，省略时只核对提交。核验器通过 `git ls-tree` 和 `git cat-file` 读取原始文件，不受工作区换行转换影响。缺少对象即停止。全程关闭 Git 传输，不切换分支、不解压或执行包内文件。

| 退出码 | 含义 | 处理 |
| --- | --- | --- |
| 0 | 全部路径及内容一致 | 用独立保存的下载记录分别核对两个 `zip_sha256`。 |
| 1 | 路径或字节有差异 | 暂停发布，逐项检查 `differences`。 |
| 2 | 输入无效或核验失败 | 暂停发布，解决报告中的问题。 |

`project` 对比完整项目，`skill` 对比独立包与基准的 `skills/agent-context-planner/`，`embedded_vs_skill` 对比两个包里的 Skill。每项列出相对路径及双方 SHA-256，某一方缺失时显示 `null`。报告包含文件名和摘要，分享前请复核。

工具适用于本项目的小型发行包，每包使用指定顶层目录、普通文件、可移植的 ASCII 路径和无扩展字段的 ZIP 条目。空输入、链接、重名及路径冲突会被拒绝。先对原始文件逐一计算摘要，再对按键排序的紧凑 JSON 路径到摘要映射计算树摘要。压缩时间、压缩方式及可执行位不参与内容比较。若要确认压缩包逐字节一致，另核对整包摘要。本地比对无法证明发布者身份、签名有效性或远端状态。

For these distributions the verifier accepts ZIPs up to 20 MiB, 512 files, 16 MiB total uncompressed and 4 MiB per file. Entries must be stored or deflated. Use local, trusted physical directories and approved inputs only.

本工具面向此项目的小型发行包。每包最多 20 MiB、512 个文件，解压总量不超过 16 MiB，单文件不超过 4 MiB，仅接受存储或 Deflate。只在本地可信实体目录中检查已获准的文件。
