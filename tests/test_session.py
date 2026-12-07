"""Tests for the session state and the interactive loop."""

from collections.abc import Callable, Iterator

import pytest

from cruxai.config import Config, bundled_text, parse_config
from cruxai.session import HELP, PipelineUnavailable, Session, run_loop, run_pipeline

STUB = "the pipeline is not available yet"


@pytest.fixture
def config() -> Config:
    return parse_config(bundled_text(), "bundled")


class Console:
    """Input and output functions for the loop. The input comes from a list of lines."""

    def __init__(self, lines: list[str | type[BaseException]]) -> None:
        self._lines: Iterator[str | type[BaseException]] = iter(lines)
        self.prompts: list[str] = []
        self.output: list[str] = []

    def read(self, prompt: str) -> str:
        self.prompts.append(prompt)
        line = next(self._lines, EOFError)
        if isinstance(line, str):
            return line
        raise line()

    def write(self, text: str) -> None:
        self.output.append(text)


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch) -> list[Session]:
    """Record a copy of the session each time the loop calls the pipeline."""
    seen: list[Session] = []
    real: Callable[[Session, Config], str] = run_pipeline

    def record(session: Session, config: Config) -> str:
        seen.append(Session(session.ask, list(session.refinements)))
        return real(session, config)

    monkeypatch.setattr("cruxai.session.run_pipeline", record)
    return seen


def test_pipeline_stub_raises() -> None:
    config = parse_config(bundled_text(), "bundled")
    with pytest.raises(PipelineUnavailable, match=STUB):
        run_pipeline(Session(ask="hello"), config)


def test_first_line_is_ask_and_later_lines_are_refinements(config: Config, sessions: list[Session]) -> None:
    console = Console(["explain CRDTs", "  use an example  ", "shorter"])
    assert run_loop(config, console.read, console.write) == 0
    assert console.prompts == ["ask> ", "refine> ", "refine> ", "refine> "]
    assert sessions[-1] == Session("explain CRDTs", ["use an example", "shorter"])


def test_stub_message_after_each_input_and_loop_continues(config: Config) -> None:
    console = Console(["explain CRDTs", "shorter"])
    assert run_loop(config, console.read, console.write) == 0
    assert sum(STUB in line for line in console.output) == 2


def test_white_space_line_is_ignored(config: Config, sessions: list[Session]) -> None:
    console = Console(["   ", "", "explain CRDTs", "\t"])
    run_loop(config, console.read, console.write)
    assert console.prompts == ["ask> ", "ask> ", "ask> ", "refine> ", "refine> "]
    assert sessions == [Session("explain CRDTs", [])]


def test_new_removes_ask_and_refinements(config: Config, sessions: list[Session]) -> None:
    console = Console(["first", "refine", "/new", "second"])
    run_loop(config, console.read, console.write)
    assert console.prompts == ["ask> ", "refine> ", "refine> ", "ask> ", "refine> "]
    assert sessions[-1] == Session("second", [])


def test_help_shows_commands(config: Config, sessions: list[Session]) -> None:
    console = Console(["/help"])
    run_loop(config, console.read, console.write)
    assert HELP in console.output
    assert sessions == []


@pytest.mark.parametrize("command", ["/exit", "/quit"])
def test_exit_commands_stop(config: Config, command: str) -> None:
    console = Console(["hello", command, "not read"])
    assert run_loop(config, console.read, console.write) == 0
    assert console.prompts == ["ask> ", "refine> "]


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
def test_eof_and_interrupt_stop_with_code_0(config: Config, stop: type[BaseException]) -> None:
    console = Console(["hello", stop, "not read"])
    assert run_loop(config, console.read, console.write) == 0
    assert console.prompts == ["ask> ", "refine> "]


def test_unknown_command(config: Config, sessions: list[Session]) -> None:
    console = Console(["/foo", "hello"])
    run_loop(config, console.read, console.write)
    assert "cruxai: unknown command: /foo" in console.output
    assert HELP in console.output
    assert console.prompts[:2] == ["ask> ", "ask> "]
    assert sessions == [Session("hello", [])]
