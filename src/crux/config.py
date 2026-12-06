"""Configuration schema, file lookup, load, and error report."""

from dataclasses import dataclass
from importlib.resources import files
from os import environ
from pathlib import Path
from tomllib import TOMLDecodeError, loads
from typing import Literal

from platformdirs import user_cache_dir, user_config_dir
from pydantic import BaseModel, ConfigDict, Field, ValidationError

APP_NAME = "crux"
ENV_VAR = "CRUX_CONFIG"

SOURCE_OPTION = "--config option"
SOURCE_ENV = f"{ENV_VAR} environment variable"
SOURCE_USER = "user configuration file"
SOURCE_BUNDLED = "bundled default"

LOCAL_PREFIX = "ollama_chat/"
OLLAMA_PREFIXES = ("ollama/", "ollama_chat/")


class ConfigError(Exception):
    """The configuration file is missing or is not valid. The message is the full report."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ModelSpec(_Section):
    """One model in the registry."""

    id: str = Field(min_length=1)
    local: bool = False
    context: int | None = Field(default=None, gt=0)
    cost_in: float | None = Field(default=None, ge=0)
    cost_out: float | None = Field(default=None, ge=0)
    api_key_env: str | None = None
    api_base: str | None = None


class OllamaSettings(_Section):
    base_url: str = "http://localhost:11434"
    keep_alive: str = "10m"


class DefaultsSettings(_Section):
    local_model: str
    timeout_s: float = Field(default=120, gt=0)
    max_retries: int = Field(default=2, ge=0)


class ClassifySettings(_Section):
    model: str
    timeout_s: float = Field(default=15, gt=0)
    fanout_threshold: float = Field(default=0.6, ge=0, le=1)
    on_unavailable: Literal["fallback", "fail"] = "fallback"


class RouteSettings(_Section):
    simple: list[str] = Field(min_length=1)
    moderate: list[str] = Field(min_length=1)
    complex: list[str] = Field(min_length=1)
    fallback: str
    fanout_max: int = Field(default=3, ge=2)


class UnifySettings(_Section):
    strategy: Literal["judge", "vote"] = "judge"
    judge_model: str


class SessionSettings(_Section):
    refine_mode: Literal["fold", "revise"] = "fold"
    rewrite_model: str
    show_rewrite: bool = True


class CacheSettings(_Section):
    enabled: bool = True
    ttl_days: int = Field(default=30, ge=1)
    path: Path | None = None

    @property
    def resolved_path(self) -> Path:
        """Return the cache directory. This does not make the directory."""
        return self.path if self.path is not None else Path(user_cache_dir(APP_NAME))


# A section that is not in the file validates as an empty table. Thus the
# report names each missing setting, for example "defaults.local_model".
class Config(_Section):
    """The full crux configuration."""

    models: dict[str, ModelSpec] = Field(min_length=1)
    ollama: OllamaSettings = Field(default_factory=OllamaSettings)
    defaults: DefaultsSettings = Field(default_factory=dict, validate_default=True)
    classify: ClassifySettings = Field(default_factory=dict, validate_default=True)
    route: RouteSettings = Field(default_factory=dict, validate_default=True)
    unify: UnifySettings = Field(default_factory=dict, validate_default=True)
    session: SessionSettings = Field(default_factory=dict, validate_default=True)
    cache: CacheSettings = Field(default_factory=CacheSettings)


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


def check_references(config: Config) -> list[Issue]:
    """Check the alias references and the local-model rules. Return all errors."""
    issues: list[Issue] = []

    for alias, model in config.models.items():
        if model.local and not model.id.startswith(LOCAL_PREFIX):
            issues.append(
                Issue(
                    f"models.{alias}",
                    f"a local model must have an id that starts with '{LOCAL_PREFIX}'",
                )
            )
        if not model.local and model.id.startswith(OLLAMA_PREFIXES):
            issues.append(Issue(f"models.{alias}", "an Ollama model must have 'local = true'"))

    references: list[tuple[str, str]] = [
        ("defaults.local_model", config.defaults.local_model),
        ("classify.model", config.classify.model),
        *((f"route.simple.{i}", alias) for i, alias in enumerate(config.route.simple)),
        *((f"route.moderate.{i}", alias) for i, alias in enumerate(config.route.moderate)),
        *((f"route.complex.{i}", alias) for i, alias in enumerate(config.route.complex)),
        ("route.fallback", config.route.fallback),
        ("unify.judge_model", config.unify.judge_model),
        ("session.rewrite_model", config.session.rewrite_model),
    ]
    for path, alias in references:
        if alias not in config.models:
            issues.append(Issue(path, f"unknown model alias '{alias}': add a [models.{alias}] table"))

    # These models read the prompt before routing. The prompt must stay on this computer.
    for path, alias in (
        ("defaults.local_model", config.defaults.local_model),
        ("classify.model", config.classify.model),
        ("session.rewrite_model", config.session.rewrite_model),
    ):
        target = config.models.get(alias)
        if target is not None and not target.local:
            issues.append(Issue(path, "must be a local model"))

    return issues


def _field_issues(error: ValidationError) -> list[Issue]:
    # Use only "loc" and "msg". Never use "input": it can contain a secret value.
    return [
        Issue(
            ".".join(str(part) for part in item["loc"]),
            _MESSAGES.get(item["type"], item["msg"]),
        )
        for item in error.errors(include_input=False, include_url=False)
    ]


def format_report(source: str, issues: list[Issue]) -> str:
    """Make the error report for a configuration that is not valid."""
    lines = [f"crux: configuration is not valid: {source}"]
    lines += [f"  {issue.path}: {issue.message}" for issue in issues]
    return "\n".join(lines)


def parse_config(text: str, source: str) -> Config:
    """Parse and validate configuration text. Raise ConfigError with the full report."""
    try:
        data = loads(text)
    except TOMLDecodeError as error:
        issue = Issue(f"line {error.lineno}, column {error.colno}", error.msg)
        raise ConfigError(format_report(source, [issue])) from None

    try:
        config = Config.model_validate(data)
    except ValidationError as error:
        raise ConfigError(format_report(source, _field_issues(error))) from None

    issues = check_references(config)
    if issues:
        raise ConfigError(format_report(source, issues))
    return config


def bundled_path() -> Path:
    """Return the path of the bundled default configuration."""
    return Path(str(files(APP_NAME).joinpath("config.toml")))


def bundled_text() -> str:
    """Return the text of the bundled default configuration."""
    return files(APP_NAME).joinpath("config.toml").read_text(encoding="utf-8")


def user_config_path() -> Path:
    """Return the path of the user configuration file. The file can be absent."""
    return Path(user_config_dir(APP_NAME)) / "config.toml"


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
                raise ConfigError(f"crux: configuration file not found: {path} (from the {source})")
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
        raise ConfigError(f"crux: cannot read configuration file: {path}: {error.__class__.__name__}") from None


def load_config(option: Path | None = None) -> tuple[Config, Path, str]:
    """Find, read, and validate the configuration. Return it with its path and source."""
    path, source = find_config(option)
    config = parse_config(read_config_text(path, source), str(path))
    return config, path, source
