# Tasks

## 1. Package and command

- [x] 1.1 Move `src/crux/` to `src/cruxai/` with `git mv`. In `pyproject.toml`, set `name = "cruxai"` and the script `cruxai = "cruxai.cli:main"`, then run `uv lock`. Verify that `uv sync` passes and that `uv run cruxai --help` runs.
- [x] 1.2 Change all imports and monkeypatch targets from `crux.` to `cruxai.` in `src/` and `tests/`. Verify that `uv run mypy` passes and that no `from crux` or `"crux.` string remains.
- [x] 1.3 Add the script `crai = "cruxai.cli:main"` to `[project.scripts]` in `pyproject.toml`, then run `uv lock` and `uv sync`. Add a test that reads the installed entry points and checks that `cruxai` and `crai` both point to `cruxai.cli:main`. Verify that `uv run crai config path` gives the same output as `uv run cruxai config path`, and that the built wheel lists both commands.

## 2. Names that users see

- [x] 2.1 Set `APP_NAME = "cruxai"` and `ENV_VAR = "CRUXAI_CONFIG"`, change the message prefix to `cruxai:`, and change the help text and the comments in `config.yaml` to the new command name. Change the tests that check these names. Add a test that the user configuration path and the default cache path use the `cruxai` directory, and that `CRUX_CONFIG` has no effect. Verify that `uv run pytest` passes.

## 3. Documentation

- [x] 3.1 Change `README.md` to the new name: title, install and run commands (`uv run cruxai ...`), `CRUXAI_CONFIG`, and the configuration directory. Keep the "Classify, Route, Unify, eXecute" tagline. Verify that each command in the README runs as written.

## 4. Final checks

- [x] 4.1 Run all checks and verify that each one passes: `uv run ruff format --check`, `uv run ruff check`, `uv run mypy`, and `uv run pytest`.
- [x] 4.2 Search the repository, except `openspec/changes/archive/` and `openspec/config.yaml`, for the old names (`crux` as a command, package, or directory, and `CRUX_CONFIG`), and verify that only intended references remain. Run `openspec validate rename-to-cruxai --strict` and verify that it passes.
