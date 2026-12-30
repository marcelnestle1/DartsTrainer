"""Active throwing session tab for DartsTrainer."""

from __future__ import annotations

from datetime import date, datetime
import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from darts_trainer.models import (
    Session,
    Visit,
    format_date_de,
    parse_date_to_iso,
    parse_individual_visit,
    parse_total_visit,
)
from darts_trainer.stats import StatsCalculator, evaluate_x01_session
from darts_trainer.storage import SessionRepository
from darts_trainer.ui.charts import RecentVisitsPlot, VisitScoreHistogram
from darts_trainer.ui.keypad import DartKeypad

SESSION_TYPE_FREE = "Free Practice"
SESSION_TYPE_X01 = "X01 Practice"
X01_MODE_OPTIONS = ("101", "201", "301", "501")
X01_DEFAULT_MODE = "301"
X01_CHECKBOX_OPTIONS = ("Double-In", "Double-Out")
X01_DEFAULT_CHECKED_OPTIONS = ("Double-Out",)


class SessionTab(ttk.Frame):
    """UI tab for throwing sessions with optional X01 mode selection."""

    def __init__(
        self,
        master: ttk.Notebook,
        *,
        repository: SessionRepository,
        calculator: StatsCalculator,
        on_status: Callable[[str], None],
        on_session_saved: Callable[[], None],
        session_type: str = SESSION_TYPE_FREE,
        session_title: str | None = None,
        mode_options: tuple[str, ...] = (),
        default_mode: str | None = None,
        boolean_options: tuple[str, ...] = (),
        checked_boolean_options: tuple[str, ...] = (),
    ) -> None:
        super().__init__(master, padding=10)
        self._repository = repository
        self._calculator = calculator
        self._on_status = on_status
        self._on_session_saved = on_session_saved
        self._session_type = session_type.strip() or SESSION_TYPE_FREE
        self._session_title = session_title or self._session_type
        self._is_x01 = self._session_type == SESSION_TYPE_X01
        self._mode_options = tuple(mode_options)
        initial_mode = default_mode
        if initial_mode is None and self._mode_options:
            initial_mode = self._mode_options[0]
        if self._mode_options and initial_mode not in self._mode_options:
            raise ValueError(f"Invalid default mode: {initial_mode}")
        self._mode_var = tk.StringVar(value=initial_mode or "")

        self._boolean_options = tuple(boolean_options)
        checked_set = set(checked_boolean_options)
        unknown_checks = checked_set - set(self._boolean_options)
        if unknown_checks:
            raise ValueError(f"Invalid default checkboxes: {', '.join(sorted(unknown_checks))}")
        self._boolean_vars = {
            option: tk.BooleanVar(value=option in checked_set)
            for option in self._boolean_options
        }

        self._session: Session | None = None
        self._dirty = False

        self._session_name_var = tk.StringVar(value="Training")
        self._session_date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))

        self._darts_input_var = tk.StringVar()
        self._total_input_var = tk.StringVar()
        self._error_var = tk.StringVar()

        self._darts_visits_var = tk.StringVar(value="0 (0)")
        self._average_1_var = tk.StringVar(value="0.00")
        self._average_3_var = tk.StringVar(value="0.00")
        self._highest_visit_var = tk.StringVar(value="0")
        self._total_score_var = tk.StringVar(value="0")
        self._remaining_score_var = tk.StringVar(value=self._mode_var.get() or "301")
        self._current_leg_title_var = tk.StringVar(value="Current Leg (Leg 1)")
        self._session_darts_visits_var = tk.StringVar(value="0 (0)")
        self._session_avg_3_var = tk.StringVar(value="0.00")
        self._session_highest_visit_var = tk.StringVar(value="0")
        self._session_state_var = tk.StringVar(value="No session started yet.")

        self._build_layout()
        self._set_entry_enabled(False)

    def _build_layout(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # 1. Session controls
        session_box = ttk.LabelFrame(
            self, text=f"{self._session_title} – Session", style="Card.TLabelframe", padding=8
        )
        session_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        session_box.columnconfigure(1, weight=1)

        ttk.Label(session_box, text="Name:", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self._name_entry = ttk.Entry(session_box, textvariable=self._session_name_var)
        self._name_entry.grid(row=0, column=1, sticky="ew", padx=(0, 12))

        ttk.Label(session_box, text="Date (DD.MM.YYYY):", style="Card.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, 6)
        )
        self._date_entry = ttk.Entry(session_box, textvariable=self._session_date_var, width=12)
        self._date_entry.grid(row=0, column=3, sticky="w", padx=(0, 12))

        self._start_button = ttk.Button(
            session_box,
            text="Start Session",
            style="Primary.TButton",
            command=self.start_session,
        )
        self._start_button.grid(row=0, column=4, padx=(0, 6))

        self._save_button = ttk.Button(
            session_box,
            text="Save Session",
            command=self.save_session,
        )
        self._save_button.grid(row=0, column=5)

        has_options = bool(self._mode_options or self._boolean_options)
        if has_options:
            options_frame = ttk.Frame(session_box, style="Card.TFrame")
            options_frame.grid(row=1, column=0, columnspan=6, sticky="w", pady=(6, 0))

            if self._mode_options:
                ttk.Label(options_frame, text="Mode:", style="Card.TLabel").pack(
                    side=tk.LEFT, padx=(0, 6)
                )
                self._mode_combo = ttk.Combobox(
                    options_frame,
                    textvariable=self._mode_var,
                    values=self._mode_options,
                    state="readonly",
                    width=8,
                )
                self._mode_combo.pack(side=tk.LEFT, padx=(0, 12))
                if self._is_x01:
                    self._mode_combo.bind("<<ComboboxSelected>>", self._on_mode_changed)

            for option in self._boolean_options:
                ttk.Checkbutton(
                    options_frame,
                    text=option,
                    variable=self._boolean_vars[option],
                    style="Card.TCheckbutton",
                ).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(
            session_box,
            textvariable=self._session_state_var,
            style="CardMuted.TLabel",
        ).grid(
            row=2 if has_options else 1,
            column=0,
            columnspan=6,
            sticky="w",
            pady=(4, 0),
        )

        # 2. Side-by-side visit entry + Dart keypad
        input_box = ttk.LabelFrame(
            self, text="Enter Visit", style="Card.TLabelframe", padding=8
        )
        input_box.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        input_box.columnconfigure(0, weight=3)
        input_box.columnconfigure(2, weight=2)

        darts_panel = ttk.Frame(input_box, style="Card.TFrame")
        darts_panel.grid(row=0, column=0, sticky="ew")
        darts_panel.columnconfigure(0, weight=1)

        ttk.Label(
            darts_panel,
            text="Individual darts (comma/space e.g. 20, d20, t20 or 20 d20 t20 or keypad)",
            style="CardMuted.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 3))

        self._darts_entry = ttk.Entry(darts_panel, textvariable=self._darts_input_var)
        self._darts_entry.grid(row=1, column=0, sticky="ew", padx=(0, 6))
        self._darts_entry.bind("<Return>", lambda _e: self.add_individual_visit())

        self._add_darts_button = ttk.Button(
            darts_panel,
            text="Add",
            style="Primary.TButton",
            command=self.add_individual_visit,
        )
        self._add_darts_button.grid(row=1, column=1)

        ttk.Separator(input_box, orient=tk.VERTICAL).grid(
            row=0, column=1, sticky="ns", padx=12
        )

        total_panel = ttk.Frame(input_box, style="Card.TFrame")
        total_panel.grid(row=0, column=2, sticky="ew")
        total_panel.columnconfigure(0, weight=1)

        ttk.Label(
            total_panel,
            text="3-dart visit (0-180 e.g. 26)",
            style="CardMuted.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 3))

        self._total_entry = ttk.Entry(total_panel, textvariable=self._total_input_var)
        self._total_entry.grid(row=1, column=0, sticky="ew", padx=(0, 6))
        self._total_entry.bind("<Return>", lambda _e: self.add_total_visit())

        self._add_total_button = ttk.Button(
            total_panel,
            text="Add",
            style="Primary.TButton",
            command=self.add_total_visit,
        )
        self._add_total_button.grid(row=1, column=1)

        self._keypad = DartKeypad(
            input_box,
            on_dart_click=self.append_keypad_dart,
            on_backspace=self.backspace_keypad_dart,
        )
        self._keypad.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))

        footer_row = ttk.Frame(input_box, style="Card.TFrame")
        footer_row.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        footer_row.columnconfigure(0, weight=1)

        ttk.Label(
            footer_row,
            textvariable=self._error_var,
            style="CardError.TLabel",
        ).grid(row=0, column=0, sticky="w")

        self._undo_button = ttk.Button(
            footer_row,
            text="Undo Last Visit",
            style="Danger.TButton",
            command=self.undo_last_visit,
        )
        self._undo_button.grid(row=0, column=1, sticky="e")

        # 3. Bottom area: Live stats on left, narrower visits list on right
        bottom_frame = ttk.Frame(self)
        bottom_frame.grid(row=2, column=0, sticky="nsew")
        bottom_frame.columnconfigure(0, weight=5)
        bottom_frame.columnconfigure(1, weight=0)
        bottom_frame.rowconfigure(0, weight=1)

        stats_box = ttk.LabelFrame(
            bottom_frame, text="Live Session Stats", style="Card.TLabelframe", padding=8
        )
        stats_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        if self._is_x01:
            self._build_x01_stats_area(stats_box)
        else:
            self._build_free_stats_area(stats_box)

        # Compact recorded visits list right beside the stats
        list_box = ttk.LabelFrame(
            bottom_frame, text="Recorded Visits", style="Card.TLabelframe", padding=6
        )
        list_box.grid(row=0, column=1, sticky="nsew")
        list_box.columnconfigure(0, weight=1)
        list_box.rowconfigure(0, weight=1)

        columns = ("nr", "notation", "darts", "score")
        self._visits_tree = ttk.Treeview(
            list_box,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        self._visits_tree.heading("nr", text="#")
        self._visits_tree.heading("notation", text="Input")
        self._visits_tree.heading("darts", text="D")
        self._visits_tree.heading("score", text="Pts")
        self._visits_tree.column("nr", width=28, anchor="center", stretch=False)
        self._visits_tree.column("notation", width=92, anchor="center", stretch=False)
        self._visits_tree.column("darts", width=26, anchor="center", stretch=False)
        self._visits_tree.column("score", width=40, anchor="center", stretch=False)
        self._visits_tree.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(list_box, orient=tk.VERTICAL, command=self._visits_tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self._visits_tree.configure(yscrollcommand=scrollbar.set)

    def _build_free_stats_area(self, stats_box: ttk.LabelFrame) -> None:
        stats_box.columnconfigure(0, weight=1)
        stats_box.rowconfigure(1, weight=1)

        tiles_frame = ttk.Frame(stats_box, style="Card.TFrame")
        tiles_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for col in range(5):
            tiles_frame.columnconfigure(col, weight=1)

        self._build_stat_tile(tiles_frame, 0, "Darts (Visits)", self._darts_visits_var)
        self._build_stat_tile(tiles_frame, 1, "1-Dart Avg", self._average_1_var, emphasize=True)
        self._build_stat_tile(tiles_frame, 2, "3-Dart Avg", self._average_3_var, emphasize=True)
        self._build_stat_tile(tiles_frame, 3, "Highest Visit", self._highest_visit_var)
        self._build_stat_tile(tiles_frame, 4, "Total Score", self._total_score_var)

        charts_frame = ttk.Frame(stats_box, style="Card.TFrame")
        charts_frame.grid(row=1, column=0, sticky="nsew")
        charts_frame.columnconfigure(0, weight=1)
        charts_frame.columnconfigure(1, weight=1)
        charts_frame.rowconfigure(0, weight=1)

        self._histogram = VisitScoreHistogram(charts_frame, height=195)
        self._histogram.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self._recent_plot = RecentVisitsPlot(charts_frame, height=195)
        self._recent_plot.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

    def _build_x01_stats_area(self, stats_box: ttk.LabelFrame) -> None:
        stats_box.columnconfigure(0, weight=1)
        stats_box.columnconfigure(2, weight=1)
        stats_box.rowconfigure(0, weight=1)

        # Left side: Current Leg (large remaining points + leg stats)
        leg_frame = ttk.Frame(stats_box, style="Card.TFrame", padding=(8, 4))
        leg_frame.grid(row=0, column=0, sticky="nsew")
        leg_frame.columnconfigure(0, weight=1)
        leg_frame.columnconfigure(1, weight=1)

        ttk.Label(
            leg_frame,
            textvariable=self._current_leg_title_var,
            style="CardMuted.TLabel",
            font=("TkDefaultFont", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(
            leg_frame,
            textvariable=self._remaining_score_var,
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

        self._build_stat_tile(leg_stats, 0, "Darts (Visits)", self._darts_visits_var, row=0)
        self._build_stat_tile(leg_stats, 1, "Highest Visit", self._highest_visit_var, row=0)
        self._build_stat_tile(
            leg_stats, 0, "1-Dart Avg", self._average_1_var, row=1, emphasize=True
        )
        self._build_stat_tile(
            leg_stats, 1, "3-Dart Avg", self._average_3_var, row=1, emphasize=True
        )

        ttk.Separator(stats_box, orient=tk.VERTICAL).grid(
            row=0, column=1, sticky="ns", padx=12
        )

        # Right side: Completed legs list + whole-session summary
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
            session_summary_frame, 0, "Darts (Visits)", self._session_darts_visits_var
        )
        self._build_stat_tile(
            session_summary_frame, 1, "3-Dart Avg", self._session_avg_3_var, emphasize=True
        )
        self._build_stat_tile(
            session_summary_frame, 2, "Highest Visit", self._session_highest_visit_var
        )

        legs_list_frame = ttk.Frame(session_legs_frame, style="Card.TFrame")
        legs_list_frame.grid(row=2, column=0, sticky="nsew")
        legs_list_frame.columnconfigure(0, weight=1)
        legs_list_frame.rowconfigure(0, weight=1)

        self._legs_tree = ttk.Treeview(
            legs_list_frame,
            columns=("leg", "darts", "avg3", "high"),
            show="headings",
            selectmode="none",
        )
        self._legs_tree.heading("leg", text="Leg")
        self._legs_tree.heading("darts", text="Darts (V)")
        self._legs_tree.heading("avg3", text="3-Dart Avg")
        self._legs_tree.heading("high", text="Highest")
        self._legs_tree.column("leg", width=44, anchor="center", stretch=False)
        self._legs_tree.column("darts", width=82, anchor="center")
        self._legs_tree.column("avg3", width=82, anchor="center")
        self._legs_tree.column("high", width=68, anchor="center")
        self._legs_tree.grid(row=0, column=0, sticky="nsew")

        legs_scrollbar = ttk.Scrollbar(
            legs_list_frame, orient=tk.VERTICAL, command=self._legs_tree.yview
        )
        legs_scrollbar.grid(row=0, column=1, sticky="ns")
        self._legs_tree.configure(yscrollcommand=legs_scrollbar.set)

        self._histogram = None
        self._recent_plot = None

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

    def _set_entry_enabled(self, enabled: bool) -> None:
        state = tk.NORMAL if enabled else tk.DISABLED
        for widget in (
            self._darts_entry,
            self._add_darts_button,
            self._total_entry,
            self._add_total_button,
            self._undo_button,
            self._save_button,
        ):
            widget.configure(state=state)
        self._keypad.set_enabled(enabled)

    def _validate_session_metadata(self) -> tuple[str, str] | None:
        name = self._session_name_var.get().strip()
        if not name:
            self._error_var.set("Please enter a session name.")
            self._name_entry.focus_set()
            return None

        try:
            iso_date = parse_date_to_iso(self._session_date_var.get())
        except ValueError as exc:
            self._error_var.set(str(exc))
            self._date_entry.focus_set()
            return None

        self._session_date_var.set(format_date_de(iso_date))
        return name, iso_date

    def _current_session_type(self) -> str:
        """Return the session type including all selected options."""
        parts = [self._session_type]
        if self._mode_options:
            mode = self._mode_var.get().strip()
            if mode:
                parts.append(mode)
        for option in self._boolean_options:
            if self._boolean_vars[option].get():
                parts.append(option)
        return " ".join(parts)

    def start_session(self) -> bool:
        """Start a new active session."""
        if self._session is not None and self._dirty and self._session.visits:
            discard = messagebox.askyesno(
                "Unsaved Visits",
                "The current session has unsaved visits. Discard and start a new session?",
                parent=self,
            )
            if not discard:
                return False

        metadata = self._validate_session_metadata()
        if metadata is None:
            return False

        name, iso_date = metadata
        now_time = datetime.now().strftime("%H:%M:%S")
        session_type = self._current_session_type()
        self._session = Session(
            name=name,
            session_date=iso_date,
            session_time=now_time,
            session_type=session_type,
        )
        self._dirty = False
        self._error_var.set("")
        self._darts_input_var.set("")
        self._total_input_var.set("")
        self._set_entry_enabled(True)
        self._start_button.configure(text="Start New Session")
        self._refresh_stats_and_table()
        date_de = format_date_de(iso_date)
        self._session_state_var.set(
            f"Active Session ({session_type}): {name} ({date_de}, {now_time})"
        )
        self._on_status(f"{session_type} session '{name}' started.")
        self._darts_entry.focus_set()
        return True

    def append_keypad_dart(self, token: str) -> bool:
        """Append a dart from the keypad; auto-submits once 3 darts are entered."""
        if self._session is None:
            self._error_var.set("Please start a session first.")
            return False

        existing = self._split_dart_tokens(self._darts_input_var.get())
        if len(existing) >= 3:
            self._error_var.set("Maximum 3 darts per visit. Please add or delete.")
            return False

        existing.append(token)
        self._darts_input_var.set(", ".join(existing))
        self._error_var.set("")

        if len(existing) == 3:
            return self.add_individual_visit()

        self._on_status(f"Dart {len(existing)}/3 selected: {', '.join(existing)}")
        return True

    def backspace_keypad_dart(self) -> bool:
        """Remove the last dart token from the individual darts input field."""
        if self._session is None:
            return False

        existing = self._split_dart_tokens(self._darts_input_var.get())
        if not existing:
            return False

        existing.pop()
        self._darts_input_var.set(", ".join(existing))
        self._error_var.set("")
        return True

    @staticmethod
    def _split_dart_tokens(raw: str) -> list[str]:
        stripped = raw.strip()
        if not stripped:
            return []
        return [part for part in re.split(r"[\s,;]+", stripped) if part]

    def add_individual_visit(self) -> bool:
        """Parse and add 1-3 individual darts from the left input line."""
        return self._record_visit(
            lambda: parse_individual_visit(self._darts_input_var.get()),
            clear_var=self._darts_input_var,
            focus_widget=self._darts_entry,
        )

    def add_total_visit(self) -> bool:
        """Parse and add a full 3-dart visit total from the right input line."""
        return self._record_visit(
            lambda: parse_total_visit(self._total_input_var.get()),
            clear_var=self._total_input_var,
            focus_widget=self._total_entry,
        )

    def _record_visit(
        self,
        parser: Callable[[], Visit],
        *,
        clear_var: tk.StringVar,
        focus_widget: ttk.Entry,
    ) -> bool:
        if self._session is None:
            self._error_var.set("Please start a session first.")
            return False

        try:
            visit = parser()
        except ValueError as exc:
            self._error_var.set(str(exc))
            return False

        self._session.add_visit(visit)
        self._dirty = True
        self._error_var.set("")
        clear_var.set("")
        self._refresh_stats_and_table()
        self._on_status(
            f"Visit ({visit.score} pts) added – 1-Dart Avg: {self._average_1_var.get()} | 3-Dart Avg: {self._average_3_var.get()}"
        )
        focus_widget.focus_set()
        return True

    def undo_last_visit(self) -> bool:
        """Remove the last entered visit from the active session."""
        if self._session is None:
            return False

        removed = self._session.pop_visit()
        if removed is None:
            self._error_var.set("No visits to undo.")
            return False

        self._dirty = True
        self._error_var.set("")
        self._refresh_stats_and_table()
        self._on_status(f"Last visit ({removed.notation} = {removed.score}) removed.")
        return True

    def save_session(self) -> bool:
        """Persist the active session with date and save time."""
        if self._session is None:
            self._error_var.set("No active session to save.")
            return False

        metadata = self._validate_session_metadata()
        if metadata is None:
            return False

        if not self._session.visits:
            self._error_var.set("Please enter at least one visit before saving.")
            return False

        name, iso_date = metadata
        self._session.name = name
        self._session.session_date = iso_date
        if self._session.id is None:
            self._session.session_time = datetime.now().strftime("%H:%M:%S")
        self._session.session_type = self._current_session_type()

        saved = self._repository.save_session(self._session)
        self._dirty = False
        self._error_var.set("")
        date_de = format_date_de(saved.session_date)
        self._session_state_var.set(
            f"Saved ({saved.session_type}): {saved.name} ({date_de}, {saved.session_time})"
        )
        self._on_status(
            f"Session '{saved.name}' ({saved.session_type}, {date_de} {saved.session_time}) saved."
        )
        self._on_session_saved()
        return True

    def _on_mode_changed(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        if self._session is None or not self._session.visits:
            self._remaining_score_var.set(self._mode_var.get() or "301")

    def _current_x01_start_score(self) -> int:
        raw = self._mode_var.get().strip()
        try:
            return int(raw)
        except ValueError:
            return int(X01_DEFAULT_MODE)

    def _current_x01_flags(self) -> tuple[bool, bool]:
        double_in_var = self._boolean_vars.get("Double-In")
        double_out_var = self._boolean_vars.get("Double-Out")
        return (
            bool(double_in_var.get()) if double_in_var is not None else False,
            bool(double_out_var.get()) if double_out_var is not None else True,
        )

    def _refresh_stats_and_table(self) -> None:
        visits = self._session.visits if self._session is not None else []
        x01_state = None
        if self._is_x01:
            double_in, double_out = self._current_x01_flags()
            x01_session = evaluate_x01_session(
                visits,
                start_score=self._current_x01_start_score(),
                double_in=double_in,
                double_out=double_out,
            )
            x01_state = x01_session.current_leg
            self._current_leg_title_var.set(f"Current Leg (Leg {x01_session.current_leg_number})")
            self._darts_visits_var.set(f"{x01_state.darts_thrown} ({x01_state.total_visits})")
            self._average_1_var.set(f"{x01_state.average_per_dart:.2f}")
            self._average_3_var.set(f"{x01_state.average_per_three_darts:.2f}")
            self._highest_visit_var.set(str(x01_state.highest_visit))
            self._total_score_var.set(str(x01_state.scored_points))
            self._remaining_score_var.set(str(x01_state.remaining))
            self._session_darts_visits_var.set(
                f"{x01_session.total_darts_thrown} ({x01_session.total_visits})"
            )
            self._session_avg_3_var.set(f"{x01_session.average_per_three_darts:.2f}")
            self._session_highest_visit_var.set(str(x01_session.highest_visit))

            for item in self._legs_tree.get_children():
                self._legs_tree.delete(item)
            last_leg_item = None
            for leg_idx, leg in enumerate(x01_session.completed_legs, start=1):
                last_leg_item = self._legs_tree.insert(
                    "",
                    tk.END,
                    values=(
                        leg_idx,
                        f"{leg.darts_thrown} ({leg.total_visits})",
                        f"{leg.average_per_three_darts:.2f}",
                        leg.highest_visit,
                    ),
                )
            if last_leg_item is not None:
                self._legs_tree.see(last_leg_item)
            visit_results = x01_session.visit_results
        else:
            visit_results = None
            summary = self._calculator.summarize_visits(visits)
            self._darts_visits_var.set(f"{summary.total_throws} ({summary.total_visits})")
            self._average_1_var.set(f"{summary.average_per_dart:.2f}")
            self._average_3_var.set(f"{summary.average_per_three_darts:.2f}")
            self._highest_visit_var.set(str(summary.highest_visit))
            self._total_score_var.set(str(summary.total_score))

            if self._histogram is not None:
                self._histogram.update_data(visits)
            if self._recent_plot is not None:
                self._recent_plot.update_data(
                    visits, average_three_dart=summary.average_per_three_darts
                )

        for item in self._visits_tree.get_children():
            self._visits_tree.delete(item)

        last_item = None
        for idx, visit in enumerate(visits, start=1):
            pts_display = str(visit.score)
            if visit_results is not None and idx - 1 < len(visit_results):
                result = visit_results[idx - 1]
                if result.outcome == "bust":
                    pts_display = "BUST"
                elif result.outcome == "no_in":
                    pts_display = "0*"
                elif result.outcome == "checkout":
                    pts_display = f"{result.effective_score}*"
                else:
                    pts_display = str(result.effective_score)
            last_item = self._visits_tree.insert(
                "",
                tk.END,
                values=(idx, visit.notation, visit.darts_count, pts_display),
            )
        if last_item is not None:
            self._visits_tree.see(last_item)
