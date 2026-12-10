# Copyright (c) 2026 - Present. Hardfin, Inc. All rights reserved.
"""Read the change files that say how the next release bumps the version, and apply them."""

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

# The files that carry the version. The release workflow writes them, and no pull request does.
VERSIONED = (
    "hardfin-skills.json",
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".cursor-plugin/marketplace.json",
)

CHANGES = "changes"
BUMPS = ("patch", "minor", "major")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")


def git(root, *arguments):
    return subprocess.run(["git", *arguments], cwd=root, text=True, capture_output=True, check=False)


def parse(version):
    return tuple(int(part) for part in version.split("."))


def read_version(root):
    version = json.loads((root / "hardfin-skills.json").read_text(encoding="utf-8")).get("version")
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError(f"hardfin-skills.json: version={version!r}; expected X.Y.Z")
    return version


def read_changes(root):
    """read_changes answers the change files waiting for a release, and the errors in them."""
    changes, errors = [], []
    for path in sorted((root / CHANGES).glob("*.json")):
        name = path.relative_to(root).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            errors.append(f"{name}: {error}")
            continue

        if not isinstance(data, dict) or set(data) != {"bump", "summary"}:
            errors.append(f"{name}: expected exactly the fields bump and summary")
            continue

        if data["bump"] not in BUMPS:
            errors.append(f"{name}: bump={data['bump']!r}; expected one of {', '.join(BUMPS)}")

        if not isinstance(data["summary"], str) or not data["summary"].strip():
            errors.append(f"{name}: summary is empty")

        changes.append({"file": name, **data})

    return changes, errors


def next_version(version, changes):
    """next_version applies the largest bump among the change files to the current version."""
    if not changes:
        return None

    major, minor, patch = parse(version)
    bump = max((change["bump"] for change in changes), key=BUMPS.index)

    if bump == "major":
        return f"{major + 1}.0.0"

    if bump == "minor":
        return f"{major}.{minor + 1}.0"

    return f"{major}.{minor}.{patch + 1}"


def check(root, base):
    """check answers why a pull request cannot merge as it is."""
    changes, errors = read_changes(root)
    if errors:
        return errors

    try:
        version = read_version(root)
    except (OSError, ValueError) as error:
        return [str(error)]

    if git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        return [f"--base {base} is not a commit"]

    # The version moves only in the release workflow, so a pull request that edits it by hand would
    # collide with another pull request that does the same. We compare with where the branch began, so
    # a release that reached main after the branch was cut does not count against it.
    fork = git(root, "merge-base", base, "HEAD").stdout.strip()
    shown = git(root, "show", f"{fork}:hardfin-skills.json")
    base_version = json.loads(shown.stdout).get("version") if shown.returncode == 0 else None
    if base_version is not None and version != base_version:
        errors.append(
            f"hardfin-skills.json: version changed from {base_version} to {version}. "
            f"The release workflow sets the version. Add a file under {CHANGES}/ instead, as AGENTS.md describes"
        )

    # A shipped file can only change alongside a change file, or the change would never be released.
    changed = git(root, "diff", "--name-only", "--diff-filter=d", f"{base}...HEAD").stdout.split()
    shipped = [name for name in changed if any(name.startswith(path) if path.endswith("/") else name == path for path in SHIPPED)]
    added = [name for name in changed if name.startswith(f"{CHANGES}/") and name.endswith(".json")]
    if shipped and not added:
        errors.append(
            f"this change edits files a release ships: {', '.join(shipped)}. "
            f"Add a file under {CHANGES}/ that says how it bumps the version, as AGENTS.md describes"
        )

    return errors


def apply(root, version, notes):
    """apply writes the version into every versioned file, removes the change files, and writes the notes."""
    changes, errors = read_changes(root)
    if errors:
        raise ValueError("\n".join(errors))

    current = read_version(root)
    for name in VERSIONED:
        path = root / name
        source = path.read_text(encoding="utf-8")
        updated, count = re.subn(rf'("version":\s*"){re.escape(current)}"', rf'\g<1>{version}"', source)
        if count != 1:
            raise ValueError(f'{name}: expected one "version": "{current}"; found {count}')
        path.write_text(updated, encoding="utf-8")

    lines = []
    for bump in reversed(BUMPS):
        summaries = [change["summary"].strip() for change in changes if change["bump"] == bump]
        if summaries:
            lines += [f"## {bump.capitalize()}", "", *(f"- {summary}" for summary in summaries), ""]

    for change in changes:
        (root / change["file"]).unlink()

    notes.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check", help="Fail a pull request that ships a change without a change file")
    check_parser.add_argument("--base", required=True, help="The commit the pull request starts from, such as origin/main")
    commands.add_parser("next", help="Print the version the change files release, or nothing when there are none")
    apply_parser = commands.add_parser("apply", help="Write the next version and remove the change files")
    apply_parser.add_argument("--notes", required=True, type=Path, help="Where to write the release notes")
    args = parser.parse_args()
    root = Path.cwd()

    try:
        if args.command == "check":
            errors = check(root, args.base)
            for error in errors:
                print(error, file=sys.stderr)
            if not errors:
                print("Change checks passed")
            return 1 if errors else 0

        changes, errors = read_changes(root)
        if errors:
            raise ValueError("\n".join(errors))

        version = next_version(read_version(root), changes)
        if args.command == "next":
            print(version or "")
            return 0

        if version is None:
            raise ValueError(f"no files under {CHANGES}/, so there is nothing to release")

        apply(root, version, args.notes)
        print(version)
        return 0
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
