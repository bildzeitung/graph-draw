"""Shared Rich console helpers for the command-line tools."""

from __future__ import annotations

import os
from typing import NoReturn

import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import (
    BarColumn,
    Progress,
    ProgressColumn,
    SpinnerColumn,
    Task,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.text import Text

_PIPE_WIDTH = 160  # when not writing to a terminal, don't squeeze tables into 80 columns


def _console(stderr: bool) -> Console:
    console = Console(stderr=stderr, highlight=False)
    if not console.is_terminal and "COLUMNS" not in os.environ:
        console = Console(stderr=stderr, highlight=False, width=_PIPE_WIDTH)
    return console


def stderr_console() -> Console:
    """Console for progress, diagnostics and errors, keeping stdout for results."""
    return _console(stderr=True)


def stdout_console() -> Console:
    return _console(stderr=False)


def fail(prog: str, message: str, code: int) -> NoReturn:
    """Print ``prog: message`` to stderr and exit with ``code``."""
    stderr_console().print(f"[bold red]{prog}:[/] {escape(message)}", soft_wrap=True)
    raise typer.Exit(code)


class _AmountColumn(ProgressColumn):
    """``done/total`` or a percentage; blank while the total is unknown."""

    def __init__(self, counts: bool) -> None:
        super().__init__()
        self.counts = counts

    def render(self, task: Task) -> Text:
        if task.total is None:
            return Text("")
        if self.counts:
            return Text(f"{int(task.completed)}/{int(task.total)}", style="progress.download")
        return Text(f"{task.percentage:>3.0f}%", style="progress.percentage")


class _EtaColumn(TimeRemainingColumn):
    """``eta 0:00:12``; blank while the total is unknown."""

    def render(self, task: Task) -> Text:
        if task.total is None:
            return Text("")
        return Text.assemble(("eta ", "progress.remaining"), super().render(task))


def progress_bar(
    console: Console, *, counts: bool = True, transient: bool = True, enabled: bool = True
) -> Progress:
    """Spinner, description, bar, amount done, elapsed and remaining time.

    With an unknown total (``total=None``) the bar pulses and the amount and ETA
    are left blank. The display is disabled when ``enabled`` is false or the
    console is not a terminal, so quiet runs, logs and pipes stay clean.
    """
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        _AmountColumn(counts),
        TimeElapsedColumn(),
        _EtaColumn(),
        console=console,
        transient=transient,
        disable=not (enabled and console.is_terminal),
    )
