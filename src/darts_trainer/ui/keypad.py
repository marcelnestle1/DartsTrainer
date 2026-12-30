"""Dartboard keypad widget for entering individual dart values."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable


class DartKeypad(ttk.Frame):
    """Button keypad grouped into Single (1-20), Double (D1-D20), Triple (T1-T20), and Bull."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        on_dart_click: Callable[[str], None],
        on_backspace: Callable[[], None],
    ) -> None:
        super().__init__(master, style="Card.TFrame")
        self._on_dart_click = on_dart_click
        self._on_backspace = on_backspace
        self._buttons: list[ttk.Button] = []

        self._build_layout()

    def _build_layout(self) -> None:
        for col in range(3):
            self.columnconfigure(col, weight=1)
        self.columnconfigure(3, weight=0)

        self._build_segment_group("Single", prefix="", column=0, btn_style="Keypad.TButton")
        self._build_segment_group("Double", prefix="D", column=1, btn_style="KeypadDouble.TButton")
        self._build_segment_group("Triple", prefix="T", column=2, btn_style="KeypadTriple.TButton")
        self._build_special_group(column=3)

    def _build_segment_group(
        self, title: str, *, prefix: str, column: int, btn_style: str
    ) -> None:
        group = ttk.LabelFrame(self, text=title, style="Card.TLabelframe", padding=4)
        group.grid(row=0, column=column, sticky="nsew", padx=(0, 6))
        for col in range(5):
            group.columnconfigure(col, weight=1)

        for number in range(1, 21):
            row = (number - 1) // 5
            col = (number - 1) % 5
            token = f"{prefix}{number}"
            btn = ttk.Button(
                group,
                text=token,
                width=4,
                style=btn_style,
                command=lambda value=token: self._on_dart_click(value),
            )
            btn.grid(row=row, column=col, sticky="ew", padx=1, pady=1)
            self._buttons.append(btn)

    def _build_special_group(self, *, column: int) -> None:
        group = ttk.LabelFrame(self, text="Bull / Spezial", style="Card.TLabelframe", padding=4)
        group.grid(row=0, column=column, sticky="ns")
        group.columnconfigure(0, weight=1)

        specials = (
            ("Bull (25)", "25", "KeypadSpecial.TButton"),
            ("Bullseye (50)", "DB", "KeypadSpecial.TButton"),
            ("Miss (0)", "Miss", "KeypadMiss.TButton"),
        )
        for row, (label, token, btn_style) in enumerate(specials):
            btn = ttk.Button(
                group,
                text=label,
                width=13,
                style=btn_style,
                command=lambda value=token: self._on_dart_click(value),
            )
            btn.grid(row=row, column=0, sticky="ew", padx=1, pady=1)
            self._buttons.append(btn)

        back_btn = ttk.Button(
            group,
            text="⌫ Letzter Dart",
            width=13,
            style="Danger.TButton",
            command=self._on_backspace,
        )
        back_btn.grid(row=3, column=0, sticky="ew", padx=1, pady=1)
        self._buttons.append(back_btn)

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable all keypad buttons."""
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in self._buttons:
            btn.configure(state=state)
