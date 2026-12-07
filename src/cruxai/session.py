"""Session state, the pipeline entry point, and the interactive loop."""

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from importlib import import_module

from cruxai.config import Config

ASK_PROMPT = "ask> "
REFINE_PROMPT = "refine> "

HELP = """Commands:
  /new   start a new problem
  /help  show the commands
  /exit  stop the session
  /quit  stop the session"""


class PipelineUnavailable(Exception):
    """The pipeline stages are not available yet."""


@dataclass
class Session:
    """One problem: the initial ask and the refinements to it."""

    ask: str | None = None
    refinements: list[str] = field(default_factory=list)

    def add(self, text: str) -> None:
        """Record the text as the ask, or as a refinement if the ask is set."""
        if self.ask is None:
            self.ask = text
        else:
            self.refinements.append(text)

    def reset(self) -> None:
        """Remove the ask and the refinements."""
        self.ask = None
        self.refinements = []


def run_pipeline(session: Session, config: Config) -> str:
    """Run the pipeline for the session and return the answer.

    This is a stub. It does not call a model and it does not use the cache.
    """
    raise PipelineUnavailable(
        "cruxai: the pipeline is not available yet. "
        "A later version adds the Classify, Route, Unify, and eXecute stages."
    )


def run_loop(
    config: Config,
    read: Callable[[str], str] = input,
    write: Callable[[str], None] = print,
) -> int:
    """Run the interactive session until the user stops it. Return the exit code."""
    # readline gives line editing and history. It is not available on Windows.
    with suppress(ImportError):
        import_module("readline")

    session = Session()
    while True:
        prompt = ASK_PROMPT if session.ask is None else REFINE_PROMPT
        try:
            line = read(prompt)
        except EOFError, KeyboardInterrupt:
            write("")
            return 0

        text = line.strip()
        if not text:
            continue

        if text.startswith("/"):
            command = text.split()[0]
            if command in ("/exit", "/quit"):
                return 0
            if command == "/new":
                session.reset()
            elif command == "/help":
                write(HELP)
            else:
                write(f"cruxai: unknown command: {command}")
                write(HELP)
            continue

        session.add(text)
        try:
            write(run_pipeline(session, config))
        except PipelineUnavailable as error:
            write(str(error))
