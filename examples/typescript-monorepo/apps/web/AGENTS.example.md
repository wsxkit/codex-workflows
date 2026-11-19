# apps/web/AGENTS.md

## 应用约定

- 页面路由、请求和页面状态保留在 `apps/web/`。共享组件通过 `@demo/ui` 的公开入口使用。
- 先复用应用现有的页面和组件模式。涉及多个应用的组件改动放在 `packages/ui/`，并检查调用方。

## 应用验证

从仓库根目录执行与改动相关的检查。

| 操作 | 命令 |
| --- | --- |
| 检查代码规范 | `pnpm --filter @demo/web run lint` |
| 检查类型 | `pnpm --filter @demo/web run typecheck` |
| 运行测试 | `pnpm --filter @demo/web run test` |
| 验证构建 | `pnpm --filter @demo/web run build` |

路由或构建配置变更时运行应用构建。交互变更时启动应用并检查受影响的流程，覆盖相关的加载、空数据和错误状态。
