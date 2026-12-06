"""Tests for the configuration schema, validation, error report, and file lookup."""

from pathlib import Path

import pytest

from crux.config import (
    SOURCE_BUNDLED,
    SOURCE_ENV,
    SOURCE_OPTION,
    SOURCE_USER,
    Config,
    ConfigError,
    bundled_path,
    bundled_text,
    check_references,
    find_config,
    load_config,
    parse_config,
    user_config_path,
)

BUNDLED = bundled_text()


def edit(old: str, new: str, text: str = BUNDLED) -> str:
    """Replace one occurrence of old in the bundled default."""
    assert text.count(old) == 1, old
    return text.replace(old, new)


def errors(text: str) -> str:
    """Return the error report for configuration text that is not valid."""
    with pytest.raises(ConfigError) as info:
        parse_config(text, "test.toml")
    return str(info.value)


# ---------- Schema ----------


def test_bundled_default_is_valid() -> None:
    config = parse_config(BUNDLED, "bundled")
    assert check_references(config) == []


def test_bundled_default_is_valid_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    parse_config(BUNDLED, "bundled")


def test_alias_reference_gives_model() -> None:
    config = parse_config(BUNDLED, "bundled")
    assert config.models[config.route.fallback].id == "anthropic/claude-sonnet-5-5"


@pytest.mark.parametrize(
    ("old", "new", "path"),
    [
        ("fanout_threshold = 0.6", "fanout_threshold = 1.5", "classify.fanout_threshold"),
        ("fanout_threshold = 0.6", "fanout_threshold = -0.1", "classify.fanout_threshold"),
        ("fanout_max = 3", "fanout_max = 1", "route.fanout_max"),
        ("timeout_s = 120", "timeout_s = 0", "defaults.timeout_s"),
        ("timeout_s = 15", "timeout_s = -1", "classify.timeout_s"),
        ("max_retries = 2", "max_retries = -1", "defaults.max_retries"),
        ("ttl_days = 30", "ttl_days = 0", "cache.ttl_days"),
        ('moderate = ["sonnet"]', "moderate = []", "route.moderate"),
        (
            "context = 32768\n\n[models.local-large]",
            "context = 0\n\n[models.local-large]",
            "models.local-small.context",
        ),
        (
            'api_key_env = "ANTHROPIC_API_KEY"\n\n[models.sonnet]',
            'api_key_env = "ANTHROPIC_API_KEY"\ncost_in = -1.0\n\n[models.sonnet]',
            "models.haiku.cost_in",
        ),
    ],
)
def test_value_out_of_range(old: str, new: str, path: str) -> None:
    assert f"  {path}: " in errors(edit(old, new))


@pytest.mark.parametrize(
    ("old", "new", "path", "allowed"),
    [
        ('strategy = "judge"', 'strategy = "best"', "unify.strategy", ("'judge'", "'vote'")),
        (
            'on_unavailable = "fallback"',
            'on_unavailable = "x"',
            "classify.on_unavailable",
            ("'fallback'", "'fail'"),
        ),
        (
            'refine_mode = "fold"',
            'refine_mode = "x"',
            "session.refine_mode",
            ("'fold'", "'revise'"),
        ),
    ],
)
def test_value_not_in_enum(old: str, new: str, path: str, allowed: tuple[str, ...]) -> None:
    line = next(line for line in errors(edit(old, new)).splitlines() if f"  {path}: " in line)
    for value in allowed:
        assert value in line


def test_misspelled_key() -> None:
    report = errors(edit('model = "local-small"         #', 'modle = "local-small"         #'))
    assert "  classify.modle: unknown key" in report


def test_absent_cache_section_gets_defaults() -> None:
    text = BUNDLED.split("# ---------- Cache")[0]
    cache = parse_config(text, "test.toml").cache
    assert (cache.enabled, cache.ttl_days, cache.path) == (True, 30, None)


@pytest.mark.parametrize("text", ["", "[models]\n"])
def test_no_models(text: str) -> None:
    assert "\n  models: " in errors(text)


def test_missing_section_names_each_setting() -> None:
    text = BUNDLED.split("# ---------- Unify")[0]
    report = errors(text)
    assert "  unify.judge_model: missing setting" in report
    assert "  session.rewrite_model: missing setting" in report


# ---------- Reference checks ----------


def test_unknown_alias() -> None:
    report = errors(edit('judge_model = "sonnet"', 'judge_model = "gpt"'))
    assert "  unify.judge_model: unknown model alias 'gpt'" in report


def test_unknown_alias_in_route_tier() -> None:
    report = errors(edit('moderate = ["sonnet"]', 'moderate = ["sonnet", "gpt"]'))
    assert "  route.moderate.1: unknown model alias 'gpt'" in report


def test_two_reference_errors_in_one_report() -> None:
    text = edit('judge_model = "sonnet"', 'judge_model = "gpt"')
    text = edit('fallback = "sonnet"', 'fallback = "llama"', text)
    report = errors(text)
    assert "  unify.judge_model: unknown model alias 'gpt'" in report
    assert "  route.fallback: unknown model alias 'llama'" in report


@pytest.mark.parametrize(
    ("old", "path"),
    [
        ('model = "local-small"         #', "classify.model"),
        ('local_model = "local-small"   #', "defaults.local_model"),
        ('rewrite_model = "local-small" #', "session.rewrite_model"),
    ],
)
def test_triage_model_must_be_local(old: str, path: str) -> None:
    new = old.replace('"local-small"', '"sonnet"')
    assert f"  {path}: must be a local model" in errors(edit(old, new))


@pytest.mark.parametrize(
    ("table", "message"),
    [
        (
            'id = "anthropic/claude-haiku-5-5"\nlocal = true',
            "must have an id that starts with 'ollama_chat/'",
        ),
        ('id = "ollama/qwen3:4b"\nlocal = true', "must have an id that starts with 'ollama_chat/'"),
        ('id = "ollama_chat/qwen3:4b"', "must have 'local = true'"),
        ('id = "ollama/qwen3:4b"\nlocal = false', "must have 'local = true'"),
    ],
)
def test_local_prefix_agrees_with_local(table: str, message: str) -> None:
    report = errors(BUNDLED + f"\n[models.bad]\n{table}\n")
    assert "  models.bad: " in report
    assert message in report


# ---------- Error report ----------


def test_report_has_file_and_all_value_errors() -> None:
    text = edit("fanout_threshold = 0.6", "fanout_threshold = 1.5")
    text = edit("fanout_max = 3", "fanout_max = 1", text)
    lines = errors(text).splitlines()
    assert lines[0] == "crux: configuration is not valid: test.toml"
    assert lines[1].startswith("  classify.fanout_threshold: ")
    assert lines[2].startswith("  route.fanout_max: ")
    assert len(lines) == 3


def test_reference_errors_come_after_value_errors() -> None:
    text = edit("fanout_max = 3", "fanout_max = 1")
    text = edit('judge_model = "sonnet"', 'judge_model = "gpt"', text)
    report = errors(text)
    assert "route.fanout_max" in report
    assert "unify.judge_model" not in report


def test_toml_syntax_error_has_line_and_column() -> None:
    lines = BUNDLED.splitlines()
    lines.insert(11, "= broken")
    report = errors("\n".join(lines))
    assert report.startswith("crux: configuration is not valid: test.toml\n")
    assert "  line 12, column 1: " in report
    assert "Traceback" not in report


def test_report_has_no_secret_value() -> None:
    text = edit(
        'id = "anthropic/claude-haiku-5-5"\n',
        'id = "anthropic/claude-haiku-5-5"\napi_key = "sk-test-secret"\n',
    )
    report = errors(text)
    assert "  models.haiku.api_key: unknown key" in report
    assert "sk-test-secret" not in report


def test_report_has_no_setting_value() -> None:
    report = errors(edit('base_url = "http://localhost:11434"', "base_url = 12345"))
    assert "  ollama.base_url: " in report
    assert "12345" not in report


# ---------- File lookup ----------


def write_config(path: Path, text: str = BUNDLED) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_lookup_bundled_default() -> None:
    assert find_config() == (bundled_path(), SOURCE_BUNDLED)
    assert bundled_path().read_text(encoding="utf-8") == BUNDLED


def test_lookup_user_file_has_priority_over_bundled() -> None:
    user = write_config(user_config_path())
    assert find_config() == (user, SOURCE_USER)


def test_lookup_env_has_priority_over_user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_config(user_config_path())
    env = write_config(tmp_path / "env.toml")
    monkeypatch.setenv("CRUX_CONFIG", str(env))
    assert find_config() == (env, SOURCE_ENV)


def test_lookup_option_has_priority_over_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = write_config(tmp_path / "env.toml")
    option = write_config(tmp_path / "option.toml")
    monkeypatch.setenv("CRUX_CONFIG", str(env))
    assert find_config(option) == (option, SOURCE_OPTION)


def test_lookup_missing_option_gives_error_and_no_fallback(tmp_path: Path) -> None:
    write_config(user_config_path())
    missing = tmp_path / "missing.toml"
    with pytest.raises(ConfigError, match=r"not found: .*missing\.toml"):
        find_config(missing)


def test_lookup_missing_env_gives_error_and_no_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_config(user_config_path())
    monkeypatch.setenv("CRUX_CONFIG", str(tmp_path / "missing.toml"))
    with pytest.raises(ConfigError, match="CRUX_CONFIG"):
        find_config()


def test_load_config_validates_the_file_it_finds(tmp_path: Path) -> None:
    option = write_config(tmp_path / "bad.toml", edit("fanout_max = 3", "fanout_max = 1"))
    with pytest.raises(ConfigError, match=r"bad\.toml"):
        load_config(option)


# ---------- Cache path ----------


def test_default_cache_path_is_not_made(tmp_path: Path) -> None:
    config, _, _ = load_config()
    assert config.cache.path is None
    assert config.cache.resolved_path == tmp_path / "cache"
    assert not config.cache.resolved_path.exists()


def test_cache_path_from_file(tmp_path: Path) -> None:
    text = edit('# path = "/custom/cache/dir"', f'path = "{tmp_path / "custom"}"')
    config: Config = parse_config(text, "test.toml")
    assert config.cache.resolved_path == tmp_path / "custom"
    assert not config.cache.resolved_path.exists()
