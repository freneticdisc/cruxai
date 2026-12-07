# Tasks

## 1. Tag lookup

- [x] 1.1 In `.github/workflows/version.yml`, replace the `git ls-remote` line with `gh api --paginate "repos/${GITHUB_REPOSITORY}/tags?per_page=100" --jq '.[].name'` and the error message "cannot get the tags: the GitHub API request failed", and add `GH_TOKEN: ${{ github.token }}` to the step environment. Keep `persist-credentials: false` and `contents: read`. Verify with a YAML parse that the job permissions are only `contents: read`, the checkout keeps `persist-credentials: false`, and no `run` script has a `${{ }}` expression.
- [x] 1.2 Test the step on a local computer with a copy of it and a fake `gh` that prints tag names over two pages: verify that `0.1.0a2` passes after `v0.1.0a1`, that `0.1.0a1` fails with a message that names the tag `v0.1.0a1`, that a tag on the second page counts for the latest version, and that a fake `gh` that exits with 1 makes the step fail with "cannot get the tags". Verify the `--jq '.[].name'` filter with `jq` on a sample answer of the tags endpoint.

## 2. Final checks

- [x] 2.1 Run all checks and verify that each one passes: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`, and `uv run pytest`. Run `openspec validate fix-version-check-private-repo --strict` and verify that it passes.

## Workflow follow-up

- Push `init-concept`, open the pull request to `main`, and verify that `version / check` passes on GitHub with the tag lookup through the API.
- If the repository name must stay private, decide about `attestations: false` for the PyPI step in a separate change.
