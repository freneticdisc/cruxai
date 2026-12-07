# Proposal

## Why

The repository has no code. Each pipeline stage needs a Python package, a command-line entry point, and a configuration file that lists the models. This change adds that base, so that later changes can add the stages one at a time.

## What Changes

- Add a uv project with a `src/crux` package. Set `requires-python = ">=3.15,<3.16"` in `pyproject.toml`. LiteLLM 1.112 does not support Python 3.16, and pydantic-core has no wheels for Python 3.16.
- Add the runtime dependencies: `litellm`, `cyclopts`, `platformdirs`, and `pydantic`. Add the development dependencies: `pytest`, `pytest-asyncio`, `ruff`, and `mypy`.
- Add the `crux` command with two modes:
  - `crux "<prompt>"` starts a one-shot session. It runs the pipeline one time, writes the answer to standard output, and stops.
  - `crux` with no prompt starts an interactive session. The session is about one problem. Each subsequent input refines the initial ask.
- Add the `crux config` subcommands: `path`, `show`, and `init`.
- Add a `config.toml` schema with these sections: model registry, Ollama, defaults, Classify, Route, Unify, session, and cache. Add a bundled default configuration.
- Validate the configuration when the tool loads it. Show a clear error for a configuration that is not valid.
- The pipeline stages are stubs in this change. A stub tells the user that the stage is not available yet.

Pipeline stages and cache layers that this change affects:

- Classify, Route, Unify, eXecute: this change adds only their configuration sections and the stub entry point. It does not change their behavior.
- Full-request cache and subcomponent cache: this change adds only the `[cache]` configuration section. It does not add cache reads or cache writes.

Out of scope:

- Real triage, routing, fan-out, ranking, and model calls.
- Cache reads, cache writes, and cache invalidation.
- The fold and revise refinement logic. This change adds only the `session.refine_mode` setting.
- Streaming output.
- Tool use or agent behavior (file access, shell commands).
- Python 3.16 support.

## Capabilities

### New Capabilities

- `cli`: The `crux` command, its one-shot and interactive modes, the `config` subcommands, and the exit codes and errors that the command shows.
- `config`: The `config.toml` schema, the order in which the tool finds the file, the bundled defaults, and the validation rules.

### Modified Capabilities

None.

## Impact

- New files: `pyproject.toml`, `uv.lock`, `src/crux/` (CLI, configuration loader, bundled default configuration), and `tests/`.
- New dependencies: `litellm`, `cyclopts`, `platformdirs`, `pydantic`, and the development tools above.
- The project needs Python 3.15. uv selects or downloads a 3.15 interpreter from `requires-python`.
- The configured package index must have the dependency versions. If the index is not available, `uv sync` fails.
