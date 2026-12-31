# Rebuild both archives · 复现两份发布包

[English](../README.md) · [中文](../README.zh-CN.md) · [MIT](../LICENSE) · [Files](../distribution.json)

Start in the clean, verified full project directory. Use CPython 3.12+ with original UTF-8 and LF bytes. Choose a new private output directory outside the source tree. On Windows use `python` in place of `python3`.

在完整、已核对的项目根目录执行。保留原始 UTF-8 和 LF 字节，使用 CPython 3.12+。在源码目录外选择新的本地私有目录。Windows 可使用 `python`。

```sh
python3 -I -X utf8 -B -S tools/package.py --out ../rebuilt
python3 -I -X utf8 -B -S tools/package.py --out ../rebuilt --check
```

- The first command creates two ZIPs and two text files. The second reconstructs the expected bytes in memory and compares every file. Neither command publishes or installs. A nonempty output directory stops a build. Preserve any interrupted output and choose a fresh directory.
- Compare the two ZIP entries in `SHA256SUMS.txt` to independently trusted values. `SKILL-TREE-SHA256.txt` is the installer's optional `--digest` value. It hashes the compact, key-sorted JSON map from relative paths with forward slashes to lowercase SHA-256 file digests. This value covers the 41 original files, including the installer.
- The manifest records SHA-256 for every project file except itself. It is included in the full archive only. Review changed filenames, bytes, links, permissions, tests and licensing before a maintainer issues a new manifest. Do not regenerate it just to pass a failed check. A matching manifest cannot establish publisher identity.
- Each archive has one root directory, lexicographic file order, uncompressed entries, regular file mode 0644 and fixed ZIP timestamps. The builder ignores only root Git metadata. It rejects file drift, links, installer list drift and policy changes. Run it on a quiet, trusted local directory.

第一条命令生成两个 ZIP 和两个摘要文件。第二条只在内存中重建并比对，无安装和发布动作。打包目标必须为空。若中断，保留现场，另选新目录。

| 文件 | 核对内容 |
| --- | --- |
| `SHA256SUMS.txt` | 两份 ZIP 的完整字节。另从可信渠道确认。 |
| `SKILL-TREE-SHA256.txt` | 安装器 `--digest` 使用的 41 文件摘要。以正斜杠相对路径为键，单文件小写 SHA-256 为值，对键排序后的紧凑 JSON 计算 SHA-256。 |
| `distribution.json` | 完整项目中除清单自身外的逐文件摘要。独立 Skill 包不含此清单。 |

两个 ZIP 都使用单一根目录、按名称排序、无压缩、固定时间和 0644 普通文件权限。打包时只忽略根部 Git 元数据。请在可信且没有其他写入的目录内执行。若检测到漂移、链接、清单或策略异常，先人工审核文件变更、测试、引用和许可。不要为消除报错重新生成摘要。摘要本身不能证明发布者身份。


[Check both ZIPs against an independent tree or pinned commit · 用独立文件树或指定提交核对两份 ZIP](VERIFY-RELEASE.md)

Matching Skill copies in two archives can both be stale. At release time verify both against the final commit and tag, then compare the downloaded assets again. Keep candidate and release hashes separate.

两个包的 Skill 完全一致时也可能同时过期。候选阶段保留独立的源码记录。发布时核对最终提交和标签，回下载后再比对原件。候选摘要与正式摘要分开记录。
