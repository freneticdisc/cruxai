"""The cruxai command: one-shot and interactive sessions, and the config subcommands."""

import sys
from pathlib import Path
from typing import Annotated, NoReturn

from cyclopts import App, Parameter

from cruxai.config import (
    Config,
    ConfigError,
    bundled_text,
    find_config,
    load_config,
    parse_config,
    read_config_text,
    user_config_path,
)
from cruxai.session import PipelineUnavailable, Session, run_loop, run_pipeline

ConfigOption = Annotated[
    Path | None,
    Parameter(name="--config", help="Path of the configuration file to use."),
]

app = App(
    name="cruxai",
    help=(
        "Local-first LLM router: Classify, Route, Unify, eXecute.\n\n"
        "Give a prompt to run one-shot, or give no prompt to start an interactive session. "
        "For a prompt that starts with 'config', put '--' before it: cruxai -- config ..."
    ),
)
config_app = App(name="config", help="Show and make the configuration file.")
app.command(config_app)


def _fail(message: str, code: int = 1) -> NoReturn:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def _load(config: Path | None) -> Config:
    try:
        loaded, _, _ = load_config(config)
    except ConfigError as error:
        _fail(str(error))
    return loaded


@app.default
def run(*words: str, config: ConfigOption = None) -> None:
    """Run one-shot with the prompt WORDS, or start an interactive session.

    Parameters
    ----------
    words
        The prompt. The command joins the words with one space.
    """
    if words:
        prompt = " ".join(words).strip()
        if not prompt:
            _fail("cruxai: error: the prompt is empty", code=2)
        settings = _load(config)
        try:
            print(run_pipeline(Session(ask=prompt), settings))
        except PipelineUnavailable as error:
            _fail(str(error))
        return

    if not sys.stdin.isatty():
        _fail("cruxai: error: standard input is not a terminal: give a prompt as an argument", code=2)
    settings = _load(config)
    raise SystemExit(run_loop(settings))


@config_app.command(name="path")
def config_path(*, config: ConfigOption = None) -> None:
    """Show the path and the source of the configuration file that cruxai uses."""
    try:
        path, source = find_config(config)
    except ConfigError as error:
        _fail(str(error))
    print(f"{path} ({source})")
    print(f"user configuration file: {user_config_path()}")


@config_app.command(name="show")
def config_show(*, config: ConfigOption = None) -> None:
    """Validate the configuration file that cruxai uses, then show its text."""
    try:
        path, source = find_config(config)
        text = read_config_text(path, source)
        parse_config(text, str(path))
    except ConfigError as error:
        _fail(str(error))
    print(text, end="")


@config_app.command(name="init")
def config_init(*, force: bool = False) -> None:
    """Write the bundled default configuration to the user configuration file.

    Parameters
    ----------
    force
        Replace the user configuration file if it exists.
    """
    path = user_config_path()
    if path.exists() and not force:
        _fail(f"cruxai: file exists: {path}. Use --force to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(bundled_text(), encoding="utf-8")
    print(path)


def main() -> None:
    """Run the cruxai command."""
    app()
