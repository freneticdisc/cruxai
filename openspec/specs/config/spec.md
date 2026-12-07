# config Specification

## Purpose

Defines the `config.yaml` file that tells cruxai which local and hosted models it can use and which models each pipeline stage uses. It also defines where cruxai finds the file and how cruxai validates it.

## Requirements

### Requirement: Configuration file lookup order

The tool SHALL use the first configuration file that it finds in this order: the `--config` option, the `CRUXAI_CONFIG` environment variable, the user configuration file `config.yaml` in the platform user configuration directory for `cruxai`, and the bundled default configuration.

#### Scenario: Option has priority

- **GIVEN** a `--config` option and a `CRUXAI_CONFIG` variable that point to different files
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the file from the `--config` option

#### Scenario: User file has priority over the bundled default

- **GIVEN** no `--config` option, no `CRUXAI_CONFIG` variable, and a user configuration file
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the user configuration file

#### Scenario: No user file

- **GIVEN** no `--config` option, no `CRUXAI_CONFIG` variable, and no user configuration file
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the bundled default configuration

#### Scenario: Old TOML user file

- **GIVEN** a user configuration file `config.toml` and no `config.yaml` in the user configuration directory
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the bundled default configuration

### Requirement: Explicit path must exist

When the `--config` option or the `CRUXAI_CONFIG` variable gives a path, and no file exists at that path, the tool SHALL show an error that names the path. The tool SHALL NOT use another configuration file in its place.

#### Scenario: Missing explicit file

- **WHEN** the user runs `cruxai --config /missing.toml "hello"`
- **THEN** the tool writes an error that names `/missing.toml` to standard error
- **AND** the tool exits with code 1

### Requirement: One file is the full configuration

The tool SHALL read only one configuration file. The tool SHALL NOT merge a user file with the bundled default. The file can omit a setting that has a documented default. The `providers` array and the `classify` section MUST be in the file.

#### Scenario: Absent setting with a default

- **GIVEN** a user configuration file that has no `cache` section
- **WHEN** the tool loads the configuration
- **THEN** the tool uses the documented defaults for the cache settings

#### Scenario: No model registry

- **GIVEN** a configuration file that has no `providers` entries
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `providers`

### Requirement: Triage stays local

The `classify` model choice MUST have `provider: "ollama"`. The Classify model reads the prompt text before the tool selects a model, so the prompt must not go to a hosted provider at this step.

#### Scenario: Hosted model for Classify

- **GIVEN** `classify` with `provider: "anthropic"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that says `classify.provider` must be `ollama`

### Requirement: Stage settings

The configuration SHALL have these sections, with these settings: `providers` (`provider`, `url` for a hosted provider, `api_key_file`, `api_key_env`, `timeout`, `max_retries`, `models`), each model (`model`, `url` for an `ollama` model, `description`, `reasoning`, `fast`, `context`, `cost_in`, `cost_out`), `classify` (`provider`, `model`, `reasoning`, `fanout_threshold`, `fanout_max`), `unify` (`strategy`, `judge_model`), and `cache` (`enabled`, `ttl_days`, `path`).

#### Scenario: Bundled default is valid

- **WHEN** the tool validates the bundled default configuration
- **THEN** the validation passes

#### Scenario: Removed section

- **GIVEN** a configuration file with a `route` section
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `route`

### Requirement: Value validation

The tool SHALL reject values that are out of range or not in the permitted set. `fanout_threshold` is from 0 to 1. `fanout_max` is 2 or more. `max_retries` is 0 or more. `ttl_days` is 1 or more. `context` is more than 0. Costs are 0 or more. A `reasoning` list has one or more values, and each value occurs one time. The enum is: `strategy` is `judge` or `vote`.

#### Scenario: Value out of range

- **GIVEN** `classify.fanout_threshold: 1.5`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `classify.fanout_threshold`

#### Scenario: Value not in the permitted set

- **GIVEN** `unify.strategy: "best"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `unify.strategy` that lists `judge` and `vote`

#### Scenario: Same reasoning value two times

- **GIVEN** a model with `reasoning: ["low", "low"]`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `reasoning` of that model

### Requirement: Unknown keys

The tool SHALL reject a key that the schema does not define, in all sections. This finds spelling errors in key names.

#### Scenario: Misspelled key

- **GIVEN** `[classify]` with the key `modle = "local-small"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for `classify.modle`

### Requirement: No secrets in the configuration

The configuration SHALL refer to an API key only by the name of an environment variable (`api_key_env`) or the path of a file (`api_key_file`). The schema SHALL NOT have a key for an API key value. Loading the configuration SHALL NOT require that the environment variable has a value or that the file exists. The tool SHALL NOT write API key values to standard output, standard error, or logs.

#### Scenario: API key value in the file

- **GIVEN** a provider entry with `api_key: "sk-..."`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `api_key`
- **AND** the error does not contain the key value

#### Scenario: Environment variable is not set

- **GIVEN** a provider entry with `api_key_env: "ANTHROPIC_API_KEY"` and that variable is not set
- **WHEN** the tool loads the configuration
- **THEN** the validation passes

### Requirement: Cache settings

The `[cache]` section SHALL set `enabled` (default `true`), `ttl_days` (default 30), and `path`. When `path` is absent, the cache path SHALL be the platform user cache directory for `cruxai`. Loading the configuration SHALL NOT make the cache directory.

#### Scenario: Default cache path

- **GIVEN** a configuration with no `cache.path`
- **WHEN** the tool loads the configuration
- **THEN** the cache path is the platform user cache directory for `cruxai`
- **AND** the tool does not make that directory

### Requirement: YAML file format

The configuration file SHALL be a YAML 1.2 file with a mapping at the top level. The tool SHALL read plain words such as `off`, `on`, `yes`, and `no` as strings, not as booleans. The tool SHALL reject a key that occurs two times in one mapping. The tool SHALL NOT run code or make objects from YAML tags.

#### Scenario: Words that YAML 1.1 reads as booleans

- **GIVEN** a model with `reasoning: [off, on]`
- **WHEN** the tool loads the configuration
- **THEN** the reasoning values are the strings `off` and `on`

#### Scenario: Key two times in one mapping

- **GIVEN** a `classify` section with the key `model` on line 40 and again on line 41
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that names line 41 and says that the key occurs two times
- **AND** the error does not contain the value of the key

#### Scenario: File that is not a mapping

- **GIVEN** a configuration file that contains only a list
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that says the file must contain a mapping

#### Scenario: YAML tag that makes an object

- **GIVEN** a configuration file with the tag `!!python/object/apply:os.system`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error and does not run code

### Requirement: Provider entries

The `providers` list SHALL define each provider that the tool can call. Each entry SHALL have a `provider` name and a `models` list with one or more models. The value `ollama` is a self-hosted provider. All other values are hosted providers. Each provider SHALL occur in one entry only.

#### Scenario: Two entries for one hosted provider

- **GIVEN** two `providers` entries with `provider: "anthropic"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the second entry that names the provider `anthropic`

#### Scenario: Two Ollama entries

- **GIVEN** two `providers` entries with `provider: "ollama"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the second entry that names the provider `ollama`

#### Scenario: Provider with no models

- **GIVEN** a `providers` entry with an empty `models` list
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `models` list of that entry

### Requirement: Ollama endpoints

Each model of the `ollama` entry MUST have a `url`. The `ollama` entry itself MUST NOT have a `url`. Models can have the same `url` or different ones. The tool SHALL use the `url` as the only information about the server. The tool SHALL NOT start the server, or load, pull, or unload models on it.

#### Scenario: Models on two Ollama servers

- **GIVEN** an `ollama` model with `url: "http://10.0.0.5:11434"` and an `ollama` model with `url: "http://10.0.0.6:11500"`
- **WHEN** the tool loads the configuration
- **THEN** the validation passes

#### Scenario: Ollama model with no url

- **GIVEN** an `ollama` model with no `url`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `url` of that model

#### Scenario: url on the Ollama entry

- **GIVEN** an `ollama` entry with a `url`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `url` of that entry

### Requirement: Model entries

Each model in a `models` list SHALL have a `model` name and a `description`. A model name SHALL occur one time in its provider. A model can have `reasoning`, `fast`, `context`, `cost_in`, and `cost_out`. Only an `ollama` model can have `url`.

#### Scenario: Model with no description

- **GIVEN** a model with no `description`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `description` of that model

#### Scenario: Same model two times in a provider

- **GIVEN** an `ollama` entry that lists `model: "qwen3:4b"` two times, with different `url` values
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that names `qwen3:4b`

#### Scenario: url on a hosted model

- **GIVEN** a hosted model with a `url`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `url` of that model

### Requirement: Model references

A setting that selects a model SHALL use a model choice with a `provider` and a `model`. A model choice can also have `reasoning` and `fast`. The `provider` and the `model` MUST identify a model in `providers`. For an `ollama` model, the tool SHALL use the `url` of that model.

#### Scenario: Reference to an Ollama model

- **GIVEN** an `ollama` model `qwen3:14b` with `url: "http://10.0.0.6:11500"`
- **AND** `unify.judge_model: { provider: "ollama", model: "qwen3:14b" }`
- **WHEN** the tool loads the configuration
- **THEN** the judge model uses the server at `http://10.0.0.6:11500`

#### Scenario: Reference to a model that does not exist

- **GIVEN** `unify.judge_model: { provider: "anthropic", model: "claude-x" }` and no such model
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that names `unify.judge_model`, the provider, and the model

### Requirement: Reasoning values

A model's `reasoning` list SHALL give the values that the model accepts, from the lowest to the highest. The user sets the values for each model. The tool SHALL send a value to the provider as it is in the configuration. A `reasoning` value in a model choice MUST be in that model's list.

#### Scenario: Value not in the model's list

- **GIVEN** a model with `reasoning: ["low", "medium", "high"]`
- **AND** a model choice for that model with `reasoning: "max"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error that names the model choice and lists the permitted values

#### Scenario: Reasoning for a model with no list

- **GIVEN** a model with no `reasoning` list
- **AND** a model choice for that model with `reasoning: "high"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `reasoning` of that model choice

### Requirement: Default reasoning value

When a model choice has no `reasoning` value, the tool SHALL use the last value in the list of an `ollama` model. For a hosted model, the tool SHALL send no reasoning value, so that the provider uses its own default.

#### Scenario: Ollama model with no value in the choice

- **GIVEN** an `ollama` model with `reasoning: ["none", "high"]` and a model choice for it with no `reasoning`
- **WHEN** the tool loads the configuration
- **THEN** the reasoning value for that model choice is `high`

#### Scenario: Hosted model with no value in the choice

- **GIVEN** a hosted model with a `reasoning` list and a model choice for it with no `reasoning`
- **WHEN** the tool loads the configuration
- **THEN** the model choice has no reasoning value

### Requirement: Fast mode

A hosted model can set `fast: true` when the provider has a fast mode for that model. An `ollama` model MUST NOT set `fast`. A model choice can set `fast: true` only for a model with `fast: true`. When a model choice does not set `fast`, the tool SHALL NOT ask for fast mode.

#### Scenario: Fast mode on an Ollama model

- **GIVEN** an `ollama` model with `fast: true`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `fast` of that model

#### Scenario: Fast mode for a model that does not have it

- **GIVEN** a hosted model with no `fast` setting and a model choice for it with `fast: true`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the `fast` of that model choice

### Requirement: API key source

A hosted provider entry MUST have `api_key_file`, `api_key_env`, or both. An `ollama` entry can have them. When both are set, the tool SHALL use `api_key_file` only. A relative `api_key_file` path starts at the directory of the configuration file. The file SHALL contain only the key. The tool removes white space at the start and at the end.

#### Scenario: Hosted provider with no key source

- **GIVEN** a hosted provider entry with no `api_key_file` and no `api_key_env`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for that entry

#### Scenario: Both sources are set

- **GIVEN** a provider entry with `api_key_file` and `api_key_env`
- **AND** the file and the environment variable contain different keys
- **WHEN** the tool reads the key
- **THEN** the tool uses the key from the file

#### Scenario: Relative key file path

- **GIVEN** the configuration file `/home/u/.config/cruxai/config.yaml` with `api_key_file: "keys/anthropic"`
- **WHEN** the tool reads the key
- **THEN** the tool reads `/home/u/.config/cruxai/keys/anthropic`

### Requirement: API key is read when the tool calls the model

The tool SHALL read the API key when it calls a model of that provider, not when it loads the configuration. When `api_key_file` is set and the file does not exist or is empty, the tool SHALL stop with an error that names the file. It SHALL NOT use `api_key_env` in its place. When only `api_key_env` is set and the variable is not set or is empty, the tool SHALL stop with an error that names the variable.

#### Scenario: Key file does not exist when the configuration loads

- **GIVEN** a provider entry with `api_key_file: "keys/anthropic"` and no file at that path
- **WHEN** the tool loads the configuration
- **THEN** the validation passes

#### Scenario: Key file is missing at call time

- **GIVEN** a provider entry with `api_key_file` and `api_key_env`, no file at the path, and the variable is set
- **WHEN** the tool reads the key for that provider
- **THEN** the tool stops with an error that names the file path
- **AND** the error does not contain a key value

### Requirement: Durations

A `timeout` SHALL be a duration string: a positive whole number followed by one unit, `ms`, `s`, `m`, or `h`. Examples are `"500ms"`, `"15s"`, and `"2m"`.

#### Scenario: Duration with no unit

- **GIVEN** a provider entry with `timeout: "15"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for that `timeout` that lists the permitted units

#### Scenario: Zero duration

- **GIVEN** a provider entry with `timeout: "0s"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for that `timeout`

### Requirement: Provider call settings

Each provider entry can set `timeout` (default `"2m"`) and `max_retries` (default 2). The timeout applies to each call to a model of that provider. When a call does not complete in the timeout, or fails with an error that the provider permits to retry, the tool SHALL try the call again up to `max_retries` times.

#### Scenario: Provider with no call settings

- **GIVEN** a provider entry with no `timeout` and no `max_retries`
- **WHEN** the tool loads the configuration
- **THEN** the timeout for that provider is 2 minutes and the maximum number of retries is 2

### Requirement: Classify has no fallback

The configuration SHALL NOT have a fallback model for Classify. When the Classify model is not available, does not answer in its timeout, or gives an answer that is not valid, the tool SHALL stop with an error that names the `url` and the model. The tool SHALL NOT send the prompt to another model.

#### Scenario: Old fallback setting

- **GIVEN** `classify` with `on_unavailable: "fallback"`
- **WHEN** the tool loads the configuration
- **THEN** the tool shows a validation error for the unknown key `classify.on_unavailable`

### Requirement: Classify candidates

Classify SHALL select from all models in `providers`, also the Classify model. For each model that it selects, Classify can set a `reasoning` value from that model's list and `fast` for a model with `fast: true`. `classify.fanout_threshold` and `classify.fanout_max` SHALL control when Classify selects more than one model and the maximum number of models.

#### Scenario: All models are candidates

- **GIVEN** an `ollama` entry with two models and a hosted entry with three models
- **WHEN** the tool loads the configuration
- **THEN** the Classify candidates are the five models

### Requirement: Network endpoints

The tool SHALL send network requests only to the `ollama` urls and the hosted providers in the configuration. The tool SHALL use the model cost data that LiteLLM includes in its package, and SHALL NOT download it.

#### Scenario: Tool starts with no network

- **GIVEN** a computer with no network connection
- **WHEN** the tool loads the configuration and imports LiteLLM
- **THEN** the tool makes no network request

### Requirement: Configuration error report

When validation fails, the tool SHALL write all errors that it finds to standard error in one report. Each error SHALL name the configuration file and the dotted path of the setting. For a YAML syntax error, the error SHALL name the line and the column. The report SHALL NOT include a Python traceback or the value of the setting.

The tool checks the type and range of each value first. It checks model references and the other rules only when all values pass the first check.

#### Scenario: More than one value error

- **GIVEN** a configuration file with `classify.fanout_threshold: 1.5` and `classify.fanout_max: 1`
- **WHEN** the tool loads the configuration
- **THEN** the report shows both errors, each with its dotted path

#### Scenario: More than one reference error

- **GIVEN** a configuration file where `classify` and `unify.judge_model` refer to models that do not exist
- **WHEN** the tool loads the configuration
- **THEN** the report shows both errors, each with its dotted path

#### Scenario: Error in a model list

- **GIVEN** the second model of the first provider entry has no `description`
- **WHEN** the tool loads the configuration
- **THEN** the report shows an error for `providers[0].models[1].description`

#### Scenario: YAML syntax error

- **GIVEN** a configuration file with a YAML syntax error on line 12
- **WHEN** the tool loads the configuration
- **THEN** the report names the file, line 12, and the column
