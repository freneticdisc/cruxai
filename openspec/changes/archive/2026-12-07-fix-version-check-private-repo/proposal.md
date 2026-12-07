# Proposal

## Why

The repository `freneticdisc/cruxai` is private. The version check gets the tags with `git ls-remote origin` after a checkout with `persist-credentials: false`, so git has no credentials for the private repository. The command fails, and `version / check` fails for each pull request to `main` and for each release. No pull request can merge, and no release can start.

## What Changes

- The version check gets the tag names from the GitHub API with the token that GitHub gives to the run, not with `git ls-remote`. It reads all pages of the answer.
- The checkout keeps `persist-credentials: false`. The job permissions do not change: `contents: read` is sufficient to read the tags.
- The `release` spec adds a requirement: the checks and the release work in a private repository.

Pipeline stages and cache layers that this change affects:

- Classify, Route, Unify, eXecute: no change.
- Full-request cache and subcomponent cache: no change.

Out of scope:

- A change to the repository visibility.
- Installation from GitHub release files. These need GitHub authentication in a private repository. The README tells users to install from PyPI.
- PEP 740 attestations. See design.md (Risks).
- The other steps of the workflows. They already use the run token.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `release`: a new requirement says that the checks and the release work when the repository is private.

## Impact

- `.github/workflows/version.yml`: the tag lookup step.
- No change to code, tests, dependencies, or the README commands.
