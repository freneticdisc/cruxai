# Design

## Context

`version.yml` reads the tags with `git ls-remote --tags --refs origin 'refs/tags/v*'`. The checkout before it sets `persist-credentials: false`, so `origin` has no credentials. This works for a public repository and fails for a private one. The other steps that read repository data use the run token: the merged pull request check (`gh api` with `GH_TOKEN`) and the GitHub release lookup (`curl` with `Authorization: Bearer`). For the motivation, see proposal.md (Why).

This change does not touch the pipeline. The workflows do not select a provider or a model, do not call an LLM, and do not use the pipeline cache.

## Goals / Non-Goals

**Goals:**

- Get the tags in a private repository with no new permission and no new secret.
- Keep the step output the same: one tag name per line, in `tags`.

**Non-Goals:**

- A change to the version rules or to the PyPI and GitHub release lookups.

## Decisions

### `gh api --paginate` on the tags endpoint

```
tags="$(gh api --paginate "repos/${GITHUB_REPOSITORY}/tags?per_page=100" --jq '.[].name')" \
  || { echo "cannot get the tags: the GitHub API request failed" >&2; exit 1; }
```

The step gets `GH_TOKEN: ${{ github.token }}`. `gh` is installed on the GitHub runners, and `release.yml` already uses it. `--paginate` follows the `Link` header, so the step gets all tags, not only the first page. `--jq '.[].name'` gives one name per line, as `git ls-remote | cut | sed` did. The Python block already ignores names that do not start with `v` or are not versions, so the endpoint does not need a `v*` filter. `gh api` exits with a non-zero code for an HTTP error, so the error branch covers the "Tag lookup fails" scenario. The time-out is the job `timeout-minutes: 10`.

Alternatives:

- `git -c http.extraheader="Authorization: ..." ls-remote`. It puts the token in a command line, where a log or a process list can show it.
- `persist-credentials: true` on the checkout. Then each later step can read the token from the git configuration, which zizmor reports and the `release` spec does not allow.
- `GET /repos/{repo}/git/matching-refs/tags/v`. It filters on `v`, but its pagination is not documented as clearly as the tags endpoint.

## Risks / Trade-offs

- [The tags endpoint returns tag names in the order that GitHub selects, not by version.] → The Python block sorts with `packaging` and takes the maximum. The order has no effect.
- [Many tags give many pages.] → The step asks for 100 tags on each page (`per_page=100`), the API maximum, so 100 tags need one request.
- [PEP 740 attestations from a private repository record the repository name and the workflow in the public Sigstore transparency log.] → The PyPI trusted publisher already names the repository. If the name must stay private, set `attestations: false` on the PyPI step in a separate change.

## Migration Plan

Merge this change on `init-concept` before the pull request to `main`. The first `version / check` run then uses the API.
