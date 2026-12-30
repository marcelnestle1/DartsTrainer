"""Interactive scaled dartboard Canvas widget using official WDF/PDC dimensions."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

from darts_trainer.models import Throw
from darts_trainer.stats.throw_analysis import (
    BOARD_OUTER_RADIUS_MM,
    BOARD_SECTORS,
    DOUBLE_INNER_RADIUS_MM,
    DOUBLE_OUTER_RADIUS_MM,
    INNER_BULL_RADIUS_MM,
    OUTER_BULL_RADIUS_MM,
    TREBLE_INNER_RADIUS_MM,
    TREBLE_OUTER_RADIUS_MM,
    coords_to_throw,
)
from darts_trainer.ui.theme import BG_INPUT, BORDER

_COLOR_SURROUND = "#111317"
_COLOR_BLACK_BED = "#18181b"
_COLOR_CREAM_BED = "#f4ebd0"
_COLOR_RED_RING = "#d62828"
_COLOR_GREEN_RING = "#1b7f3a"
_COLOR_WIRE = "#d4d4d8"
_COLOR_NUMBER = "#f8fafc"
_COLOR_TARGET = "#f59e0b"
_COLOR_HIT = "#38bdf8"
_COLOR_HIT_LATEST = "#facc15"


class DartboardCanvas(ttk.Frame):
    """Interactive dartboard widget that maps mouse clicks to exact (x_mm, y_mm) coordinates."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        on_throw_click: Callable[[float, float], None] | None = None,
        on_hover: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(master)
        self._on_throw_click = on_throw_click
        self._on_hover = on_hover
        self._enabled = False

        self._throws: list[Throw] = []
        self._target_mm: tuple[float, float] | None = None

        self._cx = 200.0
        self._cy = 200.0
        self._scale = 0.8  # pixels per mm

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._canvas = tk.Canvas(
            self,
            background=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
            cursor="crosshair",
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")
        self._canvas.bind("<Configure>", lambda _e: self._redraw())
        self._canvas.bind("<Button-1>", self._handle_click)
        self._canvas.bind("<Motion>", self._handle_motion)
        self._canvas.bind("<Leave>", self._handle_leave)

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable click recording on the dartboard."""
        self._enabled = enabled
        self._canvas.configure(cursor="crosshair" if enabled else "arrow")

    def set_throws(self, throws: Sequence[Throw]) -> None:
        """Update the throws displayed on the board."""
        self._throws = list(throws)
        self._redraw_markers()

    def set_target(self, target_mm: tuple[float, float] | None) -> None:
        """Update the optional target crosshair position."""
        self._target_mm = target_mm
        self._redraw_markers()

    def _canvas_to_mm(self, px: float, py: float) -> tuple[float, float]:
        if self._scale <= 0:
            return (0.0, 0.0)
        x_mm = (px - self._cx) / self._scale
        y_mm = (self._cy - py) / self._scale
        return (x_mm, y_mm)

    def _mm_to_canvas(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        return (self._cx + x_mm * self._scale, self._cy - y_mm * self._scale)

    def _handle_click(self, event: tk.Event[tk.Misc]) -> None:
        if not self._enabled or self._on_throw_click is None:
            return
        x_mm, y_mm = self._canvas_to_mm(event.x, event.y)
        if math.hypot(x_mm, y_mm) > BOARD_OUTER_RADIUS_MM:
            return
        self._on_throw_click(x_mm, y_mm)

    def _handle_motion(self, event: tk.Event[tk.Misc]) -> None:
        if self._on_hover is None:
            return
        x_mm, y_mm = self._canvas_to_mm(event.x, event.y)
        if math.hypot(x_mm, y_mm) > BOARD_OUTER_RADIUS_MM:
            self._on_hover("")
            return
        preview = coords_to_throw(x_mm, y_mm)
        self._on_hover(
            f"Feld: {preview.notation} ({preview.score} Pkt) | x={x_mm / 10.0:+.1f} cm, y={y_mm / 10.0:+.1f} cm"
        )

    def _handle_leave(self, _event: tk.Event[tk.Misc]) -> None:
        if self._on_hover is not None:
            self._on_hover("")

    def _redraw(self) -> None:
        canvas = self._canvas
        canvas.delete("all")

        width = max(canvas.winfo_width(), 240)
        height = max(canvas.winfo_height(), 240)
        self._cx = width / 2.0
        self._cy = height / 2.0

        padding = 12.0
        available_radius = max(min(width, height) / 2.0 - padding, 60.0)
        self._scale = available_radius / BOARD_OUTER_RADIUS_MM

        # Outer surround
        r_board = BOARD_OUTER_RADIUS_MM * self._scale
        canvas.create_oval(
            self._cx - r_board,
            self._cy - r_board,
            self._cx + r_board,
            self._cy + r_board,
            fill=_COLOR_SURROUND,
            outline="#000000",
            width=2,
        )

        # Draw rings from outside in: Double, Outer Single, Treble, Inner Single
        ring_specs = (
            (DOUBLE_OUTER_RADIUS_MM, True),
            (DOUBLE_INNER_RADIUS_MM, False),
            (TREBLE_OUTER_RADIUS_MM, True),
            (TREBLE_INNER_RADIUS_MM, False),
        )
        for radius_mm, is_ring in ring_specs:
            r_px = radius_mm * self._scale
            x0, y0 = self._cx - r_px, self._cy - r_px
            x1, y1 = self._cx + r_px, self._cy + r_px
            for idx in range(20):
                even_sector = idx % 2 == 0
                if is_ring:
                    fill = _COLOR_RED_RING if even_sector else _COLOR_GREEN_RING
                else:
                    fill = _COLOR_BLACK_BED if even_sector else _COLOR_CREAM_BED
                start_deg = (90.0 - idx * 18.0) - 9.0
                canvas.create_arc(
                    x0,
                    y0,
                    x1,
                    y1,
                    start=start_deg,
                    extent=18.0,
                    style=tk.PIESLICE,
                    fill=fill,
                    outline="",
                )

        # Outer & Inner Bull
        r_ob = OUTER_BULL_RADIUS_MM * self._scale
        canvas.create_oval(
            self._cx - r_ob,
            self._cy - r_ob,
            self._cx + r_ob,
            self._cy + r_ob,
            fill=_COLOR_GREEN_RING,
            outline=_COLOR_WIRE,
            width=1,
        )
        r_ib = INNER_BULL_RADIUS_MM * self._scale
        canvas.create_oval(
            self._cx - r_ib,
            self._cy - r_ib,
            self._cx + r_ib,
            self._cy + r_ib,
            fill=_COLOR_RED_RING,
            outline=_COLOR_WIRE,
            width=1,
        )

        # Concentric ring wires
        for radius_mm in (
            DOUBLE_OUTER_RADIUS_MM,
            DOUBLE_INNER_RADIUS_MM,
            TREBLE_OUTER_RADIUS_MM,
            TREBLE_INNER_RADIUS_MM,
        ):
            r_px = radius_mm * self._scale
            canvas.create_oval(
                self._cx - r_px,
                self._cy - r_px,
                self._cx + r_px,
                self._cy + r_px,
                outline=_COLOR_WIRE,
                width=1,
            )

        # Radial sector wires
        r_wire_inner = OUTER_BULL_RADIUS_MM * self._scale
        r_wire_outer = DOUBLE_OUTER_RADIUS_MM * self._scale
        for idx in range(20):
            angle_rad = math.radians(idx * 18.0 + 9.0)
            sin_a = math.sin(angle_rad)
            cos_a = math.cos(angle_rad)
            canvas.create_line(
                self._cx + r_wire_inner * sin_a,
                self._cy - r_wire_inner * cos_a,
                self._cx + r_wire_outer * sin_a,
                self._cy - r_wire_outer * cos_a,
                fill=_COLOR_WIRE,
                width=1,
            )

        # Sector numbers
        number_radius = ((DOUBLE_OUTER_RADIUS_MM + BOARD_OUTER_RADIUS_MM) / 2.0) * self._scale
        font_size = max(9, min(15, int(round(13 * self._scale))))
        for idx, number in enumerate(BOARD_SECTORS):
            angle_rad = math.radians(idx * 18.0)
            nx = self._cx + number_radius * math.sin(angle_rad)
            ny = self._cy - number_radius * math.cos(angle_rad)
            canvas.create_text(
                nx,
                ny,
                text=str(number),
                fill=_COLOR_NUMBER,
                font=("TkDefaultFont", font_size, "bold"),
            )

        self._redraw_markers()

    def _redraw_markers(self) -> None:
        canvas = self._canvas
        canvas.delete("marker")

        # Target crosshair
        if self._target_mm is not None:
            tx, ty = self._mm_to_canvas(*self._target_mm)
            arm = 9
            canvas.create_oval(
                tx - 6,
                ty - 6,
                tx + 6,
                ty + 6,
                outline=_COLOR_TARGET,
                width=2,
                tags="marker",
            )
            canvas.create_line(tx - arm, ty, tx + arm, ty, fill=_COLOR_TARGET, width=2, tags="marker")
            canvas.create_line(tx, ty - arm, tx, ty + arm, fill=_COLOR_TARGET, width=2, tags="marker")

        coord_throws = [t for t in self._throws if t.x_mm is not None and t.y_mm is not None]
        if coord_throws:
            latest = coord_throws[-1]
            assert latest.x_mm is not None and latest.y_mm is not None
            px, py = self._mm_to_canvas(latest.x_mm, latest.y_mm)
            radius = 4.5
            canvas.create_oval(
                px - radius,
                py - radius,
                px + radius,
                py + radius,
                fill=_COLOR_HIT_LATEST,
                outline="#0f172a",
                width=1.5,
                tags="marker",
            )
