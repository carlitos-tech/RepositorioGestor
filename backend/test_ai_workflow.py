import runpy
import unittest
from pathlib import Path


workflow = runpy.run_path(
    str(Path(__file__).resolve().parent.parent / "scripts" / "ai-workflow.py")
)


class AiWorkflowTests(unittest.TestCase):
    def test_selects_latest_compatible_stable_release(self):
        release = {
            "tag_name": "v2.7.0",
            "draft": False,
            "prerelease": False,
            "assets": [
                {
                    "name": "opencode-linux-x64-baseline.tar.gz",
                    "digest": "sha256:" + "a" * 64,
                }
            ],
        }
        self.assertEqual(workflow["release_info"](release), ("v2.7.0", "a" * 64))
        release["tag_name"] = "v3.0.0"
        with self.assertRaisesRegex(ValueError, "compatible"):
            workflow["release_info"](release)
        release["tag_name"] = "v2.7.0"
        release["assets"][0]["digest"] = None
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            workflow["release_info"](release)

    def test_checks_required_cli_flags(self):
        workflow["check_help"]("--model --auto --standalone")
        with self.assertRaisesRegex(ValueError, "--auto"):
            workflow["check_help"]("--model --standalone")

    def test_rejects_sensitive_or_excessive_changes(self):
        workflow["check_paths"](["backend/app.py", "backend/test_app.py"])
        for path in (".github/workflows/ci.yml", "scripts/ai-workflow.py", ".env.local", "backend/auth/login.py"):
            with self.subTest(path=path):
                with self.assertRaisesRegex(ValueError, "restringida"):
                    workflow["check_paths"]([path])
        with self.assertRaisesRegex(ValueError, "más de 20"):
            workflow["check_paths"]([f"backend/file-{index}.py" for index in range(21)])
        with self.assertRaisesRegex(ValueError, "no produjo cambios"):
            workflow["check_paths"]([])

    def test_prompt_contains_issue_contract(self):
        event = {"issue": {"number": 1, "title": "Salud", "body": "Criterios verificables"}}
        prompt = workflow["build_prompt"](event)
        self.assertIn("Issue #1: Salud", prompt)
        self.assertIn("Criterios verificables", prompt)
        self.assertIn("Do not commit, push", prompt)


if __name__ == "__main__":
    unittest.main()
