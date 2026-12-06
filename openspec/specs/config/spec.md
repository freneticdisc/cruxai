# config Specification

## Purpose

Defines the `config.toml` file that tells crux which local and hosted models it can use and which models each pipeline stage uses. It also defines where crux finds the file and how crux validates it.

## Requirements

### Requirement: Configuration file lookup order

The tool SHALL use the first configuration file that it finds in this order: the `--config` option, the `CRUX_CONFIG` environment variable, the user configuration file `config.toml` in the platform user configuration directory for `crux`, and the bundled default configuration.

#### Scenario: Option has priority

- **GIVEN** a `--config` option and a `CRUX_CONFIG` variable that point to different files
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the file from the `--config` option

#### Scenario: User file has priority over the bundled default

- **GIVEN** no `--config` option, no `CRUX_CONFIG` variable, and a user configuration file
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the user configuration file

#### Scenario: No user file

- **GIVEN** no `--config` option, no `CRUX_CONFIG` variable, and no user configuration file
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the bundled default configuration

### Requirement: Explicit path must exist

When the `--config` option or the `CRUX_CONFIG` variable gives a path, and no file exists at that path, the tool SHALL show an error that names the path. The tool SHALL NOT use another configuration file in its place.

#### Scenario: Missing explicit file

- **WHEN** the user runs `crux --config /missing.toml "hello"`
- **THEN** the tool writes an error that names `/missing.toml` to standard error
- **AND** the tool exits with code 1

### Requirement: One file is the full configuration

The tool SHALL read only one configuration file. The tool SHALL NOT merge a user file with the bundled default. The file can omit a setting that has a documented default. The `[models]` registry MUST be in the file.

#### Scenario: Absent setting with a default

- **GIVEN** a user configuration file that has no `[cache]` section
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the documented defaults for the cache settings

#### Scenario: No model registry

- **GIVEN** a configuration file that has no `[models]` entries
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `models`

### Requirement: Model registry

The `[models.<alias>]` tables SHALL define each model one time. Each model SHALL have an `id` (the LiteLLM model string). Each model can have `local`, `context`, `cost_in`, `cost_out`, `api_key_env`, and `api_base`. All other sections SHALL refer to models by alias.

#### Scenario: Alias reference

- **GIVEN** `[models.sonnet]` with `id = "anthropic/claude-sonnet-5-5"`
- **AND** `route.fallback = "sonnet"`
- **WHEN** the tool loads the configuration
- **THEN** the route fallback model is the model with the id `anthropic/claude-sonnet-5-5`

#### Scenario: Unknown alias

- **GIVEN** `unify.judge_model = "gpt"` and no `[models.gpt]` table
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that names `unify.judge_model` and the alias `gpt`

### Requirement: Local model ids

A model with `local = true` MUST have an `id` that starts with `ollama_chat/`. A model with `local = false` MUST NOT have an `id` that starts with `ollama/` or `ollama_chat/`.

#### Scenario: Local model with a hosted id

- **GIVEN** a model with `local = true` and `id = "anthropic/claude-haiku-5-5"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for that model

#### Scenario: Ollama model that is not marked local

- **GIVEN** a model with `id = "ollama_chat/qwen3:4b"` and no `local = true`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for that model

### Requirement: Triage stays local

The models in `classify.model`, `session.rewrite_model`, and `defaults.local_model` MUST be local models. These models read the prompt text before routing, so the prompt must not go to a hosted provider at these steps.

#### Scenario: Hosted model for Classify

- **GIVEN** `classify.model = "sonnet"` and `[models.sonnet]` is not local
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that says `classify.model` must be a local model

### Requirement: Stage settings

The configuration SHALL have these sections, with these settings: `[ollama]` (`base_url`, `keep_alive`), `[defaults]` (`local_model`, `timeout_s`, `max_retries`), `[classify]` (`model`, `timeout_s`, `fanout_threshold`, `on_unavailable`), `[route]` (`simple`, `moderate`, `complex`, `fallback`, `fanout_max`), `[unify]` (`strategy`, `judge_model`), `[session]` (`refine_mode`, `rewrite_model`, `show_rewrite`), and `[cache]` (`enabled`, `ttl_days`, `path`).

#### Scenario: Bundled default is valid

- **WHEN** the tool validates the bundled default configuration
- **THEN** the validation passes

### Requirement: Value validation

The tool SHALL reject values that are out of range or not in the permitted set. `fanout_threshold` is from 0 to 1. `fanout_max` is 2 or more. Timeouts are more than 0. `max_retries` is 0 or more. `ttl_days` is 1 or more. Costs are 0 or more. Each route tier list has one or more aliases. The enums are: `on_unavailable` is `fallback` or `fail`, `strategy` is `judge` or `vote`, and `refine_mode` is `fold` or `revise`.

#### Scenario: Value out of range

- **GIVEN** `classify.fanout_threshold = 1.5`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `classify.fanout_threshold`

#### Scenario: Value not in the permitted set

- **GIVEN** `unify.strategy = "best"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `unify.strategy` that lists `judge` and `vote`

### Requirement: Unknown keys

The tool SHALL reject a key that the schema does not define, in all sections. This finds spelling errors in key names.

#### Scenario: Misspelled key

- **GIVEN** `[classify]` with the key `modle = "local-small"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `classify.modle`

### Requirement: No secrets in the configuration

The configuration SHALL refer to an API key only by the name of an environment variable (`api_key_env`). The schema SHALL NOT have a key for an API key value. Loading the configuration SHALL NOT require that the environment variable has a value. The tool SHALL NOT write API key values to standard output, standard error, or logs.

#### Scenario: API key value in the file

- **GIVEN** a model with `api_key = "sk-..."`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `api_key`
- **AND** the error does not contain the key value

#### Scenario: Environment variable is not set

- **GIVEN** a model with `api_key_env = "ANTHROPIC_API_KEY"` and that variable is not set
- **WHEN** the tool loads the configuration
- **THEN** the validation passes

### Requirement: Validation error report

When validation fails, the tool SHALL write all errors that it finds to standard error in one report. Each error SHALL name the configuration file and the dotted path of the setting. For a TOML syntax error, the error SHALL name the line and the column. The report SHALL NOT include a Python traceback or the value of the setting.

The tool checks the type and range of each value first. It checks alias references and local-model rules only when all values pass the first check.

#### Scenario: More than one value error

- **GIVEN** a configuration file with `classify.fanout_threshold = 1.5` and `route.fanout_max = 1`
- **WHEN** the tool loads the configuration
- **THEN** the report shows both errors, each with its dotted path

#### Scenario: More than one reference error

- **GIVEN** a configuration file where `unify.judge_model` and `route.fallback` refer to aliases that do not exist
- **WHEN** the tool loads the configuration
- **THEN** the report shows both errors, each with its dotted path

#### Scenario: TOML syntax error

- **GIVEN** a configuration file with a TOML syntax error on line 12
- **WHEN** the tool loads the configuration
- **THEN** the report names the file, line 12, and the column

### Requirement: Cache settings

The `[cache]` section SHALL set `enabled` (default `true`), `ttl_days` (default 30), and `path`. When `path` is absent, the cache path SHALL be the platform user cache directory for `crux`. Loading the configuration SHALL NOT make the cache directory.

#### Scenario: Default cache path

- **GIVEN** a configuration with no `cache.path`
- **WHEN** the tool loads the configuration
- **THEN** the cache path is the platform user cache directory for `crux`
- **AND** the tool does not make that directory
