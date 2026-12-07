# Tasks

## 1. Spike: reasoning and fast mode in LiteLLM

- [x] 1.1 Read the installed LiteLLM source (no live calls) to find how `acompletion` sends a reasoning value to `anthropic`, `openai`, and `ollama_chat` models (`reasoning_effort`, `think`), and how it asks for fast mode (for example `speed`, `service_tier`, or a provider-specific parameter). Record the parameter for each provider, and each value that LiteLLM changes or rejects, in the "Open Questions" section of `design.md`. Verify that each recorded parameter has a source file and line reference.

## 2. Schema

- [x] 2.1 Add the `Duration` type with the pattern `^([1-9][0-9]*)(ms|s|m|h)$` in `src/crux/config.py`. Add tests for `"500ms"`, `"15s"`, `"2m"`, `"1h"`, and errors for `"15"`, `"0s"`, `"1.5s"`, `"15 s"`, and `"1d"`.
- [x] 2.2 Add `ModelEntry`, `OllamaProvider`, `HostedProvider`, and the `Provider` union with a callable discriminator on `provider`. Add tests for a valid `ollama` entry, a valid hosted entry, an `ollama` entry with no `url`, a hosted entry with no key source, an empty `models` list, a model with no `description`, `fast = true` on an `ollama` model, `reasoning = ["low", "low"]`, and an error in one hosted entry that gives errors for the hosted shape only.
- [x] 2.3 Add `ModelChoice`, the new `ClassifySettings` (choice fields, `fanout_threshold`, `fanout_max`), the new `UnifySettings` (`judge_model` as a `ModelChoice`), and the new `Config` (`providers`, `classify`, `unify`, `cache`). Remove `ModelSpec`, `OllamaSettings`, `DefaultsSettings`, `RouteSettings`, and `SessionSettings`. Add tests for no `[[providers]]`, no `[classify]`, an absent `[cache]` that gets the defaults, and unknown-key errors for `[route]`, `[session]`, `[defaults]`, `[ollama]`, `classify.on_unavailable`, and `api_key = "sk-test-secret"` (the value is not in the report).
- [x] 2.4 Change `_field_issues` to write list indexes as `[i]` and to remove the union tag from the location. Add a test that a missing description in the second model of the first entry gives `providers[0].models[1].description`.

## 3. Second validation step

- [x] 3.1 Replace `check_references` with `check_rules`: uniqueness (hosted provider, `ollama` url, model name in a provider, `ollama` model name in all `ollama` entries), model references for `classify` and `unify.judge_model`, reasoning values in the model's list, `fast = true` only for a model with `fast`, and `classify.provider == "ollama"`. Add one test for each rule, and a test with two reference errors in one report.

## 4. Catalog and model resolution

- [x] 4.1 Add `ResolvedModel` and the catalog of all models (with `litellm_id` as `ollama_chat/<model>` or `<provider>/<model>`, and `api_base` from the entry `url`). Add tests that a configuration with two `ollama` entries and one hosted entry gives all models, also the Classify model, and that each Ollama model has the `url` of its own entry.
- [x] 4.2 Add `Config.resolve(choice)` with the defaults: for `ollama`, the last reasoning value; for hosted, no reasoning value; `fast` is `False` when the choice does not set it. Add tests for each default, for an explicit value, and for a model with no `reasoning` list.

## 5. API key and call settings

- [x] 5.1 Make `load_config` keep the directory of the configuration file. Add `read_api_key(provider, config_dir)`: the file has precedence, a relative path starts at `config_dir`, `~` is expanded, white space is removed, and a missing, unreadable, or empty file is an error that names the path, with no change to `api_key_env`. Add tests for the file only, the variable only, both set (the file wins), a missing file with the variable set (error, no fallback), an empty file, an unset variable, and a relative path. Verify that no error text contains a key value.
- [x] 5.2 Add the provider call settings with defaults (`timeout` 2 minutes, `max_retries` 2) and a way to get them as seconds and a retry count for a resolved model. Add tests for the defaults and for set values.

## 6. Network endpoints

- [x] 6.1 Set `LITELLM_LOCAL_MODEL_COST_MAP=True` in `src/crux/__init__.py` before any LiteLLM import. Add a test that the variable is `True` after `import crux`, also when the variable had a different value before. Verify that the existing test that `litellm` is not imported in a one-shot run still passes.

## 7. Bundled default and CLI

- [x] 7.1 Replace `src/crux/config.toml` with the content from `design.md`, with a comment header that explains each setting. Add a test that the bundled default passes validation and that its catalog has five models.
- [x] 7.2 Update the configuration content in `tests/test_cli.py` and `tests/conftest.py` to the new structure. Verify that `uv run crux config show` and `uv run crux config init` work with the new bundled default.

## 8. Documentation

- [x] 8.1 Update the "Configuration" section of `README.md`: the `[[providers]]` structure, `ollama` and hosted entries, `description`, `reasoning` from lowest to highest, `fast`, `api_key_file` and `api_key_env` with the precedence, durations, `[classify]` with the `ollama` rule, and the note that an old configuration file must be written again (`crux config init --force`). Verify that each command in the section runs as written with `uv run crux ...`.

## 9. One entry for each provider

- [x] 9.1 Move `url` from `OllamaProvider` to a new `OllamaModel` (required), and make `ResolvedModel.api_base` use the model `url` for `ollama`. Add tests for models on two servers, an `ollama` model with no `url`, a `url` on the `ollama` entry (unknown key), a `url` on a hosted model (unknown key), and a reference to an Ollama model that uses the `url` of that model.
- [x] 9.2 Change the uniqueness rules to one entry for each provider (`ollama` included) and one time for each model name in its provider. Remove the rules for Ollama urls and for Ollama model names across entries. Add tests for two `ollama` entries and for the same Ollama model two times in the entry with different urls.
- [x] 9.3 Write the bundled `config.toml` and the README examples with one `ollama` entry and inline `models` arrays, from `design.md`. Verify that the bundled default passes validation, that its catalog has five models with the expected urls, and that `uv run crux config show` and `uv run crux config init` work.

## 10. YAML configuration file

- [x] 10.1 Add `ruamel.yaml` with `uv add --raw ruamel.yaml`. Verify that `uv sync` passes and that `pyproject.toml` has no version specifier for it.
- [x] 10.2 Replace `tomllib` with `ruamel.yaml` (`typ="safe"`, `pure=True`) in `parse_config`, and give the data to `Config.model_validate`. Report a YAML syntax error and a duplicate key with line and column, with no key value in the duplicate-key message, and report a top level that is not a mapping. Add tests for `reasoning: [off, on]` as strings, a duplicate key (line, no value), a syntax error (line and column, no traceback), a list at the top level, an empty file, and a `!!python/object/apply` tag that gives an error.
- [x] 10.3 Rename the bundled default to `src/crux/config.yaml` and the user file to `config.yaml`. Remove `src/crux/config.toml`. Add a test that a `config.toml` in the user directory is not used. Verify that `uv run crux config show`, `config init`, and `config path` work with a temporary home directory.
- [x] 10.4 Change the configuration text in `tests/test_config.py` and `tests/test_cli.py` to YAML, and the test file names to `.yaml`. Verify that all earlier test cases still have a YAML equivalent.
- [x] 10.5 Change the "Configuration" section of `README.md` to YAML: file names, examples, the quote rule for text with `: `, and the migration note for `config.toml`. Verify that the README examples parse as a valid configuration.

## 11. Final checks

- [x] 11.1 Run all checks and verify that each one passes: `uv run ruff format --check`, `uv run ruff check`, `uv run mypy`, and `uv run pytest`.
- [x] 11.2 Run `openspec validate restructure-config --strict` and verify that it passes.
