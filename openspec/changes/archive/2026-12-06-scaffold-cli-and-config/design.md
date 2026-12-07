# Design

## Context

The repository has only documentation and OpenSpec files. See proposal.md (Why) for the motivation. The requirements are in `specs/cli/spec.md` and `specs/config/spec.md`.

We verified these facts before we wrote this design (December 2026, public PyPI, macOS arm64 and Linux x86_64):

- On Python 3.15, all dependencies resolve to current versions with wheels only: litellm 1.112.2, pydantic 2.14.4, cyclopts 5.7.3, platformdirs 4.14.9, mypy 2.4.1, ruff 0.17.6, pytest 9.2.0.
- litellm 1.112.2 declares `requires_python <3.16`. pydantic-core has no wheels for Python 3.16. On Python 3.16, the resolver selects litellm 0.1.202 with pydantic 1 and shows no error.
- cyclopts sends `crux config path` to the subcommand, and sends `crux -- config path` to the default command as prompt words. A variadic positional parameter accepts unquoted words. An unknown option gives exit code 2.

## Goals / Non-Goals

**Goals:**

- A package layout and a configuration schema that later changes can extend without a large restructure.
- Configuration errors that the user can correct from the message alone.
- Tests that run with no network, no Ollama server, and no access to the real user directories.

**Non-Goals:**

- A plugin system or a stage interface. Each stage gets code when its change adds the stage.
- A merge of more than one configuration file.
- A TOML writer. `config show` writes the file text, not the data after parsing.

## Decisions

### 1. Project layout

```
pyproject.toml           requires-python = ">=3.15,<3.16"
                         [project.scripts] crux = "crux.cli:main"
src/crux/
  __init__.py
  cli.py                 cyclopts App: default command, config subcommands
  config.py              pydantic schema, file lookup, load, error report
  session.py             Session state and the interactive loop
  config.toml            bundled default (package data)
tests/
  conftest.py            fixtures: temp config dir, temp cache dir, env cleanup
  test_cli.py
  test_config.py
  test_session.py
```

We make the project with `uv init --package` and the uv build backend. The build backend includes `config.toml` because the file is in the package directory. The code reads it with `importlib.resources.files("crux")`.

The Python version is set only in `pyproject.toml` (`requires-python = ">=3.15,<3.16"`). There is no `.python-version` file. uv uses `requires-python` to select the interpreter. The upper limit prevents the silent fallback to litellm 0.1.202 on Python 3.16. When litellm supports Python 3.16, change the limit and run `uv lock --upgrade`.

Alternative: `requires-python = ">=3.15"` with a `.python-version` pin. We did not use it because the user wants the limit in `pyproject.toml`, and the open range does not agree with the litellm limit.

### 2. Command structure

```
crux [--config PATH] [--] [WORDS...]      default command
crux config path   [--config PATH]
crux config show   [--config PATH]
crux config init   [--force]
```

```
            argv
              |
     +--------+---------+
     | first token is   |
     | "config"?        |
     +--+-----------+---+
        | yes       | no
        v           v
   config app    default command
                    |
          WORDS empty?
          +---------+----------+
          | no                 | yes
          v                    v
     join with " "        stdin is a TTY?
     strip; empty? -> 2   +----------+-----------+
          |               | yes                  | no
          v               v                      v
     load config      load config            usage error, exit 2
     one-shot         interactive session
```

- The default command has a variadic `*words: str` parameter. The command joins the words with one space. This lets the user type `crux explain CRDTs`. Quotes are still necessary for shell characters such as `?` in zsh.
- Each command has its own `--config` parameter. A cyclopts meta-app could give one global option, but it adds code that this change does not need.
- `config init` has no `--config` option. It always writes to the user configuration path.
- Errors that crux finds (configuration, file exists, pipeline stub) write to standard error and raise `SystemExit(1)`. cyclopts handles usage errors with exit code 2.

### 3. Session model (one problem, refined)

```
Session
  ask:         str | None
  refinements: list[str]

  input "/new"        -> ask = None, refinements = []
  input text, ask None -> ask = text
  input text, ask set  -> refinements.append(text)
```

A one-shot run is a `Session` with an ask and no refinements. This lets a later change use one pipeline entry point for the two modes. In this change, the pipeline entry point is a stub function that raises `PipelineUnavailable`. The one-shot path turns that error into exit code 1. The interactive loop shows the message and continues.

The loop reads lines with `input()`. It imports `readline` (if available) for line editing and history in memory. The prompts are `ask> ` and `refine> `. `EOFError` and `KeyboardInterrupt` at the prompt stop the loop with exit code 0. The loop gets its input and output functions as parameters, so that tests do not need a terminal.

### 4. Configuration schema

We use pydantic models with `extra="forbid"` on each model. LiteLLM already depends on pydantic, so pydantic adds no new install. It gives a clear location (`loc`) for each error.

Alternative: dataclasses and validation that we write. This needs more code for the same error messages.

The bundled default:

```toml
# crux configuration. Run `crux config path` to see which file is in use.

# ---------- Model registry ----------
# Each other section refers to models by alias (the table name).
# id: LiteLLM model string. Local models use the "ollama_chat/" prefix.
# api_key_env: name of the environment variable with the API key. Never put the key here.
# cost_in / cost_out: USD per 1 million tokens. Set them from your provider's price list.

[models.local-small]
id = "ollama_chat/qwen3:4b"
local = true
context = 32768

[models.local-large]
id = "ollama_chat/qwen3:14b"
local = true
context = 32768

[models.haiku]
id = "anthropic/claude-haiku-5-5"
api_key_env = "ANTHROPIC_API_KEY"

[models.sonnet]
id = "anthropic/claude-sonnet-5-5"
api_key_env = "ANTHROPIC_API_KEY"

[models.opus]
id = "anthropic/claude-opus-5-5"
api_key_env = "ANTHROPIC_API_KEY"

# ---------- Ollama ----------
[ollama]
base_url = "http://localhost:11434"
keep_alive = "10m"            # keep the triage model in memory between inputs

# ---------- Defaults ----------
[defaults]
local_model = "local-small"   # must be local
timeout_s = 120
max_retries = 2

# ---------- Classify ----------
[classify]
model = "local-small"         # must be local: the prompt does not leave this computer
timeout_s = 15
fanout_threshold = 0.6        # confidence below this value -> fan out
on_unavailable = "fallback"   # "fallback": use route.fallback | "fail": stop with an error

# ---------- Route ----------
[route]
simple = ["local-large", "haiku"]   # aliases in order of preference
moderate = ["sonnet"]
complex = ["opus", "sonnet"]
fallback = "sonnet"
fanout_max = 3

# ---------- Unify ----------
[unify]
strategy = "judge"            # "judge" | "vote"
judge_model = "sonnet"

# ---------- Session ----------
[session]
refine_mode = "fold"          # "fold": rewrite ask + refinements as one prompt | "revise": improve the last answer
rewrite_model = "local-small" # must be local
show_rewrite = true

# ---------- Cache ----------
[cache]
enabled = true
ttl_days = 30
# path = "/custom/cache/dir"  # default: platform user cache directory for crux
```

Schema defaults: every setting except the model registry has a default in the schema, so a user file can omit a section. The model registry and the alias settings have no default, because a default alias can refer to a model that the user file does not define. Thus a user file must set `defaults.local_model`, `classify.model`, `route.*` tiers, `route.fallback`, `unify.judge_model`, and `session.rewrite_model`. `crux config init` gives the user a full file, so this is not a problem in practice.

We put no costs in the bundled default. Prices change, and a wrong price gives wrong routing. The `cost_in` and `cost_out` fields default to `None` (unknown). The Route change will decide how to use an unknown cost.

### 5. Two validation phases

```
read file --> tomllib.loads --> pydantic model_validate --> reference checks --> Config
                  |                     |                         |
             syntax error         field errors              alias + local errors
             (line, column)       (all, in one report)      (all, in one report)
```

Pydantic runs `model_validator(mode="after")` only when all fields are valid. Thus the reference checks (alias exists, model is local, `ollama_chat/` prefix agrees with `local`) are a separate function that collects all its errors in a list. The tool shows the field errors, or, if there are none, the reference errors.

Alternative: run the reference checks on the raw TOML data at the same time as pydantic. This shows more errors at one time, but it repeats the type checks. The two-phase approach is simpler, and the user sees the second group after they correct the first.

The error report uses only `loc` (as a dotted path) and `msg` from each pydantic error. It never uses `input`. This keeps values, for example an API key in an unknown `api_key` field, out of the output.

### 6. File lookup

```
--config PATH ----> exists? --yes--> use it
      | absent        | no --> error, exit 1 (no fallback)
      v
CRUX_CONFIG ------> exists? --yes--> use it
      | absent        | no --> error, exit 1 (no fallback)
      v
user_config_dir("crux")/config.toml --exists--> use it
      | absent
      v
bundled src/crux/config.toml
```

The lookup returns the path and the source name. `config path` uses both.

### 7. Pipeline, retry, timeout, fallback, cache, and streaming

This change makes no model calls and has no cache reads or writes. It only defines the settings that later changes will use:

- Model selection and fan-out: `route.simple`, `route.moderate`, and `route.complex` give the models in order of preference for each tier. `classify.fanout_threshold` and `route.fanout_max` will control fan-out. The Route change will specify the selection logic.
- Retry and timeout: `defaults.timeout_s`, `defaults.max_retries`, and `classify.timeout_s`.
- Fallback: `route.fallback`, and `classify.on_unavailable` for an Ollama server that is not available.
- Cache: `cache.enabled`, `cache.ttl_days`, and `cache.path`. This change defines no cache key and no invalidation rule. It does not make the cache directory. The cache change will specify the key, invalidation, and the effect on latency and cost.
- Streaming: this change has no streaming.

### 8. Tests

- `conftest.py` has an autouse fixture that sets the platformdirs configuration and cache directories to `tmp_path`, and removes `CRUX_CONFIG` from the environment. No test reads or writes the real user directories.
- CLI tests call the cyclopts app with an argument list, and check the exit code, standard output, and standard error.
- Session tests give the loop a list of input lines and collect its output.
- A test makes sure that `litellm` is not imported by the CLI path in this change. This is the check for "no provider calls".

## Risks / Trade-offs

- [The package index has no Python 3.15 wheels or older versions] -> `uv sync` fails or selects old versions. Mitigation: commit `uv.lock`. If the private mirror lags behind PyPI, use public PyPI for this project.
- [A prompt that starts with `config` runs the subcommand] -> The user must type `crux -- config ...`. Mitigation: `crux --help` and the README tell the user about `--`.
- [Alias settings have no schema default, so a short user file fails validation] -> Mitigation: `crux config init` writes a full file, and the error names each missing setting.
- [Validation shows the reference errors only after the field errors are correct] -> The user can need two runs to correct a file. This is acceptable for a file that changes rarely.
- [Model names in the bundled default become old] -> The ids are data in one file. Change them there.
- [The `readline` module is not available on Windows] -> The import is optional. Without it, line editing is not available, but the session works.

## Migration Plan

There is no code and no user data yet. No migration is necessary. To roll back, revert the commit.
