# Working in this repository

This repository publishes the Hardfin skills. A pull request that changes what a release
ships says how it bumps the version, and merging it publishes the next release. These
instructions are for agents changing the skills. This file is not part of any release.

## What ships

| Path | Reaches people through |
| --- | --- |
| `skills/`, `hardfin-skills.json` | The release archive, `npx skills add` and `hardfin init` |
| `release/cli-surface.json` | The release's `cli-surface-X.Y.Z.json` |
| `plugin.json`, `.claude-plugin/`, `.cursor-plugin/`, `.mcp.json`, `mcp.json`, `assets/` | Plugin installs |

`scripts/changes.py` holds the same list as `SHIPPED`. Everything else, such as this file,
`README.md`, `scripts/`, `tests/` and `.github/`, changes without a change file.

Never put instructions about this repository under `skills/`. Every file there is sent to
every agent that installs the skills.

## Describing a change

A pull request that changes a shipped file adds one **change file**: a JSON file under
`changes/` that says how the change bumps the version. The release workflow reads the change
files to choose the next version. CI fails a pull request that changes a shipped file without
adding one.

```json
{ "bump": "minor", "summary": "Name the connector's per-operation tools in the skills" }
```

- Name the file after the change, such as `changes/connector-tools.json`
- `summary` is one sentence for the release notes, written for someone who installs the skills
- The file has these two fields and no others

| Change | `bump` |
| --- | --- |
| Corrects or rewords guidance, with no new command, flag or tool named | `patch` |
| Adds guidance, a reference, or a skill, or names a CLI command, flag or connector tool that the last release did not | `minor` |
| Removes or renames a skill, or must not reach the CLIs released so far | `major` |

A major release reaches no one until a CLI release declares it. The CLI downloads only the
releases in its `SKILLS_RANGE`, which is `>=1.0.0 <2.0.0` today. Ask before choosing
`major`.

Never edit a version field. The release workflow writes all five, and CI fails a pull
request that changes the version in `hardfin-skills.json`.

If a skill names a CLI command or flag that the recorded surface lacks, refresh the surface
from a CLI that has it: `hardfin agent-guide --json > release/cli-surface.json`. Its `cli`
field names that CLI's version.

Run the checks before opening the pull request:

```bash
python3 scripts/check_release.py
python3 scripts/changes.py check --base origin/main
python3 -I tests/check_release_test.py
python3 -I tests/changes_test.py
```

## How a release is published

The release workflow runs on every push to `main`, one run at a time.

1. If `changes/` holds change files, the workflow takes the largest `bump` among them and
   applies it to the version in `hardfin-skills.json`. A `minor` and a `patch` from 1.2.0
   make 1.3.0.
2. It waits for the CLI named in `release/cli-surface.json` to be on npm.
3. It writes the new version into all five version fields, deletes the change files, and
   pushes that commit to `main` as `Release X.Y.Z`.
4. It creates the `vX.Y.Z` tag and the release, with the three files and the summaries as
   release notes.

With no change files, the workflow only finishes the release `hardfin-skills.json` names.
It attaches any file that release lacks, built from its tag's commit.

Pull requests that merge before a release runs ship together in that release. No two pull
requests can take the same version, because the version is chosen after they merge.

When the CLI is not on npm yet, the run fails and names it. Run the workflow again from the
Actions tab once that CLI is published.

Never create a `v*` tag or a GitHub release by hand. Publishing a release in GitHub's web
page creates its tag with no files attached. Never delete or replace a file on a published
release, because the CLI checks each archive against its published checksum.
