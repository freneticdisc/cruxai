# Proposal

## Why

The project has no automatic checks and no release process. The checks run only when a developer runs them, and there is no way to install cruxai from PyPI or from a GitHub release. Each change to `main` must be checked, and each merge to `main` must give a new release that has a unique version.

## What Changes

- A GitHub Actions workflow runs the checks (ruff format, ruff check, mypy, pytest) for each pull request and for each push to a branch other than `main`.
- A required pull request check fails when the version in `pyproject.toml` is not higher than the latest released version, or when the version is already on PyPI or in a GitHub release. GitHub then does not let the pull request merge.
- A release workflow runs only for a push to `main`. It stops with an error, and publishes nothing, when the commit does not come from a merged pull request, or when the version already exists as a git tag, a GitHub release, or a PyPI version.
- Each merge to `main` is a release. The release workflow runs the checks, builds the wheel and the source distribution one time, publishes these files to PyPI as `cruxai`, then makes the tag `v<version>` and a GitHub release with the same files.
- PyPI publication uses trusted publishing (OpenID Connect). The repository keeps no PyPI token.
- The workflow files contain all the release logic. There is no separate script. A reusable version workflow does the version checks for the pull request and for the release.
- The README tells how to make a release, and lists the repository settings that the workflows need. The user sets these by hand: a `main` ruleset, a `pypi` environment, and a pending trusted publisher on PyPI.

Pipeline stages and cache layers that this change affects:

- Classify, Route, Unify, eXecute: no change.
- Full-request cache and subcomponent cache: no change. The workflows run the tests with no provider API keys and no Ollama server. The tests mock LiteLLM and use temporary cache directories.

Out of scope:

- Pipeline behavior.
- Tests on more than one operating system, or on Python versions other than 3.15.
- A repository settings change from a workflow. The ruleset, the environment, and the trusted publisher are set by hand.
- TestPyPI.
- A change log file. The GitHub release notes are made from the merged pull requests.
- Release of a version that is not from `main`, and a manual release button.

## Capabilities

### New Capabilities

- `release`: how the repository checks each change, makes sure that each merge to `main` has a new version, and publishes each version to PyPI and to GitHub Releases.

### Modified Capabilities

None.

## Impact

- New files in `.github/workflows/`: the check workflow, the version workflow, the pull request workflow, and the release workflow.
- `README.md`: a release section.
- GitHub repository `freneticdisc/cruxai`: a ruleset on `main` and a `pypi` environment, set by the user.
- PyPI: a pending trusted publisher for the project `cruxai`, set by the user. The first merge to `main` after this change publishes the pre-release version `0.1.0a1`.
- This change uses the name `cruxai` from the change `rename-to-cruxai`.
