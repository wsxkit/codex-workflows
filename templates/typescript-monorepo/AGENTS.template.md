# AGENTS.md

> 使用本示例前，按实际工作区替换规则中的包名 `@demo/web` 和 `@demo/ui`，调整目录和验证命令，并同步更新 Web 目录规则 `apps/web/AGENTS.md` 中的对应约定。

## 项目概况

工作区使用 TypeScript 和 pnpm workspace 开发 Web 应用与共享 UI 库。

## 仓库结构

- `apps/web/`（`@demo/web`）维护页面、交互和应用内数据流。
- `packages/ui/`（`@demo/ui`）维护跨应用使用的 UI 组件，从包的公开入口导出。
- `apps/web/package.json` 的 `dependencies` 通过 `"@demo/ui": "workspace:*"` 声明对本地共享包的依赖。通过 `@demo/ui` 导入公共组件，避免跨包访问内部文件。
- 处理 `apps/web/` 下的文件前，读取该目录实际生效的规则。非空的 `apps/web/AGENTS.override.md` 优先，其他情况使用 `apps/web/AGENTS.md`。

## 工具链与配置

- 从根 `package.json` 的 `packageManager` 确认 pnpm 版本，按仓库版本声明和 CI 核对构建用的 Node.js 版本。部署运行时和浏览器支持范围以项目声明及构建或部署配置为准。
- 从各包的 `typecheck` 和 `build` 脚本找到实际使用的 `tsconfig.json` 或其他 TSConfig。沿 `extends` 核对共享选项和包内覆盖项，有 `references` 时查看脚本使用的项目引用及构建入口。将 `target`、`lib` 等编译选项与实际运行环境分别核对。
- 代码检查遵循现有 ESLint 配置。对照各包 `package.json` 的 `scripts` 和 CI 任务，确认各项检查的命令、运行目录和覆盖范围。

## 开发命令

从仓库根目录运行命令。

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
- 修改 `@demo/ui` 的公开导出或类型声明时，运行 `pnpm --filter "...@demo/ui" run typecheck`。按影响运行同一筛选范围内的 `test` 或 `build` 脚本。核对筛选命中的包和命令输出，确认 `@demo/ui`、`@demo/web` 与其他预期依赖方实际运行了相应检查，再报告覆盖范围。
- 修改 `@demo/ui` 的 `exports`、声明产物或打包路径时，按项目现有流程重建共享包。运行至少一个受影响的实际调用方（如 `@demo/web`）的构建或集成检查，核对实际解析路径，确认按包名导入时通过共享包的 `package.json` 命中改动涉及的公开入口。若生效的 `tsconfig.paths` 或构建别名绕过包清单，例如将导入直接指向源码，用项目已有的产物消费检查验证受影响的 `exports` 入口。项目已有导出检查时一并运行。
- 修改 `@demo/ui` 组件的布局或交互行为时，启动 `@demo/web` 等有代表性的调用方应用，在实际使用该组件的页面验证受影响的布局、响应式表现和操作流程。记录实际验证的页面。这项检查也适用于公开导出和类型均保持兼容的改动。
- 修改依赖时，核对相关 `package.json` 与 `pnpm-lock.yaml` 的差异。
