"""Interactive throw-analysis tab with scaled dartboard, spatial stats, and distributions."""

from __future__ import annotations

from datetime import date, datetime
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from darts_trainer.models import Session, Visit, format_date_de, parse_date_to_iso
from darts_trainer.stats.throw_analysis import (
    TARGET_OPTIONS,
    compute_spatial_stats,
    coords_to_throw,
    target_to_coords_mm,
)
from darts_trainer.storage import SessionRepository
from darts_trainer.ui.charts import CombinedThrowDistributionPlot
from darts_trainer.ui.dartboard import DartboardCanvas

SESSION_TYPE_THROW_ANALYSIS = "Wurf Analyse"


class ThrowAnalysisTab(ttk.Frame):
    """Tab for recording exact dart impact coordinates and analyzing throw dispersion."""

    def __init__(
        self,
        master: ttk.Notebook,
        *,
        repository: SessionRepository,
        on_status: Callable[[str], None],
        on_session_saved: Callable[[], None],
    ) -> None:
        super().__init__(master, padding=10)
        self._repository = repository
        self._on_status = on_status
        self._on_session_saved = on_session_saved

        self._session: Session | None = None
        self._dirty = False

        self._session_name_var = tk.StringVar(value="Wurf Analyse")
        self._session_date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        self._target_var = tk.StringVar(value=TARGET_OPTIONS[0])
        self._session_state_var = tk.StringVar(value="Noch keine Session gestartet.")
        self._hover_var = tk.StringVar(value="")

        # Live stat variables
        self._darts_score_var = tk.StringVar(value="0 / 0")
        self._avg1_var = tk.StringVar(value="0.00")
        self._avg3_var = tk.StringVar(value="0.00")
        self._centroid_var = tk.StringVar(value="+0.00, +0.00 cm")
        self._variance_xy_var = tk.StringVar(value="0.00 / 0.00 cm²")
        self._variance_total_var = tk.StringVar(value="0.00 cm²")
        self._std_xy_var = tk.StringVar(value="0.00 / 0.00 cm")
        self._radial_spread_var = tk.StringVar(value="0.00 cm")
        self._target_error_var = tk.StringVar(value="–")
        self._hit_breakdown_var = tk.StringVar(value="0 / 0 / 0 / 0 / 0")

        self._build_layout()
        self._set_entry_enabled(False)

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # 1. Top Session controls
        session_box = ttk.LabelFrame(
            self, text="Wurf Analyse – Session", style="Card.TLabelframe", padding=8
        )
        session_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        session_box.columnconfigure(1, weight=1)

        ttk.Label(session_box, text="Name:", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self._name_entry = ttk.Entry(session_box, textvariable=self._session_name_var)
        self._name_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12))

        ttk.Label(session_box, text="Datum (TT.MM.JJJJ):", style="Card.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, 6)
        )
        self._date_entry = ttk.Entry(session_box, textvariable=self._session_date_var, width=12)
        self._date_entry.grid(row=0, column=3, sticky="w", padx=(0, 12))

        self._start_button = ttk.Button(
            session_box,
            text="Session starten",
            style="Primary.TButton",
            command=self.start_session,
        )
        self._start_button.grid(row=0, column=4, padx=(0, 6))

        self._save_button = ttk.Button(
            session_box,
            text="Session speichern",
            command=self.save_session,
        )
        self._save_button.grid(row=0, column=5)

        controls_row = ttk.Frame(session_box, style="Card.TFrame")
        controls_row.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(6, 0))
        controls_row.columnconfigure(4, weight=1)

        ttk.Label(controls_row, text="Ziel-Feld:", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self._target_combo = ttk.Combobox(
            controls_row,
            textvariable=self._target_var,
            values=TARGET_OPTIONS,
            state="readonly",
            width=16,
        )
        self._target_combo.grid(row=0, column=1, sticky="w", padx=(0, 12))
        self._target_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_views())

        self._undo_button = ttk.Button(
            controls_row,
            text="Letzten Wurf rückgängig",
            style="Danger.TButton",
            command=self.undo_last_throw,
        )
        self._undo_button.grid(row=0, column=2, sticky="w", padx=(0, 12))

        ttk.Label(
            controls_row,
            textvariable=self._session_state_var,
            style="CardMuted.TLabel",
        ).grid(row=0, column=3, sticky="w")

        ttk.Label(
            controls_row,
            textvariable=self._hover_var,
            style="CardInfo.TLabel",
        ).grid(row=0, column=4, sticky="e")

        # 2. Main Split: Left Dartboard | Right Stats + Charts
        main_pane = ttk.Frame(self)
        main_pane.grid(row=1, column=0, sticky="nsew")
        main_pane.columnconfigure(0, weight=5, minsize=400)
        main_pane.columnconfigure(1, weight=6, minsize=440)
        main_pane.rowconfigure(0, weight=1)

        board_box = ttk.LabelFrame(
            main_pane,
            text="Dartscheibe (Maßstab WDF/PDC – Klick für Treffer)",
            style="Card.TLabelframe",
            padding=8,
        )
        board_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        board_box.columnconfigure(0, weight=1)
        board_box.rowconfigure(0, weight=1)

        self._dartboard = DartboardCanvas(
            board_box,
            on_throw_click=self._on_board_click,
            on_hover=self._hover_var.set,
        )
        self._dartboard.grid(row=0, column=0, sticky="nsew")

        right_panel = ttk.Frame(main_pane)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(1, weight=1)

        # Stats Box
        stats_box = ttk.LabelFrame(
            right_panel, text="Laufende Statistiken", style="Card.TLabelframe", padding=8
        )
        stats_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for col in (1, 3):
            stats_box.columnconfigure(col, weight=1)

        stat_rows = [
            ("Darts / Punkte:", self._darts_score_var, "Treffer (S/D/T/B/M):", self._hit_breakdown_var),
            ("1-Dart-Average:", self._avg1_var, "3-Dart-Average:", self._avg3_var),
            ("Schwerpunkt (x, y):", self._centroid_var, "Mittl. Streuung:", self._radial_spread_var),
            ("Varianz X / Y:", self._variance_xy_var, "Gesamtvarianz:", self._variance_total_var),
            ("Std.-Abw. (σx, σy):", self._std_xy_var, "Ziel-Abweichung:", self._target_error_var),
        ]
        for row_idx, (lbl1, var1, lbl2, var2) in enumerate(stat_rows):
            ttk.Label(stats_box, text=lbl1, style="CardMuted.TLabel").grid(
                row=row_idx, column=0, sticky="w", padx=(0, 6), pady=1
            )
            ttk.Label(
                stats_box, textvariable=var1, style="Card.TLabel", font=("TkDefaultFont", 9, "bold")
            ).grid(row=row_idx, column=1, sticky="w", padx=(0, 14), pady=1)
            ttk.Label(stats_box, text=lbl2, style="CardMuted.TLabel").grid(
                row=row_idx, column=2, sticky="w", padx=(0, 6), pady=1
            )
            ttk.Label(
                stats_box, textvariable=var2, style="Card.TLabel", font=("TkDefaultFont", 9, "bold")
            ).grid(row=row_idx, column=3, sticky="w", pady=1)

        # Combined Hit Scatter + X/Y Probability Distributions
        plot_box = ttk.LabelFrame(
            right_panel,
            text="Trefferverteilung & Wahrscheinlichkeitsdichte",
            style="Card.TLabelframe",
            padding=8,
        )
        plot_box.grid(row=1, column=0, sticky="nsew")
        plot_box.columnconfigure(0, weight=1)
        plot_box.rowconfigure(0, weight=1)

        self._joint_plot = CombinedThrowDistributionPlot(plot_box, height=410)
        self._joint_plot.grid(row=0, column=0, sticky="nsew")

    def _set_entry_enabled(self, enabled: bool) -> None:
        self._dartboard.set_enabled(enabled)
        state = tk.NORMAL if enabled else tk.DISABLED
        self._save_button.configure(state=state)
        self._undo_button.configure(state=state)

    def start_session(self) -> None:
        """Start a new Wurf Analyse session."""
        if self._session is not None and self._dirty:
            proceed = messagebox.askyesno(
                "Ungespeicherte Session",
                "Die aktuelle Wurf-Analyse-Session enthält ungespeicherte Würfe. Verwerfen und neue Session starten?",
            )
            if not proceed:
                return

        name = self._session_name_var.get().strip()
        if not name:
            messagebox.showwarning("Session-Name fehlt", "Bitte einen Session-Namen eingeben.")
            return

        try:
            iso_date = parse_date_to_iso(self._session_date_var.get())
        except ValueError as exc:
            messagebox.showwarning("Ungültiges Datum", str(exc))
            return

        self._session_date_var.set(format_date_de(iso_date))
        session_time = datetime.now().strftime("%H:%M:%S")
        self._session = Session(
            name=name,
            session_date=iso_date,
            session_time=session_time,
            session_type=SESSION_TYPE_THROW_ANALYSIS,
        )
        self._dirty = False
        self._set_entry_enabled(True)
        self._session_state_var.set(
            f"Aktive Session: {name} ({format_date_de(iso_date)} {session_time})"
        )
        self._on_status(f"Neue Wurf-Analyse-Session '{name}' gestartet.")
        self._refresh_views()

    def save_session(self) -> None:
        """Persist the active Wurf Analyse session to SQLite."""
        if self._session is None:
            return
        name = self._session_name_var.get().strip()
        if not name:
            messagebox.showwarning("Session-Name fehlt", "Bitte einen Session-Namen eingeben.")
            return
        try:
            iso_date = parse_date_to_iso(self._session_date_var.get())
        except ValueError as exc:
            messagebox.showwarning("Ungültiges Datum", str(exc))
            return

        self._session.name = name
        self._session.session_date = iso_date
        self._session_date_var.set(format_date_de(iso_date))

        saved = self._repository.save_session(self._session)
        self._session = saved
        self._dirty = False
        self._on_session_saved()
        self._session_state_var.set(
            f"Gespeichert: {saved.name} ({format_date_de(saved.session_date)}, ID {saved.id})"
        )
        self._on_status(f"Wurf-Analyse-Session '{saved.name}' gespeichert.")

    def _on_board_click(self, x_mm: float, y_mm: float) -> None:
        if self._session is None:
            return
        throw = coords_to_throw(x_mm, y_mm)
        if self._session.visits and self._session.visits[-1].darts_count < 3:
            last_visit = self._session.pop_visit()
            assert last_visit is not None
            self._session.add_visit(Visit.from_throws((*last_visit.throws, throw)))
        else:
            self._session.add_visit(Visit.from_throws((throw,)))

        self._dirty = True
        self._on_status(
            f"Wurf erfasst: {throw.notation} ({throw.score} Pkt) bei ({x_mm / 10.0:+.1f}, {y_mm / 10.0:+.1f}) cm"
        )
        self._refresh_views()

    def undo_last_throw(self) -> None:
        """Remove the most recently recorded throw from the active session."""
        if self._session is None or not self._session.visits:
            self._on_status("Kein Wurf zum Rückgängigmachen vorhanden.")
            return

        last_visit = self._session.pop_visit()
        assert last_visit is not None
        if last_visit.darts_count > 1:
            self._session.add_visit(Visit.from_throws(last_visit.throws[:-1]))
        self._dirty = True
        self._on_status("Letzter Wurf entfernt.")
        self._refresh_views()

    def _refresh_views(self) -> None:
        target_mm = target_to_coords_mm(self._target_var.get())
        throws = self._session.throws if self._session is not None else []

        self._dartboard.set_target(target_mm)
        self._dartboard.set_throws(throws)
        self._joint_plot.update_data(throws, target_mm=target_mm)

        stats = compute_spatial_stats(throws, target_mm=target_mm)
        self._darts_score_var.set(f"{stats.total_throws} / {stats.total_score}")
        self._avg1_var.set(f"{stats.average_per_dart:.2f}")
        self._avg3_var.set(f"{stats.average_per_three_darts:.2f}")
        self._centroid_var.set(f"{stats.mean_x_cm:+.2f}, {stats.mean_y_cm:+.2f} cm")
        self._variance_xy_var.set(f"{stats.var_x_cm2:.2f} / {stats.var_y_cm2:.2f} cm²")
        self._variance_total_var.set(f"{stats.total_var_cm2:.2f} cm²")
        self._std_xy_var.set(f"{stats.std_x_cm:.2f} / {stats.std_y_cm:.2f} cm")
        self._radial_spread_var.set(f"{stats.mean_radial_spread_cm:.2f} cm")
        self._target_error_var.set(
            f"{stats.mean_target_error_cm:.2f} cm"
            if stats.mean_target_error_cm is not None
            else "–"
        )
        self._hit_breakdown_var.set(
            f"{stats.singles} / {stats.doubles} / {stats.trebles} / {stats.bulls} / {stats.misses}"
        )
