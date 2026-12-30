"""Saved sessions history tab for DartsTrainer."""

from __future__ import annotations

import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from darts_trainer.models import Session, format_date_de
from darts_trainer.stats import StatsCalculator, evaluate_x01_session
from darts_trainer.stats.throw_analysis import compute_spatial_stats
from darts_trainer.storage import SessionRepository
from darts_trainer.ui.charts import (
    CombinedThrowDistributionPlot,
    RecentVisitsPlot,
    VisitScoreHistogram,
)
from darts_trainer.ui.session_tab import SESSION_TYPE_X01
from darts_trainer.ui.throw_analysis_tab import SESSION_TYPE_THROW_ANALYSIS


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

        # Free Practice stats variables
        self._free_darts_visits_var = tk.StringVar(value="0 (0)")
        self._free_avg1_var = tk.StringVar(value="0.00")
        self._free_avg3_var = tk.StringVar(value="0.00")
        self._free_highest_var = tk.StringVar(value="0")
        self._free_total_var = tk.StringVar(value="0")

        # X01 Practice stats variables
        self._x01_leg_title_var = tk.StringVar(value="Current Leg (Leg 1)")
        self._x01_remaining_var = tk.StringVar(value="301")
        self._x01_leg_darts_visits_var = tk.StringVar(value="0 (0)")
        self._x01_leg_highest_var = tk.StringVar(value="0")
        self._x01_leg_avg1_var = tk.StringVar(value="0.00")
        self._x01_leg_avg3_var = tk.StringVar(value="0.00")
        self._x01_session_darts_visits_var = tk.StringVar(value="0 (0)")
        self._x01_session_avg3_var = tk.StringVar(value="0.00")
        self._x01_session_highest_var = tk.StringVar(value="0")

        # Throw Analysis stats variables
        self._ta_darts_score_var = tk.StringVar(value="0 / 0")
        self._ta_avg1_var = tk.StringVar(value="0.00")
        self._ta_avg3_var = tk.StringVar(value="0.00")
        self._ta_centroid_var = tk.StringVar(value="+0.00, +0.00 cm")
        self._ta_variance_xy_var = tk.StringVar(value="0.00 / 0.00 cm²")
        self._ta_variance_total_var = tk.StringVar(value="0.00 cm²")
        self._ta_std_xy_var = tk.StringVar(value="0.00 / 0.00 cm")
        self._ta_radial_spread_var = tk.StringVar(value="0.00 cm")
        self._ta_target_error_var = tk.StringVar(value="–")
        self._ta_hit_breakdown_var = tk.StringVar(value="0 / 0 / 0 / 0 / 0")

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=2)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side=tk.LEFT)
        ttk.Button(
            toolbar,
            text="Delete Selected Session",
            style="Danger.TButton",
            command=self.delete_selected,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # Sessions table
        sessions_frame = ttk.LabelFrame(
            self, text="Saved Sessions", style="Card.TLabelframe", padding=8
        )
        sessions_frame.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))
        sessions_frame.columnconfigure(0, weight=1)
        sessions_frame.rowconfigure(0, weight=1)

        self._sessions_tree = ttk.Treeview(
            sessions_frame,
            columns=("date", "time", "type", "name", "darts", "total", "avg1", "avg3"),
            show="headings",
            selectmode="browse",
        )
        self._sessions_tree.heading("date", text="Date")
        self._sessions_tree.heading("time", text="Time")
        self._sessions_tree.heading("type", text="Type")
        self._sessions_tree.heading("name", text="Name")
        self._sessions_tree.heading("darts", text="Darts (Visits)")
        self._sessions_tree.heading("total", text="Total")
        self._sessions_tree.heading("avg1", text="1-Dart Avg")
        self._sessions_tree.heading("avg3", text="3-Dart Avg")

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
            self, text="Visits of Selected Session", style="Card.TLabelframe", padding=8
        )
        details_frame.grid(row=1, column=1, sticky="nsew", pady=(0, 10))
        details_frame.columnconfigure(0, weight=1)
        details_frame.rowconfigure(0, weight=1)

        self._details_tree = ttk.Treeview(
            details_frame,
            columns=("nr", "notation", "darts", "score"),
            show="headings",
            selectmode="none",
        )
        self._details_tree.heading("nr", text="#")
        self._details_tree.heading("notation", text="Input")
        self._details_tree.heading("darts", text="Darts")
        self._details_tree.heading("score", text="Points")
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

        # Area for statistics of the selected session (about half the tab)
        self._stats_container = ttk.Frame(self)
        self._stats_container.grid(row=2, column=0, columnspan=2, sticky="nsew")
        self._stats_container.columnconfigure(0, weight=1)
        self._stats_container.rowconfigure(0, weight=1)

        self._empty_stats_frame = ttk.LabelFrame(
            self._stats_container,
            text="Session Statistics",
            style="Card.TLabelframe",
            padding=12,
        )
        self._empty_stats_frame.columnconfigure(0, weight=1)
        self._empty_stats_frame.rowconfigure(0, weight=1)
        ttk.Label(
            self._empty_stats_frame,
            text="Select a session to view its statistics.",
            style="CardMuted.TLabel",
        ).grid(row=0, column=0)

        self._free_stats_frame = self._build_free_stats_panel(self._stats_container)
        self._x01_stats_frame = self._build_x01_stats_panel(self._stats_container)
        self._ta_stats_frame = self._build_throw_analysis_stats_panel(self._stats_container)
        self._stats_panels = (
            self._empty_stats_frame,
            self._free_stats_frame,
            self._x01_stats_frame,
            self._ta_stats_frame,
        )
        self._show_stats_panel(self._empty_stats_frame)

    @staticmethod
    def _build_stat_tile(
        parent: ttk.Frame,
        column: int,
        title: str,
        value_var: tk.StringVar,
        *,
        row: int = 0,
        emphasize: bool = False,
    ) -> None:
        tile = ttk.Frame(parent, style="Card.TFrame", padding=(4, 4))
        tile.grid(row=row, column=column, sticky="ew")
        ttk.Label(tile, text=title, style="CardMuted.TLabel").pack()
        font = ("TkDefaultFont", 15, "bold") if emphasize else ("TkDefaultFont", 12, "bold")
        value_style = "CardAverage.TLabel" if emphasize else "Card.TLabel"
        ttk.Label(tile, textvariable=value_var, style=value_style, font=font).pack()

    def _build_free_stats_panel(self, parent: ttk.Frame) -> ttk.LabelFrame:
        stats_box = ttk.LabelFrame(
            parent, text="Live Session Stats", style="Card.TLabelframe", padding=8
        )
        stats_box.columnconfigure(0, weight=1)
        stats_box.rowconfigure(1, weight=1)

        tiles_frame = ttk.Frame(stats_box, style="Card.TFrame")
        tiles_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for col in range(5):
            tiles_frame.columnconfigure(col, weight=1)

        self._build_stat_tile(tiles_frame, 0, "Darts (Visits)", self._free_darts_visits_var)
        self._build_stat_tile(tiles_frame, 1, "1-Dart Avg", self._free_avg1_var, emphasize=True)
        self._build_stat_tile(tiles_frame, 2, "3-Dart Avg", self._free_avg3_var, emphasize=True)
        self._build_stat_tile(tiles_frame, 3, "Highest Visit", self._free_highest_var)
        self._build_stat_tile(tiles_frame, 4, "Total Score", self._free_total_var)

        charts_frame = ttk.Frame(stats_box, style="Card.TFrame")
        charts_frame.grid(row=1, column=0, sticky="nsew")
        charts_frame.columnconfigure(0, weight=1)
        charts_frame.columnconfigure(1, weight=1)
        charts_frame.rowconfigure(0, weight=1)

        self._free_histogram = VisitScoreHistogram(charts_frame, height=195)
        self._free_histogram.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self._free_recent_plot = RecentVisitsPlot(charts_frame, height=195)
        self._free_recent_plot.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        return stats_box

    def _build_x01_stats_panel(self, parent: ttk.Frame) -> ttk.LabelFrame:
        stats_box = ttk.LabelFrame(
            parent, text="Live Session Stats", style="Card.TLabelframe", padding=8
        )
        stats_box.columnconfigure(0, weight=1)
        stats_box.columnconfigure(2, weight=1)
        stats_box.rowconfigure(0, weight=1)

        leg_frame = ttk.Frame(stats_box, style="Card.TFrame", padding=(8, 4))
        leg_frame.grid(row=0, column=0, sticky="nsew")
        leg_frame.columnconfigure(0, weight=1)
        leg_frame.columnconfigure(1, weight=1)

        ttk.Label(
            leg_frame,
            textvariable=self._x01_leg_title_var,
            style="CardMuted.TLabel",
            font=("TkDefaultFont", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(
            leg_frame,
            textvariable=self._x01_remaining_var,
            style="CardAccent.TLabel",
            font=("TkDefaultFont", 48, "bold"),
        ).grid(row=1, column=0, columnspan=2, pady=(8, 2))

        ttk.Label(
            leg_frame,
            text="Remaining",
            style="CardMuted.TLabel",
            font=("TkDefaultFont", 11),
        ).grid(row=2, column=0, columnspan=2, pady=(0, 12))

        leg_stats = ttk.Frame(leg_frame, style="Card.TFrame")
        leg_stats.grid(row=3, column=0, columnspan=2, sticky="ew")
        for col in range(2):
            leg_stats.columnconfigure(col, weight=1)

        self._build_stat_tile(leg_stats, 0, "Darts (Visits)", self._x01_leg_darts_visits_var, row=0)
        self._build_stat_tile(leg_stats, 1, "Highest Visit", self._x01_leg_highest_var, row=0)
        self._build_stat_tile(
            leg_stats, 0, "1-Dart Avg", self._x01_leg_avg1_var, row=1, emphasize=True
        )
        self._build_stat_tile(
            leg_stats, 1, "3-Dart Avg", self._x01_leg_avg3_var, row=1, emphasize=True
        )

        ttk.Separator(stats_box, orient=tk.VERTICAL).grid(row=0, column=1, sticky="ns", padx=12)

        session_legs_frame = ttk.Frame(stats_box, style="Card.TFrame", padding=(8, 4))
        session_legs_frame.grid(row=0, column=2, sticky="nsew")
        session_legs_frame.columnconfigure(0, weight=1)
        session_legs_frame.rowconfigure(2, weight=1)

        ttk.Label(
            session_legs_frame,
            text="All Legs Stats",
            style="CardMuted.TLabel",
            font=("TkDefaultFont", 10, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        session_summary_frame = ttk.Frame(session_legs_frame, style="Card.TFrame")
        session_summary_frame.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        for col in range(3):
            session_summary_frame.columnconfigure(col, weight=1)

        self._build_stat_tile(
            session_summary_frame, 0, "Darts (Visits)", self._x01_session_darts_visits_var
        )
        self._build_stat_tile(
            session_summary_frame, 1, "3-Dart Avg", self._x01_session_avg3_var, emphasize=True
        )
        self._build_stat_tile(
            session_summary_frame, 2, "Highest Visit", self._x01_session_highest_var
        )

        legs_list_frame = ttk.Frame(session_legs_frame, style="Card.TFrame")
        legs_list_frame.grid(row=2, column=0, sticky="nsew")
        legs_list_frame.columnconfigure(0, weight=1)
        legs_list_frame.rowconfigure(0, weight=1)

        self._x01_legs_tree = ttk.Treeview(
            legs_list_frame,
            columns=("leg", "darts", "avg3", "high"),
            show="headings",
            selectmode="none",
        )
        self._x01_legs_tree.heading("leg", text="Leg")
        self._x01_legs_tree.heading("darts", text="Darts (V)")
        self._x01_legs_tree.heading("avg3", text="3-Dart Avg")
        self._x01_legs_tree.heading("high", text="Highest")
        self._x01_legs_tree.column("leg", width=44, anchor="center", stretch=False)
        self._x01_legs_tree.column("darts", width=82, anchor="center")
        self._x01_legs_tree.column("avg3", width=82, anchor="center")
        self._x01_legs_tree.column("high", width=68, anchor="center")
        self._x01_legs_tree.grid(row=0, column=0, sticky="nsew")

        legs_scrollbar = ttk.Scrollbar(
            legs_list_frame, orient=tk.VERTICAL, command=self._x01_legs_tree.yview
        )
        legs_scrollbar.grid(row=0, column=1, sticky="ns")
        self._x01_legs_tree.configure(yscrollcommand=legs_scrollbar.set)
        return stats_box

    def _build_throw_analysis_stats_panel(self, parent: ttk.Frame) -> ttk.Frame:
        container = ttk.Frame(parent)
        container.columnconfigure(0, weight=4)
        container.columnconfigure(1, weight=6)
        container.rowconfigure(0, weight=1)

        stats_box = ttk.LabelFrame(
            container, text="Running Statistics", style="Card.TLabelframe", padding=8
        )
        stats_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        for col in (1, 3):
            stats_box.columnconfigure(col, weight=1)

        stat_rows = [
            ("Darts / Score:", self._ta_darts_score_var, "Hits (S/D/T/B/M):", self._ta_hit_breakdown_var),
            ("1-Dart Average:", self._ta_avg1_var, "3-Dart Average:", self._ta_avg3_var),
            ("Centroid (x, y):", self._ta_centroid_var, "Mean Spread:", self._ta_radial_spread_var),
            ("Variance X / Y:", self._ta_variance_xy_var, "Total Variance:", self._ta_variance_total_var),
            ("Std. Dev. (σx, σy):", self._ta_std_xy_var, "Target Error:", self._ta_target_error_var),
        ]
        for row_idx, (lbl1, var1, lbl2, var2) in enumerate(stat_rows):
            ttk.Label(stats_box, text=lbl1, style="CardMuted.TLabel").grid(
                row=row_idx, column=0, sticky="w", padx=(0, 6), pady=4
            )
            ttk.Label(
                stats_box, textvariable=var1, style="Card.TLabel", font=("TkDefaultFont", 9, "bold")
            ).grid(row=row_idx, column=1, sticky="w", padx=(0, 14), pady=4)
            ttk.Label(stats_box, text=lbl2, style="CardMuted.TLabel").grid(
                row=row_idx, column=2, sticky="w", padx=(0, 6), pady=4
            )
            ttk.Label(
                stats_box, textvariable=var2, style="Card.TLabel", font=("TkDefaultFont", 9, "bold")
            ).grid(row=row_idx, column=3, sticky="w", pady=4)

        plot_box = ttk.LabelFrame(
            container,
            text="Hit Distribution & Probability Density",
            style="Card.TLabelframe",
            padding=8,
        )
        plot_box.grid(row=0, column=1, sticky="nsew")
        plot_box.columnconfigure(0, weight=1)
        plot_box.rowconfigure(0, weight=1)

        self._ta_joint_plot = CombinedThrowDistributionPlot(plot_box, height=280)
        self._ta_joint_plot.grid(row=0, column=0, sticky="nsew")
        return container

    def _show_stats_panel(self, panel: tk.Widget) -> None:
        for candidate in self._stats_panels:
            candidate.grid_remove()
        panel.grid(row=0, column=0, sticky="nsew")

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
            "Delete Session",
            f"Really delete session '{session.name}' ({date_de}, {session.session_time})?",
            parent=self,
        )
        if not confirmed:
            return

        self._repository.delete_session(session.id)
        self.refresh()
        self._on_status(f"Session '{session.name}' deleted.")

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

        self._update_stats_panel(session)

    def _update_stats_panel(self, session: Session) -> None:
        session_type = session.session_type or ""
        if session_type.startswith(SESSION_TYPE_X01):
            self._update_x01_stats(session)
            self._show_stats_panel(self._x01_stats_frame)
        elif session_type.startswith(SESSION_TYPE_THROW_ANALYSIS):
            self._update_throw_analysis_stats(session)
            self._show_stats_panel(self._ta_stats_frame)
        else:
            self._update_free_stats(session)
            self._show_stats_panel(self._free_stats_frame)

    def _update_free_stats(self, session: Session) -> None:
        summary = self._calculator.summarize_visits(session.visits)
        self._free_darts_visits_var.set(f"{summary.total_throws} ({summary.total_visits})")
        self._free_avg1_var.set(f"{summary.average_per_dart:.2f}")
        self._free_avg3_var.set(f"{summary.average_per_three_darts:.2f}")
        self._free_highest_var.set(str(summary.highest_visit))
        self._free_total_var.set(str(summary.total_score))

        scores = [v.score for v in session.visits]
        self._free_histogram.update_scores(scores)
        self._free_recent_plot.update_scores(scores)

    def _update_x01_stats(self, session: Session) -> None:
        match = re.search(r"\b(101|201|301|501)\b", session.session_type)
        start_score = int(match.group(1)) if match else 301
        double_in = "Double-In" in session.session_type
        double_out = "Double-Out" in session.session_type if ("Double-Out" in session.session_type or "Double-In" in session.session_type) else True

        state = evaluate_x01_session(
            session.visits,
            start_score=start_score,
            double_in=double_in,
            double_out=double_out,
        )
        self._x01_leg_title_var.set(f"Current Leg (Leg {state.current_leg_number})")
        self._x01_remaining_var.set(str(state.remaining_score))

        leg_summary = self._calculator.summarize_visits(state.current_leg_visits)
        self._x01_leg_darts_visits_var.set(f"{leg_summary.total_throws} ({leg_summary.total_visits})")
        self._x01_leg_highest_var.set(str(leg_summary.highest_visit))
        self._x01_leg_avg1_var.set(f"{leg_summary.average_per_dart:.2f}")
        self._x01_leg_avg3_var.set(f"{leg_summary.average_per_three_darts:.2f}")

        total_summary = self._calculator.summarize_visits(session.visits)
        self._x01_session_darts_visits_var.set(
            f"{total_summary.total_throws} ({total_summary.total_visits})"
        )
        self._x01_session_avg3_var.set(f"{total_summary.average_per_three_darts:.2f}")
        self._x01_session_highest_var.set(str(total_summary.highest_visit))

        for item in self._x01_legs_tree.get_children():
            self._x01_legs_tree.delete(item)
        for leg in state.completed_legs:
            summary = self._calculator.summarize_visits(leg.visits)
            self._x01_legs_tree.insert(
                "",
                tk.END,
                values=(
                    leg.leg_number,
                    f"{summary.total_throws} ({summary.total_visits})",
                    f"{summary.average_per_three_darts:.2f}",
                    summary.highest_visit,
                ),
            )

    def _update_throw_analysis_stats(self, session: Session) -> None:
        throws = session.throws
        stats = compute_spatial_stats(throws, target_mm=None)
        self._ta_darts_score_var.set(f"{stats.total_throws} / {stats.total_score}")
        self._ta_avg1_var.set(f"{stats.average_per_dart:.2f}")
        self._ta_avg3_var.set(f"{stats.average_per_three_darts:.2f}")
        self._ta_centroid_var.set(f"{stats.mean_x_cm:+.2f}, {stats.mean_y_cm:+.2f} cm")
        self._ta_variance_xy_var.set(f"{stats.var_x_cm2:.2f} / {stats.var_y_cm2:.2f} cm²")
        self._ta_variance_total_var.set(f"{stats.total_var_cm2:.2f} cm²")
        self._ta_std_xy_var.set(f"{stats.std_x_cm:.2f} / {stats.std_y_cm:.2f} cm")
        self._ta_radial_spread_var.set(f"{stats.mean_radial_spread_cm:.2f} cm")
        self._ta_target_error_var.set(
            f"{stats.mean_target_error_cm:.2f} cm"
            if stats.mean_target_error_cm is not None
            else "–"
        )
        self._ta_hit_breakdown_var.set(
            f"{stats.singles} / {stats.doubles} / {stats.trebles} / {stats.bulls} / {stats.misses}"
        )
        self._ta_joint_plot.update_data(throws, target_mm=None)

    def _clear_details(self) -> None:
        for item in self._details_tree.get_children():
            self._details_tree.delete(item)
        self._show_stats_panel(self._empty_stats_frame)
