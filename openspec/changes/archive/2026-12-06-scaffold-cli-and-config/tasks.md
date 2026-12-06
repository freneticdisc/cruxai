# Tasks

## 1. Project setup

- [x] 1.1 Run `uv init --package --name crux --no-pin-python` in the repository root, then set `requires-python = ">=3.15,<3.16"` and the `crux = "crux.cli:main"` script in `pyproject.toml`. Verify that no `.python-version` file exists, and that the existing `README.md` and `.gitignore` did not change.
- [x] 1.2 Add the runtime dependencies (`litellm`, `cyclopts`, `platformdirs`, `pydantic`) and the development dependencies (`pytest`, `pytest-asyncio`, `ruff`, `mypy`) with `uv add`. Verify that `uv sync` passes, that `uv run python --version` shows 3.15, and that `uv.lock` has litellm 1.112 or later.
- [x] 1.3 Configure ruff, mypy (strict, `files = ["src", "tests"]`), and pytest in `pyproject.toml`. Add `tests/conftest.py` with an autouse fixture that sets the platformdirs configuration and cache directories to `tmp_path` and removes `CRUX_CONFIG`. Verify that `uv run ruff check`, `uv run mypy`, and `uv run pytest` run with no errors on the empty package.

## 2. Configuration schema and validation

- [x] 2.1 Add the pydantic schema in `src/crux/config.py` for the model registry and the sections `ollama`, `defaults`, `classify`, `route`, `unify`, `session`, and `cache`, with `extra="forbid"`, the ranges, the enums, and the defaults from design.md. Add tests for values out of range, values not in an enum, a misspelled key, an absent `[cache]` section that gets the defaults, and no `[models]` entries.
- [x] 2.2 Add the reference checks (alias exists, `classify.model`, `session.rewrite_model`, and `defaults.local_model` are local, the `ollama_chat/` prefix agrees with `local`) as one function that collects all errors. Add tests for each rule and for two reference errors in one report.
- [x] 2.3 Add the error report: dotted path and message for each error, the file name, the line and column for a TOML syntax error, no traceback, and no setting values. Add tests that check the report text, also a test where `api_key = "sk-test-secret"` does not appear in the report.
- [x] 2.4 Add `src/crux/config.toml` with the content from design.md and load it with `importlib.resources`. Add a test that the bundled default passes validation.

## 3. Configuration file lookup

- [x] 3.1 Add the lookup in this order: `--config` option, `CRUX_CONFIG`, user `config.toml` in `user_config_dir("crux")`, bundled default. Return the path and the source name. Add tests for each source, for the priority order, and for a missing explicit path that gives an error and no fallback.
- [x] 3.2 Make the default cache path `user_cache_dir("crux")` when `cache.path` is absent, and do not make the directory. Add a test that the cache directory does not exist after the configuration loads.

## 4. CLI

- [x] 4.1 Add the cyclopts app in `src/crux/cli.py` with the default command (`*words`, `--config`) and `main()`. Join the words, show a usage error with exit code 2 for an empty prompt, and load the configuration before a session. Add tests for quoted and unquoted prompts, an empty prompt, `crux -- config path` as a prompt, an unknown option (exit code 2), and a configuration that is not valid (exit code 1, no session).
- [x] 4.2 Add the pipeline stub that raises `PipelineUnavailable`, and the one-shot path that writes the message to standard error with exit code 1. Add a test for the stub message and the exit code, and a test that `litellm` is not in `sys.modules` after a one-shot run.
- [x] 4.3 Add `crux config path`, `crux config show`, and `crux config init [--force]`. Add tests for the path and source output, the user path in the `config path` output when no user file exists, `show` with a valid and a file that is not valid, `init` on a new directory, `init` when the file exists (no change, exit code 1, message about `--force`), and `init --force`.

## 5. Interactive session

- [x] 5.1 Add `Session` and the interactive loop in `src/crux/session.py` with the `ask> ` and `refine> ` prompts, optional `readline`, and input and output functions as parameters. Add tests that the first line becomes the ask and later lines become refinements, and that a line of only white space is ignored.
- [x] 5.2 Add the session commands `/new`, `/help`, `/exit`, and `/quit`, the unknown-command error, and exit code 0 on `EOFError` and `KeyboardInterrupt`. Add a test for each command and for each way to stop.
- [x] 5.3 Connect the loop to the default command when there are no words: start the loop when standard input is a terminal, otherwise show a usage error with exit code 2. Show the pipeline stub message after each ask or refinement and continue. Add tests with a terminal and with no terminal for standard input.

## 6. Documentation

- [x] 6.1 Add a "Usage" and a "Configuration" section to `README.md`: the two modes, the session commands, `--` for a prompt that starts with `config`, the `config` subcommands, the file lookup order, and `api_key_env`. Verify that each command in the README runs as written with `uv run crux ...`.

## 7. Final checks

- [x] 7.1 Run all checks and verify that each one passes: `uv run ruff format --check`, `uv run ruff check`, `uv run mypy`, and `uv run pytest`.
