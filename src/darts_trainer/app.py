"""Application bootstrap and wiring."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk

from darts_trainer.stats import StatsCalculator
from darts_trainer.storage import SessionRepository, SqliteSessionRepository
from darts_trainer.ui import MainWindow

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "darts_trainer.db"


def create_app(
    *,
    db_path: Path | str | None = None,
    repository: SessionRepository | None = None,
) -> tuple[tk.Tk, MainWindow]:
    """Create and wire the Tkinter root window and MainWindow."""
    root = tk.Tk()
    resolved_repo = (
        repository
        if repository is not None
        else SqliteSessionRepository(db_path if db_path is not None else DEFAULT_DB_PATH)
    )
    calculator = StatsCalculator()
    window = MainWindow(root, repository=resolved_repo, calculator=calculator)
    return root, window


def main() -> int:
    """Start the DartsTrainer desktop application."""
    root, _ = create_app()
    root.mainloop()
    return 0
