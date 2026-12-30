"""Tests for dartboard geometry, spatial throw statistics, persistence, and ThrowAnalysisTab."""

from __future__ import annotations

import os
import sys
import tkinter as tk
import unittest
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from darts_trainer.app import create_app  # noqa: E402
from darts_trainer.models import Session, Throw, Visit  # noqa: E402
from darts_trainer.stats import (  # noqa: E402
    compute_spatial_stats,
    coords_to_throw,
    target_to_coords_mm,
)
from darts_trainer.storage import InMemorySessionRepository, SqliteSessionRepository  # noqa: E402


class TestThrowAnalysisGeometryAndStats(unittest.TestCase):
    def test_coords_to_throw_official_dimensions(self) -> None:
        db = coords_to_throw(0.0, 0.0)
        self.assertEqual((db.segment, db.multiplier, db.score), (25, 2, 50))

        sb = coords_to_throw(0.0, 10.0)
        self.assertEqual((sb.segment, sb.multiplier, sb.score), (25, 1, 25))

        t20 = coords_to_throw(0.0, 103.4)
        self.assertEqual((t20.segment, t20.multiplier, t20.score), (20, 3, 60))

        d20 = coords_to_throw(0.0, 166.0)
        self.assertEqual((d20.segment, d20.multiplier, d20.score), (20, 2, 40))

        s6 = coords_to_throw(50.0, 0.0)
        self.assertEqual((s6.segment, s6.multiplier, s6.score), (6, 1, 6))

        s3 = coords_to_throw(0.0, -50.0)
        self.assertEqual((s3.segment, s3.multiplier, s3.score), (3, 1, 3))

        s11 = coords_to_throw(-50.0, 0.0)
        self.assertEqual((s11.segment, s11.multiplier, s11.score), (11, 1, 11))

        miss = coords_to_throw(0.0, 180.0)
        self.assertEqual((miss.segment, miss.score), (0, 0))

    def test_target_to_coords_mm(self) -> None:
        self.assertIsNone(target_to_coords_mm("Kein Ziel"))
        self.assertEqual(target_to_coords_mm("Bull (50)"), (0.0, 0.0))
        t20_coords = target_to_coords_mm("T20")
        self.assertIsNotNone(t20_coords)
        assert t20_coords is not None
        self.assertAlmostEqual(t20_coords[0], 0.0, places=5)
        self.assertAlmostEqual(t20_coords[1], 103.4, places=5)

    def test_compute_spatial_stats(self) -> None:
        throws = [
            Throw(segment=20, multiplier=1, x_mm=10.0, y_mm=20.0),   # (1.0, 2.0) cm
            Throw(segment=20, multiplier=1, x_mm=30.0, y_mm=40.0),   # (3.0, 4.0) cm
        ]
        stats = compute_spatial_stats(throws, target_mm=(20.0, 30.0))  # target (2.0, 3.0) cm
        self.assertEqual(stats.total_throws, 2)
        self.assertEqual(stats.coordinate_throws, 2)
        self.assertAlmostEqual(stats.mean_x_cm, 2.0)
        self.assertAlmostEqual(stats.mean_y_cm, 3.0)
        self.assertAlmostEqual(stats.var_x_cm2, 2.0)
        self.assertAlmostEqual(stats.var_y_cm2, 2.0)
        self.assertAlmostEqual(stats.total_var_cm2, 4.0)
        self.assertAlmostEqual(stats.mean_target_error_cm or 0.0, (2.0 ** 0.5))

    def test_sqlite_persists_throw_coordinates(self) -> None:
        repo = SqliteSessionRepository(":memory:")
        throw = coords_to_throw(12.5, -45.25)
        session = Session(
            name="Geo Test",
            session_date="2026-12-29",
            session_type="Wurf Analyse",
            visits=[Visit.from_throws((throw,))],
        )
        repo.save_session(session)
        loaded = repo.list_sessions()
        self.assertEqual(len(loaded), 1)
        loaded_throw = loaded[0].throws[0]
        self.assertAlmostEqual(loaded_throw.x_mm or 0.0, 12.5)
        self.assertAlmostEqual(loaded_throw.y_mm or 0.0, -45.25)


class TestThrowAnalysisUI(unittest.TestCase):
    def test_throw_analysis_tab_click_undo_save(self) -> None:
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            self.skipTest("Kein X-Display verfügbar")

        repo = InMemorySessionRepository()
        try:
            root, window = create_app(repository=repo)
        except tk.TclError as exc:
            self.skipTest(f"Tkinter UI nicht verfügbar: {exc}")
            return

        try:
            tab = window.throw_analysis_tab
            tab.start_session()
            tab._on_board_click(0.0, 103.4)
            tab._on_board_click(0.0, 0.0)
            self.assertEqual(tab._darts_score_var.get(), "2 / 110")

            tab.undo_last_throw()
            self.assertEqual(tab._darts_score_var.get(), "1 / 60")

            tab.save_session()
            self.assertEqual(len(repo.list_sessions()), 1)
        finally:
            root.destroy()
