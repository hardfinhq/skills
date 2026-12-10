# Copyright (c) 2026 - Present. Hardfin, Inc. All rights reserved.
"""Check that a change to released files carries a version no release has used."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

# Every path a person or agent receives from a release, through its archive or a plugin install.
SHIPPED = (
    "skills/",
    "hardfin-skills.json",
    "release/",
    "plugin.json",
    ".claude-plugin/",
    ".cursor-plugin/",
    ".mcp.json",
    "mcp.json",
    "assets/",
)


def git(root, *arguments):
    return subprocess.run(["git", *arguments], cwd=root, text=True, capture_output=True, check=False)


def parse(version):
    return tuple(int(part) for part in version.split("."))


def check(root, base=None):
    errors = []
    try:
        version = json.loads((root / "hardfin-skills.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError) as error:
        return [f"hardfin-skills.json: {error}"]

    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        return [f"hardfin-skills.json: version={version!r}; expected X.Y.Z"]

    tags = git(root, "tag", "--list", "v*").stdout.split()
    released = sorted((tag[1:] for tag in tags if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)), key=parse)

    if version not in released:
        # A new version has to sort after every release, or the CLI would never pick it as the newest.
        if released and parse(version) <= parse(released[-1]):
            errors.append(f"hardfin-skills.json: version {version} is not above the newest release, {released[-1]}")

        return errors

    if base is None or git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        return errors

    # The version is already released, so any shipped file this change touches would go out under a
    # version whose files are already published, and no one would receive it.
    changed = git(root, "diff", "--name-only", f"{base}...HEAD").stdout.split()
    shipped = [name for name in changed if any(name.startswith(path) if path.endswith("/") else name == path for path in SHIPPED)]

    if shipped:
        errors.append(
            f"version {version} is already released, and this change edits files a release ships: "
            f"{', '.join(shipped)}. Bump the version, as AGENTS.md describes"
        )

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="The commit the change starts from, such as origin/main")
    args = parser.parse_args()
    errors = check(Path.cwd(), args.base)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("Version checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
