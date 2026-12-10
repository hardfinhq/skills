# Copyright (c) 2026 - Present. Hardfin, Inc. All rights reserved.
"""Exercise the change files against throwaway git repositories with fictional versions."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
VERSIONED = (
    "hardfin-skills.json",
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".cursor-plugin/marketplace.json",
)


class ChangesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in (*VERSIONED, "scripts/changes.py"):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        self.set_versions("4.5.6")
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\n")
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.commit("Release 4.5.6")
        self.git("checkout", "--quiet", "-b", "change")

    def git(self, *arguments):
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def set_versions(self, version):
        # The fixtures keep each file's layout and change only its one version field, as a release does.
        for name in VERSIONED:
            path = self.root / name
            data = json.loads(path.read_text())
            current = data["plugins"][0]["version"] if "plugins" in data else data["version"]
            path.write_text(path.read_text().replace(f'"version": "{current}"', f'"version": "{version}"'))

    def add_change(self, name, bump, summary="Sample guidance"):
        self.write(f"changes/{name}.json", json.dumps({"bump": bump, "summary": summary}) + "\n")

    def edit_skill(self):
        self.write("skills/sample-skill/SKILL.md", "---\nname: sample-skill\n---\nMore guidance\n")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", message)

    def run_changes(self, *arguments):
        return subprocess.run(
            [sys.executable, "-I", str(self.root / "scripts/changes.py"), *arguments],
            cwd=self.root, text=True, capture_output=True, check=False,
        )

    def assert_passed(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def assert_rejected(self, result, *details):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for detail in details:
            self.assertIn(detail, result.stderr)

    def test_skill_change_without_a_change_file(self):
        self.edit_skill()
        self.commit("Change a skill")
        self.assert_rejected(self.run_changes("check", "--base", "main"), "skills/sample-skill/SKILL.md", "changes/")

    def test_plugin_change_without_a_change_file(self):
        self.write(".mcp.json", "{}\n")
        self.commit("Change the MCP config")
        self.assert_rejected(self.run_changes("check", "--base", "main"), ".mcp.json")

    def test_skill_change_with_a_change_file(self):
        self.edit_skill()
        self.add_change("more-guidance", "minor")
        self.commit("Change a skill")
        self.assert_passed(self.run_changes("check", "--base", "main"))

    def test_repository_change_needs_no_change_file(self):
        self.write("README.md", "Notes\n")
        self.write("AGENTS.md", "Rules\n")
        self.write("tests/other_test.py", "")
        self.commit("Change the repository only")
        self.assert_passed(self.run_changes("check", "--base", "main"))

    def test_version_edited_by_hand(self):
        self.edit_skill()
        self.add_change("more-guidance", "minor")
        self.set_versions("4.6.0")
        self.commit("Bump by hand")
        self.assert_rejected(self.run_changes("check", "--base", "main"), "changed from 4.5.6 to 4.6.0")

    def test_branch_cut_before_a_release(self):
        # A release reaches main after this branch began, so main has a newer version than the branch.
        self.edit_skill()
        self.add_change("more-guidance", "minor")
        self.commit("Change a skill")
        self.git("checkout", "--quiet", "main")
        self.set_versions("4.6.0")
        self.commit("Release 4.6.0")
        self.git("checkout", "--quiet", "change")
        self.assert_passed(self.run_changes("check", "--base", "main"))

    def test_change_file_with_an_unknown_bump(self):
        self.add_change("more-guidance", "huge")
        self.commit("Add a bad change file")
        self.assert_rejected(self.run_changes("check", "--base", "main"), "changes/more-guidance.json", "'huge'")

    def test_change_file_with_no_summary(self):
        self.add_change("more-guidance", "patch", " ")
        self.commit("Add a bad change file")
        self.assert_rejected(self.run_changes("check", "--base", "main"), "summary is empty")

    def test_change_file_with_another_field(self):
        self.write("changes/more-guidance.json", '{"bump": "patch", "summary": "Fix", "version": "9.9.9"}\n')
        self.commit("Add a bad change file")
        self.assert_rejected(self.run_changes("check", "--base", "main"), "exactly the fields bump and summary")

    def test_next_with_no_change_files(self):
        result = self.run_changes("next")
        self.assert_passed(result)
        self.assertEqual(result.stdout.strip(), "")

    def test_next_takes_the_largest_bump(self):
        for bumps, expected in ((["patch"], "4.5.7"), (["patch", "minor"], "4.6.0"), (["minor", "major", "patch"], "5.0.0")):
            with self.subTest(bumps=bumps):
                shutil.rmtree(self.root / "changes", ignore_errors=True)
                for index, bump in enumerate(bumps):
                    self.add_change(f"change-{index}", bump)
                result = self.run_changes("next")
                self.assert_passed(result)
                self.assertEqual(result.stdout.strip(), expected)

    def test_apply_writes_every_version_and_removes_the_change_files(self):
        before = {name: (self.root / name).read_text() for name in VERSIONED}
        self.add_change("connector-tools", "minor", "Name the connector's tools")
        self.add_change("typo", "patch", "Fix a typo")
        notes = self.root / "notes.md"
        result = self.run_changes("apply", "--notes", str(notes))
        self.assert_passed(result)
        self.assertEqual(result.stdout.strip(), "4.6.0")
        for name in VERSIONED:
            # Only the version field changes, so a release commit does not reformat the manifests.
            self.assertEqual((self.root / name).read_text(), before[name].replace('"4.5.6"', '"4.6.0"'), name)
        self.assertEqual(list((self.root / "changes").glob("*.json")), [])
        self.assertEqual(notes.read_text(), "## Minor\n\n- Name the connector's tools\n\n## Patch\n\n- Fix a typo\n")

    def test_apply_with_no_change_files(self):
        self.assert_rejected(self.run_changes("apply", "--notes", str(self.root / "notes.md")), "nothing to release")


if __name__ == "__main__":
    unittest.main()
