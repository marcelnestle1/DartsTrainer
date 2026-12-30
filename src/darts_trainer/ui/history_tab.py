"""Saved sessions history tab for DartsTrainer."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from darts_trainer.models import Session, format_date_de
from darts_trainer.stats import StatsCalculator
from darts_trainer.storage import SessionRepository


class HistoryTab(ttk.Frame):
    """UI tab displaying saved sessions (with date, time, type) and their visits."""

    def __init__(
        self,
        master: ttk.Notebook,
        *,
        repository: SessionRepository,
        calculator: StatsCalculator,
        on_status: Callable[[str], None],
    ) -> None:
        super().__init__(master, padding=12)
        self._repository = repository
        self._calculator = calculator
        self._on_status = on_status
        self._sessions_by_iid: dict[str, Session] = {}

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(toolbar, text="Aktualisieren", command=self.refresh).pack(side=tk.LEFT)
        ttk.Button(
            toolbar,
            text="Ausgewählte Session löschen",
            style="Danger.TButton",
            command=self.delete_selected,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Sessions table
        sessions_frame = ttk.LabelFrame(
            self, text="Gespeicherte Sessions", style="Card.TLabelframe", padding=8
        )
        sessions_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        sessions_frame.columnconfigure(0, weight=1)
        sessions_frame.rowconfigure(0, weight=1)

        self._sessions_tree = ttk.Treeview(
            sessions_frame,
            columns=("date", "time", "type", "name", "darts", "total", "avg1", "avg3"),
            show="headings",
            selectmode="browse",
        )
        self._sessions_tree.heading("date", text="Datum")
        self._sessions_tree.heading("time", text="Uhrzeit")
        self._sessions_tree.heading("type", text="Typ")
        self._sessions_tree.heading("name", text="Name")
        self._sessions_tree.heading("darts", text="Darts (Aufn.)")
        self._sessions_tree.heading("total", text="Gesamt")
        self._sessions_tree.heading("avg1", text="1-Dart-Avg")
        self._sessions_tree.heading("avg3", text="3-Dart-Avg")

        self._sessions_tree.column("date", width=95, anchor="center", stretch=False)
        self._sessions_tree.column("time", width=80, anchor="center", stretch=False)
        self._sessions_tree.column("type", width=260, anchor="center", stretch=False)
        self._sessions_tree.column("name", width=180, anchor="w")
        self._sessions_tree.column("darts", width=95, anchor="center", stretch=False)
        self._sessions_tree.column("total", width=80, anchor="center", stretch=False)
        self._sessions_tree.column("avg1", width=90, anchor="center", stretch=False)
        self._sessions_tree.column("avg3", width=90, anchor="center", stretch=False)
        self._sessions_tree.grid(row=0, column=0, sticky="nsew")
        self._sessions_tree.bind("<<TreeviewSelect>>", lambda _event: self._on_select())

        sessions_scroll = ttk.Scrollbar(
            sessions_frame,
            orient=tk.VERTICAL,
            command=self._sessions_tree.yview,
        )
        sessions_scroll.grid(row=0, column=1, sticky="ns")
        self._sessions_tree.configure(yscrollcommand=sessions_scroll.set)

        # Visit details for selected session
        details_frame = ttk.LabelFrame(
            self, text="Aufnahmen der ausgewählten Session", style="Card.TLabelframe", padding=8
        )
        details_frame.grid(row=2, column=0, sticky="nsew")
        details_frame.columnconfigure(0, weight=1)
        details_frame.rowconfigure(0, weight=1)

        self._details_tree = ttk.Treeview(
            details_frame,
            columns=("nr", "notation", "darts", "score"),
            show="headings",
            selectmode="none",
        )
        self._details_tree.heading("nr", text="#")
        self._details_tree.heading("notation", text="Eingabe")
        self._details_tree.heading("darts", text="Darts")
        self._details_tree.heading("score", text="Punkte")
        self._details_tree.column("nr", width=60, anchor="center", stretch=False)
        self._details_tree.column("notation", width=240, anchor="center")
        self._details_tree.column("darts", width=80, anchor="center", stretch=False)
        self._details_tree.column("score", width=110, anchor="center", stretch=False)
        self._details_tree.grid(row=0, column=0, sticky="nsew")

        details_scroll = ttk.Scrollbar(
            details_frame,
            orient=tk.VERTICAL,
            command=self._details_tree.yview,
        )
        details_scroll.grid(row=0, column=1, sticky="ns")
        self._details_tree.configure(yscrollcommand=details_scroll.set)

    def refresh(self) -> None:
        """Reload all saved sessions from the repository."""
        for item in self._sessions_tree.get_children():
            self._sessions_tree.delete(item)
        self._sessions_by_iid.clear()
        self._clear_details()

        sessions = self._repository.list_sessions()
        for session in sessions:
            summary = self._calculator.summarize_visits(session.visits)
            iid = self._sessions_tree.insert(
                "",
                tk.END,
                values=(
                    format_date_de(session.session_date),
                    session.session_time,
                    session.session_type,
                    session.name,
                    f"{summary.total_throws} ({summary.total_visits})",
                    summary.total_score,
                    f"{summary.average_per_dart:.2f}",
                    f"{summary.average_per_three_darts:.2f}",
                ),
            )
            self._sessions_by_iid[iid] = session

    def delete_selected(self) -> None:
        """Delete the currently selected session from the repository."""
        selected = self._sessions_tree.selection()
        if not selected:
            return
        session = self._sessions_by_iid.get(selected[0])
        if session is None or session.id is None:
            return

        date_de = format_date_de(session.session_date)
        confirmed = messagebox.askyesno(
            "Session löschen",
            f"Session '{session.name}' ({date_de}, {session.session_time}) wirklich löschen?",
            parent=self,
        )
        if not confirmed:
            return

        self._repository.delete_session(session.id)
        self.refresh()
        self._on_status(f"Session '{session.name}' gelöscht.")

    def _on_select(self) -> None:
        selected = self._sessions_tree.selection()
        self._clear_details()
        if not selected:
            return

        session = self._sessions_by_iid.get(selected[0])
        if session is None:
            return

        for idx, visit in enumerate(session.visits, start=1):
            self._details_tree.insert(
                "",
                tk.END,
                values=(idx, visit.notation, visit.darts_count, visit.score),
            )

    def _clear_details(self) -> None:
        for item in self._details_tree.get_children():
            self._details_tree.delete(item)
