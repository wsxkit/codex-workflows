import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import init_project


REPOSITORY = Path(__file__).resolve().parents[1]
INIT_PROJECT = REPOSITORY / "scripts" / "init_project.py"
TEMPLATES = REPOSITORY / "templates"


class InitProjectCliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)

    def run_init(self, destination, *options, cwd=None):
        return subprocess.run(
            [sys.executable, str(INIT_PROJECT), str(destination), *options],
            cwd=self.workspace if cwd is None else cwd,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            encoding="utf-8",
        )

    def test_default_creates_new_project_and_refuses_existing_destination(self):
        project = self.workspace / "新项目"
        result = self.run_init(project)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertCountEqual(
            (path.name for path in project.iterdir()), ["AGENTS.md", ".editorconfig", ".gitignore"]
        )
        agents = project / "AGENTS.md"
        expected = (TEMPLATES / "AGENTS.template.md").read_text(encoding="utf-8")
        self.assertEqual(agents.read_text(encoding="utf-8"), expected.replace("{{项目名称}}", project.name))

        agents.write_bytes(b"local rules\r\n")
        result = self.run_init(project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(agents.read_bytes(), b"local rules\r\n")

    def test_initializes_every_template_from_cli(self):
        templates = {"generic": TEMPLATES}
        templates.update((path.name, path) for path in sorted(TEMPLATES.iterdir()) if path.is_dir())
        self.assertEqual(templates.keys(), init_project.TEMPLATES.keys())

        for name, template in templates.items():
            with self.subTest(template=name):
                project = self.workspace / f"{name} 示例项目"
                result = self.run_init(project, "--template", name)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

                expected = {
                    "AGENTS.md": (template / "AGENTS.template.md").read_bytes().replace(
                        "{{项目名称}}".encode("utf-8"), project.name.encode("utf-8")
                    ),
                    ".editorconfig": (template / ".editorconfig.template").read_bytes(),
                    ".gitignore": (template / ".gitignore.template").read_bytes(),
                }
                if name == "typescript-monorepo":
                    expected["apps/web/AGENTS.md"] = (template / "apps/web/AGENTS.template.md").read_bytes()
                actual = {
                    path.relative_to(project).as_posix(): path.read_bytes()
                    for path in project.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(actual, expected)

    def test_existing_creates_missing_files_and_reports_manual_merge_on_repeat(self):
        project = self.workspace / "已有 仓库"
        apps = project / "apps"
        apps.mkdir(parents=True)
        (project / "AGENTS.md").write_bytes(b"local rules\r\n")
        (project / ".gitignore").write_bytes(b"local-ignore\n")
        (apps / "source.txt").write_bytes(b"local app")
        template = TEMPLATES / "typescript-monorepo"
        expected = {
            "AGENTS.md": b"local rules\r\n",
            ".gitignore": b"local-ignore\n",
            ".editorconfig": (template / ".editorconfig.template").read_bytes(),
            "apps/source.txt": b"local app",
            "apps/web/AGENTS.md": (template / "apps/web/AGENTS.template.md").read_bytes(),
        }

        for invocation in ("first", "repeat"):
            with self.subTest(invocation=invocation):
                result = self.run_init(project, "--existing", "--template", "typescript-monorepo")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("手动合并", result.stdout)
                self.assertIn("AGENTS.md", result.stdout)
                self.assertIn(".gitignore", result.stdout)
                if invocation == "repeat":
                    self.assertIn("apps/web/AGENTS.md", result.stdout.replace("\\", "/"))
                actual = {
                    path.relative_to(project).as_posix(): path.read_bytes()
                    for path in project.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(actual, expected)

    def test_existing_requires_a_directory(self):
        missing = self.workspace / "missing"
        ordinary_file = self.workspace / "file"
        ordinary_file.write_bytes(b"unrelated")

        for target in (missing, ordinary_file):
            with self.subTest(target=target.name):
                result = self.run_init(target, "--existing")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(target.name, result.stderr)

        self.assertFalse(missing.exists())
        self.assertEqual(ordinary_file.read_bytes(), b"unrelated")

    def test_existing_accepts_current_directory(self):
        project = self.workspace / "current project"
        project.mkdir()

        result = self.run_init(".", cwd=project)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(project.iterdir()), [])

        result = self.run_init(".", "--existing", cwd=project)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((project / "AGENTS.md").is_file())

    def test_dry_run_previews_new_project_without_creating_parent(self):
        project = self.workspace / "missing-parent" / "new"
        result = self.run_init(project, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("AGENTS.md", ".editorconfig", ".gitignore"):
            self.assertIn(name, result.stdout)
        self.assertFalse(project.parent.exists())

    def test_existing_dry_run_previews_create_and_merge_without_writes(self):
        project = self.workspace / "project"
        project.mkdir()
        agents = project / "AGENTS.md"
        agents.write_bytes(b"local rules\r\n")

        result = self.run_init(project, "--existing", "--dry-run", "--template", "typescript-monorepo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("手动合并", result.stdout)
        self.assertIn(".editorconfig", result.stdout)
        self.assertIn("apps/web/AGENTS.md", result.stdout.replace("\\", "/"))
        self.assertEqual(list(project.iterdir()), [agents])
        self.assertEqual(agents.read_bytes(), b"local rules\r\n")

    def test_existing_reports_active_override_at_each_template_scope(self):
        project = self.workspace / "project"
        web = project / "apps" / "web"
        web.mkdir(parents=True)
        overrides = {
            project / "AGENTS.override.md": b"root override",
            web / "AGENTS.override.md": b"web override",
        }
        for path, content in overrides.items():
            path.write_bytes(content)

        result = self.run_init(project, "--existing", "--template", "typescript-monorepo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("手动合并", result.stdout)
        output = result.stdout.replace("\\", "/")
        for path, content in overrides.items():
            self.assertIn(path.relative_to(project).as_posix(), output)
            self.assertEqual(path.read_bytes(), content)
            self.assertFalse(path.with_name("AGENTS.md").exists())
        self.assertTrue((project / ".editorconfig").is_file())
        self.assertTrue((project / ".gitignore").is_file())

    def test_existing_uses_agents_when_override_is_whitespace(self):
        project = self.workspace / "project"
        project.mkdir()
        override = project / "AGENTS.override.md"
        override.write_bytes(b" \r\n\t")

        result = self.run_init(project, "--existing")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((project / "AGENTS.md").is_file())
        self.assertEqual(override.read_bytes(), b" \r\n\t")
