"""Configuration schema, file lookup, load, and error report."""

from dataclasses import dataclass
from datetime import timedelta
from importlib.resources import files
from os import environ
from pathlib import Path
from re import fullmatch
from typing import Annotated, Literal, Self

from platformdirs import user_cache_dir, user_config_dir
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Discriminator,
    Field,
    Tag,
    ValidationError,
    field_validator,
    model_validator,
)
from ruamel.yaml import YAML
from ruamel.yaml.constructor import DuplicateKeyError
from ruamel.yaml.error import MarkedYAMLError, YAMLError

APP_NAME = "cruxai"
ENV_VAR = "CRUXAI_CONFIG"

SOURCE_OPTION = "--config option"
SOURCE_ENV = f"{ENV_VAR} environment variable"
SOURCE_USER = "user configuration file"
SOURCE_BUNDLED = "bundled default"

OLLAMA = "ollama"
OLLAMA_PREFIX = "ollama_chat/"

_UNITS = {
    "ms": timedelta(milliseconds=1),
    "s": timedelta(seconds=1),
    "m": timedelta(minutes=1),
    "h": timedelta(hours=1),
}
_DURATION_ERROR = 'must be a positive whole number and one unit (ms, s, m, h), for example "15s"'


class ConfigError(Exception):
    """The configuration file is missing or is not valid. The message is the full report."""


def parse_duration(value: object) -> object:
    """Change a duration string such as "15s" to a timedelta."""
    if isinstance(value, timedelta):
        return value
    match = fullmatch(r"([1-9][0-9]*)(ms|s|m|h)", value) if isinstance(value, str) else None
    if match is None:
        raise ValueError(_DURATION_ERROR)
    return int(match[1]) * _UNITS[match[2]]


Duration = Annotated[timedelta, BeforeValidator(parse_duration)]


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelEntry(_Section):
    """One model of a provider: what it can do."""

    model: str = Field(min_length=1)
    description: str = Field(min_length=1)
    reasoning: list[str] | None = Field(default=None, min_length=1)
    fast: bool = False
    context: int | None = Field(default=None, gt=0)
    cost_in: float | None = Field(default=None, ge=0)
    cost_out: float | None = Field(default=None, ge=0)

    @field_validator("reasoning")
    @classmethod
    def _values_occur_one_time(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("each value must occur one time")
        return value


class OllamaModel(ModelEntry):
    """A model on an Ollama server. The tool uses only the url of the server."""

    url: str = Field(min_length=1)


class _ProviderBase(_Section):
    api_key_file: Path | None = None
    api_key_env: str | None = Field(default=None, min_length=1)
    timeout: Duration = timedelta(minutes=2)
    max_retries: int = Field(default=2, ge=0)


class OllamaProvider(_ProviderBase):
    """The self-hosted Ollama models. Each model has the url of its server."""

    provider: Literal["ollama"]
    models: list[OllamaModel] = Field(min_length=1)


class HostedProvider(_ProviderBase):
    """A hosted provider. The url is optional, for a gateway or proxy."""

    provider: str = Field(min_length=1)
    url: str | None = Field(default=None, min_length=1)
    models: list[ModelEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def _has_key_source(self) -> Self:
        if self.api_key_file is None and self.api_key_env is None:
            raise ValueError("a hosted provider needs api_key_file or api_key_env")
        return self


def _provider_kind(value: object) -> str:
    provider = value.get("provider") if isinstance(value, dict) else getattr(value, "provider", None)
    return OLLAMA if provider == OLLAMA else "hosted"


# The tag selects one shape, so an error in an entry gives the errors for that shape only.
Provider = Annotated[
    Annotated[OllamaProvider, Tag(OLLAMA)] | Annotated[HostedProvider, Tag("hosted")],
    Discriminator(_provider_kind),
]
_TAGS = {OLLAMA, "hosted"}


class ModelChoice(_Section):
    """A setting that selects a model, with optional reasoning value and fast mode."""

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    reasoning: str | None = None
    fast: bool | None = None


class ClassifySettings(_Section):
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    reasoning: str | None = None
    fanout_threshold: float = Field(default=0.6, ge=0, le=1)
    fanout_max: int = Field(default=3, ge=2)

    @property
    def choice(self) -> ModelChoice:
        """Return the Classify model as a model choice."""
        return ModelChoice(provider=self.provider, model=self.model, reasoning=self.reasoning)


class UnifySettings(_Section):
    strategy: Literal["judge", "vote"] = "judge"
    judge_model: ModelChoice


class CacheSettings(_Section):
    enabled: bool = True
    ttl_days: int = Field(default=30, ge=1)
    path: Path | None = None

    @property
    def resolved_path(self) -> Path:
        """Return the cache directory. This does not make the directory."""
        return self.path if self.path is not None else Path(user_cache_dir(APP_NAME))


@dataclass(frozen=True)
class ResolvedModel:
    """A model with the provider entry that serves it."""

    settings: OllamaProvider | HostedProvider
    entry: ModelEntry

    @property
    def provider(self) -> str:
        return self.settings.provider

    @property
    def model(self) -> str:
        return self.entry.model

    @property
    def litellm_id(self) -> str:
        """Return the LiteLLM model string."""
        if self.provider == OLLAMA:
            return f"{OLLAMA_PREFIX}{self.model}"
        return f"{self.provider}/{self.model}"

    @property
    def api_base(self) -> str | None:
        if isinstance(self.entry, OllamaModel):
            return self.entry.url
        return self.settings.url if isinstance(self.settings, HostedProvider) else None

    @property
    def timeout_s(self) -> float:
        return self.settings.timeout.total_seconds()

    @property
    def max_retries(self) -> int:
        return self.settings.max_retries


@dataclass(frozen=True)
class ResolvedChoice:
    """A model choice with the values that the tool sends."""

    target: ResolvedModel
    reasoning: str | None
    fast: bool


# A section that is not in the file validates as an empty table. Thus the
# report names each missing setting, for example "unify.judge_model".
class Config(_Section):
    """The full cruxai configuration."""

    providers: list[Provider] = Field(min_length=1)
    classify: ClassifySettings
    unify: UnifySettings = Field(default_factory=dict, validate_default=True)
    cache: CacheSettings = Field(default_factory=CacheSettings)

    def catalog(self) -> list[ResolvedModel]:
        """Return all models of all providers. Classify selects from these models."""
        return [ResolvedModel(settings, entry) for settings in self.providers for entry in settings.models]

    def find(self, provider: str, model: str) -> ResolvedModel | None:
        """Return the model of the provider, or None if it is not configured."""
        return next(
            (item for item in self.catalog() if item.provider == provider and item.model == model),
            None,
        )

    def resolve(self, choice: ModelChoice) -> ResolvedChoice:
        """Return the model and the reasoning and fast values to send for the choice."""
        target = self.find(choice.provider, choice.model)
        if target is None:
            raise ConfigError(f"cruxai: no model '{choice.model}' for provider '{choice.provider}'")
        reasoning = choice.reasoning
        if reasoning is None and target.provider == OLLAMA and target.entry.reasoning:
            reasoning = target.entry.reasoning[-1]
        return ResolvedChoice(target, reasoning, bool(choice.fast))


@dataclass(frozen=True)
class Issue:
    """One validation error: the dotted path of the setting and a message."""

    path: str
    message: str


# Pydantic messages that are not clear for a configuration file.
_MESSAGES = {
    "extra_forbidden": "unknown key",
    "missing": "missing setting",
}


def _uniqueness_issues(config: Config) -> list[Issue]:
    issues: list[Issue] = []
    providers: set[str] = set()
    for i, settings in enumerate(config.providers):
        where = f"providers[{i}]"
        if settings.provider in providers:
            issues.append(Issue(f"{where}.provider", f"provider '{settings.provider}' is in more than one entry"))
        providers.add(settings.provider)

        names: set[str] = set()
        for j, entry in enumerate(settings.models):
            path = f"{where}.models[{j}]"
            if entry.model in names:
                issues.append(Issue(f"{path}.model", f"model '{entry.model}' is in this provider more than one time"))
            names.add(entry.model)
            if isinstance(settings, OllamaProvider) and entry.fast:
                issues.append(Issue(f"{path}.fast", "an ollama model cannot set fast"))
    return issues


def _choice_issues(config: Config, path: str, choice: ModelChoice) -> list[Issue]:
    target = config.find(choice.provider, choice.model)
    if target is None:
        return [Issue(path, f"no model '{choice.model}' for provider '{choice.provider}' in providers")]
    issues: list[Issue] = []
    values = target.entry.reasoning
    if choice.reasoning is not None and values is None:
        issues.append(Issue(f"{path}.reasoning", f"the model '{choice.model}' has no reasoning values"))
    elif choice.reasoning is not None and values is not None and choice.reasoning not in values:
        permitted = ", ".join(f"'{value}'" for value in values)
        issues.append(Issue(f"{path}.reasoning", f"must be one of: {permitted}"))
    if choice.fast and not target.entry.fast:
        issues.append(Issue(f"{path}.fast", f"the model '{choice.model}' has no fast mode"))
    return issues


def check_rules(config: Config) -> list[Issue]:
    """Check uniqueness, model references, reasoning and fast values, and triage. Return all errors."""
    issues = _uniqueness_issues(config)
    issues += _choice_issues(config, "classify", config.classify.choice)
    issues += _choice_issues(config, "unify.judge_model", config.unify.judge_model)
    # The Classify model reads the prompt before the tool selects a model.
    if config.classify.provider != OLLAMA:
        issues.append(Issue("classify.provider", "must be 'ollama': the prompt must not go to a hosted provider"))
    return issues


def read_api_key(settings: OllamaProvider | HostedProvider, config_dir: Path) -> str | None:
    """Read the API key of the provider when the tool calls a model.

    api_key_file has precedence. If the file is set but cannot give a key, raise
    ConfigError and do not use api_key_env. Messages never contain the key.
    """
    if settings.api_key_file is not None:
        path = settings.api_key_file.expanduser()
        if not path.is_absolute():
            path = config_dir / path
        try:
            key = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError) as error:
            raise ConfigError(f"cruxai: cannot read the API key file: {path}: {error.__class__.__name__}") from None
        if not key:
            raise ConfigError(f"cruxai: the API key file is empty: {path}")
        return key

    if settings.api_key_env is not None:
        key = environ.get(settings.api_key_env, "").strip()
        if not key:
            raise ConfigError(f"cruxai: the environment variable {settings.api_key_env} has no API key")
        return key
    return None


def _location(loc: tuple[int | str, ...]) -> str:
    """Make a path such as providers[0].models[1].description. Remove the union tag."""
    path = ""
    previous: int | str | None = None
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        elif not (part in _TAGS and isinstance(previous, int)):
            path += f".{part}" if path else part
        previous = part
    return path


def _field_issues(error: ValidationError) -> list[Issue]:
    # Use only "loc" and "msg". Never use "input": it can contain a secret value.
    return [
        Issue(
            _location(item["loc"]),
            _MESSAGES.get(item["type"], item["msg"].removeprefix("Value error, ")),
        )
        for item in error.errors(include_input=False, include_url=False)
    ]


def format_report(source: str, issues: list[Issue]) -> str:
    """Make the error report for a configuration that is not valid."""
    lines = [f"cruxai: configuration is not valid: {source}"]
    lines += [f"  {issue.path}: {issue.message}" for issue in issues]
    return "\n".join(lines)


def _load_yaml(text: str) -> dict[str, object]:
    """Read YAML 1.2 text. Plain words such as off and on stay strings, and a duplicate key is an error."""
    # The "safe" loader makes only plain data. It does not run code from tags.
    data = YAML(typ="safe", pure=True).load(text)
    if not isinstance(data, dict):
        raise ConfigError("must contain a mapping")
    return data


def _yaml_issue(error: MarkedYAMLError) -> Issue:
    mark = error.problem_mark
    where = f"line {mark.line + 1}, column {mark.column + 1}" if mark is not None else "file"
    # The text of a duplicate-key error contains the value. Do not show it.
    if isinstance(error, DuplicateKeyError):
        return Issue(where, "duplicate key: the key occurs two times in this mapping")
    return Issue(where, error.problem or "not valid YAML")


def parse_config(text: str, source: str) -> Config:
    """Parse and validate configuration text. Raise ConfigError with the full report."""
    try:
        data = _load_yaml(text)
    except ConfigError as error:
        raise ConfigError(format_report(source, [Issue("file", str(error))])) from None
    except MarkedYAMLError as error:
        raise ConfigError(format_report(source, [_yaml_issue(error)])) from None
    except YAMLError:
        raise ConfigError(format_report(source, [Issue("file", "not a valid YAML file")])) from None

    try:
        config = Config.model_validate(data)
    except ValidationError as error:
        raise ConfigError(format_report(source, _field_issues(error))) from None

    issues = check_rules(config)
    if issues:
        raise ConfigError(format_report(source, issues))
    return config


def bundled_path() -> Path:
    """Return the path of the bundled default configuration."""
    return Path(str(files(APP_NAME).joinpath("config.yaml")))


def bundled_text() -> str:
    """Return the text of the bundled default configuration."""
    return files(APP_NAME).joinpath("config.yaml").read_text(encoding="utf-8")


def user_config_path() -> Path:
    """Return the path of the user configuration file. The file can be absent."""
    return Path(user_config_dir(APP_NAME)) / "config.yaml"


def find_config(option: Path | None = None) -> tuple[Path, str]:
    """Find the configuration file. Return the path and the source name.

    An explicit path (option or environment variable) must exist. If it does
    not exist, raise ConfigError. Do not use another file in its place.
    """
    explicit: list[tuple[str | Path | None, str]] = [
        (option, SOURCE_OPTION),
        (environ.get(ENV_VAR), SOURCE_ENV),
    ]
    for value, source in explicit:
        if value:
            path = Path(value).expanduser()
            if not path.is_file():
                raise ConfigError(f"cruxai: configuration file not found: {path} (from the {source})")
            return path, source

    user_path = user_config_path()
    if user_path.is_file():
        return user_path, SOURCE_USER
    return bundled_path(), SOURCE_BUNDLED


def read_config_text(path: Path, source: str) -> str:
    """Read the text of the configuration file from find_config."""
    if source == SOURCE_BUNDLED:
        return bundled_text()
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigError(f"cruxai: cannot read configuration file: {path}: {error.__class__.__name__}") from None


def load_config(option: Path | None = None) -> tuple[Config, Path, str]:
    """Find, read, and validate the configuration. Return it with its path and source."""
    path, source = find_config(option)
    config = parse_config(read_config_text(path, source), str(path))
    return config, path, source
