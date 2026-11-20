#!/usr/bin/env python3

import argparse
from pathlib import Path
import sys


REPOSITORY = Path(__file__).resolve().parents[1]
TEMPLATES = {
    "generic": ("templates/project", "template"),
    "android-kotlin": ("templates/project/android-kotlin", "template"),
    "cpp-qt": ("templates/project/cpp-qt", "template"),
    "dotnet-avalonia": ("templates/project/dotnet-avalonia", "template"),
    "dotnet-wpf": ("templates/project/dotnet-wpf", "template"),
    "flutter-app": ("templates/project/flutter-app", "template"),
    "dotnet-class-library": ("examples/dotnet-class-library", "example"),
    "typescript-monorepo": ("examples/typescript-monorepo", "example"),
}


def read_template(template: str, project_name: str) -> list[tuple[Path, bytes]]:
    source_directory, suffix = TEMPLATES[template]
    source_root = REPOSITORY / source_directory
    mapping = [
        (f"AGENTS.{suffix}.md", "AGENTS.md"),
        (f".editorconfig.{suffix}", ".editorconfig"),
        (f".gitignore.{suffix}", ".gitignore"),
    ]
    if template == "typescript-monorepo":
        mapping.append(("apps/web/AGENTS.example.md", "apps/web/AGENTS.md"))

    files = []
    for source, target in mapping:
        content = (source_root / source).read_bytes()
        if source == "AGENTS.template.md":
            content = content.replace("{{项目名称}}".encode("utf-8"), project_name.encode("utf-8"))
        files.append((Path(target), content))
    return files


def create_project(destination: Path, files: list[tuple[Path, bytes]]) -> None:
    destination.mkdir(parents=True)
    created_directories = [destination]
    created_files = []

    try:
        for relative_path, content in files:
            for parent in reversed(relative_path.parents):
                directory = destination / parent
                if directory not in created_directories:
                    directory.mkdir()
                    created_directories.append(directory)
            path = destination / relative_path
            with path.open("xb") as output:
                created_files.append(path)
                output.write(content)
    except (OSError, KeyboardInterrupt) as failure:
        # 只清理本次创建的路径。保留后来出现的文件和已有父目录。
        cleanup_failures = []
        for paths, remove in ((created_files, Path.unlink), (created_directories, Path.rmdir)):
            for path in reversed(paths):
                try:
                    remove(path)
                except FileNotFoundError:
                    pass
                except OSError:
                    cleanup_failures.append(str(path))
        if cleanup_failures:
            remaining = "、".join(cleanup_failures)
            raise OSError(f"{failure}。未能清理 {remaining}。") from failure
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="从所选模板初始化新项目目录。", add_help=False)
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("destination", type=Path, metavar="目标目录", help="尚不存在的项目目录路径")
    parser.add_argument("--template", choices=TEMPLATES, default="generic", help="模板名称（默认 generic）")
    args = parser.parse_args()

    try:
        requested = args.destination.expanduser()
        if not requested.name or requested.name == "..":
            parser.error("目标路径须指定一个新目录的名称。")
        destination = requested.parent.resolve() / requested.name
        files = read_template(args.template, destination.name)
        create_project(destination, files)
    except FileExistsError as failure:
        print(f"路径已存在，无法初始化 {failure.filename}。", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, UnicodeError) as failure:
        print(f"初始化失败。{failure}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("初始化已取消。", file=sys.stderr)
        return 130

    print(f"已在 {destination} 写入 {len(files)} 个文件。")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
