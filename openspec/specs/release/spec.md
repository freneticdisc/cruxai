# release Specification

## Purpose

Defines how the repository checks each change, makes sure that each merge to `main` has a new version, and publishes each version of cruxai to PyPI and to GitHub Releases.

## Requirements

### Requirement: Checks for each change

The repository SHALL run the checks for each pull request and for each push to a branch other than `main`. The checks SHALL be: the format check, the lint check, the type check, and the tests. The checks SHALL install the dependencies from the lock file, and SHALL fail when the lock file does not agree with `pyproject.toml`.

#### Scenario: Pull request with a type error

- **GIVEN** a pull request that adds a type error
- **WHEN** the checks run
- **THEN** the type check fails
- **AND** the pull request shows a failed check

#### Scenario: Version changed without a lock file update

- **GIVEN** a pull request that changes the version in `pyproject.toml` and does not update `uv.lock`
- **WHEN** the checks run
- **THEN** the checks fail before the tests run

#### Scenario: Push to a feature branch

- **WHEN** a developer pushes a commit to a branch other than `main`
- **THEN** the checks run for that commit
- **AND** no release step runs

### Requirement: Checks need no LLM provider

The checks SHALL pass with no provider API key, no Ollama server, and no network access to an LLM provider. The tests SHALL NOT use the real user configuration or cache directory.

#### Scenario: No API key and no Ollama server

- **GIVEN** a check environment with no `ANTHROPIC_API_KEY` and no Ollama server
- **WHEN** the tests run
- **THEN** all tests pass
- **AND** no test sends a request to a provider or to an Ollama server

#### Scenario: Provider error and timeout behavior is tested without a provider

- **GIVEN** a test for a provider error, a timeout, or an Ollama server that is not available
- **WHEN** the test runs in the checks
- **THEN** the test gets that result from a mock, not from a live provider

### Requirement: Released version

The released version SHALL be the version in `pyproject.toml`. The version SHALL be a valid version in its normalized form with three release numbers, for example `0.2.0`, not `0.2` and not `1.0.0-RC1`. The version SHALL NOT have a local part, for example `+abc`, because PyPI does not accept it.

#### Scenario: Version that is not normalized

- **GIVEN** the version `0.2` in `pyproject.toml`
- **WHEN** the version check runs
- **THEN** the check fails with a message that names the normalized form `0.2.0`

#### Scenario: Local version

- **GIVEN** the version `1.0.0+abc` in `pyproject.toml`
- **WHEN** the version check runs
- **THEN** the check fails with a message that says that PyPI does not accept local versions

### Requirement: Latest released version

The tag for a version SHALL be `v<version>`. The latest released version SHALL be the highest version of the tags whose names start with `v`. When there is no such tag, there is no latest released version.

#### Scenario: Version order

- **GIVEN** the tags `v0.9.0` and `v0.10.0`
- **THEN** the latest released version is `0.10.0`

#### Scenario: Pre-release order

- **GIVEN** the tag `v1.0.0rc1` and the version `1.0.0` in `pyproject.toml`
- **THEN** the version `1.0.0` is higher than the latest released version

### Requirement: Version bump on each pull request

A required check SHALL run for each pull request to `main`. The check SHALL fail when one of these conditions is true:

- The version in `pyproject.toml` is not higher than the latest released version.
- PyPI has the version for the project `cruxai`.
- A GitHub release for the tag of the version exists.

When the check fails, the message SHALL name the version and the condition that is true.

#### Scenario: Pull request with a new version

- **GIVEN** the latest released version `0.1.0`
- **AND** a pull request with the version `0.2.0`
- **WHEN** the version check runs
- **THEN** the check passes

#### Scenario: Pull request with no version bump

- **GIVEN** the latest released version `0.1.0`
- **AND** a pull request with the version `0.1.0`
- **WHEN** the version check runs
- **THEN** the check fails with a message that names `0.1.0` and the tag `v0.1.0`
- **AND** GitHub does not let the pull request merge

#### Scenario: Pull request with a lower version

- **GIVEN** the latest released version `0.2.0`
- **AND** a pull request with the version `0.1.5`
- **WHEN** the version check runs
- **THEN** the check fails

#### Scenario: First release

- **GIVEN** no tags that start with `v`, and no `cruxai` project on PyPI
- **AND** a pull request with the version `0.1.0`
- **WHEN** the version check runs
- **THEN** the check passes

### Requirement: Version check fails when data is missing

When the version check cannot get the tags, the PyPI data, or the GitHub data, the check SHALL fail with a message that names the source. The check SHALL NOT pass because the data is missing.

#### Scenario: PyPI is not available

- **GIVEN** PyPI does not answer, or answers with a server error
- **WHEN** the version check runs
- **THEN** the check fails with a message that says that it cannot get the PyPI data

#### Scenario: GitHub API error

- **GIVEN** the GitHub API answers with a server error
- **WHEN** the version check runs
- **THEN** the check fails with a message that says that it cannot get the GitHub data

### Requirement: Release only from a merged pull request

A release SHALL start only for a push to `main`. Before it builds, the release SHALL make sure that the pushed commit comes from a pull request that was merged into `main`. When it does not, the release SHALL stop with an error and SHALL NOT build or publish.

#### Scenario: Merge of a pull request

- **GIVEN** a pull request to `main` with a new version
- **WHEN** the pull request is merged
- **THEN** the release starts for the merge commit

#### Scenario: Direct push to main

- **GIVEN** an administrator who pushes a commit to `main` with no pull request
- **WHEN** the release starts
- **THEN** the release stops with an error that says that the commit does not come from a merged pull request
- **AND** nothing is built or published

#### Scenario: Push to another branch

- **WHEN** a developer pushes to a branch other than `main`
- **THEN** no release starts

### Requirement: No release of an existing version

Before it builds, the release SHALL stop with an error when the version already exists as a git tag, as a GitHub release, or as a PyPI version. The message SHALL name the version and each place where the version exists. When the release cannot get the data for one of these places, it SHALL stop with an error.

#### Scenario: Version already released

- **GIVEN** the tag `v0.2.0` and the PyPI version `0.2.0`
- **AND** a merge to `main` with the version `0.2.0`
- **WHEN** the release starts
- **THEN** the release stops with an error that names `0.2.0`, the tag, and PyPI
- **AND** nothing is built or published

#### Scenario: Version on PyPI only

- **GIVEN** no tag `v0.3.0` and the PyPI version `0.3.0`
- **AND** a merge to `main` with the version `0.3.0`
- **WHEN** the release starts
- **THEN** the release stops with an error that names `0.3.0` and PyPI

### Requirement: One build for all targets

The release SHALL run the checks, then build one wheel and one source distribution. The file names SHALL have the version from `pyproject.toml`. PyPI and the GitHub release SHALL get the same files. No release step SHALL build the files again.

#### Scenario: Same files in both places

- **WHEN** the release for version `0.2.0` completes
- **THEN** PyPI and the GitHub release `v0.2.0` have the same `cruxai-0.2.0-py3-none-any.whl` and `cruxai-0.2.0.tar.gz` files

#### Scenario: Check failure on main

- **GIVEN** a merge to `main` where a test fails
- **WHEN** the release runs the checks
- **THEN** the release stops before the build
- **AND** nothing is published

### Requirement: PyPI publication

The release SHALL publish the files to PyPI as the project `cruxai` with trusted publishing. The repository SHALL NOT keep a PyPI token. The publication SHALL run only in the `pypi` environment, so that the repository settings can limit it to `main` and can ask for an approval.

#### Scenario: Publication with trusted publishing

- **GIVEN** a trusted publisher on PyPI for the repository, the release workflow, and the `pypi` environment
- **WHEN** the release publishes version `0.2.0`
- **THEN** `pip install cruxai==0.2.0` installs that version
- **AND** the installed `cruxai` and `crai` commands run

#### Scenario: No trusted publisher

- **GIVEN** no trusted publisher on PyPI for the repository
- **WHEN** the release tries to publish
- **THEN** the publication fails
- **AND** no tag and no GitHub release are made

### Requirement: GitHub release

After the PyPI publication, the release SHALL make the tag `v<version>` on the merge commit and a GitHub release for that tag. The GitHub release SHALL have the wheel and the source distribution, and release notes made from the merged pull requests. The release SHALL NOT be a draft.

#### Scenario: GitHub release after publication

- **WHEN** the release for version `0.2.0` publishes to PyPI
- **THEN** the tag `v0.2.0` points to the merge commit
- **AND** the GitHub release `v0.2.0` has the two files and release notes

### Requirement: Pre-release mark on the GitHub release

When the version is a pre-release (`a`, `b`, `rc`, or `dev`), the GitHub release SHALL be marked as a pre-release, so that GitHub does not show it as the latest release. A stable or post release SHALL NOT be marked as a pre-release.

#### Scenario: Pre-release version

- **WHEN** the release for version `0.1.0a1` publishes to PyPI
- **THEN** the GitHub release `v0.1.0a1` is marked as a pre-release

#### Scenario: Stable version

- **WHEN** the release for version `0.1.0` publishes to PyPI
- **THEN** the GitHub release `v0.1.0` is not marked as a pre-release

### Requirement: Retry of a failed release step

When a release step fails after the version check, the user SHALL be able to run only the failed step again. That retry SHALL NOT run the version check again, and SHALL use the files of the first build. A new run of the full release for the same version SHALL fail at the version check when the version exists in one or more places.

#### Scenario: GitHub release fails after PyPI publication

- **GIVEN** a release that published `0.2.0` to PyPI, then failed to make the GitHub release
- **WHEN** the user runs the failed step again
- **THEN** the tag `v0.2.0` and the GitHub release are made with the files of the first build

#### Scenario: Full release run again

- **GIVEN** a release that published `0.2.0` to PyPI
- **WHEN** the user runs all steps of the release again
- **THEN** the release stops at the version check with an error that names PyPI

### Requirement: Least permissions

Each workflow SHALL give each step only the permissions that it needs. Only the GitHub release step SHALL have write access to the repository contents. Only the PyPI publication step SHALL get an OpenID Connect token. The workflows SHALL use no secret other than the token that GitHub gives to each run.

#### Scenario: Pull request from a fork

- **GIVEN** a pull request from a fork
- **WHEN** the checks and the version check run
- **THEN** they run with read access only
- **AND** they have no OpenID Connect token and no write access

### Requirement: One release at a time

Two releases SHALL NOT run at the same time. When a release is running, a new release SHALL wait until the first one completes. It SHALL NOT cancel the running release.

#### Scenario: Two merges in a short time

- **GIVEN** two pull requests that are merged one after the other
- **WHEN** the second release starts while the first one runs
- **THEN** the second release waits until the first one completes

### Requirement: Private repository

The checks, the version check, and the release SHALL work when the repository is private. Each step that reads repository data SHALL use the token that GitHub gives to the run. No step SHALL need a credential that the checkout keeps in the git configuration, or a personal token.

#### Scenario: Version check in a private repository

- **GIVEN** a private repository with the tag `v0.1.0a1`
- **AND** a pull request to `main` with the version `0.1.0a2`
- **WHEN** the version check runs
- **THEN** the check gets the tag `v0.1.0a1` and passes

#### Scenario: Existing tag in a private repository

- **GIVEN** a private repository with the tag `v0.1.0a1`
- **AND** a pull request to `main` with the version `0.1.0a1`
- **WHEN** the version check runs
- **THEN** the check fails with a message that names the tag `v0.1.0a1`

#### Scenario: More tags than one page

- **GIVEN** a repository with more tags than the GitHub API returns on one page
- **WHEN** the version check gets the tags
- **THEN** it uses the tags from all pages to find the latest released version

#### Scenario: Tag lookup fails

- **GIVEN** the GitHub API answers the tag request with an error
- **WHEN** the version check runs
- **THEN** the check fails with a message that says that it cannot get the tags
