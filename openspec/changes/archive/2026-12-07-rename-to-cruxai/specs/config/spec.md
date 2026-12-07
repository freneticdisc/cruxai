# Spec Delta

## MODIFIED Requirements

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

### Requirement: Cache settings

The `[cache]` section SHALL set `enabled` (default `true`), `ttl_days` (default 30), and `path`. When `path` is absent, the cache path SHALL be the platform user cache directory for `cruxai`. Loading the configuration SHALL NOT make the cache directory.

#### Scenario: Default cache path

- **GIVEN** a configuration with no `cache.path`
- **WHEN** the tool loads the configuration
- **THEN** the cache path is the platform user cache directory for `cruxai`
- **AND** the tool does not make that directory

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
