# Copyright (c) 2026 - Present. Hardfin, Inc. All rights reserved.
"""Exercise the version check against throwaway git repositories with fictional releases."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent


class VersionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "scripts").mkdir()
        shutil.copyfile(ROOT / "scripts/check_version.py", self.root / "scripts/check_version.py")
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\n")
        self.set_version("4.5.6")
        self.commit("Release 4.5.6")
        self.git("tag", "v4.5.6")
        self.git("checkout", "--quiet", "-b", "change")

    def git(self, *arguments):
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def set_version(self, version):
        self.write("hardfin-skills.json", json.dumps({"name": "hardfin", "version": version}) + "\n")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", message)

    def run_check(self, *arguments):
        return subprocess.run(
            [sys.executable, "-I", str(self.root / "scripts/check_version.py"), *arguments],
            cwd=self.root, text=True, capture_output=True, check=False,
        )

    def assert_passed(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Version checks passed", result.stdout)

    def assert_rejected(self, result, *details):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for detail in details:
            self.assertIn(detail, result.stderr)

    def test_skill_change_on_a_released_version(self):
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")
        self.commit("Change a skill")
        self.assert_rejected(self.run_check("--base", "main"), "4.5.6 is already released", "skills/sample-skill/SKILL.md")

    def test_plugin_change_on_a_released_version(self):
        self.write(".claude-plugin/plugin.json", "{}\n")
        self.commit("Change the plugin")
        self.assert_rejected(self.run_check("--base", "main"), ".claude-plugin/plugin.json")

    def test_skill_change_with_a_new_version(self):
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")
        self.set_version("4.6.0")
        self.commit("Release 4.6.0")
        self.assert_passed(self.run_check("--base", "main"))

    def test_repository_change_on_a_released_version(self):
        self.write("README.md", "Notes\n")
        self.write("scripts/other.py", "")
        self.write("AGENTS.md", "Rules\n")
        self.commit("Change the repository only")
        self.assert_passed(self.run_check("--base", "main"))

    def test_version_already_released_elsewhere(self):
        # Another pull request released 4.6.0 while this one, which also chose 4.6.0, was open.
        self.git("tag", "v4.6.0")
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")
        self.set_version("4.6.0")
        self.commit("Release 4.6.0 too")
        self.assert_rejected(self.run_check("--base", "main"), "4.6.0 is already released")

    def test_version_below_the_newest_release(self):
        self.git("tag", "v5.0.0")
        self.set_version("4.7.0")
        self.commit("Go backwards")
        self.assert_rejected(self.run_check("--base", "main"), "4.7.0 is not above the newest release, 5.0.0")

    def test_no_base_checks_only_the_version(self):
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")
        self.commit("Change a skill")
        self.assert_passed(self.run_check())

    def test_unknown_base_checks_only_the_version(self):
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")
        self.commit("Change a skill")
        self.assert_passed(self.run_check("--base", "0000000000000000000000000000000000000000"))

    def test_invalid_version(self):
        self.set_version("next")
        self.assert_rejected(self.run_check(), "hardfin-skills.json", "'next'")


if __name__ == "__main__":
    unittest.main()
