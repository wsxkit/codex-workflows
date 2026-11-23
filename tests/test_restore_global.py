from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import install_global


REPOSITORY = Path(__file__).resolve().parents[1]
INSTALL_GLOBAL = REPOSITORY / "scripts" / "install_global.py"
MODULE = Path("rules/ai-coding-agent-rules.md")
CREATED_MODULE = Path("rules/testing-validation-rules.md")


def snapshot(directory):
    entries = {}
    for path in directory.rglob("*"):
        info = path.stat()
        contents = path.read_bytes() if path.is_file() else None
        entries[path.relative_to(directory)] = (
            contents, info.st_mode, info.st_ino, info.st_mtime_ns, info.st_ctime_ns
        )
    return entries


class RestoreGlobalTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.home = Path(workspace.name) / "Codex 配置"
        (self.home / "rules").mkdir(parents=True)

    def run_install(self, *options):
        return subprocess.run(
            [sys.executable, str(INSTALL_GLOBAL), "--codex-home", str(self.home), *map(str, options)],
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            encoding="utf-8",
        )

    def replace(self, originals):
        for path, content in originals.items():
            (self.home / path).write_bytes(content)
        result = self.run_install("--replace")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        backup, = self.home.glob("codex-workflows-backup-*")
        return backup

    def test_previews_and_restores_backed_up_files_only(self):
        originals = {
            Path("AGENTS.md"): b"personal instructions\r\n",
            MODULE: b"module with CRLF\r\nand no final newline",
        }
        backup = self.replace(originals)
        self.assertTrue((backup / "manifest.json").is_file())
        backup_before = snapshot(backup)
        installed = {path: (self.home / path).read_bytes() for path in originals}
        created = (self.home / CREATED_MODULE).read_bytes()
        (self.home / "unrelated.txt").write_bytes(b"keep")
        before = snapshot(self.home)

        preview = self.run_install("--restore", backup, "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        self.assertIn("待恢复", preview.stdout)
        for path in originals:
            self.assertIn(path.as_posix(), preview.stdout.replace("\\", "/"))
        self.assertNotIn(CREATED_MODULE.as_posix(), preview.stdout.replace("\\", "/"))
        self.assertEqual(snapshot(self.home), before)

        result = self.run_install("--restore", backup)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(snapshot(backup), backup_before)
        restore_backup, = (path for path in self.home.glob("codex-workflows-backup-*") if path != backup)
        for path, content in originals.items():
            with self.subTest(path=path):
                self.assertEqual((self.home / path).read_bytes(), content)
                self.assertEqual((restore_backup / path).read_bytes(), installed[path])
        self.assertEqual((self.home / CREATED_MODULE).read_bytes(), created)
        self.assertEqual((self.home / "unrelated.txt").read_bytes(), b"keep")

    def test_edited_target_aborts_entire_restore(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules", MODULE: b"personal module"})
        (self.home / MODULE).write_bytes(b"edited after installation")
        before = snapshot(self.home)

        for flags in (("--dry-run",), ()):
            with self.subTest(dry_run=bool(flags)):
                result = self.run_install("--restore", backup, *flags)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                output = (result.stdout + result.stderr).replace("\\", "/")
                self.assertIn("冲突", output)
                self.assertIn(MODULE.as_posix(), output)
                self.assertEqual(snapshot(self.home), before)

    def test_deleted_target_is_preserved_as_conflict(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules"})
        (self.home / "AGENTS.md").unlink()
        before = snapshot(self.home)

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("冲突", result.stdout + result.stderr)
        self.assertIn("AGENTS.md", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)

    @unittest.skipIf(sys.platform == "win32", "requires POSIX mode bits")
    def test_changed_permissions_conflict_even_with_unchanged_content(self):
        relative = Path("AGENTS.md")
        backup = self.replace({relative: b"personal rules"})
        target = self.home / relative
        target.chmod(stat.S_IMODE(target.stat().st_mode) ^ stat.S_IXUSR)
        before = snapshot(self.home)

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("恢复冲突", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_modified_archive_is_preserved_as_conflict(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules"})
        (backup / "AGENTS.md").write_bytes(b"modified archive")
        before = snapshot(self.home)

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("AGENTS.md", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_restores_backed_up_override_and_leaves_inactive_entry(self):
        override = Path("AGENTS.override.md")
        entry = self.home / "AGENTS.md"
        entry.write_bytes(b"plain instructions")
        backup = self.replace({override: b"active personal instructions"})
        self.assertTrue((backup / override).is_file())

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.home / override).read_bytes(), b"active personal instructions")
        self.assertEqual(entry.read_bytes(), b"plain instructions")

    def test_new_override_conflicts_with_restoring_plain_entry(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules"})
        (self.home / "AGENTS.override.md").write_bytes(b"new active instructions")
        before = snapshot(self.home)

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("恢复冲突", result.stdout + result.stderr)
        self.assertIn("AGENTS.md", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_restore_preserves_concurrent_save_after_preflight(self):
        original = b"personal rules\r\n"
        saved = b"saved during restore"
        backup = self.replace({Path("AGENTS.md"): original})
        home = self.home.resolve()
        entry = home / "AGENTS.md"
        original_rename = Path.rename
        saved_during_restore = False

        def save_before_move(path, target):
            nonlocal saved_during_restore
            if path == entry:
                entry.write_bytes(saved)
                saved_during_restore = True
            return original_rename(path, target)

        with patch.object(Path, "rename", save_before_move), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "文件在恢复期间发生变化"):
                install_global.restore_backup(home, backup, dry_run=False)

        self.assertTrue(saved_during_restore)
        self.assertEqual(entry.read_bytes(), saved)
        self.assertEqual((backup / "AGENTS.md").read_bytes(), original)
        displaced, = (path for path in self.home.glob("codex-workflows-backup-*") if path != backup)
        self.assertEqual((displaced / "AGENTS.md").read_bytes(), saved)

    def test_refuses_missing_or_invalid_manifest(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules"})
        manifest = backup / "manifest.json"
        for manifest_content in (None, b"{broken"):
            with self.subTest(manifest_content=manifest_content):
                if manifest_content is None:
                    manifest.unlink(missing_ok=True)
                else:
                    manifest.write_bytes(manifest_content)
                before = snapshot(self.home)

                result = self.run_install("--restore", backup)

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("清单", result.stdout + result.stderr)
                self.assertEqual(snapshot(self.home), before)

    def test_refuses_combining_replace_and_restore(self):
        before = snapshot(self.home)

        result = self.run_install("--restore", self.home, "--replace")

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_manifest_rejects_target_outside_rules(self):
        backup = self.replace({Path("AGENTS.md"): b"personal rules"})
        manifest = backup / "manifest.json"
        data = json.loads(manifest.read_bytes())
        outside = self.home.parent / "unrelated.md"
        outside.write_bytes(b"unrelated")
        data["files"][0]["target"] = "../unrelated.md"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        before = snapshot(self.home)

        result = self.run_install("--restore", backup)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("清单", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertEqual(outside.read_bytes(), b"unrelated")
