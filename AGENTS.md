# Working in this repository

This repository publishes the Hardfin skills. A pull request that changes what a release
ships also sets the version that ships it, and merging it publishes that release. These
instructions are for agents changing the skills. This file is not part of any release.

## What ships

| Path | Reaches people through |
| --- | --- |
| `skills/`, `hardfin-skills.json` | The release archive, `npx skills add` and `hardfin init` |
| `release/cli-surface.json` | The release's `cli-surface-X.Y.Z.json` |
| `plugin.json`, `.claude-plugin/`, `.cursor-plugin/`, `.mcp.json`, `mcp.json`, `assets/` | Plugin installs |

`scripts/check_version.py` holds the same list as `SHIPPED`. Everything else, such as this
file, `README.md`, `scripts/`, `tests/` and `.github/`, changes without a version bump.

Never put instructions about this repository under `skills/`. Every file there is sent to
every agent that installs the skills.

## Versioning a change

A pull request that changes a shipped file bumps the version in the same pull request. CI
fails a pull request that changes a shipped file while its version is already released.

1. Choose the next version from the newest release. List releases with `git tag --list 'v*'`
   after `git fetch --tags`.

   | Change | Bump | Example from 1.2.0 |
   | --- | --- | --- |
   | Corrects or rewords guidance, with no new command, flag or tool named | Patch | 1.2.1 |
   | Adds guidance, a reference, or a skill, or names a CLI command, flag or connector tool that the last release did not | Minor | 1.3.0 |
   | Removes or renames a skill, or must not reach the CLIs released so far | Major | 2.0.0 |

2. Write the version into all five fields. `scripts/check_release.py` fails if they differ.
   - `hardfin-skills.json`: `version`
   - `plugin.json` and `.claude-plugin/plugin.json`: `version`
   - `.claude-plugin/marketplace.json` and `.cursor-plugin/marketplace.json`: the `hardfin` entry's `version`
3. If a skill names a CLI command or flag that the recorded surface lacks, refresh the
   surface from a CLI that has it: `hardfin agent-guide --json > release/cli-surface.json`.
   Its `cli` field names that CLI's version.
4. Run the checks:

   ```bash
   python3 scripts/check_release.py
   python3 scripts/check_version.py --base origin/main
   python3 -I tests/check_release_test.py
   python3 -I tests/check_version_test.py
   ```

A major version reaches no one until a CLI release declares it. The CLI downloads only the
releases in its `SKILLS_RANGE`, which is `>=1.0.0 <2.0.0` today. Ask before choosing one.

## When another pull request takes the version

Two open pull requests can choose the same version. The first to merge releases it. The
second fails the version check the next time its CI runs, which GitHub does not do on its
own when `main` moves. Before merging a pull request that bumps the version, rebase it on
`main` so CI runs against the newest release. If the check says the version is already
released, bump it again.

A pull request merged without that rebase fails the check on `main`, and its changes do not
ship. Fix it with a new pull request that bumps the version.

## How a release is published

The release workflow runs on every push to `main`. It reads the version from
`hardfin-skills.json`, and does nothing if that release already has all its files.

| State of `vX.Y.Z` | What the workflow does |
| --- | --- |
| No tag | Waits for the CLI named in `release/cli-surface.json` to be on npm, then creates the tag and the release with its three files |
| Tag and release, files missing | Builds the files from the tag's commit and attaches the missing ones |
| Tag and release, every file attached | Nothing |

When the CLI is not on npm yet, the run fails and names it. Run the workflow again from the
Actions tab once that CLI is published.

Never create a `v*` tag or a GitHub release by hand. Publishing a release in GitHub's web
page creates its tag with no files attached. Never delete or replace a file on a published
release, because the CLI checks each archive against its published checksum.
