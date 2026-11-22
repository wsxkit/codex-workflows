#!/usr/bin/env python3
"""将本仓库的全局规则安装到 Codex home。"""

import argparse
from contextlib import contextmanager, ExitStack
import ctypes
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from typing import Optional, TYPE_CHECKING
from uuid import uuid4

if sys.platform == "win32" or TYPE_CHECKING:
    if __package__:
        from ._windows_acl import DaclSnapshot, copy_dacl, read_dacl
    else:
        from _windows_acl import DaclSnapshot, copy_dacl, read_dacl


SOURCE = Path(__file__).resolve().parents[1] / "global"
MODULE_REFERENCE = re.compile(r"^[ \t]*\|[^\r\n]*\|[ \t]*`([a-z0-9-]+-rules\.md)`[ \t]*\|[ \t]*\r?$", re.M)
COPYFILE_METADATA = (1 << 0) | (1 << 1) | (1 << 2)
COPYFILE_NOFOLLOW = (1 << 18) | (1 << 19)


@dataclass(frozen=True)
class FileSnapshot:
    content: bytes
    version: tuple[int, ...]
    dacl: Optional["DaclSnapshot"] = None

    def matches_moved(self, snapshot: Optional["FileSnapshot"]) -> bool:
        # 重命名、创建或删除硬链接可能更新 ctime。
        return (
            snapshot is not None
            and self.version[:-1] == snapshot.version[:-1]
            and self.content == snapshot.content
            and self.dacl == snapshot.dacl
        )


@dataclass(frozen=True)
class RuleFile:
    path: Path
    desired: bytes
    existing: Optional[FileSnapshot]

    def matches(self, snapshot: Optional[FileSnapshot]) -> bool:
        return (
            snapshot is not None
            and snapshot.content.replace(b"\r\n", b"\n") == self.desired.replace(b"\r\n", b"\n")
        )


@dataclass
class RuleBackup:
    path: Path
    snapshot: Optional[FileSnapshot] = None
    move_started: bool = False


@dataclass
class WriteAttempt:
    rule: RuleFile
    backup: Optional[RuleBackup] = None
    staged: Optional[FileSnapshot] = None
    published: Optional[FileSnapshot] = None


def file_version(info: os.stat_result) -> tuple[int, ...]:
    return (
        info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
        getattr(info, "st_flags", 0), info.st_size, info.st_mtime_ns, info.st_ctime_ns,
    )


def read_existing(path: Path) -> Optional[FileSnapshot]:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"规则路径须为普通文件：{path}")
    version = file_version(info)
    dacl = read_dacl(path) if sys.platform == "win32" else None
    content = path.read_bytes()
    if sys.platform == "win32" and read_dacl(path) != dacl:
        raise ValueError(f"文件权限在读取期间发生变化：{path}")
    if file_version(path.lstat()) != version:
        raise ValueError(f"文件在读取期间发生变化：{path}")
    return FileSnapshot(content, version, dacl)


def check_rule_directory(home: Path) -> None:
    rules = home / "rules"
    if home.resolve() != home or (home.exists() and not home.is_dir()):
        raise ValueError(f"Codex home 须为目录：{home}")
    if rules.is_symlink() or rules.resolve() != rules or (rules.exists() and not rules.is_dir()):
        raise ValueError(f"规则目录须为 Codex home 内的普通目录：{rules}")


def effective_entry(home: Path) -> tuple[Path, Optional[FileSnapshot]]:
    override = home / "AGENTS.override.md"
    existing = read_existing(override)
    if existing and existing.content.decode("utf-8", errors="replace").strip():
        return override, existing
    target = home / "AGENTS.md"
    return target, read_existing(target)


def plan_install(home: Path) -> list[RuleFile]:
    check_rule_directory(home)
    target, existing = effective_entry(home)
    template = (SOURCE / "AGENTS.template.md").read_bytes()
    modules = MODULE_REFERENCE.findall(template.decode("utf-8"))
    sources = {file.name: file for file in (SOURCE / "rules").glob("*-rules.md")}
    if not modules or len(modules) != len(set(modules)) or set(modules) != sources.keys():
        raise ValueError("全局模板引用的任务模块与仓库模块文件不一致。")

    files = []
    for module in modules:
        destination = home / "rules" / module
        files.append(RuleFile(destination, sources[module].read_bytes(), read_existing(destination)))
    files.append(RuleFile(target, template, existing))
    return files


def check_entry(home: Path, expected: Path) -> None:
    check_rule_directory(home)
    actual, _ = effective_entry(home)
    if actual != expected:
        raise ValueError("全局规则生效入口在安装期间发生变化，请重新预览。")


def check_snapshot(rule: RuleFile) -> None:
    if read_existing(rule.path) != rule.existing:
        raise ValueError(f"文件在安装期间发生变化：{rule.path}")


def copy_metadata(source: Path, destination: Path) -> None:
    if sys.platform == "win32":
        shutil.copystat(source, destination)
        copy_dacl(source, destination)
        return
    if sys.platform != "darwin":
        shutil.copystat(source, destination)
        return

    # 原件没有 ACL 时，copyfile 会保留新文件从父目录继承的 ACL。
    try:
        subprocess.run(["/bin/chmod", "-N", str(destination)], check=True, capture_output=True)
    except subprocess.CalledProcessError as error:
        raise OSError(f"无法清除新文件继承的访问控制：{destination}") from error

    # macOS 的 copyfile(3) 可在保留目的文件内容的同时复制 ACL 和扩展属性。
    copyfile = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True).copyfile
    copyfile.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint32)
    copyfile.restype = ctypes.c_int
    flags = COPYFILE_METADATA | COPYFILE_NOFOLLOW
    if copyfile(os.fsencode(source), os.fsencode(destination), None, flags) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"复制文件属性失败：{os.strerror(error)}", str(source))
    original = source.stat()
    copied = destination.stat()
    if (original.st_mode, original.st_uid, original.st_gid, original.st_flags) != (
        copied.st_mode, copied.st_uid, copied.st_gid, copied.st_flags
    ):
        raise ValueError(f"无法保留文件属性：{source}")


def write_candidate(path: Path, content: bytes, metadata: Optional[Path]) -> None:
    with path.open("xb") as file:
        if metadata is not None and sys.platform == "win32":
            # 先验证备份或恢复副本的访问权限，再通过已打开的句柄写入内容。
            copy_dacl(metadata, path)
        if file.write(content) != len(content):
            raise OSError(f"规则文件未写完整：{path}")
    if metadata is not None:
        copy_metadata(metadata, path)


@contextmanager
def staged_macos_new_rule(path: Path, content: bytes):
    # 只对文件生效的 ACL 必须从目标父目录直接继承。
    temporary = path.with_name(f".{path.name}.{uuid4().hex}")
    identity = None
    try:
        with ExitStack() as stack:
            # 创建后先记录文件身份，确保收到 Ctrl-C 时仍能安全清理。
            mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
            try:
                file = stack.enter_context(temporary.open("xb"))
                identity = os.fstat(file.fileno())
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, mask)
            if file.write(content) != len(content):
                raise OSError(f"规则文件未写完整：{temporary}")
        if not os.path.samestat(identity, temporary.lstat()):
            raise ValueError(f"候选文件在写入期间发生变化：{temporary}")
        yield temporary
    finally:
        try:
            if identity is not None and os.path.samestat(identity, temporary.lstat()):
                temporary.unlink()
        except FileNotFoundError:
            pass


@contextmanager
def staged_rule(path: Path, content: bytes, metadata: Optional[Path]):
    if sys.platform == "darwin" and metadata is None:
        with staged_macos_new_rule(path, content) as temporary:
            yield temporary
        return
    with tempfile.TemporaryDirectory(prefix=f".{path.name}.", dir=path.parent) as directory:
        temporary = Path(directory) / path.name
        write_candidate(temporary, content, metadata)
        yield temporary


def publish_new(temporary: Path, destination: Path) -> None:
    if sys.platform == "win32":
        temporary.rename(destination)
    else:
        os.link(temporary, destination)


def publish_replacement(
    temporary: Path, destination: Path, backup: RuleBackup, expected: FileSnapshot, *, operation: str
) -> None:
    # 移走实际占据目标路径的文件，再独占发布。并发保存的版本仍保留在原路径或备份中。
    if os.path.lexists(backup.path):
        raise FileExistsError(f"备份路径已存在：{backup.path}")
    backup.move_started = True
    destination.rename(backup.path)
    backup.snapshot = read_existing(backup.path)
    if not expected.matches_moved(backup.snapshot):
        raise ValueError(f"文件在{operation}期间发生变化：{destination}。移出的文件保存在 {backup.path}。")
    publish_new(temporary, destination)


def write_rule(attempt: WriteAttempt) -> None:
    rule = attempt.rule
    backup = attempt.backup
    check_snapshot(rule)
    with staged_rule(rule.path, rule.desired, rule.path if backup is not None else None) as temporary:
        # 先登记写好的候选文件，发布完成后立即中断也能回滚。
        attempt.staged = read_existing(temporary)
        if attempt.staged is None or not attempt.staged.version[1] or attempt.staged.content != rule.desired:
            raise OSError(f"无法确认候选文件身份：{temporary}")
        check_snapshot(rule)
        if backup is not None and rule.existing is not None:
            publish_replacement(temporary, rule.path, backup, rule.existing, operation="安装")
        else:
            publish_new(temporary, rule.path)
    attempt.published = current_installation(attempt)
    if attempt.published is None:
        raise ValueError(f"发布后无法确认规则文件：{rule.path}")


def current_installation(attempt: WriteAttempt) -> Optional[FileSnapshot]:
    path = attempt.rule.path
    current = read_existing(path)
    staged = attempt.staged
    if current is None or current == attempt.rule.existing:
        return None
    if staged is None or current.version[:2] != staged.version[:2]:
        raise ValueError(f"无法确认文件仍为本次安装所写入：{path}")
    if attempt.published is not None:
        unchanged = current == attempt.published
    else:
        unchanged = staged.matches_moved(current)
    if not unchanged:
        raise ValueError(f"文件已再次变化：{path}")
    return current


def restore_replacement(attempt: WriteAttempt, backup: RuleBackup) -> None:
    if not backup.move_started:
        return
    path = attempt.rule.path
    saved = read_existing(backup.path)
    if backup.snapshot is not None and saved != backup.snapshot:
        raise ValueError(f"规则备份在安装期间发生变化：{backup.path}")
    # 中断可能发生在移动旧文件之后、读取备份快照之前。
    if saved is None:
        return
    current = current_installation(attempt)
    if current is None and attempt.published is not None:
        return
    with staged_rule(path, saved.content, backup.path) as temporary:
        if read_existing(backup.path) != saved:
            raise ValueError(f"规则备份在恢复期间发生变化：{backup.path}")
        if current is None:
            publish_new(temporary, path)
            return
        if read_existing(path) != current:
            raise ValueError(f"文件在恢复期间发生变化：{path}")

        displaced = RuleBackup(backup.path.with_name(f".{path.name}.rollback"))
        try:
            publish_replacement(temporary, path, displaced, current, operation="恢复")
        except (OSError, ValueError, RuntimeError, KeyboardInterrupt):
            if displaced.move_started and os.path.lexists(displaced.path) and not os.path.lexists(path):
                try:
                    if read_existing(displaced.path) is not None:
                        publish_new(displaced.path, path)
                except (OSError, ValueError, RuntimeError) as error:
                    print(f"恢复失败：{error}。移出的文件保存在 {displaced.path}。", file=sys.stderr)
            raise


def rollback_rule(attempt: WriteAttempt) -> None:
    if attempt.staged is None:
        return
    if attempt.backup is not None:
        restore_replacement(attempt, attempt.backup)
        return
    current = current_installation(attempt)
    if current is None:
        return
    path = attempt.rule.path
    if read_existing(path) != current:
        raise ValueError(f"文件在恢复期间发生变化：{path}")
    path.unlink()


def apply_plan(home: Path, files: list[RuleFile], changes: list[RuleFile]) -> None:
    entry = files[-1].path
    check_entry(home, entry)
    attempts = [WriteAttempt(rule) for rule in changes]
    for rule in files:
        check_snapshot(rule)
    if changes:
        (home / "rules").mkdir(parents=True, exist_ok=True)

    backup_roots: dict[Path, Path] = {}
    for attempt in attempts:
        rule = attempt.rule
        if rule.existing is None:
            continue
        # 规则目录可独立挂载。备份需要与原文件位于同一文件系统，才能直接重命名。
        parent = rule.path.parent if rule.path.parent.stat().st_dev != home.stat().st_dev else home
        if parent not in backup_roots:
            backup_roots[parent] = Path(tempfile.mkdtemp(prefix="codex-workflows-backup-", dir=parent))
            print(f"备份目录：{backup_roots[parent]}", flush=True)
        destination = backup_roots[parent] / rule.path.relative_to(parent)
        destination.parent.mkdir(parents=True, exist_ok=True)
        attempt.backup = RuleBackup(destination)

    try:
        for attempt in attempts:
            check_entry(home, entry)
            write_rule(attempt)
        for attempt in attempts:
            backup = attempt.backup
            if backup is not None and read_existing(backup.path) != backup.snapshot:
                raise ValueError(f"规则备份在安装期间发生变化：{backup.path}")
        for rule in files:
            current = read_existing(rule.path)
            if not rule.matches(current):
                raise ValueError(f"安装后无法确认规则内容：{rule.path}")
        check_entry(home, entry)
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt):
        for attempt in reversed(attempts):
            try:
                check_rule_directory(home)
                rollback_rule(attempt)
            except (OSError, ValueError, RuntimeError) as error:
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
            if rule.matches(rule.existing):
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
        apply_plan(home, files, changes)
        if changes:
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
