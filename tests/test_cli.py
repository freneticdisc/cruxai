"""Tests for the cruxai command."""

import io
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

import pytest

from cruxai.cli import app
from cruxai.config import Config, bundled_path, bundled_text, user_config_path
from cruxai.session import Session

STUB = "the pipeline is not available yet"
INVALID = bundled_text().replace("fanout_max: 3", "fanout_max: 1")


def cruxai(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    """Run the app with the arguments. Return the exit code, stdout, and stderr."""
    code: int | str | None = 0
    try:
        app(list(args))
    except SystemExit as stop:
        code = stop.code
    out = capsys.readouterr()
    assert isinstance(code, int | None)
    return code or 0, out.out, out.err


@pytest.fixture
def prompts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record the ask that the one-shot path gives to the pipeline."""
    seen: list[str] = []

    def record(session: Session, config: Config) -> str:
        assert session.ask is not None
        seen.append(session.ask)
        return "answer"

    monkeypatch.setattr("cruxai.cli.run_pipeline", record)
    return seen


@pytest.fixture
def invalid_config(tmp_path: Path) -> Path:
    path = tmp_path / "bad.yaml"
    path.write_text(INVALID, encoding="utf-8")
    return path


class Terminal(io.StringIO):
    """Standard input that is a terminal."""

    def isatty(self) -> bool:
        return True


# ---------- One-shot mode ----------


@pytest.mark.parametrize("args", [("explain CRDTs",), ("explain", "CRDTs"), (" explain", "CRDTs ")])
def test_one_shot_prompt(capsys: pytest.CaptureFixture[str], prompts: list[str], args: tuple[str, ...]) -> None:
    code, out, _ = cruxai(capsys, *args)
    assert (code, out, prompts) == (0, "answer\n", ["explain CRDTs"])


@pytest.mark.parametrize("args", [("   ",), ("",), (" ", " ")])
def test_empty_prompt_is_usage_error(
    capsys: pytest.CaptureFixture[str], prompts: list[str], args: tuple[str, ...]
) -> None:
    code, _, err = cruxai(capsys, *args)
    assert code == 2
    assert "prompt is empty" in err
    assert prompts == []


def test_double_dash_makes_config_a_prompt(capsys: pytest.CaptureFixture[str], prompts: list[str]) -> None:
    code, _, _ = cruxai(capsys, "--", "config", "path")
    assert (code, prompts) == (0, ["config path"])


def test_double_dash_with_option_words(capsys: pytest.CaptureFixture[str], prompts: list[str]) -> None:
    cruxai(capsys, "--", "--help", "me")
    assert prompts == ["--help me"]


def test_unknown_option_is_usage_error(capsys: pytest.CaptureFixture[str], prompts: list[str]) -> None:
    code, _, err = cruxai(capsys, "--no-such-option")
    assert code == 2
    assert "--no-such-option" in err
    assert prompts == []


def test_invalid_config_stops_one_shot(
    capsys: pytest.CaptureFixture[str], prompts: list[str], invalid_config: Path
) -> None:
    code, out, err = cruxai(capsys, "--config", str(invalid_config), "explain CRDTs")
    assert (code, out) == (1, "")
    assert "classify.fanout_max" in err
    assert "Traceback" not in err
    assert prompts == []


def test_missing_config_option(capsys: pytest.CaptureFixture[str], tmp_path: Path, prompts: list[str]) -> None:
    missing = tmp_path / "missing.yaml"
    code, _, err = cruxai(capsys, "--config", str(missing), "hello")
    assert code == 1
    assert str(missing) in err
    assert prompts == []


def test_one_shot_pipeline_stub(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = cruxai(capsys, "explain CRDTs")
    assert (code, out) == (1, "")
    assert STUB in err


def test_one_shot_does_not_import_litellm(tmp_path: Path) -> None:
    # Use a new interpreter, so that no other test has an effect on sys.modules.
    script = (
        "import sys\n"
        "from cruxai.cli import app\n"
        "try:\n"
        "    app(['explain CRDTs'])\n"
        "except SystemExit:\n"
        "    pass\n"
        "print('litellm' in sys.modules)\n"
    )
    env = {"CRUXAI_CONFIG": str(bundled_path()), "PATH": ""}
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        cwd=tmp_path,
        check=False,
    )
    assert result.stdout == "False\n"
    assert STUB in result.stderr


# ---------- Interactive mode ----------


def test_no_prompt_with_terminal_starts_session(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", Terminal("explain CRDTs\nshorter\n/exit\n"))
    code, out, _ = cruxai(capsys)
    assert code == 0
    assert "ask> " in out
    assert "refine> " in out
    assert out.count(STUB) == 2


def test_no_prompt_with_terminal_stops_on_eof(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", Terminal(""))
    code, out, _ = cruxai(capsys)
    assert code == 0
    assert out.startswith("ask> ")


def test_no_prompt_without_terminal_is_usage_error(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("explain CRDTs\n"))
    code, out, err = cruxai(capsys)
    assert (code, out) == (2, "")
    assert "give a prompt as an argument" in err


def test_invalid_config_stops_interactive(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, invalid_config: Path
) -> None:
    started: list[Config] = []

    def record(config: Config) -> int:
        started.append(config)
        return 0

    monkeypatch.setattr("cruxai.cli.run_loop", record)
    monkeypatch.setattr("sys.stdin", Terminal(""))
    code, out, err = cruxai(capsys, "--config", str(invalid_config))
    assert (code, out, started) == (1, "", [])
    assert "classify.fanout_max" in err


# ---------- config path ----------


def test_config_path_bundled(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = cruxai(capsys, "config", "path")
    assert code == 0
    assert f"{bundled_path()} (bundled default)" in out
    assert str(user_config_path()) in out


def test_config_path_user_file(capsys: pytest.CaptureFixture[str]) -> None:
    cruxai(capsys, "config", "init")
    code, out, _ = cruxai(capsys, "config", "path")
    assert code == 0
    assert out.splitlines()[0] == f"{user_config_path()} (user configuration file)"


def test_config_path_env(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    path = tmp_path / "env.yaml"
    path.write_text(bundled_text(), encoding="utf-8")
    monkeypatch.setenv("CRUXAI_CONFIG", str(path))
    _, out, _ = cruxai(capsys, "config", "path")
    assert out.splitlines()[0] == f"{path} (CRUXAI_CONFIG environment variable)"


def test_config_path_option(capsys: pytest.CaptureFixture[str], invalid_config: Path) -> None:
    _, out, _ = cruxai(capsys, "config", "path", "--config", str(invalid_config))
    assert out.splitlines()[0] == f"{invalid_config} (--config option)"


# ---------- config show ----------


def test_config_show_valid(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = cruxai(capsys, "config", "show")
    assert (code, out) == (0, bundled_text())


def test_config_show_invalid(capsys: pytest.CaptureFixture[str], invalid_config: Path) -> None:
    code, out, err = cruxai(capsys, "config", "show", "--config", str(invalid_config))
    assert (code, out) == (1, "")
    assert f"cruxai: configuration is not valid: {invalid_config}" in err
    assert "classify.fanout_max" in err


# ---------- config init ----------


def test_config_init_new_directory(capsys: pytest.CaptureFixture[str]) -> None:
    path = user_config_path()
    assert not path.parent.exists()
    code, out, _ = cruxai(capsys, "config", "init")
    assert (code, out) == (0, f"{path}\n")
    assert path.read_text(encoding="utf-8") == bundled_text()


def test_config_init_file_exists(capsys: pytest.CaptureFixture[str]) -> None:
    path = user_config_path()
    path.parent.mkdir(parents=True)
    path.write_text("# mine\n", encoding="utf-8")
    code, out, err = cruxai(capsys, "config", "init")
    assert (code, out) == (1, "")
    assert "--force" in err
    assert path.read_text(encoding="utf-8") == "# mine\n"


def test_config_init_force(capsys: pytest.CaptureFixture[str]) -> None:
    path = user_config_path()
    path.parent.mkdir(parents=True)
    path.write_text("# mine\n", encoding="utf-8")
    code, _, _ = cruxai(capsys, "config", "init", "--force")
    assert code == 0
    assert path.read_text(encoding="utf-8") == bundled_text()


def test_cruxai_and_crai_commands_run_the_same_program() -> None:
    scripts = {entry.name: entry.value for entry in distribution("cruxai").entry_points.select(group="console_scripts")}
    assert scripts == {"cruxai": "cruxai.cli:main", "crai": "cruxai.cli:main"}
