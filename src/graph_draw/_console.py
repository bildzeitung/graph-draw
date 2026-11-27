"""Shared Rich console helpers for the command-line tools."""

from __future__ import annotations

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


def stderr_console() -> Console:
    """Console for progress, diagnostics and errors, keeping stdout for results."""
    return Console(stderr=True, highlight=False)


def stdout_console() -> Console:
    return Console(highlight=False)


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


def progress_bar(console: Console, *, counts: bool = True, transient: bool = True) -> Progress:
    """Spinner, description, bar, amount done, elapsed and remaining time.

    With an unknown total (``total=None``) the bar pulses and the amount and ETA
    are left blank. The display is disabled when the console is not a terminal,
    so logs and pipes stay clean.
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
        disable=not console.is_terminal,
    )
