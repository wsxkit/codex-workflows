#!/usr/bin/env python3
"""只读检查全局规则和项目规则。"""

import argparse
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    # 避免只读命令在脚本目录生成字节码缓存。
    sys.dont_write_bytecode = True

if __package__:
    from . import install_global
else:
    import install_global


PLACEHOLDER = re.compile(r"(?<![${])\{\{([^{}\r\n]+)\}\}(?!\})")
RULE_NAMES = {"agents.md", "agents.override.md"}


def check_global(home: Path) -> bool:
    home = home.expanduser().resolve()
    print(f"Codex home  {home}")
    files = install_global.plan_install(home)
    entry = files[-1]
    findings = False
    for rule in files:
        if rule.existing is None:
            status = "缺失全局规则" if rule.path == entry.path else "缺失规则模块"
        elif not rule.matches(rule.existing):
            status = "全局规则内容不同"
        else:
            continue
        print(f"{status}  {rule.path.relative_to(home).as_posix()}")
        findings = True

    if entry.existing is not None:
        managed = {rule.path.name for rule in files[:-1]}
        references = install_global.MODULE_REFERENCE.findall(entry.existing.content.decode("utf-8", errors="replace"))
        for module in dict.fromkeys(references):
            if module in managed:
                continue
            path = home / "rules" / module
            if install_global.read_existing(path) is None:
                print(f"缺失规则模块  {path.relative_to(home).as_posix()}")
                findings = True
    return findings


def raise_walk_error(error: OSError) -> None:
    raise error


def check_project(project: Path) -> bool:
    project = project.expanduser().resolve(strict=True)
    print(f"项目目录  {project}")
    findings = False
    for directory, subdirectories, filenames in os.walk(project, onerror=raise_walk_error):
        scope = Path(directory)
        names = {name.casefold() for name in (*filenames, *subdirectories)}
        subdirectories[:] = [
            name for name in sorted(subdirectories)
            if name.casefold() != ".git" and not getattr((scope / name).lstat(), "st_reparse_tag", 0)
        ]
        if RULE_NAMES.isdisjoint(names):
            continue
        path, existing = install_global.effective_entry(scope)
        if existing is None:
            continue
        try:
            content = existing.content.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"项目规则须为 UTF-8 文本 {path}") from None
        relative = path.relative_to(project).as_posix()
        for number, line in enumerate(content.splitlines(), start=1):
            for match in PLACEHOLDER.finditer(line):
                if match.group(1).strip() in {"", "…", "..."}:
                    continue
                print(f"未填写的占位符  {relative}:{number}:{match.start() + 1}")
                findings = True
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog="默认同时检查当前目录和环境配置的 Codex home。")
    parser.add_argument("--project", type=Path, metavar="项目目录", help="检查指定项目目录")
    parser.add_argument("--codex-home", type=Path, metavar="目录", help="检查指定 Codex home")
    args = parser.parse_args()

    check_both = args.project is None and args.codex_home is None
    checks = []
    if check_both or args.codex_home is not None:
        home = args.codex_home or Path(os.environ.get("CODEX_HOME") or "~/.codex")
        checks.append((check_global, home))
    if check_both or args.project is not None:
        checks.append((check_project, args.project or Path(".")))

    status = 0
    for check, path in checks:
        try:
            if check(path):
                status = max(status, 1)
        except (OSError, ValueError, RuntimeError) as error:
            print(f"检查失败  {error}", file=sys.stderr)
            status = 2
        except KeyboardInterrupt:
            print("检查已取消。", file=sys.stderr)
            return 130
    if status == 0:
        print("检查通过。")
    return status


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
