#!/usr/bin/env python3

import argparse
import os
from pathlib import Path
import stat
import sys
from typing import Optional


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


def current_created_path(
    path: Path, identities: dict[Path, Optional[os.stat_result]]
) -> Optional[os.stat_result]:
    if path not in identities:
        return None
    current = None
    for created_path in reversed((path, *path.parents)):
        if created_path not in identities:
            continue
        identity = identities[created_path]
        current = created_path.lstat()
        if identity is None or identity.st_ino == 0 or not os.path.samestat(identity, current):
            return None
        if stat.S_ISLNK(current.st_mode) or getattr(current, "st_reparse_tag", 0):
            return None
    return current


def check_created_path(path: Path, identities: dict[Path, Optional[os.stat_result]]) -> os.stat_result:
    current = current_created_path(path, identities)
    if current is None:
        raise OSError(f"初始化路径已变化或无法确认归属 {path}。")
    return current


def record_created_directory(path: Path, identities: dict[Path, Optional[os.stat_result]]) -> None:
    identities[path] = None
    identity = path.lstat()
    if not stat.S_ISDIR(identity.st_mode):
        raise OSError(f"初始化目录已变化 {path}。")
    identities[path] = identity
    check_created_path(path, identities)


def file_version(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def create_project(destination: Path, files: list[tuple[Path, bytes]]) -> None:
    destination.mkdir(parents=True)
    identities: dict[Path, Optional[os.stat_result]] = {destination: None}
    expected_contents = {}
    written_versions = {}
    incomplete_file = None

    try:
        record_created_directory(destination, identities)
        for relative_path, content in files:
            for parent in reversed(relative_path.parents):
                directory = destination / parent
                if directory not in identities:
                    check_created_path(directory.parent, identities)
                    directory.mkdir()
                    record_created_directory(directory, identities)
            path = destination / relative_path
            check_created_path(path.parent, identities)
            with path.open("xb") as output:
                identities[path] = None
                expected_contents[path] = content
                incomplete_file = path
                identities[path] = os.fstat(output.fileno())
                check_created_path(path, identities)
                if output.write(content) != len(content):
                    raise OSError(f"未能完整写入 {path}。")
            incomplete_file = None
            # Windows 在写入句柄关闭后才会完整更新修改时间。
            written_versions[path] = file_version(check_created_path(path, identities))
        for path in identities:
            current = check_created_path(path, identities)
            if path in written_versions and file_version(current) != written_versions[path]:
                raise OSError(f"初始化文件在写入后发生变化 {path}。")
    except (OSError, KeyboardInterrupt) as failure:
        cleanup_failures = []
        for path in reversed(identities):
            try:
                before = current_created_path(path, identities)
                if before is None:
                    cleanup_failures.append(str(path))
                    continue
                if path not in expected_contents:
                    path.rmdir()
                    continue

                before_version = file_version(before)
                if path != incomplete_file and written_versions.get(path) != before_version:
                    cleanup_failures.append(str(path))
                    continue
                actual = path.read_bytes()
                expected = expected_contents[path]
                # 失败时当前文件可能只写入了模板内容的前缀。
                if path == incomplete_file:
                    matches_content = expected.startswith(actual)
                else:
                    matches_content = actual == expected
                after = current_created_path(path, identities)
                if matches_content and after is not None and before_version == file_version(after):
                    path.unlink()
                else:
                    cleanup_failures.append(str(path))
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
