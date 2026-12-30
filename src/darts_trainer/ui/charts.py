"""Native Tkinter Canvas charts for live session statistics."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Sequence

from darts_trainer.models import Throw, Visit
from darts_trainer.stats.throw_analysis import (
    BOARD_SECTORS,
    DOUBLE_INNER_RADIUS_MM,
    DOUBLE_OUTER_RADIUS_MM,
    INNER_BULL_RADIUS_MM,
    OUTER_BULL_RADIUS_MM,
    SpatialStatsSummary,
    TREBLE_INNER_RADIUS_MM,
    TREBLE_OUTER_RADIUS_MM,
    compute_spatial_stats,
    normal_pdf,
)
from darts_trainer.ui.theme import BG_CARD, BG_INPUT, BORDER, FG_AVERAGE, FG_MUTED, FG_PRIMARY

VISIT_HISTOGRAM_BINS: tuple[tuple[int, int, str], ...] = tuple(
    (b * 10, 180 if b == 17 else b * 10 + 9, f"{b * 10}–{180 if b == 17 else b * 10 + 9}")
    for b in range(18)
)


def compute_visit_histogram_bins(visits: Sequence[Visit]) -> list[int]:
    """Bucket 3-dart visit scores (0-180) into 18 ten-point histogram bins."""
    counts = [0] * len(VISIT_HISTOGRAM_BINS)
    for visit in visits:
        if visit.darts_count != 3:
            continue
        bin_idx = min(max(visit.score, 0) // 10, len(VISIT_HISTOGRAM_BINS) - 1)
        counts[bin_idx] += 1
    return counts


class VisitScoreHistogram(ttk.Frame):
    """Histogram of 3-dart visit scores (0-180) in 10-point bins."""

    def __init__(self, master: tk.Misc, *, height: int = 190) -> None:
        super().__init__(master, style="Card.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        ttk.Label(
            header,
            text="Visit Score Histogram (3-Dart Score 0–180)",
            style="Card.TLabel",
            font=("TkDefaultFont", 9, "bold"),
        ).pack(side=tk.LEFT)
        self._hover_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=self._hover_var, style="CardMuted.TLabel").pack(side=tk.RIGHT)

        self._canvas = tk.Canvas(
            self,
            height=height,
            background=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self._canvas.grid(row=1, column=0, sticky="nsew")
        self._canvas.bind("<Configure>", lambda _e: self._redraw())
        self._canvas.bind("<Motion>", self._on_motion)
        self._canvas.bind("<Leave>", lambda _e: self._hover_var.set(""))

        self._bin_counts: list[int] = [0] * len(VISIT_HISTOGRAM_BINS)
        self._has_any_visits = False
        self._bar_regions: list[tuple[float, float, str, int]] = []

    def update_data(self, visits: Sequence[Visit]) -> None:
        """Update histogram with the current session's 3-dart visits."""
        self._bin_counts = compute_visit_histogram_bins(visits)
        self._has_any_visits = bool(visits)
        self._hover_var.set("")
        self._redraw()

    def _on_motion(self, event: tk.Event[tk.Misc]) -> None:
        for x0, x1, label, count in self._bar_regions:
            if x0 <= event.x <= x1:
                unit = "visit" if count == 1 else "visits"
                self._hover_var.set(f"{label} Pkt: {count} {unit}")
                return
        self._hover_var.set("")

    @staticmethod
    def _draw_subtle_dartboard(
        canvas: tk.Canvas,
        cx: float,
        cy: float,
        scale: float,
    ) -> None:
        """Draw low-contrast dartboard sectors and rings as a subtle background."""
        # Convert mm radii to cm * scale
        r_d_out = (DOUBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_d_in = (DOUBLE_INNER_RADIUS_MM / 10.0) * scale
        r_t_out = (TREBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_t_in = (TREBLE_INNER_RADIUS_MM / 10.0) * scale
        r_bull_out = (OUTER_BULL_RADIUS_MM / 10.0) * scale
        r_bull_in = (INNER_BULL_RADIUS_MM / 10.0) * scale

        wire_color = "#334155"
        for idx, _sector in enumerate(BOARD_SECTORS):
            start_deg = 81.0 - idx * 18.0
            is_even = idx % 2 == 0
            single_fill = "#182132" if is_even else "#1f2a3e"
            ring_fill = "#2d1d22" if is_even else "#172b28"

            # Double ring wedge
            canvas.create_arc(
                cx - r_d_out, cy - r_d_out, cx + r_d_out, cy + r_d_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Outer single wedge
            canvas.create_arc(
                cx - r_d_in, cy - r_d_in, cx + r_d_in, cy + r_d_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )
            # Treble ring wedge
            canvas.create_arc(
                cx - r_t_out, cy - r_t_out, cx + r_t_out, cy + r_t_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Inner single wedge
            canvas.create_arc(
                cx - r_t_in, cy - r_t_in, cx + r_t_in, cy + r_t_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )

        # Outer & inner bull
        canvas.create_oval(
            cx - r_bull_out, cy - r_bull_out, cx + r_bull_out, cy + r_bull_out,
            fill="#172b28", outline=wire_color,
        )
        canvas.create_oval(
            cx - r_bull_in, cy - r_bull_in, cx + r_bull_in, cy + r_bull_in,
            fill="#2d1d22", outline=wire_color,
        )

    def _redraw(self) -> None:
        canvas = self._canvas
        canvas.delete("all")
        self._bar_regions.clear()

        width = max(canvas.winfo_width(), 260)
        height = max(canvas.winfo_height(), 150)

        pad_left = 36
        pad_right = 16
        pad_top = 18
        pad_bottom = 26
        plot_w = max(width - pad_left - pad_right, 60)
        plot_h = max(height - pad_top - pad_bottom, 40)

        # Axes
        x_origin = pad_left
        y_bottom = pad_top + plot_h
        canvas.create_line(x_origin, pad_top, x_origin, y_bottom, fill="#475569")
        canvas.create_line(x_origin, y_bottom, pad_left + plot_w, y_bottom, fill="#475569")

        num_bins = len(VISIT_HISTOGRAM_BINS)
        bin_w = plot_w / num_bins

        # X ticks every 20 points (0, 20, ..., 180)
        for tick_idx in range(0, num_bins + 1, 2):
            cx = x_origin + tick_idx * bin_w
            canvas.create_line(cx, y_bottom, cx, y_bottom + 4, fill="#475569")
            canvas.create_text(
                cx,
                y_bottom + 13,
                text=str(tick_idx * 10),
                fill=FG_MUTED,
                font=("TkDefaultFont", 8),
            )

        total_three_dart_visits = sum(self._bin_counts)
        if total_three_dart_visits == 0:
            msg = (
                "No complete 3-dart visit recorded yet."
                if self._has_any_visits
                else "No visits recorded yet."
            )
            canvas.create_text(
                x_origin + plot_w / 2,
                pad_top + plot_h / 2,
                text=msg,
                fill="#64748b",
                font=("TkDefaultFont", 9),
            )
            return

        max_count = max(self._bin_counts)
        step = max(1, (max_count + 3) // 4)
        y_max = max(max_count, step)
        for val in range(0, y_max + 1, step):
            y = y_bottom - (val / y_max) * plot_h
            if val > 0:
                canvas.create_line(x_origin, y, pad_left + plot_w, y, fill=BG_CARD, dash=(2, 2))
            canvas.create_text(
                x_origin - 6,
                y,
                text=str(val),
                anchor="e",
                fill=FG_MUTED,
                font=("TkDefaultFont", 8),
            )

        for idx, ((low, _high, label), count) in enumerate(
            zip(VISIT_HISTOGRAM_BINS, self._bin_counts)
        ):
            if count <= 0:
                continue
            x0 = x_origin + idx * bin_w + 1.5
            x1 = x_origin + (idx + 1) * bin_w - 1.5
            if x1 <= x0:
                x1 = x0 + 2.0
            bar_h = (count / y_max) * plot_h
            y0 = y_bottom - bar_h

            if low < 20:
                color = "#64748b"
            elif low < 60:
                color = "#3b82f6"
            elif low < 100:
                color = "#14b8a6"
            elif low < 140:
                color = "#22c55e"
            else:
                color = "#f59e0b"

            canvas.create_rectangle(x0, y0, x1, y_bottom, fill=color, outline="")
            self._bar_regions.append((x0, x1, label, count))
            canvas.create_text(
                (x0 + x1) / 2,
                max(y0 - 6, 8),
                text=str(count),
                fill=FG_PRIMARY,
                font=("TkDefaultFont", 8, "bold"),
            )


class RecentVisitsPlot(ttk.Frame):
    """Line plot showing the scores of the last 10 visits in the session."""

    def __init__(self, master: tk.Misc, *, height: int = 190) -> None:
        super().__init__(master, style="Card.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        ttk.Label(
            header,
            text="Last 10 Visits (Score)",
            style="Card.TLabel",
            font=("TkDefaultFont", 9, "bold"),
        ).pack(side=tk.LEFT)
        self._avg_label_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=self._avg_label_var, style="CardMuted.TLabel").pack(
            side=tk.RIGHT
        )

        self._canvas = tk.Canvas(
            self,
            height=height,
            background=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self._canvas.grid(row=1, column=0, sticky="nsew")
        self._canvas.bind("<Configure>", lambda _e: self._redraw())

        self._recent_points: list[tuple[int, int]] = []
        self._session_avg_3: float = 0.0

    def update_data(self, visits: Sequence[Visit], *, average_three_dart: float = 0.0) -> None:
        """Update plot with up to the last 10 visits and the session 3-dart average."""
        total_count = len(visits)
        start_idx = max(1, total_count - 9)
        self._recent_points = [
            (idx, visit.score)
            for idx, visit in enumerate(visits[-10:], start=start_idx)
        ]
        self._session_avg_3 = average_three_dart
        self._avg_label_var.set(f"Ø 3-Dart: {average_three_dart:.1f}" if visits else "")
        self._redraw()

    @staticmethod
    def _draw_subtle_dartboard(
        canvas: tk.Canvas,
        cx: float,
        cy: float,
        scale: float,
    ) -> None:
        """Draw low-contrast dartboard sectors and rings as a subtle background."""
        # Convert mm radii to cm * scale
        r_d_out = (DOUBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_d_in = (DOUBLE_INNER_RADIUS_MM / 10.0) * scale
        r_t_out = (TREBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_t_in = (TREBLE_INNER_RADIUS_MM / 10.0) * scale
        r_bull_out = (OUTER_BULL_RADIUS_MM / 10.0) * scale
        r_bull_in = (INNER_BULL_RADIUS_MM / 10.0) * scale

        wire_color = "#334155"
        for idx, _sector in enumerate(BOARD_SECTORS):
            start_deg = 81.0 - idx * 18.0
            is_even = idx % 2 == 0
            single_fill = "#182132" if is_even else "#1f2a3e"
            ring_fill = "#2d1d22" if is_even else "#172b28"

            # Double ring wedge
            canvas.create_arc(
                cx - r_d_out, cy - r_d_out, cx + r_d_out, cy + r_d_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Outer single wedge
            canvas.create_arc(
                cx - r_d_in, cy - r_d_in, cx + r_d_in, cy + r_d_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )
            # Treble ring wedge
            canvas.create_arc(
                cx - r_t_out, cy - r_t_out, cx + r_t_out, cy + r_t_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Inner single wedge
            canvas.create_arc(
                cx - r_t_in, cy - r_t_in, cx + r_t_in, cy + r_t_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )

        # Outer & inner bull
        canvas.create_oval(
            cx - r_bull_out, cy - r_bull_out, cx + r_bull_out, cy + r_bull_out,
            fill="#172b28", outline=wire_color,
        )
        canvas.create_oval(
            cx - r_bull_in, cy - r_bull_in, cx + r_bull_in, cy + r_bull_in,
            fill="#2d1d22", outline=wire_color,
        )

    def _redraw(self) -> None:
        canvas = self._canvas
        canvas.delete("all")

        width = max(canvas.winfo_width(), 260)
        height = max(canvas.winfo_height(), 150)

        pad_left = 38
        pad_right = 18
        pad_top = 18
        pad_bottom = 26
        plot_w = max(width - pad_left - pad_right, 60)
        plot_h = max(height - pad_top - pad_bottom, 40)

        x_origin = pad_left
        y_bottom = pad_top + plot_h

        # Axes
        canvas.create_line(x_origin, pad_top, x_origin, y_bottom, fill="#475569")
        canvas.create_line(x_origin, y_bottom, pad_left + plot_w, y_bottom, fill="#475569")

        # Y grid & ticks (0, 60, 120, 180)
        for val in (0, 60, 120, 180):
            y = y_bottom - (val / 180.0) * plot_h
            if val > 0:
                canvas.create_line(x_origin, y, pad_left + plot_w, y, fill=BG_CARD, dash=(2, 2))
            canvas.create_text(
                x_origin - 6,
                y,
                text=str(val),
                anchor="e",
                fill=FG_MUTED,
                font=("TkDefaultFont", 8),
            )

        if not self._recent_points:
            canvas.create_text(
                x_origin + plot_w / 2,
                pad_top + plot_h / 2,
                text="No visits recorded yet.",
                fill="#64748b",
                font=("TkDefaultFont", 9),
            )
            return

        # Session 3-dart average reference line
        avg_clamped = min(max(self._session_avg_3, 0.0), 180.0)
        avg_y = y_bottom - (avg_clamped / 180.0) * plot_h
        canvas.create_line(
            x_origin,
            avg_y,
            pad_left + plot_w,
            avg_y,
            fill=FG_AVERAGE,
            dash=(4, 3),
            width=1.5,
        )

        count = len(self._recent_points)
        coords: list[tuple[float, float, int, int]] = []
        for idx, (visit_nr, score) in enumerate(self._recent_points):
            if count == 1:
                x = x_origin + plot_w / 2
            else:
                x = x_origin + (idx / (count - 1)) * (plot_w - 16) + 8
            y = y_bottom - (min(max(score, 0), 180) / 180.0) * plot_h
            coords.append((x, y, visit_nr, score))

        if len(coords) >= 2:
            flat_pts = [coord for x, y, _nr, _s in coords for coord in (x, y)]
            canvas.create_line(*flat_pts, fill="#38bdf8", width=2)

        for x, y, visit_nr, score in coords:
            canvas.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, fill="#60a5fa", outline=BG_INPUT)
            label_y = y - 10 if y - 10 >= pad_top else y + 12
            canvas.create_text(
                x,
                label_y,
                text=str(score),
                fill=FG_PRIMARY,
                font=("TkDefaultFont", 8, "bold"),
            )
            canvas.create_text(
                x,
                y_bottom + 13,
                text=f"#{visit_nr}",
                fill=FG_MUTED,
                font=("TkDefaultFont", 8),
            )


class CombinedThrowDistributionPlot(ttk.Frame):
    """Joint 2D scatter plot (cm) with aligned horizontal X and vertical Y probability distributions."""

    def __init__(self, master: tk.Misc, *, height: int = 410) -> None:
        super().__init__(master, style="Card.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ttk.Frame(self, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        ttk.Label(
            header,
            text="Hit Scatter & X/Y Probability Distribution (in cm)",
            style="Card.TLabel",
            font=("TkDefaultFont", 9, "bold"),
        ).pack(side=tk.LEFT)
        self._info_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=self._info_var, style="CardMuted.TLabel").pack(side=tk.RIGHT)

        self._canvas = tk.Canvas(
            self,
            height=height,
            background=BG_INPUT,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self._canvas.grid(row=1, column=0, sticky="nsew")
        self._canvas.bind("<Configure>", lambda _e: self._redraw())

        self._throws: list[Throw] = []
        self._target_mm: tuple[float, float] | None = None
        self._stats = SpatialStatsSummary()

    def update_data(
        self,
        throws: Sequence[Throw],
        *,
        target_mm: tuple[float, float] | None = None,
    ) -> None:
        """Update joint plot with session throws and optional target."""
        self._throws = [t for t in throws if t.x_mm is not None and t.y_mm is not None]
        self._target_mm = target_mm
        self._stats = compute_spatial_stats(self._throws, target_mm=target_mm)
        if self._stats.coordinate_throws:
            self._info_var.set(
                f"n={self._stats.coordinate_throws} | μ=({self._stats.mean_x_cm:+.1f}, {self._stats.mean_y_cm:+.1f}) cm"
            )
        else:
            self._info_var.set("")
        self._redraw()

    @staticmethod
    def _draw_subtle_dartboard(
        canvas: tk.Canvas,
        cx: float,
        cy: float,
        scale: float,
    ) -> None:
        """Draw low-contrast dartboard sectors and rings as a subtle background."""
        # Convert mm radii to cm * scale
        r_d_out = (DOUBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_d_in = (DOUBLE_INNER_RADIUS_MM / 10.0) * scale
        r_t_out = (TREBLE_OUTER_RADIUS_MM / 10.0) * scale
        r_t_in = (TREBLE_INNER_RADIUS_MM / 10.0) * scale
        r_bull_out = (OUTER_BULL_RADIUS_MM / 10.0) * scale
        r_bull_in = (INNER_BULL_RADIUS_MM / 10.0) * scale

        wire_color = "#334155"
        for idx, _sector in enumerate(BOARD_SECTORS):
            start_deg = 81.0 - idx * 18.0
            is_even = idx % 2 == 0
            single_fill = "#182132" if is_even else "#1f2a3e"
            ring_fill = "#2d1d22" if is_even else "#172b28"

            # Double ring wedge
            canvas.create_arc(
                cx - r_d_out, cy - r_d_out, cx + r_d_out, cy + r_d_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Outer single wedge
            canvas.create_arc(
                cx - r_d_in, cy - r_d_in, cx + r_d_in, cy + r_d_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )
            # Treble ring wedge
            canvas.create_arc(
                cx - r_t_out, cy - r_t_out, cx + r_t_out, cy + r_t_out,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=ring_fill, outline=wire_color,
            )
            # Inner single wedge
            canvas.create_arc(
                cx - r_t_in, cy - r_t_in, cx + r_t_in, cy + r_t_in,
                start=start_deg, extent=18.0, style=tk.PIESLICE,
                fill=single_fill, outline=wire_color,
            )

        # Outer & inner bull
        canvas.create_oval(
            cx - r_bull_out, cy - r_bull_out, cx + r_bull_out, cy + r_bull_out,
            fill="#172b28", outline=wire_color,
        )
        canvas.create_oval(
            cx - r_bull_in, cy - r_bull_in, cx + r_bull_in, cy + r_bull_in,
            fill="#2d1d22", outline=wire_color,
        )

    def _redraw(self) -> None:
        canvas = self._canvas
        canvas.delete("all")

        width = max(canvas.winfo_width(), 320)
        height = max(canvas.winfo_height(), 300)

        pad_left = 34.0
        pad_right = 12.0
        pad_top = 10.0
        pad_bottom = 26.0
        gap = 8.0
        marginal_ratio = 0.24

        avail_w = max(width - pad_left - pad_right - gap, 140.0)
        avail_h = max(height - pad_top - pad_bottom - gap, 140.0)
        plot_size = max(min(avail_w, avail_h) / (1.0 + marginal_ratio), 100.0)
        marginal_depth = max(plot_size * marginal_ratio, 42.0)

        total_w = plot_size + gap + marginal_depth
        scatter_x0 = pad_left + max(0.0, (width - pad_left - pad_right - total_w) / 2.0)
        scatter_y0 = pad_top + marginal_depth + gap
        scatter_x1 = scatter_x0 + plot_size
        scatter_y1 = scatter_y0 + plot_size

        cx = (scatter_x0 + scatter_x1) / 2.0
        cy = (scatter_y0 + scatter_y1) / 2.0
        max_cm = 20.0
        scale = (plot_size / 2.0) / max_cm

        # 1. Scatter background, grid & reference rings
        for cm_val in (-15, -10, -5, 5, 10, 15):
            gx = cx + cm_val * scale
            gy = cy - cm_val * scale
            canvas.create_line(gx, scatter_y0, gx, scatter_y1, fill=BG_CARD)
            canvas.create_line(scatter_x0, gy, scatter_x1, gy, fill=BG_CARD)

        canvas.create_line(scatter_x0, cy, scatter_x1, cy, fill="#334155", width=1)
        canvas.create_line(cx, scatter_y0, cx, scatter_y1, fill="#334155", width=1)
        canvas.create_rectangle(scatter_x0, scatter_y0, scatter_x1, scatter_y1, outline="#475569")

        for ref_cm, dash_pat in ((10.34, (3, 3)), (17.0, (4, 3))):
            r_px = ref_cm * scale
            canvas.create_oval(
                cx - r_px,
                cy - r_px,
                cx + r_px,
                cy + r_px,
                outline="#334155",
                dash=dash_pat,
            )

        # Subtle, semi-transparent dartboard overlay behind hits and ellipses
        self._draw_subtle_dartboard(canvas, cx, cy, scale)

        # Axis ticks on scatter plot
        for cm_val in (-20, -10, 0, 10, 20):
            tx = cx + cm_val * scale
            ty = cy - cm_val * scale
            canvas.create_text(tx, scatter_y1 + 11, text=str(cm_val), fill=FG_MUTED, font=("TkDefaultFont", 7))
            canvas.create_text(scatter_x0 - 14, ty, text=str(cm_val), fill=FG_MUTED, font=("TkDefaultFont", 7))
        canvas.create_text(scatter_x1 - 10, scatter_y1 + 20, text="x [cm]", fill=FG_MUTED, font=("TkDefaultFont", 7))
        canvas.create_text(scatter_x0 - 16, scatter_y0 + 8, text="y", fill=FG_MUTED, font=("TkDefaultFont", 7))

        # 2. Marginal frames
        top_y0 = pad_top
        top_y1 = pad_top + marginal_depth
        canvas.create_line(scatter_x0, top_y1, scatter_x1, top_y1, fill="#475569")

        right_x0 = scatter_x1 + gap
        right_x1 = right_x0 + marginal_depth
        canvas.create_line(right_x0, scatter_y0, right_x0, scatter_y1, fill="#475569")

        # 3. Legend in top-right corner (slightly larger with short explanations)
        leg_x = right_x0 + 4
        leg_y = top_y0 + 2
        leg_font = ("TkDefaultFont", 8)
        canvas.create_text(
            leg_x, leg_y, anchor="nw", text="● Hit (latest: yellow)", fill="#60a5fa", font=leg_font
        )
        canvas.create_text(
            leg_x, leg_y + 15, anchor="nw", text="+ μ (Mean / center)", fill="#f87171", font=leg_font
        )
        canvas.create_text(
            leg_x, leg_y + 30, anchor="nw", text="╌ 1σ (~68% of hits)", fill="#f87171", font=leg_font
        )
        canvas.create_text(
            leg_x, leg_y + 45, anchor="nw", text="⋯ 2σ (~95% of hits)", fill="#fb923c", font=leg_font
        )
        canvas.create_text(
            leg_x, leg_y + 60, anchor="nw", text="+ Target", fill="#f59e0b", font=leg_font
        )

        # Target marker
        target_cm: tuple[float, float] | None = None
        if self._target_mm is not None:
            target_cm = (self._target_mm[0] / 10.0, self._target_mm[1] / 10.0)
            tx = cx + target_cm[0] * scale
            ty = cy - target_cm[1] * scale
            canvas.create_line(tx - 5, ty, tx + 5, ty, fill="#f59e0b", width=2)
            canvas.create_line(tx, ty - 5, tx, ty + 5, fill="#f59e0b", width=2)

        if not self._throws:
            canvas.create_text(
                cx,
                cy,
                text="Click on the dartboard\nto record hits.",
                fill="#64748b",
                justify=tk.CENTER,
            )
            return

        xs_cm = [t.x_mm / 10.0 for t in self._throws if t.x_mm is not None]
        ys_cm = [t.y_mm / 10.0 for t in self._throws if t.y_mm is not None]

        # 4. Hit points (smaller dots)
        for idx, throw in enumerate(self._throws):
            assert throw.x_mm is not None and throw.y_mm is not None
            px = cx + (throw.x_mm / 10.0) * scale
            py = cy - (throw.y_mm / 10.0) * scale
            is_latest = idx == len(self._throws) - 1
            if is_latest:
                canvas.create_oval(px - 3, py - 3, px + 3, py + 3, fill="#facc15", outline=BG_INPUT)
            else:
                canvas.create_oval(px - 2, py - 2, px + 2, py + 2, fill="#60a5fa", outline="")

        # 5. Centroid, 1-sigma, and 2-sigma ellipses
        mx = cx + self._stats.mean_x_cm * scale
        my = cy - self._stats.mean_y_cm * scale
        if self._stats.coordinate_throws >= 2:
            rx2 = max(2.0 * self._stats.std_x_cm * scale, 2.0)
            ry2 = max(2.0 * self._stats.std_y_cm * scale, 2.0)
            canvas.create_oval(
                mx - rx2,
                my - ry2,
                mx + rx2,
                my + ry2,
                outline="#fb923c",
                width=1.5,
                dash=(2, 3),
            )
            rx1 = max(self._stats.std_x_cm * scale, 1.0)
            ry1 = max(self._stats.std_y_cm * scale, 1.0)
            canvas.create_oval(
                mx - rx1,
                my - ry1,
                mx + rx1,
                my + ry1,
                outline="#f87171",
                width=1.5,
                dash=(5, 2),
            )
        canvas.create_line(mx - 5, my, mx + 5, my, fill="#f87171", width=2)
        canvas.create_line(mx, my - 5, mx, my + 5, fill="#f87171", width=2)

        # 6. Top horizontal X probability distribution (aligned to [-20, +20] cm)
        self._draw_marginal_x(
            canvas,
            values=xs_cm,
            x0=scatter_x0,
            x1=scatter_x1,
            y_base=top_y1,
            y_top=top_y0 + 4.0,
            max_cm=max_cm,
            target_x=target_cm[0] if target_cm is not None else None,
        )

        # 7. Right vertical Y probability distribution (aligned to [-20, +20] cm)
        self._draw_marginal_y(
            canvas,
            values=ys_cm,
            x_base=right_x0,
            x_max=right_x1 - 4.0,
            y0=scatter_y0,
            y1=scatter_y1,
            max_cm=max_cm,
            target_y=target_cm[1] if target_cm is not None else None,
        )

    @staticmethod
    def _draw_marginal_x(
        canvas: tk.Canvas,
        *,
        values: list[float],
        x0: float,
        x1: float,
        y_base: float,
        y_top: float,
        max_cm: float,
        target_x: float | None,
    ) -> None:
        if not values:
            return
        n = len(values)
        mu = sum(values) / n
        sigma = math.sqrt(sum((v - mu) ** 2 for v in values) / (n - 1)) if n >= 2 else 0.0

        num_bins = 20
        bin_w_cm = (2.0 * max_cm) / num_bins
        counts = [0] * num_bins
        for v in values:
            idx = min(max(int((v + max_cm) / bin_w_cm), 0), num_bins - 1)
            counts[idx] += 1

        densities = [c / (n * bin_w_cm) for c in counts]
        pdf_peak = normal_pdf(mu, mu, sigma) if sigma > 1e-6 else 0.0
        max_dens = max(max(densities), pdf_peak, 1e-6)
        plot_h = max(y_base - y_top, 10.0)
        plot_w = x1 - x0
        bin_px = plot_w / num_bins

        for idx, dens in enumerate(densities):
            bar_h = (dens / max_dens) * plot_h
            if bar_h > 0:
                bx0 = x0 + idx * bin_px + 0.5
                bx1 = x0 + (idx + 1) * bin_px - 0.5
                canvas.create_rectangle(
                    bx0,
                    y_base - bar_h,
                    bx1,
                    y_base,
                    fill="#1d4ed8",
                    outline=BG_INPUT,
                )

        if sigma > 1e-6:
            pts: list[float] = []
            steps = 64
            for i in range(steps + 1):
                xv = -max_cm + (i / steps) * (2.0 * max_cm)
                yv = normal_pdf(xv, mu, sigma)
                px = x0 + (i / steps) * plot_w
                py = y_base - (yv / max_dens) * plot_h
                pts.extend((px, py))
            canvas.create_line(*pts, fill="#38bdf8", width=1.8, smooth=True)

        mu_px = x0 + ((mu + max_cm) / (2.0 * max_cm)) * plot_w
        if x0 <= mu_px <= x1:
            canvas.create_line(mu_px, y_top, mu_px, y_base, fill="#f87171", dash=(3, 2))
        if target_x is not None and -max_cm <= target_x <= max_cm:
            t_px = x0 + ((target_x + max_cm) / (2.0 * max_cm)) * plot_w
            canvas.create_line(t_px, y_top, t_px, y_base, fill="#f59e0b", dash=(2, 2))

    @staticmethod
    def _draw_marginal_y(
        canvas: tk.Canvas,
        *,
        values: list[float],
        x_base: float,
        x_max: float,
        y0: float,
        y1: float,
        max_cm: float,
        target_y: float | None,
    ) -> None:
        if not values:
            return
        n = len(values)
        mu = sum(values) / n
        sigma = math.sqrt(sum((v - mu) ** 2 for v in values) / (n - 1)) if n >= 2 else 0.0

        num_bins = 20
        bin_w_cm = (2.0 * max_cm) / num_bins
        counts = [0] * num_bins
        for v in values:
            # y1 is -max_cm (bottom), y0 is +max_cm (top)
            idx = min(max(int((max_cm - v) / bin_w_cm), 0), num_bins - 1)
            counts[idx] += 1

        densities = [c / (n * bin_w_cm) for c in counts]
        pdf_peak = normal_pdf(mu, mu, sigma) if sigma > 1e-6 else 0.0
        max_dens = max(max(densities), pdf_peak, 1e-6)
        plot_w = max(x_max - x_base, 10.0)
        plot_h = y1 - y0
        bin_px = plot_h / num_bins

        for idx, dens in enumerate(densities):
            bar_w = (dens / max_dens) * plot_w
            if bar_w > 0:
                by0 = y0 + idx * bin_px + 0.5
                by1 = y0 + (idx + 1) * bin_px - 0.5
                canvas.create_rectangle(
                    x_base,
                    by0,
                    x_base + bar_w,
                    by1,
                    fill="#065f46",
                    outline=BG_INPUT,
                )

        if sigma > 1e-6:
            pts: list[float] = []
            steps = 64
            for i in range(steps + 1):
                yv = max_cm - (i / steps) * (2.0 * max_cm)
                dens = normal_pdf(yv, mu, sigma)
                px = x_base + (dens / max_dens) * plot_w
                py = y0 + (i / steps) * plot_h
                pts.extend((px, py))
            canvas.create_line(*pts, fill="#34d399", width=1.8, smooth=True)

        mu_py = y0 + ((max_cm - mu) / (2.0 * max_cm)) * plot_h
        if y0 <= mu_py <= y1:
            canvas.create_line(x_base, mu_py, x_max, mu_py, fill="#f87171", dash=(3, 2))
        if target_y is not None and -max_cm <= target_y <= max_cm:
            t_py = y0 + ((max_cm - target_y) / (2.0 * max_cm)) * plot_h
            canvas.create_line(x_base, t_py, x_max, t_py, fill="#f59e0b", dash=(2, 2))
