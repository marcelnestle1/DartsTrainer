"""Tests for models, throw/visit parsers, statistics, SQLite storage, and UI."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from darts_trainer.app import create_app  # noqa: E402
from darts_trainer.models import (  # noqa: E402
    Session,
    Throw,
    Visit,
    format_date_de,
    parse_date_to_iso,
    parse_individual_visit,
    parse_three_dart_throws,
    parse_throw,
    parse_throws,
    parse_total_visit,
)
from darts_trainer.stats import StatsCalculator  # noqa: E402
from darts_trainer.storage import InMemorySessionRepository, SqliteSessionRepository  # noqa: E402
from darts_trainer.ui import DartKeypad  # noqa: E402
from darts_trainer.ui.charts import compute_visit_histogram_bins  # noqa: E402


class TestModelsAndParser(unittest.TestCase):
    def test_throw_score_and_validation(self) -> None:
        self.assertEqual(Throw(segment=20, multiplier=3).score, 60)
        self.assertEqual(Throw(segment=25, multiplier=2).score, 50)
        self.assertEqual(Throw(segment=0, multiplier=1).score, 0)
        self.assertEqual(Throw.from_score(40).score, 40)

        with self.assertRaises(ValueError):
            Throw(segment=25, multiplier=3)
        with self.assertRaises(ValueError):
            Throw(segment=21, multiplier=1)
        with self.assertRaises(ValueError):
            Throw(segment=10, multiplier=4)
        with self.assertRaises(ValueError):
            Throw.from_score(23)

    def test_parse_single_and_three_dart_visits(self) -> None:
        visit_comma = parse_individual_visit("20, d20, t20")
        self.assertEqual(visit_comma.darts_count, 3)
        self.assertEqual(visit_comma.score, 120)
        self.assertEqual(visit_comma.notation, "20, D20, T20")

        visit_space = parse_individual_visit("20 40 60")
        self.assertEqual(visit_space.darts_count, 3)
        self.assertEqual(visit_space.score, 120)

        visit_partial = parse_individual_visit("d20")
        self.assertEqual(visit_partial.darts_count, 1)
        self.assertEqual(visit_partial.score, 40)

        visit = parse_three_dart_throws(("20", "d20", "t20"))
        self.assertEqual(visit.darts_count, 3)
        self.assertEqual(visit.score, 120)
        self.assertEqual(visit.notation, "20, D20, T20")
        self.assertEqual([t.score for t in visit.throws], [20, 40, 60])

        total_visit = parse_total_visit("100")
        self.assertEqual(total_visit.darts_count, 3)
        self.assertEqual(total_visit.score, 100)
        self.assertEqual(total_visit.notation, "100")
        self.assertEqual(total_visit.throws, ())

        total_180 = parse_total_visit("180")
        self.assertEqual(total_180.score, 180)
        self.assertEqual(total_180.darts_count, 3)

    def test_parse_invalid_inputs(self) -> None:
        for invalid in ("", "   ", "23", "61", "t25", "d21", "abc"):
            with self.assertRaises(ValueError):
                parse_throws(invalid)

        with self.assertRaises(ValueError):
            parse_individual_visit("20, 20, 20, 20")

        with self.assertRaises(ValueError):
            parse_three_dart_throws(("20", "d20", ""))

        for invalid_total in ("", "163", "179", "181", "-5", "abc"):
            with self.assertRaises(ValueError):
                parse_total_visit(invalid_total)

    def test_date_formatting_and_parsing(self) -> None:
        self.assertEqual(parse_date_to_iso("11.12.2026"), "2026-12-11")
        self.assertEqual(parse_date_to_iso("2026-12-11"), "2026-12-11")
        self.assertEqual(format_date_de("2026-12-11"), "11.12.2026")
        for invalid_date in ("", "31.02.2026", "2026/12/11", "abc"):
            with self.assertRaises(ValueError):
                parse_date_to_iso(invalid_date)


class TestStatsAndStorage(unittest.TestCase):
    def test_running_1_dart_average_for_mixed_visits(self) -> None:
        calculator = StatsCalculator()
        self.assertEqual(calculator.summarize_visits([]).average_per_dart, 0.0)

        visits = [
            parse_three_dart_throws(("20", "d20", "t20")),  # 120 in 3 darts
            parse_total_visit("60"),  # 60 in 3 darts
        ]
        summary = calculator.summarize_visits(visits)
        self.assertEqual(summary.total_visits, 2)
        self.assertEqual(summary.total_throws, 6)
        self.assertEqual(summary.total_score, 180)
        self.assertAlmostEqual(summary.average_per_dart, 30.0)
        self.assertAlmostEqual(summary.average_per_three_darts, 90.0)
        self.assertEqual(summary.highest_visit, 120)
        self.assertEqual(summary.highest_throw, 60)

    def test_visit_histogram_bins_3_dart_visits(self) -> None:
        visits = [
            parse_individual_visit("20, d20, t20"),  # 120 -> bin 12 (120-129)
            parse_total_visit("60"),  # 60 -> bin 6 (60-69)
            parse_total_visit("180"),  # 180 -> bin 17 (170-180)
            parse_individual_visit("d20"),  # 1 dart only -> ignored in 3-dart histogram
        ]
        bins = compute_visit_histogram_bins(visits)
        self.assertEqual(len(bins), 18)
        self.assertEqual(bins[6], 1)
        self.assertEqual(bins[12], 1)
        self.assertEqual(bins[17], 1)
        self.assertEqual(sum(bins), 3)

    def test_in_memory_repository(self) -> None:
        repo = InMemorySessionRepository()
        session = Session(name="Test", session_date="2026-12-11")
        session.add_visit(parse_total_visit("100"))
        repo.save_session(session)

        sessions = repo.list_sessions()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0].name, "Test")
        self.assertEqual(len(sessions[0].visits), 1)

    def test_sqlite_repository_save_load_update_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "test.db"
            repo = SqliteSessionRepository(db_path)

            session = Session(
                name="Abendtraining",
                session_date="11.12.2026",
                session_time="16:00:00",
                visits=[
                    parse_three_dart_throws(("20", "d20", "t20")),
                    parse_total_visit("140"),
                ],
            )
            saved = repo.save_session(session)
            self.assertIsNotNone(saved.id)

            # Save a second session on the same date & name with a later time
            second = repo.save_session(
                Session(
                    name="Abendtraining",
                    session_date="11.12.2026",
                    session_time="16:15:30",
                    visits=[parse_total_visit("100")],
                )
            )

            loaded = repo.list_sessions()
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0].id, second.id)
            self.assertEqual(loaded[0].session_time, "16:15:30")
            self.assertEqual(loaded[1].name, "Abendtraining")
            self.assertEqual(loaded[1].session_date, "2026-12-11")
            self.assertEqual(loaded[1].session_time, "16:00:00")
            self.assertEqual(loaded[1].session_type, "Freies Training")
            self.assertEqual([v.score for v in loaded[1].visits], [120, 140])
            self.assertEqual([v.darts_count for v in loaded[1].visits], [3, 3])
            self.assertEqual([t.notation for t in loaded[1].visits[0].throws], ["20", "D20", "T20"])
            self.assertEqual(loaded[1].visits[1].throws, ())

            # Update existing session with another visit
            saved.add_visit(parse_total_visit("60"))
            repo.save_session(saved)
            reloaded = [s for s in repo.list_sessions() if s.id == saved.id]
            self.assertEqual(len(reloaded), 1)
            self.assertEqual([v.score for v in reloaded[0].visits], [120, 140, 60])

            # Delete sessions
            assert saved.id is not None and second.id is not None
            repo.delete_session(saved.id)
            repo.delete_session(second.id)
            self.assertEqual(repo.list_sessions(), [])

    def test_sqlite_repository_migrates_legacy_throws_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "legacy.db"
            with sqlite3.connect(db_path) as conn:
                conn.executescript(
                    """
                    CREATE TABLE sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        session_date TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE throws (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id INTEGER NOT NULL,
                        throw_order INTEGER NOT NULL,
                        notation TEXT NOT NULL,
                        segment INTEGER,
                        multiplier INTEGER,
                        score INTEGER NOT NULL,
                        timestamp TEXT NOT NULL
                    );
                    INSERT INTO sessions (id, name, session_date, created_at)
                    VALUES (1, 'Alt', '2026-12-10', '2026-12-10T18:00:00+00:00');
                    INSERT INTO throws (session_id, throw_order, notation, segment, multiplier, score, timestamp)
                    VALUES (1, 1, 'T20', 20, 3, 60, '2026-12-10T18:01:00+00:00');
                    """
                )

            repo = SqliteSessionRepository(db_path)
            sessions = repo.list_sessions()
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0].session_type, "Freies Training")
            self.assertEqual(len(sessions[0].visits), 1)
            self.assertEqual(sessions[0].visits[0].score, 60)
            self.assertEqual(sessions[0].visits[0].darts_count, 1)

    def test_sqlite_repository_validates_metadata(self) -> None:
        repo = SqliteSessionRepository(":memory:")
        with self.assertRaises(ValueError):
            repo.save_session(Session(name="   ", session_date="2026-12-11"))
        with self.assertRaises(ValueError):
            repo.save_session(Session(name="Valid", session_date="31.02.2026"))


class TestUiSmoke(unittest.TestCase):
    def test_create_app_initializes_window_and_both_input_modes(self) -> None:
        if (
            sys.platform.startswith("linux")
            and not os.environ.get("DISPLAY")
            and not os.environ.get("WAYLAND_DISPLAY")
        ):
            self.skipTest("No display available for Tkinter smoke test.")

        try:
            root, window = create_app(db_path=":memory:")
        except tk.TclError as exc:
            self.skipTest(f"Tkinter display unavailable: {exc}")

        try:
            self.assertEqual(root.title(), "DartsTrainer")
            self.assertTrue(window.session_tab.start_session())

            # Individual darts side-by-side input
            window.session_tab._darts_input_var.set("20, d20, t20")
            self.assertTrue(window.session_tab.add_individual_visit())
            self.assertEqual(window.session_tab._average_1_var.get(), "40.00")
            self.assertEqual(window.session_tab._average_3_var.get(), "120.00")
            self.assertEqual(window.session_tab._darts_visits_var.get(), "3 (1)")

            # Total 3-dart visit side-by-side input
            window.session_tab._total_input_var.set("60")
            self.assertTrue(window.session_tab.add_total_visit())
            self.assertEqual(window.session_tab._average_1_var.get(), "30.00")
            self.assertEqual(window.session_tab._average_3_var.get(), "90.00")
            self.assertEqual(window.session_tab._darts_visits_var.get(), "6 (2)")
            self.assertEqual(window.session_tab._highest_visit_var.get(), "120")

            # Keypad entry (3 darts auto-submits visit)
            self.assertIsInstance(window.session_tab._keypad, DartKeypad)
            self.assertTrue(window.session_tab.append_keypad_dart("T20"))
            self.assertTrue(window.session_tab.append_keypad_dart("25"))
            self.assertTrue(window.session_tab.backspace_keypad_dart())
            self.assertTrue(window.session_tab.append_keypad_dart("DB"))
            self.assertTrue(window.session_tab.append_keypad_dart("Miss"))
            self.assertEqual(window.session_tab._darts_visits_var.get(), "9 (3)")

            self.assertTrue(window.session_tab.save_session())

            # X01 Training tab with selectable mode and double checkboxes
            self.assertEqual(window.x01_tab._mode_var.get(), "301")
            self.assertFalse(window.x01_tab._boolean_vars["Double-In"].get())
            self.assertTrue(window.x01_tab._boolean_vars["Double-Out"].get())
            self.assertTrue(window.x01_tab.start_session())
            self.assertEqual(
                window.x01_tab._session.session_type,
                "X01 Training 301 Double-Out",
            )

            window.x01_tab._darts_input_var.set("20, d20, t20")
            self.assertTrue(window.x01_tab.add_individual_visit())
            self.assertEqual(window.x01_tab._darts_visits_var.get(), "3 (1)")

            window.x01_tab._mode_var.set("201")
            window.x01_tab._boolean_vars["Double-In"].set(True)
            window.x01_tab._boolean_vars["Double-Out"].set(False)
            self.assertTrue(window.x01_tab.save_session())
            self.assertEqual(
                window.x01_tab._session.session_type,
                "X01 Training 201 Double-In",
            )
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
