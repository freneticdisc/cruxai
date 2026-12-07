# Design

## Context

See proposal.md (Why) for the motivation. The requirements are in `specs/config/spec.md`.

The current loader in `src/crux/config.py` has two steps. First, a pydantic model with `extra="forbid"` checks the types and ranges. Then `check_references` checks the aliases and the local-model rules and collects all errors. The error report joins the pydantic location with dots, so a list index shows as `providers.0`. The pipeline is a stub, and no code calls LiteLLM yet.

We verified these facts before we wrote this design (December 2026, litellm 1.112):

- The LiteLLM model data that the package includes has entries for `claude-haiku-5-5`, `claude-sonnet-5-5`, and `claude-opus-5-5`. Only `claude-opus-5-5` has `supports_fast_mode: true`. The data has no entries for `qwen3:4b` or `qwen3:14b`.
- When LiteLLM loads its model data, it tries to download the newest copy from GitHub. With `LITELLM_LOCAL_MODEL_COST_MAP=True` it uses the copy in the package and makes no request.
- The Ollama `/api/show` response has a `capabilities` list and a `thinking` object with the permitted values. Provider model APIs give flags and context sizes, but no text about what each model does well. Thus `description` is a configuration setting.

## Goals / Non-Goals

**Goals:**

- One schema that later changes can read for Classify, eXecute, and Unify with no more structure changes.
- The same model choice shape at each place that selects a model.
- Errors that name the exact list position, for example `providers[0].models[1].description`.

**Non-Goals:**

- Model calls, retries, and the Classify prompt. This change adds the settings and the functions that read them, not the pipeline.
- A conversion of old configuration files.
- A check of reasoning values against provider metadata.

## Decisions

### 1. Configuration structure

```
config.yaml
|
+-- providers                connection + what each model can do
|     one entry for each provider (ollama included)
|     provider, url? (hosted only), api_key_file?, api_key_env?, timeout?, max_retries?
|     models = [ { model, url (ollama only, required), description,
|                  reasoning?, fast?, context?, cost_in?, cost_out? } ]
|
+-- classify                     the self-hosted model that selects the models
|     provider ("ollama"), model, reasoning?, fanout_threshold, fanout_max
|
+-- unify                        strategy, judge_model = { provider, model, reasoning?, fast? }
|
+-- cache                        enabled, ttl_days, path?   (no change)
```

The bundled `config.yaml` has one `ollama` entry with two models on `localhost` with different ports, and one `anthropic` entry with three models. The setting comments are short. The full comment text for each setting goes in the file header:

```yaml
providers:
  - provider: ollama
    timeout: 15s
    models:
      - model: qwen3:4b
        url: http://localhost:11434
        description: "Small and fast. Short factual answers, simple rewrites, classification. Weak at multi-step reasoning."
        reasoning: [none, high]
        context: 32768
      - model: qwen3:14b
        url: http://localhost:11500
        description: "Medium local model. Everyday questions, short code, summaries. Free, but slower than hosted models."
        reasoning: [none, high]
        context: 32768

  - provider: anthropic
    # api_key_file: keys/anthropic
    api_key_env: ANTHROPIC_API_KEY
    models:
      - model: claude-haiku-5-5
        description: "Fast, low-cost hosted model. Clear questions, short code, extraction, and formatting."
      - model: claude-sonnet-5-5
        description: "Strong general model. Most coding, analysis, and writing tasks. Balanced speed and cost."
        reasoning: [low, medium, high]
      - model: claude-opus-5-5
        description: "Hardest problems: deep reasoning, large codebases, research, long documents. Slowest and most expensive."
        reasoning: [low, medium, high, max]
        fast: true


classify:
  provider: ollama
  model: qwen3:4b
  reasoning: none          # optional. Classify needs a fast answer.
  fanout_threshold: 0.6    # 0 to 1. Confidence below this value -> fan out.
  fanout_max: 3            # 2 or more. Maximum number of models in a fan-out.


unify:
  strategy: judge          # judge | vote
  judge_model: {provider: anthropic, model: claude-sonnet-5-5, reasoning: medium}


cache:
  enabled: true
  ttl_days: 30             # 1 or more
  # path: /custom/cache/dir   # default: the platform user cache directory for crux
```

Alternatives considered:

- TOML (the format of the first version). Rejected by the user: the structure is a list of providers with a list of models in each, and YAML shows nested lists more clearly. TOML 1.1 inline tables helped, but YAML is shorter and has no `[[providers.models]]` form that looks like a separate entry.
- `[models.<alias>]` tables with one shape for local and hosted models. Rejected: aliases add a second name for each model, and the user wants one entry for each provider with its models as an array.
- One `ollama` entry for each Ollama server, with the `url` on the entry. Rejected: it breaks the rule of one entry for each provider. The user runs each Ollama model as a separate process or server, so the `url` belongs to the model. When two models are on one server, the `url` occurs two times. That is an accepted trade-off.
- A default `url` on the `ollama` entry that a model can override. Rejected: it adds a default layer, and the user removed default layers from the configuration.
- A `type` key to select the entry shape. Rejected: `provider` must be present for the LiteLLM model string, so it can also select the shape.
- `<provider>/<model>` as one string. Rejected: Ollama model names can contain `/`, and two fields give exact error paths.

### 2. YAML parser

The tool reads the file with `ruamel.yaml`, with `YAML(typ="safe", pure=True)`, and gives the result to `Config.model_validate`. Thus the pydantic model and all its checks stay the same as for TOML.

| Need | ruamel.yaml (safe) | PyYAML `safe_load` |
|---|---|---|
| YAML version | 1.2: `off`, `on`, `yes`, `no` are strings | 1.1: they become `False` and `True` |
| Duplicate key | `DuplicateKeyError` with line and column | Accepted. The last value replaces the first |
| Syntax error position | `problem_mark` (line, column) | `problem_mark` |
| Code from tags | Not with `typ="safe"` | Not with `safe_load` |

We verified the first three rows with ruamel.yaml 0.19.1 and PyYAML 6.0.4. PyYAML is already installed as a LiteLLM dependency, but the YAML 1.1 booleans and the silent duplicate keys conflict with the spec. `pure=True` uses the Python parser, so the tool needs no compiled extension.

Error mapping in `parse_config`:

```
MarkedYAMLError (syntax, duplicate key, unknown tag)
   --> Issue("line L, column C", message)      message: the parser problem text, but
                                               "duplicate key" for DuplicateKeyError,
                                               because its text contains the value
top level is not a mapping (list, string, empty file)
   --> Issue("file", "must contain a mapping")
otherwise --> Config.model_validate(data)  (no change)
```

The file name is `config.yaml` for the user file and the bundled default. The tool does not look for `config.yml` or the old `config.toml`. `config show` writes the file text, as before.

### 3. Schema in pydantic

- `Provider` is a union of `OllamaProvider` and `HostedProvider`. A callable `Discriminator` returns `"ollama"` when `provider == "ollama"`, and `"hosted"` for all other values. Thus a spelling error in one entry gives errors for that entry's shape only, not for both shapes.
- `OllamaProvider`: no `url`. `models: list[OllamaModel]`. `HostedProvider`: optional `url`, `models: list[ModelEntry]`, and a model validator that requires `api_key_file` or `api_key_env`.
- `ModelEntry`: `model`, `description` (both with `min_length=1`), `reasoning: list[str] | None` (one or more, no duplicates), `fast: bool = False`, `context`, `cost_in`, `cost_out`. `OllamaModel` is a `ModelEntry` with a required `url`. With `extra="forbid"`, a `url` on a hosted model or on the `ollama` entry is an unknown key. The second validation step rejects `fast = true` on an `ollama` model.
- `ModelChoice`: `provider`, `model`, `reasoning: str | None`, `fast: bool | None`. `ClassifySettings` has the `ModelChoice` fields plus `fanout_threshold` and `fanout_max`. It has no `fast` key, because Classify is always an `ollama` model.
- `Duration`: an `Annotated[timedelta, BeforeValidator(parse_duration)]`. The parser accepts the pattern `^([1-9][0-9]*)(ms|s|m|h)$` only.
- `Config`: `providers: list[Provider] = Field(min_length=1)`, `classify`, `unify`, `cache`. `classify` has no default, so a missing section is an error.

Alternative: a plain `float` number of seconds for `timeout`. Rejected by the user: a number has no unit.

### 4. Second validation step

`check_references` becomes `check_rules`. It runs only when the schema check passes, and it collects all errors:

```
1. uniqueness   provider name         -> one entry (ollama included)
                model name            -> one time in its provider
2. references   classify, unify.judge_model -> a (provider, model) that exists
3. reasoning    choice.reasoning in model.reasoning   (no list -> error)
4. fast         choice.fast = true -> model.fast = true
5. triage       classify.provider == "ollama"
```

A schema-level rule (an `ollama` provider for Classify) is also in step 5, so that all reference errors and the triage error are in one report.

### 5. Model lookup and model selection

The loader makes a catalog after validation. Each catalog item is a resolved model:

```
ResolvedModel
  provider      "ollama" | "anthropic" | ...
  model         "qwen3:4b"
  litellm_id    "ollama_chat/qwen3:4b"  |  "anthropic/claude-opus-5-5"
  api_base      the url of the ollama model, or the url of the hosted entry, or None
  entry         the ModelEntry (description, reasoning, fast, context, costs)
  settings      the Provider (timeout, max_retries, key source)
```

`Config.resolve(choice)` returns the resolved model and the effective call values:

```
reasoning = choice.reasoning
            -> else, for ollama: last value of entry.reasoning (if any)
            -> else: None (send nothing; the provider uses its default)
fast      = choice.fast  -> else: False (send nothing)
```

How the pipeline uses this (later changes):

```
prompt
  |
  v
Classify   resolve(config.classify) -> ollama call with reasoning (default: last value)
  |        input: prompt + catalog (provider, model, description, reasoning values, fast)
  |        output: one or more choices + confidence
  |        not available / timeout / output not valid --> stop with an error (no fallback)
  v
confidence >= fanout_threshold --> call the first choice
confidence <  fanout_threshold --> call up to fanout_max choices at the same time
  |
  v
eXecute    resolve(choice) -> acompletion(litellm_id, api_base, api_key, timeout, num_retries,
                                          reasoning value, fast value)
  |
  v
Unify      (fan-out only) strategy judge -> resolve(unify.judge_model)
```

The catalog contains all models, also the Classify model. The fan-out choices come from Classify, not from configuration tiers.

### 6. Timeouts and retries

Each call uses the `timeout` and `max_retries` of the provider entry of the model (defaults: 2 minutes, 2 retries). The tool gives them to LiteLLM as `timeout` (seconds) and `num_retries`. There is no fallback to another model when the retries stop. For Classify, this means the tool stops with an error. For a fan-out, the behavior when one of the calls fails is for the Unify change to decide.

### 7. API key resolution

`read_api_key(provider, config_dir)` runs at call time:

```
api_key_file set? --yes--> path = expanduser(file); relative -> config_dir / path
      |                    read, strip white space
      |                    missing / not readable / empty --> ConfigError naming the path
      no                   (api_key_env is NOT used)
      v
api_key_env set?  --yes--> environ value, strip; unset / empty --> ConfigError naming the variable
      |
      no --> None (ollama entry with no key)
```

`config_dir` is the directory of the configuration file that `load_config` found. For the bundled default it is the package directory, but the bundled default sets no key file. Error messages never include file content or a variable value.

### 8. No download of LiteLLM model data

`src/crux/__init__.py` sets `os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"` before any module imports LiteLLM. It sets the value and does not use `setdefault`, because the requirement does not permit the download. A test imports `crux`, then checks the variable.

### 9. Error paths

`_field_issues` writes an integer location part as `[i]` after the previous part, so `('providers', 0, 'models', 1, 'description')` becomes `providers[0].models[1].description`. The tagged union adds a tag part (for example `hosted`) to the location. The formatter removes it, because the user does not write it.

### 10. Cache

The `[cache]` section does not change. This change does not add cache reads or writes, so it has no effect on cache keys, invalidation, latency, or cost. When a later change adds the cache key, the key must include the resolved `litellm_id`, the reasoning value, and the fast value, because each one changes the answer.

### 11. Streaming

This change does not use streaming.

## Risks / Trade-offs

- [The tool ignores an old `config.toml` and uses the bundled default with no message] -> The README tells the user to run `crux config init` and copy the models to `config.yaml`. `crux config path` shows the file in use.
- [YAML text that contains `: ` is not valid without quotes, for example in a `description`] -> The bundled file puts each description in quotes, and its header tells the user to do the same. The error report gives the line and the column.
- [LiteLLM does not send a reasoning value or fast mode in the same way for each provider] -> The first task is a spike that checks how LiteLLM sends `reasoning_effort` to Anthropic, OpenAI, and `ollama_chat` (`think`), and how it asks for fast mode. If a value cannot go through LiteLLM's common parameters, the spike records the provider-specific parameter, and the eXecute change uses it.
- [A wrong reasoning value passes validation but fails at the provider] -> The user sets the values (accepted trade-off). The provider error names the value.
- [A small Classify model selects a bad model] -> Out of scope for this change. The `description` text is the user's control. The Classify change constrains its output to the catalog with a JSON schema.
- [The user puts a key file in a directory that others can read] -> No check in this change. A later change can warn about file permissions.

## Migration Plan

1. Replace the schema, the bundled default, and the tests in one commit. The `config` spec delta replaces the old requirements.
2. Users with a `config.toml` run `crux config init` to write `config.yaml`, then copy their models into it. The old file is not read and can be deleted.
3. Rollback: revert the commit. The old schema reads the old files again.

## Open Questions

- The fast mode parameter for hosted providers other than Anthropic. See the spike results below. The answer changes only the eXecute change, not this schema.

### Spike results (task 1.1, litellm 1.112.2, source read only)

Paths are relative to `.venv/lib/python3.15/site-packages/litellm/`.

| Provider | Reasoning value | Fast mode |
|---|---|---|
| `anthropic` | `reasoning_effort=<value>`. LiteLLM maps it to `thinking` and, for adaptive-thinking models, to `output_config.effort` (`llms/anthropic/chat/transformation.py:2245-2279`). Permitted values: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` (`:638-645`, `:1852-1910`). `minimal` becomes `low`. `none` disables thinking (`:1861`). Other values raise an error (`:1005`, `:1910`). | `speed="fast"` (`:2292-2294`). LiteLLM adds the fast-mode beta header (`:2536`). For a model with no `supports_speed` flag, LiteLLM raises `UnsupportedParamsError`, or drops the value when `drop_params` is set (`:919-943`). |
| `ollama_chat` | `reasoning_effort=<value>` becomes Ollama `think` (`llms/ollama/chat/transformation.py:254-255`). `low`, `medium`, `high` become `think=true`. `none` becomes `think=false`. All other values become `think=false` with a warning (`llms/ollama/common_utils.py:19`, `:314-320`). Only `gpt-oss` models get the value as a string (`:315`). | No parameter. |
| `openai` | `reasoning_effort=<value>` goes to the server as it is (`llms/openai/chat/gpt_transformation.py:1062-1065`). | Not confirmed. `service_tier` is a supported parameter (`:291`), but this spike did not confirm which value is fast mode. |

Effect on this change:

- The eXecute change sends a reasoning value as `reasoning_effort`, and fast mode for `anthropic` as `speed="fast"`.
- For Ollama models (not `gpt-oss`), LiteLLM accepts only `none`, `low`, `medium`, and `high`. A value such as `"on"` becomes `think=false`. The bundled default must use values that LiteLLM accepts, for example `reasoning = ["none", "high"]`.
