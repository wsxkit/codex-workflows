# Codex Workflows

可版本化、按需复制的 Codex 规则模板库。全局规则记录跨项目的协作约定，任务模块补充实施和验证细节，项目模板用于记录目标仓库的架构、命令和开发约定。

## 从哪里开始

| 使用场景 | 本仓库文件 | 目标位置 |
| --- | --- | --- |
| 配置个人全局规则 | [全局 AGENTS.md 模板](global/AGENTS.template.md) | `~/.codex/AGENTS.md` |
| 补充按任务查阅的规则 | [六个 Markdown 模块](global/rules/) | `~/.codex/rules/` 下的同名文件 |
| 为开发项目编写规则 | [通用项目模板](templates/project/AGENTS.template.md) | 目标仓库的 `AGENTS.md` |
| 查看仓库级和目录级规则如何配合 | [TypeScript monorepo 示例](examples/typescript-monorepo/README.md) | 按示例说明改写后放入目标仓库 |

## 配置全局规则

1. 找到 Codex home。默认是 `~/.codex`，设置了 `CODEX_HOME` 时使用该目录。
2. 将全局模板保存为 Codex home 下的 `AGENTS.md`。已有文件时按段合并，保留仍适用的个人约定。若同目录有非空的 `AGENTS.override.md`，Codex 会优先使用它。
3. 将需要的 Markdown 模块复制到 Codex home 下的 `rules/`，保留文件名。同名文件已有自定义内容时先比较，再合并。
4. 启动新的 Codex 会话，确认全局指导和相关项目指导已生效。可选一项实际任务，请 Codex 说明会查阅哪个模块。

全局模板通过任务表指示 Codex 按需读取模块。Markdown 模块属于文本指导。Codex 原生的 `.rules` 文件控制沙箱外的命令执行策略。 [Codex 指令加载](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Codex 命令规则](https://learn.chatgpt.com/docs/agent-configuration/rules)

## 接入开发项目

1. 复制通用项目模板到目标仓库根目录，保存为 `AGENTS.md`。目标仓库已有规则时，将适用内容合并进去。
2. 根据实际目录、脚本和 CI 配置填写占位项，写明每条命令的运行目录和适用范围。
3. 子目录有独立约定时，在该目录添加 `AGENTS.md`，记录局部差异。为该目录启动 Codex 会话并确认目录指导已加载。

本仓库使用 `.template.md` 和 `.example.md` 后缀保存样本，复制到目标位置后再使用 `AGENTS.md` 文件名。仓库根目录的 [AGENTS.md](AGENTS.md) 用于维护 Codex Workflows 本身。
