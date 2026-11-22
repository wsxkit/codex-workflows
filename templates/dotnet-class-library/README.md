# C#/.NET 类库与测试项目规则模板

示例假定目标仓库有一个 `Demo.Library.sln`，包含 `src/Demo.Library/Demo.Library.csproj` 和引用该类库的 `tests/Demo.Library.Tests/Demo.Library.Tests.csproj`。类库面向 `net10.0` 和 `netstandard2.0`，测试项目面向 `net10.0` 并使用 VSTest。示例中的 `TextNormalizerTests` 是演示如何筛选测试类的名称。

## 应用到目标仓库

| 模板文件 | 目标仓库内的路径 |
| --- | --- |
| [根规则](AGENTS.template.md) | `AGENTS.md` |
| [编辑器格式模板](.editorconfig.template) | `.editorconfig` |
| [Git 忽略规则模板](.gitignore.template) | `.gitignore` |

按表中的名称将文件放到目标仓库根目录，已有同名文件时按需合并。目标仓库有非空的 `AGENTS.override.md` 时，将模板规则合并到这份生效文件。配置样本沿用项目的格式、分析器和忽略约定。合并后可用 `git check-ignore -v -- <路径>` 核对实际匹配规则。

按实际解决方案、项目路径、目标框架和测试运行器调整规则中的命令，再核对 CI 使用的 SDK、构建配置和测试范围。命令从目标仓库根目录执行。 [SDK 选择](https://learn.microsoft.com/en-us/dotnet/core/tools/global-json)

构建类库时核对输出覆盖的目标框架。运行测试时核对报告中的测试目标和用例数量。示例中的构建覆盖两个类库目标，单元测试在 `net10.0` 上运行。 [目标框架](https://learn.microsoft.com/en-us/dotnet/standard/frameworks) · [VSTest 命令](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-test-vstest)
