import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]
CHECK_CONFIG = REPOSITORY / "scripts" / "check_config.py"
GLOBAL_SOURCE = REPOSITORY / "global"


def snapshot(directory):
    return {
        path.relative_to(directory): path.read_bytes() if path.is_file() else None
        for path in directory.rglob("*")
    }


class CheckConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.project = self.workspace / "项目"
        self.project.mkdir()
        self.home = self.workspace / "codex home"

    def run_check(self, *options, script=CHECK_CONFIG, write_bytecode=False):
        env = {**os.environ, "CODEX_HOME": str(self.home), "PYTHONIOENCODING": "utf-8"}
        if write_bytecode:
            env.pop("PYTHONDONTWRITEBYTECODE", None)
            env.pop("PYTHONPYCACHEPREFIX", None)
        else:
            env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, str(script), *map(str, options)],
            cwd=self.project,
            env=env,
            capture_output=True,
            encoding="utf-8",
        )

    def write_global_baseline(self, *, override=False, crlf=False):
        self.home.mkdir()
        rules = self.home / "rules"
        rules.mkdir()
        entry = self.home / ("AGENTS.override.md" if override else "AGENTS.md")
        sources = [(GLOBAL_SOURCE / "AGENTS.template.md", entry)]
        sources.extend((source, rules / source.name) for source in (GLOBAL_SOURCE / "rules").glob("*.md"))
        for source, target in sources:
            content = source.read_bytes()
            if crlf:
                content = content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            target.write_bytes(content)
        return entry

    def test_missing_home_reports_managed_files_without_creating_home(self):
        before = snapshot(self.workspace)
        result = self.run_check("--codex-home", self.home)

        self.assertEqual(result.returncode, 1, result.stderr)
        output = result.stdout.replace("\\", "/")
        self.assertIn("AGENTS.md", output)
        self.assertIn("rules/ai-coding-agent-rules.md", output)
        self.assertIn("规则模块", output)
        self.assertEqual(snapshot(self.workspace), before)

    def test_matching_global_override_and_crlf_pass(self):
        self.write_global_baseline(override=True, crlf=True)
        (self.home / "AGENTS.md").write_text("inactive", encoding="utf-8")
        (self.project / "AGENTS.md").write_text("{{ignored-project-field}}", encoding="utf-8")
        before = snapshot(self.workspace)

        result = self.run_check("--codex-home", self.home)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.workspace), before)

    def test_global_reports_missing_custom_module_and_differing_files(self):
        entry = self.write_global_baseline(override=True)
        entry.write_bytes(entry.read_bytes() + b"\n| Custom task | `custom-rules.md` |\n")
        changed = self.home / "rules" / "code-review-rules.md"
        changed.write_text("private fixture content", encoding="utf-8")
        missing = self.home / "rules" / "git-commit-rules.md"
        missing.unlink()
        before = snapshot(self.workspace)

        result = self.run_check("--codex-home", self.home)

        self.assertEqual(result.returncode, 1, result.stderr)
        output = result.stdout.replace("\\", "/")
        for path in ("rules/git-commit-rules.md", "rules/custom-rules.md"):
            self.assertRegex(output, rf"缺失[^\n]*{path}")
        for path in ("AGENTS.override.md", "rules/code-review-rules.md"):
            self.assertRegex(output, rf"内容不同[^\n]*{path}")
        self.assertNotIn("private fixture content", result.stdout + result.stderr)
        self.assertEqual(snapshot(self.workspace), before)

    def test_project_reports_effective_rules_and_skips_markers_and_git_metadata(self):
        web = self.project / "apps" / "web"
        web.mkdir(parents=True)
        (self.project / "AGENTS.md").write_text("{{inactive-field}}", encoding="utf-8")
        (self.project / "AGENTS.override.md").write_text(
            "root\nuse {{project-field}}\n说明 {{…}} 和 {{...}}\n${{ matrix.os }}\n", encoding="utf-8"
        )
        (web / "AGENTS.override.md").write_text(" \n\t", encoding="utf-8")
        web_rule = "用 {{nested-field}} 和 {{second-field}}"
        (web / "AGENTS.md").write_text(web_rule, encoding="utf-8")
        git = self.project / ".git"
        git.mkdir()
        (git / "AGENTS.md").write_text("{{git-metadata-field}}", encoding="utf-8")
        (self.project / "AGENTS.template.md").write_text("{{template-field}}", encoding="utf-8")
        before = snapshot(self.workspace)

        result = self.run_check("--project", self.project)

        self.assertEqual(result.returncode, 1, result.stderr)
        output = result.stdout.replace("\\", "/")
        self.assertIn("AGENTS.override.md:2:5", output)
        for field in ("nested-field", "second-field"):
            column = web_rule.index("{{" + field) + 1
            self.assertIn(f"apps/web/AGENTS.md:1:{column}", output)
        self.assertEqual(output.count("未填写"), 3)
        self.assertNotIn(".git/AGENTS.md", output)
        self.assertNotIn("project-field", result.stdout + result.stderr)
        self.assertNotIn("code-review-rules.md", output)
        self.assertEqual(snapshot(self.workspace), before)

    def test_project_skips_linked_directories(self):
        outside = self.workspace / "outside"
        outside.mkdir()
        (outside / "AGENTS.md").write_text("{{outside-field}}", encoding="utf-8")
        (self.project / "AGENTS.md").write_text("ready", encoding="utf-8")
        try:
            (self.project / "linked").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(str(error))

        result = self.run_check("--project", self.project)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("linked", result.stdout)

    def test_no_flags_checks_current_project_and_codex_home_from_environment(self):
        (self.project / "AGENTS.md").write_text("{{project-field}}", encoding="utf-8")
        result = self.run_check()

        self.assertEqual(result.returncode, 1, result.stderr)
        output = result.stdout.replace("\\", "/")
        self.assertIn("AGENTS.md:1:1", output)
        self.assertIn("rules/ai-coding-agent-rules.md", output)
        self.assertFalse(self.home.exists())

    def test_invalid_project_exits_two(self):
        target = self.project / "not-a-directory"
        target.write_bytes(b"fixture")

        result = self.run_check("--project", target)

        self.assertEqual(result.returncode, 2)
        self.assertIn(target.name, result.stderr)
        self.assertEqual(target.read_bytes(), b"fixture")

    def test_combined_check_does_not_create_bytecode_or_modify_inputs(self):
        isolated = self.workspace / "checker"
        scripts = isolated / "scripts"
        scripts.mkdir(parents=True)
        for name in ("check_config.py", "install_global.py", "_windows_acl.py"):
            shutil.copy2(REPOSITORY / "scripts" / name, scripts / name)
        shutil.copytree(GLOBAL_SOURCE, isolated / "global")
        self.write_global_baseline()
        (self.project / "AGENTS.md").write_text("ready", encoding="utf-8")
        before = snapshot(self.workspace)

        result = self.run_check(
            "--project", self.project, "--codex-home", self.home, script=scripts / CHECK_CONFIG.name, write_bytecode=True
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(snapshot(self.workspace), before)
