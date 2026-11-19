# AGENTS.md

## 项目概况

工作区使用 TypeScript 和 pnpm workspace 开发 Web 应用与共享 UI 库。

## 仓库结构

- `apps/web/`（`@demo/web`）维护页面、交互和应用内数据流。
- `packages/ui/`（`@demo/ui`）维护跨应用使用的 UI 组件，从包的公开入口导出。
- 依赖方向为应用到共享包。通过 `@demo/ui` 导入公共组件，避免跨包访问内部文件。
- 处理 `apps/web/` 下的文件前，查看 `apps/web/AGENTS.md` 中的应用约定。

## 开发命令

从仓库根目录运行命令。Node.js 版本以仓库的版本声明为准，pnpm 版本以根 `package.json` 的 `packageManager` 为准。

| 操作 | 命令 |
| --- | --- |
| 按锁文件安装依赖 | `pnpm install --frozen-lockfile` |
| 启动 Web 应用 | `pnpm --filter @demo/web run dev` |
| 检查各子包的代码规范 | `pnpm -r run lint` |
| 检查各子包的类型 | `pnpm -r run typecheck` |
| 运行各子包的测试 | `pnpm -r run test` |
| 构建各子包 | `pnpm -r run build` |

## 变更验证

- 限于单个包的变更，先运行该包的检查和测试。
- 修改共享包出口或类型时，验证共享包及依赖它的 Web 应用。涉及多个包的变更按影响范围运行工作区类型检查、测试或构建。
- 修改依赖时，核对相关 `package.json` 与 `pnpm-lock.yaml` 的差异。
