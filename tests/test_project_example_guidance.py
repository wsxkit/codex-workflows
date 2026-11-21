from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


INIT_PROJECT = Path(__file__).resolve().parents[1] / "scripts" / "init_project.py"


class ProjectExampleGuidanceTests(unittest.TestCase):
    def test_generated_root_rules_explain_which_example_values_to_replace(self):
        cases = (
            ("typescript-monorepo", ("@demo/web", "@demo/ui", "目录", "命令", "apps/web/AGENTS.md")),
            ("dotnet-class-library", ("Demo.Library.sln", "项目路径", "目标框架", "测试运行器", "命令")),
        )

        with tempfile.TemporaryDirectory() as workspace:
            for template, example_details in cases:
                with self.subTest(template=template):
                    destination = Path(workspace) / f"{template} sample"
                    result = subprocess.run(
                        [sys.executable, str(INIT_PROJECT), str(destination), "--template", template],
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

                    rules = (destination / "AGENTS.md").read_text(encoding="utf-8")
                    guidance, _, _ = rules.partition("\n## ")
                    self.assertIn("替换", guidance)
                    for detail in example_details:
                        self.assertIn(detail, guidance)
