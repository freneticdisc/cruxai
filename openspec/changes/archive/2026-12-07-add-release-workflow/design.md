# Design

## Context

The repository has no `.github/` directory and no tags. `origin/main` has only the first commit. The project builds with `uv_build`, which reads a fixed `version` from `pyproject.toml`. It cannot get the version from a git tag. The checks run with `uv run` and need Python 3.15, which `uv` can download. The tests mock LiteLLM and use temporary directories, so they need no network access to a provider. For the motivation, see proposal.md (Why).

## Goals / Non-Goals

**Goals:**

- One definition of the checks, used for pull requests, feature branch pushes, and releases.
- All release logic in the workflow files, with no separate script and no new project dependency.
- A release that the user can make again for one failed step, with no new build.

**Non-Goals:**

- LLM provider selection, fan-out, retry, and the pipeline cache. This change does not touch the pipeline. The tool does not select a provider or a model in the workflows, and the workflows do not call an LLM.
- Automatic setup of the repository settings.

## Decisions

### Four workflow files

```
.github/workflows/checks.yml    on: workflow_call            job: test
.github/workflows/version.yml   on: workflow_call            job: check     outputs: version, prerelease
.github/workflows/ci.yml        on: pull_request             jobs: checks (calls checks.yml), version (calls version.yml)
                                    push (branches-ignore: main)
.github/workflows/release.yml   on: push (branches: main)    jobs: guard -> version, checks -> build -> pypi -> github-release
```

`checks.yml` and `version.yml` are reusable workflows, so the release runs the same checks and the same version check as the pull request. The alternative, one file with `if:` conditions on each job, mixes pull request and release permissions in one file and makes the triggers hard to read.

In `ci.yml`, the `version` job runs only when `github.base_ref` is `main`. The required checks in the ruleset are `checks / test` and `version / check`. GitHub gives a job of a called workflow the name `<caller job> / <called job>`.

### Release flow and retry

```
push to main
  |
  v
guard           contents: read, pull-requests: read
  |  gh api repos/{repo}/commits/{sha}/pulls
  |  -> a PR merged into main with merge_commit_sha == SHA ?
  v
version         uses version.yml (contents: read)          checks   uses checks.yml (contents: read)
  |  version normalized, > latest v* tag,                    |
  |  not on PyPI, no GitHub release ?                         |
  |  outputs: version, prerelease                             |
  +---------------------------+-------------------------------+
                              v
build           contents: read
  |  uv build -> dist/cruxai-<version>-py3-none-any.whl, dist/cruxai-<version>.tar.gz
  |  fail if the file names do not have <version>
  |  upload artifact "dist"
  v
pypi            environment: pypi, id-token: write
  |  download "dist" -> pypa/gh-action-pypi-publish (trusted publishing)
  v
github-release  contents: write
     download "dist" -> gh release create v<version> dist/* --target $GITHUB_SHA --generate-notes [--prerelease]
```

PyPI comes before the tag and the GitHub release, because a PyPI version cannot be uploaded again or replaced, but a tag and a GitHub release can be deleted and made again. When `pypi` fails, nothing is public. When `github-release` fails, the user uses "Re-run failed jobs". GitHub then runs only the failed job and the jobs after it. The `guard` and `version` jobs do not run again, so the version check does not stop the retry, and the job downloads the artifact of the first build. `gh release create` uses an existing tag when the first try made the tag and then failed.

A new full run (a new push or "Re-run all jobs") runs `version` again and fails when the version exists in one or more places. This is the required behavior.

There is no automatic retry and no fallback. Each job has `timeout-minutes` (15 for `test`, 10 for the others), so a job that stops responding does not run for the GitHub limit of 6 hours.

### Release checks in the workflow files

The merged pull request check is a step in `guard`. The version checks are one step in `version.yml`. There is no separate script, so the project has no release code to install, test, or type-check.

| Check | Source | "Not found" | Error |
|---|---|---|---|
| merged pull request | `gh api repos/{repo}/commits/{sha}/pulls` with a `--jq` filter | no merged PR into `main` with `merge_commit_sha == sha` -> fail | `gh api` fails -> fail |
| version | `pyproject.toml` with `tomllib` | - | missing or not valid -> fail |
| tags | `git ls-remote --tags --refs origin 'refs/tags/v*'` | no `v*` tags -> no latest version | command fails -> fail |
| PyPI version | `curl https://pypi.org/pypi/cruxai/<version>/json` | HTTP 404 | other status, time-out (10 s) -> fail |
| GitHub release | `curl https://api.github.com/repos/{repo}/releases/tags/v<version>` with the run token | HTTP 404 | other status, time-out (10 s) -> fail |

The merged pull request check compares `merge_commit_sha` with the pushed SHA. This is true for the three merge methods: a merge commit, a squash merge, and a rebase merge (where it is the last commit of the push).

The version form and the tag comparison use a short inline Python block that `uv run --no-project --with packaging` runs. `packaging.version.Version` compares the versions (PEP 440), so `0.10.0 > 0.9.0` and `1.0.0rc1 < 1.0.0`. A shell comparison such as `sort -V` puts `1.0.0rc1` after `1.0.0`, which is wrong. The normalized form is the PEP 440 normalized form with three release numbers, as `uv version --bump` writes it. PEP 440 alone keeps `0.2` as `0.2`, so the block adds the zeros to make the form that it compares with. A local part (`+abc`) is an error, because PyPI does not accept it. The block exits with 2 for a form error, so the step stops before the lookups, and with 1 for a tag error, so the step also reports PyPI and the GitHub release.

The step prints each failed condition to standard error, exits with 1 when there is one or more, and writes `version=<version>` to `$GITHUB_OUTPUT` only when all checks pass. No step puts a `${{ }}` expression in a `run` script. The values come in through environment variables.

Alternatives:

- A Python script in `scripts/` with tests. It gives test coverage, but adds a file, a dev dependency, and tool settings for code that only the workflows use.
- A check in `src/cruxai/`. Each user would then install release code.

### PyPI upload with the PyPA action

`pypa/gh-action-pypi-publish` uses trusted publishing with no input, and also uploads signed attestations (PEP 740) by default. The alternative, `uv publish --trusted-publishing always`, keeps the tool set small but does not make attestations. The upload does not use `skip-existing`, so a file that PyPI already has makes the job fail.

### GitHub release with `gh`

`gh release create` is installed on the GitHub runners and needs only the run token with `contents: write`. `--target $GITHUB_SHA` makes the tag on the merge commit when the tag does not exist. `--generate-notes` makes the notes from the merged pull requests. `version.yml` also outputs `prerelease`. It is `true` when the normalized version has `a`, `b`, `rc`, or `.dev` and a number, the same set that `packaging` calls a pre-release. With `true`, the job adds `--prerelease`, so GitHub does not show the release as the latest one. The alternative, a third-party release action, adds a dependency for no gain.

### Action versions

Each action is pinned to a full commit SHA, with the version tag in a comment, for example `actions/checkout@<sha> # v5.0.0`. The task resolves the SHA of the latest release tag of each action when it writes the files. A tag can move, but a SHA cannot.

Each `actions/checkout` step sets `persist-credentials: false`, so later steps cannot use the token that the checkout keeps in the git configuration. Each workflow sets `permissions: {}` at the top, and each job sets only its own permissions.

### Python and dependency cache

`astral-sh/setup-uv` installs uv. `uv sync --locked` installs Python 3.15 from `requires-python` and the locked dependencies. There is no `actions/setup-python` step. `--locked` makes the checks fail when `uv.lock` does not agree with `pyproject.toml`. This is also true when a pull request changes the version without `uv lock`. `uv version --bump <part>` changes both files.

`checks.yml` turns on the setup-uv cache. The cache key is a hash of `uv.lock`, so a change to `uv.lock` makes a new cache entry, and GitHub removes entries that are not used for 7 days. A cache hit saves the download of the dependencies, about 1 minute for each run. There is no LLM cost. The jobs in `release.yml` that build or publish do not use a cache, so a cache entry made by another workflow cannot change the release files.

### One release at a time

`release.yml` sets `concurrency: {group: release, cancel-in-progress: false}`. A second release waits until the first completes.

### Repository settings that the user sets

The README release section lists these:

- PyPI, pending trusted publisher: project `cruxai`, owner `freneticdisc`, repository `cruxai`, workflow `release.yml`, environment `pypi`.
- GitHub environment `pypi`: deployment branches `main` only. Required reviewers are optional. With a reviewer, each PyPI upload waits for an approval.
- GitHub ruleset on `main`: require a pull request, require the status checks `checks / test` and `version / check`, require branches to be up to date before a merge, block force pushes, and block deletions.

## Risks / Trade-offs

- [GitHub keeps only one waiting run for a concurrency group. A third merge while one release runs and one waits cancels the waiting one.] → The user runs the canceled run again. Its `version` check passes, because its version was never released. The ruleset rule "up to date before a merge" makes merges one at a time, which makes this rare.
- [Two pull requests can each pass the version check with the same new version.] → The rule "up to date before a merge" makes the second pull request run its checks again after the first merge. Its version check then fails. When it gets past this, the `version` job of the release fails, and nothing is published.
- [An administrator can go around the ruleset.] → `guard` fails for a commit that does not come from a merged pull request.
- [A PyPI upload cannot be undone.] → PyPI is the first publication step. The optional reviewer on the `pypi` environment is a last stop. A bad version can be yanked on PyPI, and the next pull request bumps the version.
- [The first merge of the current work to `main` publishes a version where the pipeline is still a stub.] → The first version is the pre-release `0.1.0a1`. Installers do not select a pre-release when a stable release exists, and the version tells users that the tool is not complete.
- [A re-run job may not get the artifact of the first try.] → GitHub keeps an artifact for the workflow run, not for one try of a job, so a re-run job can download it. The first real release verifies this (see the Workflow follow-up in tasks.md). If it is not true, the user runs all jobs again with a new version.

## Migration Plan

1. Complete `rename-to-cruxai`, then implement this change on `init-concept`.
2. The user adds the pending trusted publisher on PyPI, the `pypi` environment, and the `main` ruleset.
3. The user opens a pull request from `init-concept` to `main`. `checks / test` and `version / check` run. `version / check` passes for the first version, `0.1.0a1`, because there are no tags.
4. The merge starts the first release.

Rollback: delete the workflow files. A release that is published stays on PyPI. It can only be yanked.
