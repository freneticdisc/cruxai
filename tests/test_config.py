"""Tests for the configuration schema, validation, error report, and file lookup."""

from datetime import timedelta
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError
from ruamel.yaml import YAML

from cruxai.config import (
    SOURCE_BUNDLED,
    SOURCE_ENV,
    SOURCE_OPTION,
    SOURCE_USER,
    Config,
    ConfigError,
    Duration,
    HostedProvider,
    ModelChoice,
    OllamaProvider,
    bundled_path,
    bundled_text,
    check_rules,
    find_config,
    load_config,
    parse_config,
    read_api_key,
    user_config_path,
)

BUNDLED = bundled_text()

# A small valid configuration. Tests change lines in it.
SMALL = """\
providers:
  - provider: ollama
    models:
      - model: qwen3:4b
        url: http://10.0.0.5:11434
        description: small
        reasoning: [none, high]
      - model: qwen3:14b
        url: http://10.0.0.6:11500
        description: medium
  - provider: anthropic
    api_key_env: ANTHROPIC_API_KEY
    models:
      - model: claude-sonnet-5-5
        description: general
        reasoning: [low, medium, high]
      - model: claude-opus-5-5
        description: hard problems
        fast: true
classify:
  provider: ollama
  model: qwen3:4b
unify:
  judge_model: {provider: anthropic, model: claude-sonnet-5-5}
"""

OLLAMA_ENTRY = "  - provider: ollama\n"
HOSTED_ENTRY = "    api_key_env: ANTHROPIC_API_KEY\n"
JUDGE = "{provider: anthropic, model: claude-sonnet-5-5}"


def edit(old: str, new: str, text: str = SMALL) -> str:
    """Replace one occurrence of old in the text."""
    assert text.count(old) == 1, old
    return text.replace(old, new)


def after(anchor: str, lines: str, text: str = SMALL) -> str:
    """Add lines after the anchor line."""
    return edit(anchor, anchor + lines, text)


def add_classify(lines: str, text: str = SMALL) -> str:
    """Add lines at the end of the classify section."""
    return edit("unify:\n", lines + "unify:\n", text)


def add_provider(entry: str, text: str = SMALL) -> str:
    """Add an entry at the end of the providers list."""
    return edit("classify:\n", entry + "classify:\n", text)


def errors(text: str) -> str:
    """Return the error report for configuration text that is not valid."""
    with pytest.raises(ConfigError) as info:
        parse_config(text, "test.yaml")
    return str(info.value)


def report_lines(text: str) -> list[str]:
    return errors(text).splitlines()[1:]


# ---------- Bundled default ----------


def test_bundled_default_is_valid() -> None:
    config = parse_config(BUNDLED, "bundled")
    assert check_rules(config) == []
    assert [(m.litellm_id, m.api_base) for m in config.catalog()] == [
        ("anthropic/claude-haiku-5-5", None),
        ("anthropic/claude-sonnet-5-5", None),
        ("anthropic/claude-opus-5-5", None),
        ("gemini/gemini-3.5-flash-lite", None),
        ("gemini/gemini-4-hydrogen", None),
        ("gemini/gemini-4-carbon", None),
        ("ollama_chat/qwen3:4b", "http://localhost:11434"),
        ("ollama_chat/qwen3:14b", "http://localhost:11500"),
        ("openai/gpt-6-luna", None),
        ("openai/gpt-6.2-sol", None),
        ("openai/gpt-6.2-astra", None),
    ]


def unsorted_mappings(node: object, path: str = "file") -> list[str]:
    """Return the path of each mapping whose keys are not in alphabetical order."""
    found: list[str] = []
    if isinstance(node, dict):
        if list(node) != sorted(node):
            found.append(path)
        for key, value in node.items():
            found += unsorted_mappings(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found += unsorted_mappings(value, f"{path}[{i}]")
    return found


def test_bundled_default_keys_are_sorted() -> None:
    assert unsorted_mappings(YAML(typ="safe", pure=True).load(BUNDLED)) == []


def test_bundled_default_providers_are_sorted() -> None:
    names = [provider.provider for provider in parse_config(BUNDLED, "bundled").providers]
    assert names == sorted(names)


def test_bundled_default_is_valid_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    parse_config(BUNDLED, "bundled")


def test_small_config_is_valid() -> None:
    parse_config(SMALL, "test.yaml")


# ---------- YAML file format ----------


def test_yaml_1_1_boolean_words_are_strings() -> None:
    text = edit("reasoning: [none, high]", "reasoning: [off, on, yes, no]")
    assert parse_config(text, "test.yaml").catalog()[0].entry.reasoning == ["off", "on", "yes", "no"]


def test_duplicate_key_has_line_and_no_value() -> None:
    text = edit("  model: qwen3:4b\nunify:", "  model: qwen3:4b\n  model: secret-value\nunify:")
    lines = report_lines(text)
    assert lines == ["  line 23, column 3: duplicate key: the key occurs two times in this mapping"]
    assert "secret-value" not in errors(text)


def test_yaml_syntax_error_has_line_and_column() -> None:
    report = errors(edit("        description: small\n", "        description: [small\n"))
    assert report.startswith("cruxai: configuration is not valid: test.yaml\n")
    assert "  line 7, column " in report
    assert "Traceback" not in report


@pytest.mark.parametrize("text", ["- a\n- b\n", "", "# only a comment\n", "just text\n"])
def test_file_must_contain_a_mapping(text: str) -> None:
    assert report_lines(text) == ["  file: must contain a mapping"]


def test_yaml_tag_does_not_run_code(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    text = f"providers: !!python/object/apply:os.system ['touch {marker}']\n"
    assert report_lines(text)[0].startswith("  line 1, column 12: could not determine a constructor")
    assert not marker.exists()


# ---------- Durations ----------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("500ms", timedelta(milliseconds=500)),
        ("15s", timedelta(seconds=15)),
        ("2m", timedelta(minutes=2)),
        ("1h", timedelta(hours=1)),
    ],
)
def test_duration(text: str, expected: timedelta) -> None:
    assert TypeAdapter(Duration).validate_python(text) == expected


@pytest.mark.parametrize("text", ["15", "0s", "1.5s", "15 s", "1d", "-5s", ""])
def test_duration_not_valid(text: str) -> None:
    with pytest.raises(ValidationError, match="ms, s, m, h"):
        TypeAdapter(Duration).validate_python(text)


def test_duration_number_is_not_valid() -> None:
    report = errors(after(OLLAMA_ENTRY, "    timeout: 15\n"))
    assert "  providers[0].timeout: must be a positive whole number and one unit (ms, s, m, h)" in report


def test_provider_timeout_in_file() -> None:
    config = parse_config(after(OLLAMA_ENTRY, "    timeout: 15s\n"), "test.yaml")
    assert config.catalog()[0].timeout_s == 15


# ---------- Provider entries ----------


def test_ollama_and_hosted_entries() -> None:
    config = parse_config(SMALL, "test.yaml")
    assert [isinstance(p, OllamaProvider) for p in config.providers] == [True, False]
    assert isinstance(config.providers[1], HostedProvider)


def test_ollama_model_with_no_url() -> None:
    lines = report_lines(edit("        url: http://10.0.0.5:11434\n", ""))
    assert "  providers[0].models[0].url: missing setting" in lines


def test_url_on_ollama_entry() -> None:
    assert "  providers[0].url: unknown key" in report_lines(after(OLLAMA_ENTRY, "    url: http://x:1\n"))


def test_url_on_hosted_model() -> None:
    text = after("        description: general\n", "        url: http://x:1\n")
    assert report_lines(text) == ["  providers[1].models[0].url: unknown key"]


def test_url_on_hosted_entry() -> None:
    text = after(HOSTED_ENTRY, "    url: https://gateway.example/v1\n")
    assert parse_config(text, "test.yaml").catalog()[2].api_base == "https://gateway.example/v1"


def test_hosted_entry_with_no_key_source() -> None:
    lines = report_lines(edit(HOSTED_ENTRY, ""))
    assert lines == ["  providers[1]: a hosted provider needs api_key_file or api_key_env"]


def test_hosted_entry_with_key_file_only() -> None:
    parse_config(edit(HOSTED_ENTRY, "    api_key_file: keys/anthropic\n"), "test.yaml")


def test_provider_with_no_models() -> None:
    text = add_provider("  - provider: openai\n    api_key_env: OPENAI_API_KEY\n    models: []\n")
    assert any(line.startswith("  providers[2].models: ") for line in report_lines(text))


def test_model_with_no_description() -> None:
    lines = report_lines(edit("        description: small\n", ""))
    assert "  providers[0].models[0].description: missing setting" in lines


def test_error_path_in_second_model() -> None:
    lines = report_lines(edit("        description: hard problems\n", ""))
    assert "  providers[1].models[1].description: missing setting" in lines


def test_same_reasoning_value_two_times() -> None:
    report = errors(edit("reasoning: [none, high]", "reasoning: [low, low]"))
    assert "  providers[0].models[0].reasoning: each value must occur one time" in report


def test_empty_reasoning_list() -> None:
    lines = report_lines(edit("reasoning: [none, high]", "reasoning: []"))
    assert any(line.startswith("  providers[0].models[0].reasoning: ") for line in lines)


def test_error_in_hosted_entry_gives_hosted_errors_only() -> None:
    lines = report_lines(after(HOSTED_ENTRY, "    keep_alive: 5m\n"))
    assert lines == ["  providers[1].keep_alive: unknown key"]


def test_provider_with_no_name() -> None:
    text = edit("  - provider: anthropic\n    api_key_env", "  - api_key_env")
    assert "  providers[1].provider: missing setting" in report_lines(text)


@pytest.mark.parametrize(
    ("text", "path"),
    [
        (add_classify("  fanout_threshold: 1.5\n"), "classify.fanout_threshold"),
        (add_classify("  fanout_threshold: -0.1\n"), "classify.fanout_threshold"),
        (add_classify("  fanout_max: 1\n"), "classify.fanout_max"),
        (after(OLLAMA_ENTRY, "    max_retries: -1\n"), "providers[0].max_retries"),
        (after("        description: small\n", "        context: 0\n"), "providers[0].models[0].context"),
        (after("        description: small\n", "        cost_in: -1.0\n"), "providers[0].models[0].cost_in"),
        (SMALL + "cache:\n  ttl_days: 0\n", "cache.ttl_days"),
    ],
)
def test_value_out_of_range(text: str, path: str) -> None:
    assert f"  {path}: " in errors(text)


def test_value_not_in_enum() -> None:
    text = edit("unify:\n", "unify:\n  strategy: best\n")
    line = next(line for line in report_lines(text) if line.startswith("  unify.strategy: "))
    assert "'judge'" in line
    assert "'vote'" in line


def test_misspelled_key() -> None:
    report = errors(edit("  model: qwen3:4b\nunify:", "  modle: qwen3:4b\nunify:"))
    assert "  classify.modle: unknown key" in report


@pytest.mark.parametrize("section", ["route", "session", "defaults", "ollama"])
def test_removed_section(section: str) -> None:
    assert f"  {section}: unknown key" in report_lines(SMALL + f"{section}: {{}}\n")


def test_old_fallback_setting() -> None:
    text = add_classify("  on_unavailable: fallback\n")
    assert "  classify.on_unavailable: unknown key" in report_lines(text)


def test_absent_cache_section_gets_defaults() -> None:
    cache = parse_config(SMALL, "test.yaml").cache
    assert (cache.enabled, cache.ttl_days, cache.path) == (True, 30, None)


def test_no_providers() -> None:
    text = "providers: []\n" + SMALL[SMALL.index("classify:") :]
    assert any(line.startswith("  providers: ") for line in report_lines(text))


def test_providers_missing() -> None:
    text = SMALL[SMALL.index("classify:") :]
    assert "  providers: missing setting" in report_lines(text)


def test_no_classify_section() -> None:
    text = edit("classify:\n  provider: ollama\n  model: qwen3:4b\n", "")
    assert "  classify: missing setting" in report_lines(text)


def test_missing_unify_section_names_each_setting() -> None:
    text = SMALL.split("unify:")[0]
    assert "  unify.judge_model: missing setting" in report_lines(text)


# ---------- Second validation step ----------

HOSTED_AGAIN = "  - provider: anthropic\n    api_key_env: KEY\n    models:\n      - model: m\n        description: d\n"
OLLAMA_AGAIN = "  - provider: ollama\n    models:\n      - model: m\n        url: http://x:1\n        description: d\n"


def test_two_hosted_entries_for_one_provider() -> None:
    lines = report_lines(add_provider(HOSTED_AGAIN))
    assert "  providers[2].provider: provider 'anthropic' is in more than one entry" in lines


def test_two_ollama_entries() -> None:
    lines = report_lines(add_provider(OLLAMA_AGAIN))
    assert "  providers[2].provider: provider 'ollama' is in more than one entry" in lines


def test_ollama_models_can_share_a_url() -> None:
    parse_config(SMALL.replace("http://10.0.0.6:11500", "http://10.0.0.5:11434"), "test.yaml")


def test_same_model_two_times_in_a_provider() -> None:
    text = edit("model: claude-opus-5-5", "model: claude-sonnet-5-5")
    assert "  providers[1].models[1].model: model 'claude-sonnet-5-5' is in this provider more than one time" in (
        report_lines(text)
    )


def test_same_ollama_model_two_times_with_different_urls() -> None:
    text = edit("model: qwen3:14b", "model: qwen3:4b")
    assert report_lines(text) == [
        "  providers[0].models[1].model: model 'qwen3:4b' is in this provider more than one time"
    ]


def test_fast_on_ollama_model() -> None:
    text = after("        description: small\n", "        fast: true\n")
    assert "  providers[0].models[0].fast: an ollama model cannot set fast" in report_lines(text)


def test_reference_to_model_that_does_not_exist() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-x}")
    assert "  unify.judge_model: no model 'claude-x' for provider 'anthropic' in providers" in report_lines(text)


def test_two_reference_errors_in_one_report() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-x}")
    text = edit("  model: qwen3:4b\nunify:", "  model: llama\nunify:", text)
    lines = report_lines(text)
    assert "  classify: no model 'llama' for provider 'ollama' in providers" in lines
    assert "  unify.judge_model: no model 'claude-x' for provider 'anthropic' in providers" in lines


def test_reasoning_value_not_in_list() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-sonnet-5-5, reasoning: max}")
    assert "  unify.judge_model.reasoning: must be one of: 'low', 'medium', 'high'" in report_lines(text)


def test_reasoning_for_model_with_no_list() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-opus-5-5, reasoning: high}")
    assert "  unify.judge_model.reasoning: the model 'claude-opus-5-5' has no reasoning values" in report_lines(text)


def test_fast_for_model_that_does_not_have_it() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-sonnet-5-5, fast: true}")
    assert "  unify.judge_model.fast: the model 'claude-sonnet-5-5' has no fast mode" in report_lines(text)


def test_fast_for_model_that_has_it() -> None:
    parse_config(edit(JUDGE, "{provider: anthropic, model: claude-opus-5-5, fast: true}"), "test.yaml")


def test_hosted_model_for_classify() -> None:
    text = edit("  provider: ollama\n  model: qwen3:4b\n", "  provider: anthropic\n  model: claude-sonnet-5-5\n")
    assert "  classify.provider: must be 'ollama': the prompt must not go to a hosted provider" in report_lines(text)


# ---------- Catalog and model resolution ----------


def test_catalog_has_all_models_and_urls() -> None:
    catalog = parse_config(SMALL, "test.yaml").catalog()
    assert [(m.provider, m.model, m.litellm_id, m.api_base) for m in catalog] == [
        ("ollama", "qwen3:4b", "ollama_chat/qwen3:4b", "http://10.0.0.5:11434"),
        ("ollama", "qwen3:14b", "ollama_chat/qwen3:14b", "http://10.0.0.6:11500"),
        ("anthropic", "claude-sonnet-5-5", "anthropic/claude-sonnet-5-5", None),
        ("anthropic", "claude-opus-5-5", "anthropic/claude-opus-5-5", None),
    ]


def test_reference_to_ollama_model_uses_its_server() -> None:
    config = parse_config(edit(JUDGE, "{provider: ollama, model: qwen3:14b}"), "test.yaml")
    assert config.resolve(config.unify.judge_model).target.api_base == "http://10.0.0.6:11500"


@pytest.mark.parametrize(
    ("choice", "reasoning", "fast"),
    [
        (ModelChoice(provider="ollama", model="qwen3:4b"), "high", False),
        (ModelChoice(provider="ollama", model="qwen3:4b", reasoning="none"), "none", False),
        (ModelChoice(provider="ollama", model="qwen3:14b"), None, False),
        (ModelChoice(provider="anthropic", model="claude-sonnet-5-5"), None, False),
        (ModelChoice(provider="anthropic", model="claude-sonnet-5-5", reasoning="low"), "low", False),
        (ModelChoice(provider="anthropic", model="claude-opus-5-5", fast=True), None, True),
    ],
)
def test_resolve_defaults(choice: ModelChoice, reasoning: str | None, fast: bool) -> None:
    resolved = parse_config(SMALL, "test.yaml").resolve(choice)
    assert (resolved.reasoning, resolved.fast) == (reasoning, fast)


def test_resolve_unknown_model() -> None:
    with pytest.raises(ConfigError, match="no model 'x'"):
        parse_config(SMALL, "test.yaml").resolve(ModelChoice(provider="ollama", model="x"))


def test_provider_call_setting_defaults() -> None:
    target = parse_config(SMALL, "test.yaml").catalog()[0]
    assert (target.timeout_s, target.max_retries) == (120, 2)


def test_provider_call_settings_from_file() -> None:
    text = after(HOSTED_ENTRY, "    timeout: 500ms\n    max_retries: 0\n")
    target = parse_config(text, "test.yaml").catalog()[2]
    assert (target.timeout_s, target.max_retries) == (0.5, 0)


# ---------- API key ----------

SECRET = "sk-test-secret"


def hosted(**keys: str) -> HostedProvider:
    return HostedProvider.model_validate(
        {"provider": "anthropic", "models": [{"model": "m", "description": "d"}], **keys}
    )


def test_key_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CRUX_TEST_KEY", f" {SECRET}\n")
    assert read_api_key(hosted(api_key_env="CRUX_TEST_KEY"), tmp_path) == SECRET


def test_key_from_file(tmp_path: Path) -> None:
    (tmp_path / "key").write_text(f"{SECRET}\n", encoding="utf-8")
    assert read_api_key(hosted(api_key_file=str(tmp_path / "key")), tmp_path) == SECRET


def test_key_file_has_precedence(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "key").write_text(SECRET, encoding="utf-8")
    monkeypatch.setenv("CRUX_TEST_KEY", "other-key")
    assert read_api_key(hosted(api_key_file=str(tmp_path / "key"), api_key_env="CRUX_TEST_KEY"), tmp_path) == SECRET


def test_relative_key_file_starts_at_config_dir(tmp_path: Path) -> None:
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / "anthropic").write_text(SECRET, encoding="utf-8")
    assert read_api_key(hosted(api_key_file="keys/anthropic"), tmp_path) == SECRET


def test_key_file_expands_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "key").write_text(SECRET, encoding="utf-8")
    assert read_api_key(hosted(api_key_file="~/key"), tmp_path / "elsewhere") == SECRET


def test_missing_key_file_gives_error_and_no_fallback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CRUX_TEST_KEY", SECRET)
    with pytest.raises(ConfigError) as info:
        read_api_key(hosted(api_key_file="keys/missing", api_key_env="CRUX_TEST_KEY"), tmp_path)
    assert str(tmp_path / "keys" / "missing") in str(info.value)
    assert SECRET not in str(info.value)


def test_empty_key_file(tmp_path: Path) -> None:
    (tmp_path / "key").write_text("  \n", encoding="utf-8")
    with pytest.raises(ConfigError, match="empty"):
        read_api_key(hosted(api_key_file="key"), tmp_path)


def test_unset_key_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("CRUX_TEST_KEY", raising=False)
    with pytest.raises(ConfigError, match="CRUX_TEST_KEY"):
        read_api_key(hosted(api_key_env="CRUX_TEST_KEY"), tmp_path)


def test_ollama_with_no_key(tmp_path: Path) -> None:
    config = parse_config(SMALL, "test.yaml")
    assert read_api_key(config.providers[0], tmp_path) is None


def test_missing_key_file_does_not_stop_load() -> None:
    parse_config(edit(HOSTED_ENTRY, "    api_key_file: keys/missing\n"), "test.yaml")


# ---------- Error report ----------


def test_report_has_file_and_all_value_errors() -> None:
    lines = errors(add_classify("  fanout_threshold: 1.5\n  fanout_max: 1\n")).splitlines()
    assert lines[0] == "cruxai: configuration is not valid: test.yaml"
    assert lines[1].startswith("  classify.fanout_threshold: ")
    assert lines[2].startswith("  classify.fanout_max: ")
    assert len(lines) == 3


def test_reference_errors_come_after_value_errors() -> None:
    text = edit(JUDGE, "{provider: anthropic, model: claude-x}", add_classify("  fanout_max: 1\n"))
    report = errors(text)
    assert "classify.fanout_max" in report
    assert "unify.judge_model" not in report


def test_report_has_no_secret_value() -> None:
    report = errors(after(HOSTED_ENTRY, f"    api_key: {SECRET}\n"))
    assert "  providers[1].api_key: unknown key" in report
    assert SECRET not in report


def test_report_has_no_setting_value() -> None:
    report = errors(add_classify("  fanout_max: 12345\n  fanout_threshold: 98765\n"))
    assert "  classify.fanout_threshold: " in report
    assert "98765" not in report


# ---------- Network endpoints ----------


def test_litellm_uses_bundled_cost_data(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib
    from os import environ

    import cruxai

    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "False")
    importlib.reload(cruxai)
    assert environ["LITELLM_LOCAL_MODEL_COST_MAP"] == "True"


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


def test_lookup_ignores_old_toml_user_file() -> None:
    write_config(user_config_path().with_name("config.toml"), "[models.x]\n")
    assert user_config_path().name == "config.yaml"
    assert find_config() == (bundled_path(), SOURCE_BUNDLED)


def test_lookup_env_has_priority_over_user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_config(user_config_path())
    env = write_config(tmp_path / "env.yaml")
    monkeypatch.setenv("CRUXAI_CONFIG", str(env))
    assert find_config() == (env, SOURCE_ENV)


def test_lookup_option_has_priority_over_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = write_config(tmp_path / "env.yaml")
    option = write_config(tmp_path / "option.yaml")
    monkeypatch.setenv("CRUXAI_CONFIG", str(env))
    assert find_config(option) == (option, SOURCE_OPTION)


def test_lookup_missing_option_gives_error_and_no_fallback(tmp_path: Path) -> None:
    write_config(user_config_path())
    missing = tmp_path / "missing.yaml"
    with pytest.raises(ConfigError, match=r"not found: .*missing\.yaml"):
        find_config(missing)


def test_lookup_missing_env_gives_error_and_no_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_config(user_config_path())
    monkeypatch.setenv("CRUXAI_CONFIG", str(tmp_path / "missing.yaml"))
    with pytest.raises(ConfigError, match="CRUXAI_CONFIG"):
        find_config()


def test_lookup_ignores_old_env_variable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = write_config(tmp_path / "old.yaml")
    monkeypatch.setenv("CRUX_CONFIG", str(old))
    assert find_config() == (bundled_path(), SOURCE_BUNDLED)


def test_user_directories_use_the_cruxai_name(monkeypatch: pytest.MonkeyPatch) -> None:
    names: list[str] = []

    def directory(appname: str) -> str:
        names.append(appname)
        return f"/dirs/{appname}"

    monkeypatch.setattr("cruxai.config.user_config_dir", directory)
    monkeypatch.setattr("cruxai.config.user_cache_dir", directory)
    assert user_config_path() == Path("/dirs/cruxai/config.yaml")
    assert parse_config(SMALL, "test.yaml").cache.resolved_path == Path("/dirs/cruxai")
    assert names == ["cruxai", "cruxai"]


def test_load_config_validates_the_file_it_finds(tmp_path: Path) -> None:
    option = write_config(tmp_path / "bad.yaml", edit("fanout_max: 3", "fanout_max: 1", BUNDLED))
    with pytest.raises(ConfigError, match=r"bad\.yaml"):
        load_config(option)


# ---------- Cache path ----------


def test_default_cache_path_is_not_made(tmp_path: Path) -> None:
    config, _, _ = load_config()
    assert config.cache.path is None
    assert config.cache.resolved_path == tmp_path / "cache"
    assert not config.cache.resolved_path.exists()


def test_cache_path_from_file(tmp_path: Path) -> None:
    text = edit("  # path: /custom/cache/dir", f"  path: {tmp_path / 'custom'}", BUNDLED)
    config: Config = parse_config(text, "test.yaml")
    assert config.cache.resolved_path == tmp_path / "custom"
    assert not config.cache.resolved_path.exists()
