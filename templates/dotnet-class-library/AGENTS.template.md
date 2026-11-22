# AGENTS.md

> 使用本示例前，按实际项目替换规则中的 `Demo.Library.sln`、项目路径、目标框架、测试运行器、测试筛选条件和验证命令。

## 项目结构

- `Demo.Library.sln` 包含类库和测试项目。
- `src/Demo.Library/` 维护类库代码和公开 API。支持的目标框架为 `net10.0` 和 `netstandard2.0`。
- `tests/Demo.Library.Tests/` 引用类库，使用 VSTest 在 `net10.0` 上覆盖公开行为和回归场景。

## SDK 与目标框架

- 在仓库根目录用 `dotnet --version` 确认 CLI 选用的 SDK，并和 CI 配置核对。若有 `global.json`，检查其中的 `sdk.version` 和适用的 `rollForward` 策略。
- 从 `.csproj` 和实际导入的 MSBuild 配置（例如 `Directory.Build.props`）核对生效的 `TargetFramework` 或 `TargetFrameworks`。使用新语法前，核对各目标的默认语言版本及已配置的 `LangVersion`。
- 遵循生效的 `.editorconfig` 和项目已启用的分析器。跨目标共享代码使用各目标均可用的 API，已有按目标框架区分的实现时，分别验证受影响的分支。

## 构建与测试

从仓库根目录执行。构建配置与运行范围以 CI 为准。

| 操作 | 命令 |
| --- | --- |
| 构建类库的所有目标框架 | `dotnet build src/Demo.Library/Demo.Library.csproj` |
| 构建整个解决方案 | `dotnet build Demo.Library.sln` |
| 运行测试项目 | `dotnet test tests/Demo.Library.Tests/Demo.Library.Tests.csproj --framework net10.0` |
| 筛选文本规范化测试 | `dotnet test tests/Demo.Library.Tests/Demo.Library.Tests.csproj --framework net10.0 --filter "FullyQualifiedName~Demo.Library.Tests.TextNormalizerTests"` |

## 变更验证

- 行为变更先运行相关测试，确认筛选表达式匹配了预期用例。修改公开 API、共享实现或目标框架配置时，构建所有受影响的类库目标并运行测试项目。
- 修改已发布的公开 API 时，检查参数名对命名参数调用的影响，并核对参数默认值和既有异常行为。项目已配置 `ApiCompat` 或包验证时，使用现有命令对照已发布版本或项目声明的兼容性基线。
- 修改 NuGet 包的打包配置、包依赖或 TFM、RID 资产时，按项目现有流程生成本地 `.nupkg`。用代表性消费项目通过 `PackageReference` 从本地包源还原，确认使用本次生成的包及预期的目标框架和运行时资产，再构建并运行受影响的路径。
- 类库声明支持裁剪或 Native AOT 时，修改反射、序列化或动态加载等相关路径后，按项目现有流程以对应模式将代表性消费程序发布到本地，覆盖受影响的目标框架和运行时。核对新增的裁剪或 AOT 分析警告，并运行该产物验证受影响的路径。
- 汇报实际构建的目标框架、测试运行时和筛选范围。若 CI 有额外的运行时或平台组合，注明本次覆盖情况。
