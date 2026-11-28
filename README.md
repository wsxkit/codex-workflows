# Codex Workflows

可版本化、按需复制的 Codex 规则模板库。全局规则记录跨项目的协作约定，任务模块补充实施和验证细节，项目模板用于记录目标仓库的架构、命令和开发约定。

## 快速安装与初始化

在仓库根目录执行以下命令。脚本使用 Python 3.9 或更高版本的标准库。

**macOS**

```sh
python3 scripts/install_global.py --dry-run
python3 scripts/install_global.py
python3 scripts/init_project.py "../My Flutter App" --template flutter-app
```

**Windows PowerShell**

```powershell
py -3 .\scripts\install_global.py --dry-run
py -3 .\scripts\install_global.py
py -3 .\scripts\init_project.py "..\My Flutter App" --template flutter-app
```

- [全局安装脚本](scripts/install_global.py) 从仓库安装全局指令和六个 Markdown 模块，优先使用 `--codex-home` 指定的目录，其次使用 `CODEX_HOME`，默认使用当前用户主目录下的 `.codex`。同目录的 `AGENTS.override.md` 含有非空白内容时，以该文件为全局指令的安装目标。[Codex 指令加载](https://learn.chatgpt.com/docs/agent-configuration/agents-md#how-codex-discovers-guidance)
- `--dry-run` 只显示安装或恢复计划。默认安装会跳过内容相同的文件（LF 和 CRLF 视为相同），发现有内容差异时暂停整次写入。保留个人规则时按下方手动说明合并。使用 `--replace` 时，脚本会输出备份目录，逐个将待替换的原文件移到备份目录，再独占创建新文件。遇到并发修改时，安装会中止并保留相关版本。Windows 在目标文件所在目录准备候选文件，使其按该目录的规则继承权限。脚本会核对备份和替换文件的所有者及 DACL，无法保留时中止。安装后新开 Codex 会话检查加载结果。
- [项目初始化脚本](scripts/init_project.py) 默认创建新目录，并按模板放置 `AGENTS.md`、`.editorconfig` 和 `.gitignore`。`typescript-monorepo` 模板还会放置 `apps/web/AGENTS.md`。模板中的项目名称用目标目录名填写，其他占位符按实际项目填写。
- `--template` 默认使用 `generic`，也可选择 `flutter-app`、`dotnet-wpf`、`dotnet-avalonia`、`cpp-qt`、`android-kotlin`、`typescript-monorepo` 或 `dotnet-class-library`。用 `--help` 查看用法。
- 使用 `typescript-monorepo` 或 `dotnet-class-library` 模板生成的规则含有演示用的包名或解决方案，以及目录和命令。先按实际项目改写这些内容，再使用项目规则。

## 从哪里开始

| 使用场景 | 本仓库文件 | 目标位置 |
| --- | --- | --- |
| 配置个人全局规则 | [全局 AGENTS.md 模板](global/AGENTS.template.md) | `~/.codex/AGENTS.md` |
| 补充按任务查阅的规则 | [六个 Markdown 模块](global/rules/) | `~/.codex/rules/` 下的同名文件 |
| 为开发项目编写规则 | [通用项目模板](templates/AGENTS.template.md) | 目标仓库的 `AGENTS.md` |
| 设置项目的基础编辑格式 | [EditorConfig 模板](templates/.editorconfig.template) | 目标仓库的 `.editorconfig` |
| 忽略项目的本地文件 | [Git 忽略模板](templates/.gitignore.template) | 目标仓库的 `.gitignore` |

## 技术栈项目规则模板

每个技术栈模板都提供项目规则、编辑格式和 Git 忽略规则。按目标仓库实际的路径、工具链和检查任务填写或改写项目规则。

| 模板 | 适用场景 | 配置样本 |
| --- | --- | --- |
| [Flutter App](templates/flutter-app/AGENTS.template.md) | Flutter SDK、应用平台、Widget 生命周期与测试 | [.editorconfig](templates/flutter-app/.editorconfig.template) · [.gitignore](templates/flutter-app/.gitignore.template) |
| [C# WPF](templates/dotnet-wpf/AGENTS.template.md) | Windows 桌面应用、XAML 绑定、UI 线程与运行验证 | [.editorconfig](templates/dotnet-wpf/.editorconfig.template) · [.gitignore](templates/dotnet-wpf/.gitignore.template) |
| [C# Avalonia](templates/dotnet-avalonia/AGENTS.template.md) | Avalonia 桌面应用、AXAML 与受影响平台的验证 | [.editorconfig](templates/dotnet-avalonia/.editorconfig.template) · [.gitignore](templates/dotnet-avalonia/.gitignore.template) |
| [C++ Qt](templates/cpp-qt/AGENTS.template.md) | Qt Widgets 或 Qt Quick、构建工具链与运行验证 | [.editorconfig](templates/cpp-qt/.editorconfig.template) · [.gitignore](templates/cpp-qt/.gitignore.template) |
| [Android Kotlin](templates/android-kotlin/AGENTS.template.md) | Gradle、Android SDK、构建变体与设备验证 | [.editorconfig](templates/android-kotlin/.editorconfig.template) · [.gitignore](templates/android-kotlin/.gitignore.template) |
| [TypeScript monorepo](templates/typescript-monorepo/AGENTS.template.md) · [使用说明](templates/typescript-monorepo/README.md) | 工作区编译配置、包级检查和子目录规则 | [.editorconfig](templates/typescript-monorepo/.editorconfig.template) · [.gitignore](templates/typescript-monorepo/.gitignore.template) |
| [C#/.NET 类库](templates/dotnet-class-library/AGENTS.template.md) · [使用说明](templates/dotnet-class-library/README.md) | 类库与测试项目的构建 SDK、目标框架和验证命令 | [.editorconfig](templates/dotnet-class-library/.editorconfig.template) · [.gitignore](templates/dotnet-class-library/.gitignore.template) |

## 配置全局规则

1. 找到 Codex home。默认是 `~/.codex`，设置了 `CODEX_HOME` 时使用该目录。
2. 在 Codex home 中选择实际生效的规则文件。`AGENTS.override.md` 含有非空白内容时使用该文件，其余情况使用 `AGENTS.md`。目标文件已存在时按段合并，保留仍适用的个人约定。目标文件不存在时将模板保存为 `AGENTS.md`。
3. 将需要的 Markdown 模块复制到 Codex home 下的 `rules/`，保留文件名。同名文件已有自定义内容时先比较，再合并。
4. 启动新的 Codex 会话，确认全局指导和相关项目指导已生效。可选一项实际任务，请 Codex 说明会查阅哪个模块。

全局模板通过任务表指示 Codex 按需读取模块。Markdown 模块属于文本指导。Codex 原生的 `.rules` 文件控制沙箱外的命令执行策略。 [Codex 指令加载](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Codex 命令规则](https://learn.chatgpt.com/docs/agent-configuration/rules)

## 恢复全局规则备份

从本仓库根目录运行。将示例路径换成安装时输出的备份目录。安装时使用了自定义 Codex home，就在恢复时通过 `--codex-home` 或 `CODEX_HOME` 指向同一目录。

**macOS**

```sh
restore_backup_dir="$HOME/.codex/codex-workflows-backup-xxxxxxxx"
python3 scripts/install_global.py --restore "$restore_backup_dir" --dry-run
python3 scripts/install_global.py --restore "$restore_backup_dir"
```

**Windows PowerShell**

```powershell
$restore_backup_dir = "$HOME\.codex\codex-workflows-backup-xxxxxxxx"
py -3 .\scripts\install_global.py --restore "$restore_backup_dir" --dry-run
py -3 .\scripts\install_global.py --restore "$restore_backup_dir"
```

`--dry-run` 以只读方式列出恢复计划。确认后去掉 `--dry-run` 即可执行。`--restore` 与 `--replace` 互斥。

成功替换后，备份目录内的 `manifest.json` 记录备份文件和安装后的文件状态。恢复只处理清单中的文件，保留原安装新建的文件，并将恢复前的版本保存到新的备份目录。

若目标文件在安装后有改动或缺失，脚本会列出冲突并以退出码 `1` 中止本次恢复，保留当前文件。缺少清单的旧备份无法自动核对，可从备份中手动合并需要恢复的内容。

## 接入开发项目

从本仓库根目录运行以下命令，把路径和模板名换成实际项目的值。`--existing` 要求目标为已存在的普通目录。新建项目和接入已有项目均可用 `--dry-run` 只预览计划。

**macOS**

```sh
python3 scripts/init_project.py "../Existing Flutter App" --template flutter-app --existing --dry-run
python3 scripts/init_project.py "../Existing Flutter App" --template flutter-app --existing
```

**Windows PowerShell**

```powershell
py -3 .\scripts\init_project.py "..\Existing Flutter App" --template flutter-app --existing --dry-run
py -3 .\scripts\init_project.py "..\Existing Flutter App" --template flutter-app --existing
```

脚本只创建缺失的目标文件，并列出需要手动合并的路径。规则目录存在含非空白内容的 `AGENTS.override.md` 时，按提示将模板规则合并到该文件。

1. 从项目配置和 CI 核对工具链版本与支持目标，再根据实际目录和脚本填写占位项，写明命令的运行目录和适用范围。
2. 子目录有独立约定时，将局部差异写入生效的规则文件，或新建 `AGENTS.md`。为该目录启动 Codex 会话并确认目录指导已加载。
3. 对照所选模板的 `.editorconfig.template` 和 `.gitignore.template`，按项目实际的格式化规则和构建输出合并设置。如果应用在子目录，按实际位置调整带前导 `/` 的忽略路径。

本仓库的规则模板使用 `.template.md` 后缀，配置样本使用 `.template` 后缀。仓库根目录的 [AGENTS.md](AGENTS.md) 用于维护 Codex Workflows 本身。

## 检查规则配置

从本仓库根目录运行。省略选项时，检查当前目录和 `CODEX_HOME` 指定的目录，未设置 `CODEX_HOME` 时使用 `~/.codex`。只检查项目时使用 `--project`，只检查全局规则时使用 `--codex-home`，也可以同时指定两个选项。 [配置检查脚本](scripts/check_config.py)

**macOS**

```sh
python3 scripts/check_config.py --project "../Existing Flutter App"
python3 scripts/check_config.py --project "../Existing Flutter App" --codex-home "$HOME/.codex"
```

**Windows PowerShell**

```powershell
py -3 .\scripts\check_config.py --project "..\Existing Flutter App"
```

全局检查报告缺失的规则文件、与仓库模板内容不同的文件，以及当前生效的全局规则任务表中引用但缺失的模块。比较时将 LF 与 CRLF 视为一致。

项目检查递归检查各目录中生效的 `AGENTS.md` 或 `AGENTS.override.md`，跳过 `.git` 和符号链接指向的子目录。按 `路径:行:列` 报告未填写的 `{{字段}}`，忽略说明用的 `{{…}}` 和 `{{...}}`。

检查过程只读，输出问题位置。CI 可用 `--project` 独立检查项目，按退出码判断结果。

| 退出码 | 含义 |
| --- | --- |
| `0` | 检查通过 |
| `1` | 发现缺失项、内容差异或未填写的占位符 |
| `2` | 参数无效或检查无法完成 |

## 测试

默认在仓库根目录运行本地测试，覆盖全部 8 个模板的 CLI 初始化。Windows PowerShell 使用 `py -3` 代替 `python3`。

```sh
python3 -B -m unittest discover -s tests -v
```

需要托管环境验证时，在 GitHub Actions 手动运行 `CI`。工作流在 macOS 和 Windows 上使用 Python 3.9 运行同一套测试。 [CI 工作流](.github/workflows/ci.yml)
