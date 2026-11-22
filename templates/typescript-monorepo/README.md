# TypeScript monorepo 规则模板

示例以 pnpm workspace 为背景。`apps/web/` 是 Web 应用，`packages/ui/` 提供共享 UI。根规则定义工作区约定，Web 目录规则补充应用边界和局部验证入口。

## 应用到目标仓库

| 模板文件 | 目标仓库内的路径 |
| --- | --- |
| [根规则](AGENTS.template.md) | `AGENTS.md` |
| [Web 目录规则](apps/web/AGENTS.template.md) | `apps/web/AGENTS.md` |
| [EditorConfig 模板](.editorconfig.template) | `.editorconfig` |
| [Git 忽略规则模板](.gitignore.template) | `.gitignore` |

将模板规则合并到对应位置。目标目录存在非空的 `AGENTS.override.md` 时，将该目录的模板规则合并到这份生效文件。 [Codex 指令查找顺序](https://learn.chatgpt.com/docs/agent-configuration/agents-md#how-codex-discovers-guidance)

将配置模板复制到目标仓库根目录并去掉 `.template` 后缀。已有同名配置时，保留项目约定并按需合并相关设置。根据项目实际输出目录调整忽略规则，`pnpm-lock.yaml` 和 `.env.example` 可纳入版本控制。

用目标仓库的 `pnpm-workspace.yaml` 核对工作区范围，用各包 `package.json` 的 `name` 和 `scripts` 调整筛选条件与命令。按根规则定位生效的 TSConfig 和 ESLint 配置，并对照 CI 核对验证命令。

示例假定 `apps/web/package.json` 的 `dependencies` 通过 `"@demo/ui": "workspace:*"` 声明本地依赖。应用包 `@demo/web` 提供 `dev`、`lint`、`typecheck`、`test` 和 `build`，共享包 `@demo/ui` 提供 `lint`、`typecheck`、`test` 和 `build`。命令供目标仓库适配，验证时从目标仓库根目录执行。 [pnpm 工作区协议](https://pnpm.io/workspaces#workspace-protocol-workspace)

`--filter "...@demo/ui"` 按工作区依赖关系选择共享包和依赖它的包。根据命令输出确认 `@demo/ui`、`@demo/web` 以及其他预期依赖方均执行了相应检查，再报告覆盖范围。使用 TypeScript 项目引用时，再核对相应脚本是否通过 `tsc -b` 构建引用项目。 [pnpm 筛选](https://pnpm.io/filtering) · [TypeScript 项目引用](https://www.typescriptlang.org/docs/handbook/project-references.html)
