#!/usr/bin/env python3

import argparse
from collections.abc import Mapping
import errno
import os
from pathlib import Path
import stat
import sys
from typing import Optional


REPOSITORY = Path(__file__).resolve().parents[1]
TEMPLATES = {
    "generic": ".",
    "android-kotlin": "android-kotlin",
    "cpp-qt": "cpp-qt",
    "dotnet-avalonia": "dotnet-avalonia",
    "dotnet-wpf": "dotnet-wpf",
    "flutter-app": "flutter-app",
    "dotnet-class-library": "dotnet-class-library",
    "typescript-monorepo": "typescript-monorepo",
}


def read_template(template: str, project_name: str) -> list[tuple[Path, bytes]]:
    source_root = REPOSITORY / "templates" / TEMPLATES[template]
    mapping = [
        ("AGENTS.template.md", "AGENTS.md"),
        (".editorconfig.template", ".editorconfig"),
        (".gitignore.template", ".gitignore"),
    ]
    if template == "typescript-monorepo":
        mapping.append(("apps/web/AGENTS.template.md", "apps/web/AGENTS.md"))

    files = []
    for source, target in mapping:
        content = (source_root / source).read_bytes()
        if source == "AGENTS.template.md":
            content = content.replace("{{项目名称}}".encode("utf-8"), project_name.encode("utf-8"))
        files.append((Path(target), content))
    return files


def path_info(path: Path) -> Optional[os.stat_result]:
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0))


def existing_directory(path: Path) -> os.stat_result:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or is_link(info):
        raise NotADirectoryError(f"已有项目路径须为普通目录 {path}。")
    return info


def merge_target(path: Path) -> Optional[Path]:
    if path.name == "AGENTS.md":
        override = path.with_name("AGENTS.override.md")
        info = path_info(override)
        if info is not None and (
            is_link(info)
            or not stat.S_ISREG(info.st_mode)
            or override.read_bytes().decode("utf-8", errors="replace").strip()
        ):
            return override
    return path if path_info(path) is not None else None


def plan_existing_project(
    destination: Path, files: list[tuple[Path, bytes]]
) -> tuple[list[tuple[Path, bytes]], list[Path], dict[Path, os.stat_result]]:
    directories = {destination: existing_directory(destination)}
    pending = []
    merge_targets = []
    for relative_path, content in files:
        for parent in reversed(relative_path.parents):
            directory = destination / parent
            if directory in directories:
                continue
            check_tracked_path(directory.parent, directories)
            try:
                directories[directory] = existing_directory(directory)
            except FileNotFoundError:
                pending.append((relative_path, content))
                break
        else:
            path = destination / relative_path
            check_tracked_path(path.parent, directories)
            target = merge_target(path)
            if target is None:
                pending.append((relative_path, content))
            else:
                merge_targets.append(target.relative_to(destination))
    return pending, merge_targets, directories


def current_tracked_path(
    path: Path, identities: Mapping[Path, Optional[os.stat_result]]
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
        if is_link(current):
            return None
    return current


def check_tracked_path(path: Path, identities: Mapping[Path, Optional[os.stat_result]]) -> os.stat_result:
    current = current_tracked_path(path, identities)
    if current is None:
        raise OSError(f"初始化路径已变化或无法确认归属 {path}。")
    return current


def record_created_directory(path: Path, identities: dict[Path, Optional[os.stat_result]]) -> None:
    identities[path] = None
    identity = path.lstat()
    if not stat.S_ISDIR(identity.st_mode):
        raise OSError(f"初始化目录已变化 {path}。")
    identities[path] = identity
    check_tracked_path(path, identities)


def file_version(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def create_project(
    destination: Path,
    files: list[tuple[Path, bytes]],
    *,
    existing_directories: Optional[dict[Path, os.stat_result]] = None,
) -> list[Path]:
    identities: dict[Path, Optional[os.stat_result]] = {}
    if existing_directories is None:
        destination.mkdir(parents=True)
        identities[destination] = None
    else:
        identities.update(existing_directories)
    preserved = set(existing_directories or ())
    skipped = []
    expected_contents = {}
    written_versions = {}
    incomplete_file = None

    try:
        if existing_directories is None:
            record_created_directory(destination, identities)

        for relative_path, content in files:
            for parent in reversed(relative_path.parents):
                directory = destination / parent
                if directory not in identities:
                    check_tracked_path(directory.parent, identities)
                    try:
                        directory.mkdir()
                    except FileExistsError:
                        if existing_directories is None:
                            raise
                        identities[directory] = existing_directory(directory)
                        preserved.add(directory)
                    else:
                        record_created_directory(directory, identities)
            path = destination / relative_path
            check_tracked_path(path.parent, identities)
            if existing_directories is not None:
                target = merge_target(path)
                if target is not None:
                    skipped.append(target.relative_to(destination))
                    continue
            try:
                output_file = path.open("xb")
            except FileExistsError:
                if existing_directories is None:
                    raise
                check_tracked_path(path.parent, identities)
                skipped.append(relative_path)
                continue
            with output_file as output:
                identities[path] = None
                expected_contents[path] = content
                incomplete_file = path
                identities[path] = os.fstat(output.fileno())
                check_tracked_path(path, identities)
                if output.write(content) != len(content):
                    raise OSError(f"未能完整写入 {path}。")
            incomplete_file = None
            # Windows 在写入句柄关闭后才会完整更新修改时间。
            written_versions[path] = file_version(check_tracked_path(path, identities))
        for path in identities:
            current = check_tracked_path(path, identities)
            if path in written_versions and file_version(current) != written_versions[path]:
                raise OSError(f"初始化文件在写入后发生变化 {path}。")
    except (OSError, KeyboardInterrupt) as failure:
        cleanup_failures = []
        for path in reversed(identities):
            if path in preserved:
                continue
            try:
                before = current_tracked_path(path, identities)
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
                after = current_tracked_path(path, identities)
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
    return skipped


def main() -> int:
    parser = argparse.ArgumentParser(description="从所选模板初始化项目规则和配置。", add_help=False)
    parser.add_argument("-h", "--help", action="help", help="显示帮助并退出")
    parser.add_argument("destination", metavar="目标目录", help="项目目录路径，默认须尚不存在")
    parser.add_argument("--template", choices=TEMPLATES, default="generic", help="模板名称（默认 generic）")
    parser.add_argument("--existing", action="store_true", help="向已有项目目录添加缺失文件")
    parser.add_argument("--dry-run", action="store_true", help="预览计划，不写入文件或目录")
    args = parser.parse_args()

    try:
        requested = Path(args.destination).expanduser()
        if args.existing and args.destination and requested.name in ("", ".."):
            requested = requested.resolve()
        if not requested.name or requested.name == "..":
            parser.error("目标路径须指定一个新目录的名称。")
        destination = requested.parent.resolve() / requested.name
        files = read_template(args.template, destination.name)
        merge_targets = []
        existing_directories = None
        if args.existing:
            files, merge_targets, existing_directories = plan_existing_project(destination, files)
        if args.dry_run:
            if not args.existing and path_info(destination) is not None:
                raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), destination)
            print(f"预览 {destination}")
            for relative_path, _ in files:
                print(f"待创建  {relative_path.as_posix()}")
        else:
            skipped = create_project(destination, files, existing_directories=existing_directories)
            merge_targets.extend(skipped)
            written = len(files) - len(skipped)
    except FileExistsError as failure:
        print(f"路径已存在，无法初始化 {failure.filename}。", file=sys.stderr)
        return 1
    except (OSError, RuntimeError, UnicodeError) as failure:
        print(f"初始化失败。{failure}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("初始化已取消。", file=sys.stderr)
        return 130

    for target in merge_targets:
        print(f"已存在，请手动合并  {target.as_posix()}")
    if not args.dry_run:
        print(f"已在 {destination} 写入 {written} 个文件。")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
