# cruxai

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

cruxai needs Python 3.15 and [uv](https://docs.astral.sh/uv/). In this repository, run the command with `uv run cruxai`.
`crai` is a short name for `cruxai`: it runs the same program.

**One-shot mode.** Give a prompt as arguments. cruxai runs the pipeline one time, writes the answer, and stops. You can
type the words without quotes. Use quotes for shell characters such as `?`.

```sh
uv run cruxai "explain CRDTs"
uv run cruxai explain CRDTs
```

**Interactive mode.** Give no prompt. The session is about one problem. Your first input is the initial ask (`ask> `).
Each subsequent input refines that ask (`refine> `).

```sh
uv run cruxai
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
uv run cruxai -- config "files in YAML or TOML?"
```

> [!NOTE]
> The pipeline stages are not available yet. For each prompt, cruxai tells you that the pipeline is not available.
> cruxai does not send the prompt to a model.

Exit codes: `0` success, `1` runtime or configuration error, `2` usage error.

## Configuration

cruxai reads one YAML file, `config.yaml`. It uses the first file that it finds in this order:

1. The `--config PATH` option.
2. The `CRUXAI_CONFIG` environment variable.
3. The user configuration file `config.yaml` in the platform user configuration directory for `cruxai`.
4. The bundled default configuration.

If the `--config` option or `CRUXAI_CONFIG` gives a path and that file does not exist, cruxai stops with an error. It
does not use another file.

```sh
uv run cruxai config path   # show the file that cruxai uses, its source, and the user configuration path
uv run cruxai config show   # validate the file, then show its text
uv run cruxai config init   # write the bundled default to the user configuration path
uv run cruxai config init --force   # replace the user configuration file
```

The file has these sections:

- `providers`: how to reach each model, and what each model can do.
- `classify`: the self-hosted model that reads each prompt and selects one or more models from all the configured
  models.
- `unify`: how cruxai selects one answer after a fan-out.
- `cache`: the request cache.

**Providers.** Each provider occurs in one entry, with a list of its models. Each Ollama model gives the `url` of the
Ollama server that has it, so your models can run on different hosts or ports. cruxai uses only the `url`. It does not
start the server or load models. A hosted provider, for example `anthropic`, can have an optional `url` for a gateway
or proxy.

```yaml
providers:
  - models:
      - description: "Small and fast. Short factual answers and classification."
        model: qwen3:4b
        reasoning: [none, high]
        url: http://192.168.1.20:11434
      - description: "Medium local model. Everyday questions, short code, summaries."
        model: qwen3:14b
        reasoning: [none, high]
        url: http://192.168.1.31:11500
    provider: ollama
    timeout: 15s              # optional. 500ms, 15s, 2m, or 1h. Default 2m.

  - api_key_env: ANTHROPIC_API_KEY
    max_retries: 2            # optional. Default 2.
    models:
      - description: "Strong general model. Most coding, analysis, and writing."
        model: claude-sonnet-5-5
        reasoning: [low, medium, high]
      - description: "Hardest problems: deep reasoning, large codebases, research."
        fast: true
        model: claude-opus-5-5
        reasoning: [low, medium, high, max]
    provider: anthropic
```

Each model must have a `description`. The Classify model reads the descriptions to select a model. `reasoning` gives
the values that the model accepts, from lowest to highest. For Ollama models, use `none`, `low`, `medium`, or `high`:
LiteLLM changes other values to "thinking off". `fast: true` is only for hosted models that have a fast mode.

> [!TIP]
> Put a text value in quotes when it contains `: `, for example `description: "Hard problems: research."`. cruxai reads
> the file as YAML 1.2, so words such as `off`, `on`, `yes`, and `no` stay text. A key that occurs two times in one
> section is an error.

**Model choices.** A setting that selects a model uses the provider and the model name:

```yaml
classify:
  fanout_max: 3
  fanout_threshold: 0.6
  model: qwen3:4b
  provider: ollama            # must be ollama, so that the prompt stays self-hosted during triage
  reasoning: none             # optional

unify:
  judge_model: {model: claude-sonnet-5-5, provider: anthropic, reasoning: medium}
```

When a choice has no `reasoning` value, cruxai uses the highest value of an Ollama model, and sends no value for a
hosted model. When a choice has no `fast` value, cruxai does not ask for fast mode. If the Classify model is not
available, cruxai stops with an error. It does not send the prompt to another model.

**API keys.** Do not put an API key in the file. A hosted provider needs `api_key_file`, `api_key_env`, or both:

- `api_key_file`: the path of a file that contains only the key. A relative path starts at the directory of the
  configuration file.
- `api_key_env`: the name of the environment variable that has the key.

When both are set, cruxai uses the file only. If the file is missing or empty, cruxai stops with an error. cruxai reads
the key when it calls the model, not when it loads the configuration.

cruxai rejects keys that the schema does not define, for example `api_key`. The error report does not show setting
values.

> [!IMPORTANT]
> Earlier versions were named `crux`. They used `config.toml` in the `crux` user configuration directory and the
> `CRUX_CONFIG` environment variable. cruxai reads none of these: without a `config.yaml` in the `cruxai` directory, it
> uses the bundled default. Run `uv run cruxai config init` to write `config.yaml`, then copy your models into it.

## Releases

Each merge of a pull request to `main` is a release. The release publishes the wheel and the source distribution to
[PyPI](https://pypi.org/project/cruxai/) as `cruxai`, then makes the tag `v<version>` and a GitHub release with the same
files. To install a release, run `uv tool install cruxai`.

**Bump the version in each pull request.** The required `version / check` check fails when the version in
`pyproject.toml` is not higher than the latest `v*` tag, or when PyPI or a GitHub release already has it. Use `uv
version`, which also updates `uv.lock`:

```shell
uv version --bump alpha    # 0.1.0a1 -> 0.1.0a2. Also: beta (0.1.0b1), rc (0.1.0rc1).
uv version --bump stable   # 0.1.0a2 -> 0.1.0
uv version --bump patch    # 0.1.0 -> 0.1.1. Also: minor, major.
```

The version must have three release numbers, for example `0.2.0` or `0.2.0a1`, and no local part such as `+abc`. Use
`--bump stable` to leave a pre-release: `--bump patch` on `0.1.0a2` gives `0.1.1`, not `0.1.0`.

The current versions are pre-releases (`a`, `b`, `rc`). While PyPI has only pre-releases of cruxai, `uv tool install
cruxai` installs the latest one. After a stable release, use `uv tool install --prerelease allow cruxai` to get a newer
pre-release.

**A failed release.** The release stops before it builds when the commit does not come from a merged pull request, or
when the version already exists. If a later job fails, for example the GitHub release, open the run in the Actions tab
and select **Re-run failed jobs**. The job uses the files of the first build. A new full run of the same version fails,
so a fix after a PyPI upload needs a new version.

**Repository settings.** Set these one time:

- PyPI: add a pending trusted publisher with project `cruxai`, owner `freneticdisc`, repository `cruxai`, workflow
  `release.yml`, and environment `pypi`.
- GitHub environment `pypi`: set the deployment branches to `main` only. A required reviewer is optional. With a
  reviewer, each PyPI upload waits for an approval.
- GitHub ruleset on `main`: require a pull request, require the status checks `checks / test` and `version / check`,
  require branches to be up to date before a merge, block force pushes, and block deletions.
