# Tasks

## 1. Workflows

- [x] 1.1 Get the commit SHA of the latest release tag of each action (`actions/checkout`, `astral-sh/setup-uv`, `actions/upload-artifact`, `actions/download-artifact`, `pypa/gh-action-pypi-publish`) with `git ls-remote`, and read the inputs of each action at that commit. Write `.github/workflows/checks.yml` (`workflow_call`, job `test`: checkout with `persist-credentials: false`, setup-uv with the cache on `uv.lock`, `uv sync --locked`, `ruff format --check`, `ruff check`, `mypy`, `pytest`, `timeout-minutes: 15`, `permissions: contents: read`). Verify with a YAML parse that each action has a full SHA, each checkout has `persist-credentials: false`, and the job has only `contents: read`.
- [x] 1.2 Write `.github/workflows/version.yml` (`workflow_call` with the output `version`, job `check` with `contents: read`, no cache) with one step that gets the tags with `git ls-remote`, checks the version form and the tag order with an inline Python block that uses `packaging`, then looks up PyPI and the GitHub release with `curl` and a 10 second time-out. Verify on a local computer with a copy of the step (fake tags, the project Python) that: `0.1.0` with no tags, `0.2.0` after `v0.1.0`, `0.10.0` after `v0.9.0`, `1.0.0` after `v1.0.0rc1`, and other tags that are ignored all pass and write `version=<version>`; that the same version, a lower version, `0.2` (message names `0.2.0`), `1.0.0-RC1`, `1.2.3.4`, `1.0.0+abc`, and `banana` fail with no output; that an existing PyPI version fails; and that a GitHub error (HTTP 401) fails with a message that names GitHub.
- [x] 1.3 Write `.github/workflows/ci.yml` (`pull_request` and `push` with `branches-ignore: main`, `permissions: {}`, job `checks` that calls `checks.yml`, job `version` that calls `version.yml` only when `github.base_ref` is `main`). Verify with a YAML parse that no job has write permissions or `id-token`.
- [x] 1.4 Write `.github/workflows/release.yml` (`push` to `main`, `permissions: {}`, `concurrency: {group: release, cancel-in-progress: false}`, job `guard` with the merged pull request check (`gh api` with a `--jq` filter), jobs `version` and `checks` that call the reusable workflows, `build`, `pypi` with `environment: pypi` and `id-token: write`, `github-release` with `contents: write`, as in design.md). `build` fails when the file names in `dist/` do not have the version from `version`. No build or publish job uses a cache. Verify the `--jq` filter with `jq` on sample answers (merged, none, not merged, other base, other merge commit), and verify with a YAML parse that only `pypi` has `id-token: write`, only `github-release` has `contents: write`, and no `run` script has a `${{ }}` expression.
- [x] 1.5 Verify the build step on a local computer: run `uv build`, and check that `dist/` has `cruxai-0.1.0-py3-none-any.whl` and `cruxai-0.1.0.tar.gz`, and that the wheel lists the `cruxai` and `crai` commands. Remove `dist/` after the check.
- [x] 1.6 Add the `prerelease` output to `version.yml` (`true` for `a`, `b`, `rc`, or `.dev` in the normalized version), and pass `--prerelease` to `gh release create` in `release.yml` when it is `true`. Verify with the local copy of the version step that `0.1.0a1`, `0.1.0b2`, `0.1.0rc1`, `0.1.0.dev1`, and `0.1.0a1.dev2` give `prerelease=true`, and `0.1.0` and `0.1.0.post1` give `prerelease=false`. Verify with a fake `gh` that the release command has `--prerelease` only for `true`, and no empty argument for `false`.
- [ ] 1.7 Run `uvx --from actionlint-py actionlint` and `uvx zizmor .github/workflows`, and fix each finding. Verify that both report no findings. This needs a package index that has the two tools.

## 2. Documentation

- [x] 2.1 Add a release section to `README.md`: each merge to `main` is a release, how to bump the version (`uv version --bump patch|minor|major`, which also updates `uv.lock`), what the `version / check` check does, how to run the failed step of a release again, and the repository settings from design.md (the pending trusted publisher, the `pypi` environment, and the `main` ruleset with the check names `checks / test` and `version / check`). Verify that each command in the section runs as written (for `uv version --bump`, use `--dry-run`).

## 3. Final checks

- [x] 3.1 Run all checks and verify that each one passes: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`, and `uv run pytest`. Run `openspec validate add-release-workflow --strict` and verify that it passes.

## Workflow follow-up

- The user adds the pending trusted publisher on PyPI, the `pypi` environment, and the `main` ruleset, as the README lists.
- Push `init-concept` and verify that `checks / test` runs on GitHub with Python 3.15 and passes.
- Open the pull request from `init-concept` to `main`, and verify that `version / check` passes.
- After the merge, verify the first release: the PyPI page for `cruxai`, `uv tool install cruxai` with `cruxai --help` and `crai --help`, the tag `v<version>`, and the GitHub release with the two files.
- Archive `rename-to-cruxai` and this change.
