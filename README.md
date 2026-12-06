# crux

**C**lassify · **R**oute · **U**nify · e**X**ecute

> Local-first LLM router with request and subcomponent caching that picks the optimal model—or collates multiple models
> to return the best answer.

* 🧠 Local Triage: Uses a fast local LLM to assess prompt complexity and choose the ideal balance of model capability,
  reasoning depth, and speed.
* ⚡ Smart Caching: Serves repeat questions—and even overlapping sub-requests or previously solved reasoning
  components—straight from cache to cut latency and cost.
* 🔀 Multi-Model Fallback: Automatically fans out across multiple configured models whenever the best path is ambiguous.
* 🏆 Best-Answer Collation: Compares and ranks outputs to return the single strongest answer.

## Usage

crux needs Python 3.15 and [uv](https://docs.astral.sh/uv/). In this repository, run the command with `uv run crux`.

**One-shot mode.** Give a prompt as arguments. crux runs the pipeline one time, writes the answer, and stops. You can
type the words without quotes. Use quotes for shell characters such as `?`.

```sh
uv run crux "explain CRDTs"
uv run crux explain CRDTs
```

**Interactive mode.** Give no prompt. The session is about one problem. Your first input is the initial ask (`ask> `).
Each subsequent input refines that ask (`refine> `).

```sh
uv run crux
```

Session commands:

| Command           | Effect                  |
|-------------------|-------------------------|
| `/new`            | Start a new problem.    |
| `/help`           | Show the commands.      |
| `/exit`, `/quit`  | Stop the session.       |

Ctrl-D and Ctrl-C at the prompt also stop the session.

The word `config` as the first argument selects the `config` subcommand. For a prompt that starts with `config`, or with
`-`, put `--` before the prompt:

```sh
uv run crux -- config "files in YAML or TOML?"
```

> [!NOTE]
> The pipeline stages are not available yet. For each prompt, crux tells you that the pipeline is not available. crux
> does not send the prompt to a model.

Exit codes: `0` success, `1` runtime or configuration error, `2` usage error.

## Configuration

crux reads one `config.toml` file. It uses the first file that it finds in this order:

1. The `--config PATH` option.
2. The `CRUX_CONFIG` environment variable.
3. The user configuration file `config.toml` in the platform user configuration directory for `crux`.
4. The bundled default configuration.

If the `--config` option or `CRUX_CONFIG` gives a path and that file does not exist, crux stops with an error. It does
not use another file.

```sh
uv run crux config path   # show the file that crux uses, its source, and the user configuration path
uv run crux config show   # validate the file, then show its text
uv run crux config init   # write the bundled default to the user configuration path
uv run crux config init --force   # replace the user configuration file
```

The file has a model registry (`[models.<alias>]`) and the sections `[ollama]`, `[defaults]`, `[classify]`, `[route]`,
`[unify]`, `[session]`, and `[cache]`. The other sections refer to models by alias. Local models must have
`local = true` and an `id` that starts with `ollama_chat/`. The models for `classify.model`, `session.rewrite_model`, and
`defaults.local_model` must be local, so that the prompt stays on your computer during triage.

**API keys.** Do not put an API key in the file. Set `api_key_env` to the name of the environment variable that has the
key:

```toml
[models.sonnet]
id = "anthropic/claude-sonnet-5-5"
api_key_env = "ANTHROPIC_API_KEY"
```

crux rejects keys that the schema does not define, for example `api_key`. The error report does not show setting
values.
