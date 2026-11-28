from contextlib import nullcontext
import ctypes
from ctypes import wintypes
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import _windows_acl, install_global


class DaclVerificationTests(unittest.TestCase):
    def test_copy_refuses_permissions_changed_by_inheritance(self):
        source = Path("source.md")
        destination = Path("destination.md")
        original = _windows_acl.DaclSnapshot(b"owner", 0x0404, (2, b"original ACEs"))
        existing = _windows_acl.DaclSnapshot(b"owner", 0x0404, (2, b"inherited ACEs"))

        with patch.object(_windows_acl, "_read_dacl", return_value=nullcontext((original, 1))):
            with patch.object(_windows_acl, "read_dacl", side_effect=(existing, existing)):
                with patch.object(_windows_acl, "_set_dacl") as set_dacl:
                    with self.assertRaisesRegex(ValueError, "无法保留 Windows 文件的 DACL"):
                        _windows_acl.copy_dacl(source, destination)
        set_dacl.assert_called_once_with(destination, 1, original.control)


@unittest.skipUnless(sys.platform == "win32", "requires Windows file ACLs")
class WindowsDaclTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name).resolve()

    def new_acl(self, owner=None, *, inheritance=0):
        acl_revision = 2
        acl = ctypes.create_string_buffer(128)
        initialize = _windows_acl._advapi.InitializeAcl
        initialize.argtypes = (ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD)
        initialize.restype = wintypes.BOOL
        if not initialize(acl, ctypes.sizeof(acl), acl_revision):
            raise ctypes.WinError(ctypes.get_last_error())

        if owner is not None:
            file_all_access = 0x001F01FF
            add_owner = _windows_acl._advapi.AddAccessAllowedAceEx
            add_owner.argtypes = (ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
            add_owner.restype = wintypes.BOOL
            if not add_owner(acl, acl_revision, inheritance, file_all_access, ctypes.create_string_buffer(owner)):
                raise ctypes.WinError(ctypes.get_last_error())
        return acl

    def test_replacement_and_backup_preserve_explicit_access_control(self):
        home = self.workspace / "项目规则"
        home.mkdir()
        entry = home / "AGENTS.md"
        original_bytes = b"personal instructions\n"
        entry.write_bytes(original_bytes)
        original = _windows_acl.read_dacl(entry)
        acl = self.new_acl(original.owner)
        _windows_acl._set_dacl(entry, ctypes.addressof(acl), _windows_acl._DACL_PROTECTED)
        expected = _windows_acl.read_dacl(entry)
        self.assertTrue(expected.control & _windows_acl._DACL_PROTECTED)
        self.assertNotEqual(expected, original)

        files = install_global.plan_install(home)
        install_global.apply_plan(home, files, files)

        backup, = home.glob("codex-workflows-backup-*/AGENTS.md")
        self.assertEqual(backup.read_bytes(), original_bytes)
        self.assertEqual(entry.read_bytes(), files[-1].desired)
        self.assertEqual(_windows_acl.read_dacl(backup), expected)
        self.assertEqual(_windows_acl.read_dacl(entry), expected)

    def test_cli_replace_and_restore_preserve_inherited_access_control(self):
        home = self.workspace / "项目规则"
        home.mkdir()
        # 对文件和目录只继承所有者的访问权限，与 Python 3.13 临时目录的默认 DACL 不同。
        inherit_files_and_directories = 0x03
        acl = self.new_acl(_windows_acl.read_dacl(home).owner, inheritance=inherit_files_and_directories)
        _windows_acl._set_dacl(home, ctypes.addressof(acl), _windows_acl._DACL_PROTECTED)
        (home / "rules").mkdir()

        originals = {
            home / "AGENTS.md": b"personal instructions\r\n",
            home / "rules/ai-coding-agent-rules.md": b"personal module\r\n",
        }
        expected = {}
        for path, content in originals.items():
            path.write_bytes(content)
            expected[path] = _windows_acl.read_dacl(path)
            self.assertFalse(expected[path].control & _windows_acl._DACL_PROTECTED)

        files = install_global.plan_install(home)
        script = Path(install_global.__file__)
        cli = [sys.executable, "-X", "utf8", "-B", script, "--codex-home", home]
        result = subprocess.run([*cli, "--replace"], capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        backup, = home.glob("codex-workflows-backup-*")
        for rule in files:
            self.assertEqual(rule.path.read_bytes(), rule.desired)
        for path, content in originals.items():
            archived = backup / path.relative_to(home)
            self.assertEqual(archived.read_bytes(), content)
            self.assertEqual(_windows_acl.read_dacl(archived), expected[path])
            self.assertEqual(_windows_acl.read_dacl(path), expected[path])

        result = subprocess.run([*cli, "--restore", backup], capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for rule in files:
            self.assertEqual(rule.path.read_bytes(), originals.get(rule.path, rule.desired))
        for path, dacl in expected.items():
            self.assertEqual(_windows_acl.read_dacl(path), dacl)

    def test_failed_replacement_cleans_up_read_only_candidate(self):
        entry = self.workspace / "AGENTS.md"
        entry.write_bytes(b"original")
        entry.chmod(stat.S_IREAD)
        files = install_global.plan_install(self.workspace)
        original = files[-1].existing

        with patch.object(install_global, "publish_replacement", side_effect=PermissionError("rename failed")):
            with self.assertRaisesRegex(PermissionError, "rename failed"):
                install_global.apply_plan(self.workspace, files, [files[-1]])

        self.assertEqual(install_global.read_existing(entry), original)
        self.assertFalse(list(self.workspace.glob(".AGENTS.md.*")))

    def test_copy_dacl_distinguishes_null_and_empty(self):
        source = self.workspace / "来源.txt"
        destination = self.workspace / "备份.txt"
        source.touch()
        destination.touch()
        empty_acl = self.new_acl()
        with _windows_acl._read_dacl(source) as (original_source, source_acl):
            with _windows_acl._read_dacl(destination) as (original_destination, destination_acl):
                for address, entries in ((None, None), (ctypes.addressof(empty_acl), (2, b""))):
                    with self.subTest(entries=entries):
                        try:
                            _windows_acl._set_dacl(source, address, _windows_acl._DACL_PROTECTED)
                            expected = _windows_acl.read_dacl(source)
                            self.assertTrue(expected.entries == entries, "Windows changed the fixture's DACL kind")
                            _windows_acl.copy_dacl(source, destination)
                            self.assertEqual(_windows_acl.read_dacl(destination), expected)
                        finally:
                            _windows_acl._set_dacl(source, source_acl, original_source.control)
                            _windows_acl._set_dacl(destination, destination_acl, original_destination.control)
