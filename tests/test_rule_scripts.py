from contextlib import redirect_stdout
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
