# Proposal

## Why

The current configuration supports only one Ollama server, and it routes with three fixed complexity tiers. The user runs Ollama models on different hosts and ports. The user also wants the local Classify model to select the model, the reasoning value, and the fast mode for each prompt from all configured models. The structure is a list of providers with a list of models in each, and YAML shows nested lists more clearly than TOML. The configuration must change before the pipeline stages read it.

## What Changes

- **BREAKING** The configuration file is YAML 1.2, not TOML. The file name is `config.yaml`. The tool reads `off`, `on`, `yes`, and `no` as strings, rejects duplicate keys, and does not run code from YAML tags. The tool validates the YAML data into the same pydantic model.
- **BREAKING** Replace the `[models.<alias>]` registry with a `providers` list. Each provider entry has a `provider` name, connection settings, and a `models` list.
- **BREAKING** Remove aliases. A setting refers to a model with two fields: `provider` and `model`.
- Each provider, `ollama` included, occurs in one entry only. Each `ollama` model has a required `url`, because each Ollama model can run on a different host or port. A hosted provider entry can have an optional `url` for a gateway or proxy.
- Each model has a required `description`, and optional `reasoning` (the values that the model accepts, from lowest to highest), `fast` (hosted models only), `context`, `cost_in`, and `cost_out`. The Classify model reads the descriptions to select a model.
- A hosted provider gets its API key from `api_key_file`, `api_key_env`, or both. The file has precedence. The tool reads the key when it calls the model, not when it loads the configuration.
- Each provider can set `timeout` and `max_retries`. A timeout is a duration string, for example `"15s"`.
- **BREAKING** Merge the local model setting into `[classify]`: `provider`, `model`, optional `reasoning`, `fanout_threshold`, and `fanout_max`. The Classify provider must be `ollama`.
- **BREAKING** `unify.judge_model` becomes a model choice: `provider`, `model`, and optional `reasoning` and `fast`.
- **BREAKING** Remove the sections `[ollama]`, `[defaults]`, `[route]`, and `[session]`. Remove the settings `local`, `id`, `api_base`, `keep_alive`, `classify.timeout_s`, `classify.on_unavailable`, and `route.fallback`.
- The tool treats each Ollama server as an external endpoint. It uses only the `url`. It does not load, pull, or unload models.
- The tool uses the model cost data that LiteLLM bundles. It does not fetch LiteLLM's remote cost data.
- Replace the bundled `config.toml` with a bundled `config.yaml`, and replace the configuration section of `README.md`.

Pipeline stages and cache layers that this change affects:

- Classify: the configuration now names one Ollama model and gives the fan-out settings. This change does not add triage logic.
- Route: there is no route configuration. Classify selects the models from all configured models. This change does not add routing logic.
- Unify: only the shape of `judge_model` changes.
- eXecute: the connection settings, the API key source, the timeouts, the retries, and the reasoning and fast values move to the provider and model entries. This change does not add model calls.
- Full-request cache and subcomponent cache: no change. The `[cache]` section stays the same.

Out of scope:

- Triage, routing, fan-out, ranking, and model calls.
- The Classify prompt and its output schema.
- Discovery of model metadata (context size, vision, tools, cost) from Ollama, provider APIs, or the LiteLLM model data.
- A command that compares the configuration with the model metadata.
- How the pipeline uses the refinements of an interactive session. The `cli` behavior for refinements does not change.
- Management of Ollama servers (start, pull, keep alive).
- A migration tool for configuration files in the old format.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `config`: the provider and model structure replaces the model registry, aliases, and stage sections. The validation rules, the triage rule, the secrets rule, and the bundled default change. New requirements cover API key files, durations, model descriptions, reasoning values, fast mode, and network endpoints.

## Impact

- Code: `src/crux/config.py` (YAML parser, schema, reference checks, duration type), `src/crux/config.toml` (replaced by `src/crux/config.yaml`), and the tests in `tests/test_config.py` and `tests/test_cli.py` that use configuration content.
- Documentation: the "Configuration" section of `README.md`.
- Users: the tool does not read the old `config.toml` file. Without a `config.yaml`, the tool uses the bundled default. The user must write the file again or run `crux config init --force`.
- New dependency: `ruamel.yaml` (YAML 1.2 parser). PyYAML is already installed as a LiteLLM dependency, but it reads YAML 1.1 and accepts duplicate keys.
