"""Main application window for DartsTrainer."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from darts_trainer.stats import StatsCalculator
from darts_trainer.storage import SessionRepository
from darts_trainer.ui.history_tab import HistoryTab
from darts_trainer.ui.session_tab import (
    SESSION_TYPE_X01,
    X01_CHECKBOX_OPTIONS,
    X01_DEFAULT_CHECKED_OPTIONS,
    X01_DEFAULT_MODE,
    X01_MODE_OPTIONS,
    SessionTab,
)
from darts_trainer.ui.theme import apply_dark_theme
from darts_trainer.ui.throw_analysis_tab import ThrowAnalysisTab


class MainWindow(ttk.Frame):
    """Root frame containing the application's primary navigation and views."""

    def __init__(
        self,
        master: tk.Tk,
        *,
        repository: SessionRepository,
        calculator: StatsCalculator,
    ) -> None:
        super().__init__(master, padding=12)
        self._master = master
        self._repository = repository
        self._calculator = calculator

        self._status_var = tk.StringVar(value="Bereit – starte eine neue Session.")
        self._configure_window()
        self._configure_style()
        self._build_layout()

    def _configure_window(self) -> None:
        self._master.title("DartsTrainer")
        self._master.geometry("1180x820")
        self._master.minsize(920, 680)
        self._master.columnconfigure(0, weight=1)
        self._master.rowconfigure(0, weight=1)
        self.grid(row=0, column=0, sticky="nsew")

    def _configure_style(self) -> None:
        apply_dark_theme(self._master)

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(
            header,
            text="DartsTrainer",
            font=("TkDefaultFont", 16, "bold"),
        ).pack(side=tk.LEFT)

        self._notebook = ttk.Notebook(self)
        self._notebook.grid(row=1, column=0, sticky="nsew")

        self.history_tab = HistoryTab(
            self._notebook,
            repository=self._repository,
            calculator=self._calculator,
            on_status=self._set_status,
        )
        self.session_tab = SessionTab(
            self._notebook,
            repository=self._repository,
            calculator=self._calculator,
            on_status=self._set_status,
            on_session_saved=self.history_tab.refresh,
        )
        self.x01_tab = SessionTab(
            self._notebook,
            repository=self._repository,
            calculator=self._calculator,
            on_status=self._set_status,
            on_session_saved=self.history_tab.refresh,
            session_type=SESSION_TYPE_X01,
            session_title=SESSION_TYPE_X01,
            mode_options=X01_MODE_OPTIONS,
            default_mode=X01_DEFAULT_MODE,
            boolean_options=X01_CHECKBOX_OPTIONS,
            checked_boolean_options=X01_DEFAULT_CHECKED_OPTIONS,
        )
        self.throw_analysis_tab = ThrowAnalysisTab(
            self._notebook,
            repository=self._repository,
            on_status=self._set_status,
            on_session_saved=self.history_tab.refresh,
        )

        self._notebook.add(self.session_tab, text="Freies Training")
        self._notebook.add(self.x01_tab, text="X01 Training")
        self._notebook.add(self.throw_analysis_tab, text="Wurf Analyse")
        self._notebook.add(self.history_tab, text="Verlauf")
        self._notebook.add(
            self._build_placeholder_tab(self._notebook, "Erweiterte Statistiken"),
            text="Statistiken",
        )

        status_bar = ttk.Label(
            self,
            textvariable=self._status_var,
            style="Status.TLabel",
            relief=tk.FLAT,
            anchor=tk.W,
            padding=(8, 4),
        )
        status_bar.grid(row=2, column=0, sticky="ew", pady=(10, 0))

    def _set_status(self, message: str) -> None:
        self._status_var.set(message)

    @staticmethod
    def _build_placeholder_tab(parent: ttk.Notebook, title: str) -> ttk.Frame:
        frame = ttk.Frame(parent, padding=16)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        ttk.Label(
            frame,
            text=f"{title}\n(Platzhalter für spätere Auswertungen)",
            style="Muted.TLabel",
            justify=tk.CENTER,
        ).grid(row=0, column=0)
        return frame
