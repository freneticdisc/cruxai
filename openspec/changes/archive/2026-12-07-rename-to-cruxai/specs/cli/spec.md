# Spec Delta

## ADDED Requirements

### Requirement: Short command name

The tool SHALL install a second command, `crai`, that runs the same program as `cruxai`. For the same arguments, standard input, and environment, `crai` SHALL give the same output and the same exit code as `cruxai`. The help text and the messages SHALL use the name `cruxai` for both commands.

#### Scenario: Short name for a subcommand

- **WHEN** the user runs `crai config path`
- **THEN** the command writes the same output as `cruxai config path`
- **AND** the exit code is 0

#### Scenario: Short name for a one-shot prompt

- **WHEN** the user runs `crai "explain CRDTs"` with a valid configuration
- **THEN** the command does the same as `cruxai "explain CRDTs"`

#### Scenario: Short name with a usage error

- **WHEN** the user runs `crai --no-such-option`
- **THEN** the exit code is 2, the same as for `cruxai --no-such-option`

## MODIFIED Requirements

### Requirement: One-shot mode

When the user gives a prompt as arguments, the `cruxai` command SHALL start a one-shot session for that prompt. The command SHALL join more than one argument into one prompt, with one space between the arguments. The session SHALL stop after the pipeline returns.

#### Scenario: Quoted prompt

- **WHEN** the user runs `cruxai "explain CRDTs"`
- **THEN** the command starts a one-shot session with the prompt `explain CRDTs`

#### Scenario: Unquoted words

- **WHEN** the user runs `cruxai explain CRDTs`
- **THEN** the command starts a one-shot session with the prompt `explain CRDTs`

#### Scenario: Prompt that is only white space

- **WHEN** the user runs `cruxai "   "`
- **THEN** the command writes a usage error to standard error
- **AND** the command exits with code 2

### Requirement: Interactive mode

When the user gives no prompt and standard input is a terminal, the `cruxai` command SHALL start an interactive session. The first input SHALL be the initial ask. Each subsequent input SHALL be a refinement of that ask.

#### Scenario: Start an interactive session

- **WHEN** the user runs `cruxai` in a terminal
- **THEN** the command shows a prompt for the initial ask

#### Scenario: Refine the ask

- **GIVEN** an interactive session that has an initial ask
- **WHEN** the user types more text
- **THEN** the session records the text as a refinement of the initial ask
- **AND** the session shows a prompt for the next refinement

#### Scenario: Standard input is not a terminal

- **WHEN** the user runs `cruxai` with no prompt and standard input is not a terminal
- **THEN** the command writes an error to standard error that tells the user to give a prompt as an argument
- **AND** the command exits with code 2

### Requirement: Pipeline stub

Until a later change adds the pipeline stages, the command SHALL NOT send a prompt to a model, contact the Ollama server, or contact a hosted provider. For each ask or refinement, the command SHALL tell the user that the pipeline is not available yet.

#### Scenario: One-shot stub

- **WHEN** the user runs `cruxai "explain CRDTs"` with a valid configuration
- **THEN** the command writes a message to standard error that says the pipeline is not available yet
- **AND** the command exits with code 1

#### Scenario: Interactive stub

- **GIVEN** an interactive session
- **WHEN** the user types an ask or a refinement
- **THEN** the session shows a message that says the pipeline is not available yet
- **AND** the session continues

#### Scenario: Ollama server is not available

- **GIVEN** the Ollama server is not running
- **WHEN** the user runs any `cruxai` command
- **THEN** the command behaves the same as when the Ollama server is running

#### Scenario: No provider calls and no cache access

- **WHEN** the user runs any `cruxai` command
- **THEN** the command makes no network request to a model provider
- **AND** the command does not read or write cache entries

### Requirement: Configuration is loaded before a session starts

The `cruxai` command SHALL load and validate the configuration before it starts a one-shot or interactive session. If the configuration is not valid, the command SHALL NOT start the session.

#### Scenario: Configuration is not valid

- **GIVEN** a configuration file that is not valid
- **WHEN** the user runs `cruxai "explain CRDTs"` or `cruxai`
- **THEN** the command writes the validation errors to standard error
- **AND** the command exits with code 1 and does not start a session

### Requirement: Config subcommand name

The word `config` as the first argument SHALL select the `config` subcommand. The `--` argument SHALL make all subsequent arguments part of the prompt, also words that start with `-` and the word `config`.

#### Scenario: Subcommand

- **WHEN** the user runs `cruxai config path`
- **THEN** the command runs the `config path` subcommand

#### Scenario: Prompt that starts with a reserved word

- **WHEN** the user runs `cruxai -- config path`
- **THEN** the command starts a one-shot session with the prompt `config path`

### Requirement: Config path subcommand

`cruxai config path` SHALL write the path of the configuration that the tool uses and the source of that path to standard output. The source SHALL be one of: `--config` option, `CRUXAI_CONFIG` environment variable, user configuration file, or bundled default.

#### Scenario: No user configuration file

- **GIVEN** no `--config` option, no `CRUXAI_CONFIG` variable, and no user configuration file
- **WHEN** the user runs `cruxai config path`
- **THEN** the command writes the path of the bundled default and the source `bundled default`
- **AND** the command writes the path where `cruxai config init` will write the user configuration file

### Requirement: Config show subcommand

`cruxai config show` SHALL validate the configuration that the tool uses, then write the text of that file to standard output.

#### Scenario: Show a valid configuration

- **WHEN** the user runs `cruxai config show` with a valid configuration
- **THEN** the command writes the text of the configuration file to standard output
- **AND** the command exits with code 0

#### Scenario: Show a configuration that is not valid

- **WHEN** the user runs `cruxai config show` with a configuration that is not valid
- **THEN** the command writes the validation errors to standard error
- **AND** the command exits with code 1

### Requirement: Config init subcommand

`cruxai config init` SHALL write a copy of the bundled default configuration to the user configuration path. It SHALL make the parent directories if they do not exist. It SHALL NOT replace a file that exists, unless the user gives `--force`.

#### Scenario: First initialization

- **GIVEN** no user configuration file
- **WHEN** the user runs `cruxai config init`
- **THEN** the command writes the bundled default to the user configuration path
- **AND** the command writes that path to standard output

#### Scenario: File exists

- **GIVEN** a user configuration file
- **WHEN** the user runs `cruxai config init`
- **THEN** the command does not change the file
- **AND** the command writes an error to standard error that tells the user about `--force`
- **AND** the command exits with code 1

#### Scenario: Replace a file with force

- **GIVEN** a user configuration file
- **WHEN** the user runs `cruxai config init --force`
- **THEN** the command replaces the file with the bundled default

### Requirement: Exit codes

The `cruxai` command SHALL use exit code 0 for success, 1 for a runtime or configuration error, and 2 for a usage error.

#### Scenario: Unknown option

- **WHEN** the user runs `cruxai --no-such-option`
- **THEN** the command writes a usage error to standard error
- **AND** the command exits with code 2
