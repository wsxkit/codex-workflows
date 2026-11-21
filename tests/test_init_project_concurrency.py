from contextlib import contextmanager
import errno
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import init_project


class InitProjectConcurrencyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name).resolve()
        self.project = self.workspace / "project"

    def test_replaced_destination_is_detected_before_next_write(self):
        moved = self.workspace / "moved"
        unrelated = self.workspace / "unrelated"
        unrelated.mkdir()
        (unrelated / "existing.txt").write_bytes(b"keep")
        open_path = Path.open

        @contextmanager
        def write_then_move(path, mode, *args, **kwargs):
            with open_path(path, mode, *args, **kwargs) as output:
                yield output
            self.project.rename(moved)
            unrelated.rename(self.project)

        def open_with_move(path, mode="r", *args, **kwargs):
            if path == self.project / "AGENTS.md" and mode == "xb":
                return write_then_move(path, mode, *args, **kwargs)
            return open_path(path, mode, *args, **kwargs)

        files = [(Path("AGENTS.md"), b"project rules"), (Path(".editorconfig"), b"config")]
        with patch.object(Path, "open", open_with_move):
            with self.assertRaisesRegex(OSError, "初始化路径已变化"):
                init_project.create_project(self.project, files)

        self.assertEqual((moved / "AGENTS.md").read_bytes(), b"project rules")
        self.assertEqual((self.project / "existing.txt").read_bytes(), b"keep")
        self.assertFalse((self.project / ".editorconfig").exists())

    def test_replacement_during_open_is_detected_before_writing_content(self):
        moved = self.workspace / "moved"
        unrelated = self.workspace / "unrelated"
        unrelated.mkdir()
        (unrelated / "existing.txt").write_bytes(b"keep")
        agents = self.project / "AGENTS.md"
        open_path = Path.open

        def move_then_open(path, mode="r", *args, **kwargs):
            if path == agents and mode == "xb":
                self.project.rename(moved)
                unrelated.rename(self.project)
            return open_path(path, mode, *args, **kwargs)

        with patch.object(Path, "open", move_then_open):
            with self.assertRaisesRegex(OSError, "初始化路径已变化"):
                init_project.create_project(self.project, [(Path("AGENTS.md"), b"project rules")])

        self.assertEqual((self.project / "existing.txt").read_bytes(), b"keep")
        if agents.exists():
            self.assertEqual(agents.read_bytes(), b"")

    def test_substituted_child_directory_symlink_is_not_followed(self):
        outside = self.workspace / "outside"
        outside.mkdir()
        probe = self.workspace / "symlink-probe"
        try:
            probe.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"无法创建目录符号链接 ({error})")
        probe.unlink()

        child = self.project / "apps"
        make_directory = Path.mkdir

        def mkdir_then_link(path, *args, **kwargs):
            make_directory(path, *args, **kwargs)
            if path == child:
                path.rmdir()
                path.symlink_to(outside, target_is_directory=True)

        with patch.object(Path, "mkdir", mkdir_then_link):
            with self.assertRaisesRegex(OSError, "初始化目录已变化"):
                init_project.create_project(self.project, [(Path("apps/web/AGENTS.md"), b"web rules")])

        self.assertTrue(child.is_symlink())
        self.assertFalse((outside / "web").exists())

    def test_rollback_preserves_in_place_edit_after_reading_file(self):
        agents = self.project / "AGENTS.md"
        config = self.project / ".editorconfig"
        edited = b"independent in-place edit"
        open_path = Path.open
        read_path = Path.read_bytes

        def fail_to_open_config(path, mode="r", *args, **kwargs):
            if path == config and mode == "xb":
                raise OSError(errno.ENOSPC, "simulated write failure")
            return open_path(path, mode, *args, **kwargs)

        def read_then_edit(path):
            content = read_path(path)
            if path == agents:
                identity = path.stat().st_ino
                path.write_bytes(edited)
                self.assertEqual(path.stat().st_ino, identity)
            return content

        files = [(Path("AGENTS.md"), b"project rules"), (Path(".editorconfig"), b"config")]
        with patch.object(Path, "open", fail_to_open_config), patch.object(Path, "read_bytes", read_then_edit):
            with self.assertRaisesRegex(OSError, "未能清理"):
                init_project.create_project(self.project, files)

        self.assertEqual(agents.read_bytes(), edited)
        self.assertFalse(config.exists())

    def test_rollback_preserves_metadata_changed_before_cleanup(self):
        agents = self.project / "AGENTS.md"
        config = self.project / ".editorconfig"
        modified_time = 1_700_000_000_000_000_000
        open_path = Path.open

        def change_metadata_then_fail(path, mode="r", *args, **kwargs):
            if path == config and mode == "xb":
                original = agents.stat()
                os.utime(agents, ns=(original.st_atime_ns, modified_time))
                raise OSError(errno.ENOSPC, "simulated write failure")
            return open_path(path, mode, *args, **kwargs)

        files = [(Path("AGENTS.md"), b"project rules"), (Path(".editorconfig"), b"config")]
        with patch.object(Path, "open", change_metadata_then_fail):
            with self.assertRaisesRegex(OSError, "未能清理"):
                init_project.create_project(self.project, files)

        self.assertEqual(agents.read_bytes(), b"project rules")
        self.assertEqual(agents.stat().st_mtime_ns, modified_time)
        self.assertFalse(config.exists())

    def test_final_check_preserves_file_edited_during_later_write(self):
        agents = self.project / "AGENTS.md"
        config = self.project / ".editorconfig"
        edited = b"independent in-place edit"
        open_path = Path.open

        @contextmanager
        def write_then_edit(path, mode, *args, **kwargs):
            with open_path(path, mode, *args, **kwargs) as output:
                yield output
                agents.write_bytes(edited)

        def open_with_edit(path, mode="r", *args, **kwargs):
            if path == config and mode == "xb":
                return write_then_edit(path, mode, *args, **kwargs)
            return open_path(path, mode, *args, **kwargs)

        files = [(Path("AGENTS.md"), b"project rules"), (Path(".editorconfig"), b"config")]
        with patch.object(Path, "open", open_with_edit):
            with self.assertRaisesRegex(OSError, "初始化文件在写入后发生变化"):
                init_project.create_project(self.project, files)

        self.assertEqual(agents.read_bytes(), edited)
        self.assertFalse(config.exists())

    def test_typical_nested_project_still_initializes(self):
        files = init_project.read_template("typescript-monorepo", self.project.name)
        init_project.create_project(self.project, files)

        self.assertTrue((self.project / "apps/web/AGENTS.md").is_file())
        for path, content in files:
            with self.subTest(path=path):
                self.assertEqual((self.project / path).read_bytes(), content)
