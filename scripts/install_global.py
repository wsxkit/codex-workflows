#!/usr/bin/env python3
"""将本仓库的全局规则安装到 Codex home。"""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
from typing import Optional


SOURCE = Path(__file__).resolve().parents[1] / "global"


@dataclass(frozen=True)
class RuleFile:
    path: Path
    desired: bytes
    existing: Optional[bytes]


def read_existing(path: Path) -> Optional[bytes]:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"规则路径须为普通文件：{path}")
    return path.read_bytes()


def plan_install(home: Path) -> list[RuleFile]:
    rules = home / "rules"
    if home.exists() and not home.is_dir():
        raise ValueError(f"Codex home 须为目录：{home}")
    if rules.is_symlink() or rules.resolve() != rules or (rules.exists() and not rules.is_dir()):
        raise ValueError(f"规则目录须为 Codex home 内的普通目录：{rules}")

    template = (SOURCE / "AGENTS.template.md").read_bytes()
    modules = re.findall(r"^\|[^|]+\| `([a-z0-9-]+-rules\.md)` \|\r?$", template.decode("utf-8"), re.M)
    if not modules or len(modules) != len(set(modules)):
        raise ValueError("全局模板的任务模块列表缺失或重复。")

    files = []
    for module in modules:
        target = rules / module
        files.append(RuleFile(target, (SOURCE / "rules" / module).read_bytes(), read_existing(target)))

    override = home / "AGENTS.override.md"
    override_content = read_existing(override)
    if override_content and override_content.decode("utf-8", errors="replace").strip():
        files.append(RuleFile(override, template, override_content))
    else:
        target = home / "AGENTS.md"
        files.append(RuleFile(target, template, read_existing(target)))
    return files


def write_rule(path: Path, content: bytes, expected: Optional[bytes]) -> None:
    if read_existing(path) != expected:
        raise ValueError(f"文件在安装期间发生变化：{path}")
    if expected is None:
        created = False
        try:
            with path.open("xb") as file:
                created = True
                file.write(content)
        except (OSError, KeyboardInterrupt):
            if created:
                path.unlink(missing_ok=True)
            raise
        return

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as file:
            temporary = Path(file.name)
            file.write(content)
        shutil.copymode(path, temporary)
        if read_existing(path) != expected:
            raise ValueError(f"文件在安装期间发生变化：{path}")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def apply_plan(home: Path, files: list[RuleFile]) -> None:
    (home / "rules").mkdir(parents=True, exist_ok=True)
    replacements = [(rule.path, rule.existing) for rule in files if rule.existing is not None]
    if replacements:
        backup = Path(tempfile.mkdtemp(prefix="codex-workflows-backup-", dir=home))
        for target, content in replacements:
            destination = backup / target.relative_to(home)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        print(f"备份目录：{backup}")

    applied = []
    try:
        for rule in files:
            write_rule(rule.path, rule.desired, rule.existing)
            applied.append(rule)
    except (OSError, ValueError, KeyboardInterrupt):
        for rule in reversed(applied):
            try:
                if read_existing(rule.path) != rule.desired:
                    raise ValueError(f"文件已再次变化：{rule.path}")
                if rule.existing is None:
                    rule.path.unlink()
                else:
                    write_rule(rule.path, rule.existing, rule.desired)
            except (OSError, ValueError) as error:
                print(f"恢复失败：{error}", file=sys.stderr)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-home", type=Path, help="目标目录，默认使用 CODEX_HOME 或 ~/.codex")
    parser.add_argument("--dry-run", action="store_true", help="仅查看每个文件的安装计划")
    parser.add_argument("--replace", action="store_true", help="备份与仓库不同的目标文件后替换")
    args = parser.parse_args()

    try:
        configured_home = args.codex_home or os.environ.get("CODEX_HOME")
        home = (Path(configured_home) if configured_home else Path.home() / ".codex").expanduser().resolve()
        files = plan_install(home)
        changes = []
        conflicts = []
        print(f"Codex home：{home}")
        for rule in files:
            if rule.existing == rule.desired:
                status = "已一致"
            else:
                changes.append(rule)
                if rule.existing is None:
                    status = "待创建"
                elif args.replace:
                    status = "待备份并替换"
                else:
                    conflicts.append(rule)
                    status = "内容不同"
            print(f"{status}  {rule.path.relative_to(home)}")

        if args.dry_run:
            return 0
        if conflicts:
            print("安装已暂停。请先合并现有规则，或明确使用 --replace 备份并替换。", file=sys.stderr)
            return 1
        if changes:
            apply_plan(home, changes)
            print(f"已安装 {len(changes)} 个规则文件。")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"安装失败：{error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("安装已中断。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
