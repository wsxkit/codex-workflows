from contextlib import redirect_stderr, redirect_stdout
import errno
import io
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import init_project, install_global


class RuleScriptsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name).resolve()
        self.home = self.workspace / "codex"

    def test_project_rollback_preserves_an_independently_replaced_file(self):
        project = self.workspace / "project"
        agents = project / "AGENTS.md"
        config = project / ".editorconfig"
        replacement = self.workspace / "edited.md"
        replacement.write_bytes(b"independent edit")
        original_open = Path.open

        def fail_after_file_replaced(path, mode="r", *args, **kwargs):
            if path == config and mode == "xb":
                replacement.replace(agents)
                raise OSError(errno.ENOSPC, "simulated write failure")
            return original_open(path, mode, *args, **kwargs)

        files = [(Path("AGENTS.md"), b"template"), (Path(".editorconfig"), b"config")]
        with patch.object(Path, "open", fail_after_file_replaced):
            with self.assertRaisesRegex(OSError, "未能清理"):
                init_project.create_project(project, files)

        self.assertEqual(agents.read_bytes(), b"independent edit")
        self.assertFalse(config.exists())

    def test_new_override_invalidates_plan_before_writing(self):
        self.home.mkdir()
        agents = self.home / "AGENTS.md"
        agents.write_bytes(b"local rules")
        files = install_global.plan_install(self.home)
        override = self.home / "AGENTS.override.md"
        override.write_bytes(b"new override")

        with self.assertRaisesRegex(ValueError, "生效入口在安装期间发生变化"):
            install_global.apply_plan(self.home, files, files)

        self.assertEqual(agents.read_bytes(), b"local rules")
        self.assertEqual(override.read_bytes(), b"new override")
        self.assertCountEqual(self.home.iterdir(), [agents, override])

    def test_new_override_during_install_rolls_back_earlier_writes(self):
        files = install_global.plan_install(self.home)
        override = self.home / "AGENTS.override.md"
        original_write = install_global.write_rule

        def write_then_add_override(attempt):
            original_write(attempt)
            override.write_bytes(b"new override")

        with patch.object(install_global, "write_rule", side_effect=write_then_add_override) as write:
            with self.assertRaisesRegex(ValueError, "生效入口在安装期间发生变化"):
                install_global.apply_plan(self.home, files, files)

        self.assertEqual(write.call_count, 1)
        self.assertEqual(override.read_bytes(), b"new override")
        self.assertTrue(all(not rule.path.exists() for rule in files))

    def test_interrupt_after_replacement_restores_rule_from_backup(self):
        self.home.mkdir()
        agents = self.home / "AGENTS.md"
        agents.write_bytes(b"local rules")
        files = install_global.plan_install(self.home)
        original_replace = Path.replace
        interrupted = False

        def replace_then_interrupt(path, target):
            nonlocal interrupted
            result = original_replace(path, target)
            if target == agents and not interrupted:
                interrupted = True
                raise KeyboardInterrupt
            return result

        with redirect_stdout(io.StringIO()), patch.object(Path, "replace", replace_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                install_global.apply_plan(self.home, files, files)

        self.assertTrue(interrupted)
        self.assertEqual(agents.read_bytes(), b"local rules")
        backup, = self.home.glob("codex-workflows-backup-*")
        self.assertEqual((backup / "AGENTS.md").read_bytes(), b"local rules")
        self.assertTrue(all(not rule.path.exists() for rule in files if rule.path != agents))

    def test_interrupt_after_first_publication_leaves_no_empty_entry(self):
        files = install_global.plan_install(self.home)
        entry = files[-1].path
        publish = install_global.publish_new

        def publish_then_interrupt(temporary, destination):
            publish(temporary, destination)
            if destination == entry:
                raise KeyboardInterrupt

        with patch.object(install_global, "publish_new", side_effect=publish_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                install_global.apply_plan(self.home, files, files)

        self.assertTrue(all(not rule.path.exists() for rule in files))
        retry = install_global.plan_install(self.home)
        install_global.apply_plan(self.home, retry, retry)
        self.assertEqual(entry.read_bytes(), files[-1].desired)

    def test_interrupt_opening_first_entry_does_not_publish_empty_file(self):
        files = install_global.plan_install(self.home)
        entry = files[-1].path
        original_open = Path.open

        def open_then_interrupt(path, mode="r", *args, **kwargs):
            if path.name == entry.name and mode == "xb":
                with original_open(path, mode, *args, **kwargs):
                    raise KeyboardInterrupt
            return original_open(path, mode, *args, **kwargs)

        with patch.object(Path, "open", open_then_interrupt), self.assertRaises(KeyboardInterrupt):
            install_global.apply_plan(self.home, files, files)

        self.assertTrue(all(not rule.path.exists() for rule in files))

    def test_first_install_does_not_overwrite_concurrently_created_file(self):
        files = install_global.plan_install(self.home)
        entry = files[-1].path
        personal = b"concurrent personal rules"
        publish = install_global.publish_new

        def create_before_publish(temporary, destination):
            if destination == entry:
                destination.write_bytes(personal)
            publish(temporary, destination)

        with patch.object(install_global, "publish_new", side_effect=create_before_publish):
            with redirect_stderr(io.StringIO()), self.assertRaises(FileExistsError):
                install_global.apply_plan(self.home, files, files)

        self.assertEqual(entry.read_bytes(), personal)
        self.assertTrue(all(not rule.path.exists() for rule in files[:-1]))

    @unittest.skipIf(sys.platform == "win32", "requires POSIX mode bits")
    def test_rollback_preserves_permissions_edited_after_replacement(self):
        (self.home / "rules").mkdir(parents=True)
        module = self.home / "rules/ai-coding-agent-rules.md"
        module.write_bytes(b"old rules")
        module.chmod(0o644)
        files = install_global.plan_install(self.home)
        original_write = install_global.write_rule
        override = self.home / "AGENTS.override.md"

        def write_then_edit_permissions(attempt):
            original_write(attempt)
            if attempt.rule.path == module:
                module.chmod(0o600)
                override.write_bytes(b"concurrent override")

        with patch.object(install_global, "write_rule", side_effect=write_then_edit_permissions):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
                with self.assertRaisesRegex(ValueError, "生效入口在安装期间发生变化"):
                    install_global.apply_plan(self.home, files, files)

        self.assertIn("文件已再次变化", errors.getvalue())
        self.assertEqual(stat.S_IMODE(module.stat().st_mode), 0o600)
        module_rule = next(rule for rule in files if rule.path == module)
        self.assertEqual(module.read_bytes(), module_rule.desired)
        self.assertEqual(override.read_bytes(), b"concurrent override")
        backup, = self.home.glob("codex-workflows-backup-*/rules/ai-coding-agent-rules.md")
        self.assertEqual(backup.read_bytes(), b"old rules")

    def test_rollback_refuses_an_independently_modified_backup(self):
        self.home.mkdir()
        entry = self.home / "AGENTS.md"
        entry.write_bytes(b"old rules")
        files = install_global.plan_install(self.home)
        original_write = install_global.write_rule

        def write_then_edit_backup(attempt):
            original_write(attempt)
            if attempt.rule.path == entry:
                backup, = self.home.glob("codex-workflows-backup-*/AGENTS.md")
                backup.write_bytes(b"independent backup edit")
                raise KeyboardInterrupt

        with patch.object(install_global, "write_rule", side_effect=write_then_edit_backup):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(KeyboardInterrupt):
                    install_global.apply_plan(self.home, files, files)

        self.assertIn("规则备份在安装期间发生变化", errors.getvalue())
        self.assertEqual(entry.read_bytes(), files[-1].desired)
        backup, = self.home.glob("codex-workflows-backup-*/AGENTS.md")
        self.assertEqual(backup.read_bytes(), b"independent backup edit")
        self.assertTrue(all(not rule.path.exists() for rule in files[:-1]))

    def test_windows_backup_acl_failure_prevents_writing_personal_content(self):
        source = self.workspace / "source.md"
        destination = self.workspace / "backup.md"
        source.write_bytes(b"personal rules")

        def refuse_dacl(metadata, path):
            self.assertEqual(metadata, source)
            self.assertEqual(path.read_bytes(), b"")
            raise OSError("DACL verification failed")

        with patch.object(install_global.sys, "platform", "win32"):
            with patch.object(install_global, "copy_dacl", side_effect=refuse_dacl, create=True):
                with self.assertRaisesRegex(OSError, "DACL verification failed"):
                    install_global.write_candidate(destination, b"personal rules", source)

        self.assertEqual(destination.read_bytes(), b"")
        self.assertEqual(source.read_bytes(), b"personal rules")

    def test_install_treats_crlf_as_equivalent_and_backs_up_exact_bytes(self):
        files = install_global.plan_install(self.home)
        install_global.apply_plan(self.home, files, files)
        crlf = {rule.path: rule.desired.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n") for rule in files}
        for path, content in crlf.items():
            path.write_bytes(content)
        args = ["install_global.py", "--codex-home", str(self.home)]

        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(install_global.main(), 0)
        self.assertEqual(output.getvalue().count("已一致"), len(files))
        self.assertFalse(list(self.home.glob("codex-workflows-backup-*")))
        self.assertEqual({path: path.read_bytes() for path in crlf}, crlf)

        entry = files[-1].path
        personal = b"personal instructions\r\n"
        entry.write_bytes(personal)
        with patch.object(sys, "argv", [*args, "--replace"]), redirect_stdout(io.StringIO()):
            self.assertEqual(install_global.main(), 0)

        backup, = self.home.glob("codex-workflows-backup-*/AGENTS.md")
        self.assertEqual(backup.read_bytes(), personal)
        self.assertEqual(entry.read_bytes(), files[-1].desired)
        self.assertTrue(all(path.read_bytes() == content for path, content in crlf.items() if path != entry))

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS file metadata")
    def test_macos_replacement_and_backup_preserve_access_metadata(self):
        self.home.mkdir()
        agents = self.home / "AGENTS.md"
        agents.write_bytes(b"local rules")
        attribute = "org.codex-workflows.test"
        subprocess.run(["/usr/bin/xattr", "-w", attribute, "test value", str(agents)], check=True)
        subprocess.run(["/bin/chmod", "+a", "nobody deny read", str(agents)], check=True)
        agents.chmod(0o400)
        files = install_global.plan_install(self.home)

        with redirect_stdout(io.StringIO()):
            install_global.apply_plan(self.home, files, files)

        backup, = self.home.glob("codex-workflows-backup-*/AGENTS.md")
        self.assertEqual(backup.read_bytes(), b"local rules")
        self.assertEqual(agents.read_bytes(), files[-1].desired)
        for path in (backup, agents):
            with self.subTest(path=path):
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o400)
                acl = subprocess.check_output(["/bin/ls", "-le", str(path)])
                self.assertRegex(acl, rb"\bdeny(?:[ ,]+)read\b")
                value = subprocess.check_output(["/usr/bin/xattr", "-p", attribute, str(path)])
                self.assertEqual(value.strip(), b"test value")

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS file metadata")
    def test_macos_replacement_and_backup_exclude_extra_inherited_acl(self):
        self.home.mkdir()
        agents = self.home / "AGENTS.md"
        agents.write_bytes(b"local rules")
        agents.chmod(0o400)
        subprocess.run(["/bin/chmod", "+a", "user:nobody allow read,file_inherit,directory_inherit",
                        str(self.home)], check=True)

        def acl_entries(path):
            return subprocess.check_output(["/bin/ls", "-led", str(path)]).splitlines()[1:]

        original_acl = acl_entries(agents)
        self.assertEqual(original_acl, [])
        probe = self.home / "inheritance-probe"
        probe.touch()
        self.assertTrue(acl_entries(probe))
        probe.unlink()
        files = install_global.plan_install(self.home)
        with redirect_stdout(io.StringIO()):
            install_global.apply_plan(self.home, files, files)

        backup, = self.home.glob("codex-workflows-backup-*/AGENTS.md")
        self.assertEqual(acl_entries(agents), original_acl)
        self.assertEqual(acl_entries(backup), original_acl)

    def test_plan_accepts_spaced_module_rows_and_rejects_missing_module(self):
        source = self.workspace / "global"
        rules = source / "rules"
        rules.mkdir(parents=True)
        template = (
            b"| Task | Module |\r\n"
            b"| --- | --- |\r\n"
            b"  | Implement |   `one-rules.md`    |  \r\n"
            b"| Test |\t`two-rules.md` | \r\n"
        )
        (source / "AGENTS.template.md").write_bytes(template)
        (rules / "one-rules.md").write_bytes(b"implementation")
        (rules / "two-rules.md").write_bytes(b"testing")

        with patch.object(install_global, "SOURCE", source):
            files = install_global.plan_install(self.home)
            self.assertEqual(
                [(rule.path.relative_to(self.home), rule.desired) for rule in files],
                [
                    (Path("rules/one-rules.md"), b"implementation"),
                    (Path("rules/two-rules.md"), b"testing"),
                    (Path("AGENTS.md"), template),
                ],
            )
            (rules / "two-rules.md").unlink()
            with self.assertRaisesRegex(ValueError, "任务模块与仓库模块文件不一致"):
                install_global.plan_install(self.home)

        self.assertFalse(self.home.exists())
