# TypeScript monorepo 规则示例

示例以 pnpm workspace 为背景。`apps/web/` 是 Web 应用，`packages/ui/` 提供共享 UI。根规则定义工作区约定，Web 目录规则补充应用边界和局部验证入口。

## 应用到目标仓库

| 示例文件 | 目标仓库内的路径 |
| --- | --- |
| [根规则](AGENTS.example.md) | `AGENTS.md` |
| [Web 目录规则](apps/web/AGENTS.example.md) | `apps/web/AGENTS.md` |

将示例内容合并到对应位置。以目标仓库的 `pnpm-workspace.yaml` 核对目录范围，以根 `package.json` 的 `packageManager` 和 `pnpm-lock.yaml` 核对工具链，再根据各包 `package.json` 的 `name` 和 `scripts` 调整过滤条件和命令。

示例假定应用包 `@demo/web` 提供 `dev`、`lint`、`typecheck`、`test` 和 `build`，共享包 `@demo/ui` 提供 `lint`、`typecheck`、`test` 和 `build`。命令供目标仓库适配，验证时从目标仓库根目录执行。
