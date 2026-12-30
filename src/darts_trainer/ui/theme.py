"""Centralized dark theme palette and ttk style configuration for DartsTrainer."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Surface hierarchy (Elevation)
BG_APP = "#0f172a"        # Global window & tab background
BG_CARD = "#1e293b"       # Elevated block / card background
BG_SUBTLE = "#263347"     # Subtle elevated surface (table headers, active tabs)
BG_INPUT = "#0b1120"      # Recessed input fields, tables, and chart canvases
BG_DISABLED = "#162032"   # Disabled controls

# Borders
BORDER = "#334155"
BORDER_INPUT = "#475569"
BORDER_FOCUS = "#38bdf8"

# Typography
FG_PRIMARY = "#f1f5f9"
FG_SECONDARY = "#cbd5e1"
FG_MUTED = "#94a3b8"
FG_DISABLED = "#64748b"

# Semantic / Accent colors
ACCENT_PRIMARY = "#2563eb"
ACCENT_PRIMARY_HOVER = "#3b82f6"
ACCENT_PRIMARY_PRESSED = "#1d4ed8"
FG_ACCENT = "#60a5fa"
FG_AVERAGE = "#e879f9"    # Purple-pink accent for averages
FG_INFO = "#38bdf8"
FG_ERROR = "#f87171"

# Secondary button
BTN_BG = "#334155"
BTN_HOVER = "#475569"
BTN_PRESSED = "#1e293b"

# Danger / Undo / Delete button
DANGER_BG = "#7f1d1d"
DANGER_HOVER = "#991b1b"
DANGER_PRESSED = "#450a0a"
DANGER_BORDER = "#b91c1c"
DANGER_FG = "#fecaca"

# Keypad semantic accents
KEYPAD_DOUBLE_BG = "#1b3a34"
KEYPAD_DOUBLE_HOVER = "#234e46"
KEYPAD_DOUBLE_FG = "#6ee7b7"
KEYPAD_DOUBLE_BORDER = "#059669"

KEYPAD_TRIPLE_BG = "#3b2a1a"
KEYPAD_TRIPLE_HOVER = "#4f3822"
KEYPAD_TRIPLE_FG = "#fcd34d"
KEYPAD_TRIPLE_BORDER = "#d97706"

KEYPAD_SPECIAL_BG = "#1e3a5f"
KEYPAD_SPECIAL_HOVER = "#274c7c"
KEYPAD_SPECIAL_FG = "#7dd3fc"
KEYPAD_SPECIAL_BORDER = "#0284c7"

KEYPAD_MISS_BG = "#273244"
KEYPAD_MISS_HOVER = "#334155"


def apply_dark_theme(root: tk.Tk) -> None:
    """Configure the application-wide modern dark ttk theme."""
    root.configure(bg=BG_APP)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # Base containers & labels (on global BG_APP)
    style.configure("TFrame", background=BG_APP)
    style.configure("TLabel", background=BG_APP, foreground=FG_PRIMARY)
    style.configure("Muted.TLabel", background=BG_APP, foreground=FG_MUTED)
    style.configure(
        "Status.TLabel",
        background=BG_INPUT,
        foreground=FG_MUTED,
        bordercolor=BORDER,
    )

    # Elevated block / card containers
    style.configure(
        "Card.TLabelframe",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        borderwidth=1,
        relief="solid",
    )
    style.configure(
        "Card.TLabelframe.Label",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        font=("TkDefaultFont", 9, "bold"),
    )
    style.configure(
        "TLabelFrame",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        borderwidth=1,
        relief="solid",
    )
    style.configure(
        "TLabelFrame.Label",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        font=("TkDefaultFont", 9, "bold"),
    )

    style.configure("Card.TFrame", background=BG_CARD)
    style.configure("Card.TLabel", background=BG_CARD, foreground=FG_PRIMARY)
    style.configure("CardMuted.TLabel", background=BG_CARD, foreground=FG_MUTED)
    style.configure("CardAccent.TLabel", background=BG_CARD, foreground=FG_ACCENT)
    style.configure("CardAverage.TLabel", background=BG_CARD, foreground=FG_AVERAGE)
    style.configure("CardInfo.TLabel", background=BG_CARD, foreground=FG_INFO)
    style.configure("CardError.TLabel", background=BG_CARD, foreground=FG_ERROR)

    style.configure(
        "Card.TCheckbutton",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        indicatorbackground=BG_INPUT,
        indicatorforeground=FG_PRIMARY,
        bordercolor=BORDER_INPUT,
    )
    style.map(
        "Card.TCheckbutton",
        background=[("active", BG_CARD)],
        foreground=[("disabled", FG_DISABLED)],
        indicatorbackground=[("selected", ACCENT_PRIMARY), ("active", BG_SUBTLE)],
    )
    style.configure(
        "TCheckbutton",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        indicatorbackground=BG_INPUT,
        indicatorforeground=FG_PRIMARY,
    )
    style.map(
        "TCheckbutton",
        background=[("active", BG_CARD)],
        foreground=[("disabled", FG_DISABLED)],
        indicatorbackground=[("selected", ACCENT_PRIMARY)],
    )

    style.configure("TSeparator", background=BORDER)

    # Notebook & Tabs
    style.configure(
        "TNotebook",
        background=BG_APP,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        tabmargins=[2, 4, 2, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=BG_CARD,
        foreground=FG_MUTED,
        bordercolor=BORDER,
        lightcolor=BORDER,
        padding=[12, 6],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_SUBTLE), ("active", BG_SUBTLE)],
        foreground=[("selected", FG_PRIMARY), ("active", FG_PRIMARY)],
    )

    # Recessed Input Fields (Entry & Combobox)
    style.configure(
        "TEntry",
        fieldbackground=BG_INPUT,
        foreground=FG_PRIMARY,
        insertcolor=FG_INFO,
        bordercolor=BORDER_INPUT,
        lightcolor=BORDER_INPUT,
        darkcolor=BORDER_INPUT,
        padding=(6, 4),
    )
    style.map(
        "TEntry",
        fieldbackground=[("disabled", BG_DISABLED), ("readonly", BG_DISABLED)],
        foreground=[("disabled", FG_DISABLED)],
        bordercolor=[("focus", BORDER_FOCUS), ("disabled", BORDER)],
        lightcolor=[("focus", BORDER_FOCUS)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=BG_INPUT,
        background=BTN_BG,
        foreground=FG_PRIMARY,
        bordercolor=BORDER_INPUT,
        lightcolor=BORDER_INPUT,
        darkcolor=BORDER_INPUT,
        arrowcolor=FG_PRIMARY,
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", BG_INPUT), ("disabled", BG_DISABLED)],
        foreground=[("readonly", FG_PRIMARY), ("disabled", FG_DISABLED)],
        background=[("readonly", BTN_BG), ("active", BTN_HOVER), ("disabled", BG_DISABLED)],
        bordercolor=[("focus", BORDER_FOCUS), ("disabled", BORDER)],
    )

    # Buttons
    _configure_button_style(
        style,
        "TButton",
        bg=BTN_BG,
        hover=BTN_HOVER,
        pressed=BTN_PRESSED,
        fg=FG_PRIMARY,
        border=BORDER_INPUT,
    )
    _configure_button_style(
        style,
        "Primary.TButton",
        bg=ACCENT_PRIMARY,
        hover=ACCENT_PRIMARY_HOVER,
        pressed=ACCENT_PRIMARY_PRESSED,
        fg="#ffffff",
        border=ACCENT_PRIMARY_HOVER,
    )
    _configure_button_style(
        style,
        "Danger.TButton",
        bg=DANGER_BG,
        hover=DANGER_HOVER,
        pressed=DANGER_PRESSED,
        fg=DANGER_FG,
        border=DANGER_BORDER,
    )
    _configure_button_style(
        style,
        "Keypad.TButton",
        bg=BTN_BG,
        hover=BTN_HOVER,
        pressed=BTN_PRESSED,
        fg=FG_PRIMARY,
        border=BORDER_INPUT,
        padding=(4, 4),
    )
    _configure_button_style(
        style,
        "KeypadDouble.TButton",
        bg=KEYPAD_DOUBLE_BG,
        hover=KEYPAD_DOUBLE_HOVER,
        pressed=BTN_PRESSED,
        fg=KEYPAD_DOUBLE_FG,
        border=KEYPAD_DOUBLE_BORDER,
        padding=(4, 4),
    )
    _configure_button_style(
        style,
        "KeypadTriple.TButton",
        bg=KEYPAD_TRIPLE_BG,
        hover=KEYPAD_TRIPLE_HOVER,
        pressed=BTN_PRESSED,
        fg=KEYPAD_TRIPLE_FG,
        border=KEYPAD_TRIPLE_BORDER,
        padding=(4, 4),
    )
    _configure_button_style(
        style,
        "KeypadSpecial.TButton",
        bg=KEYPAD_SPECIAL_BG,
        hover=KEYPAD_SPECIAL_HOVER,
        pressed=BTN_PRESSED,
        fg=KEYPAD_SPECIAL_FG,
        border=KEYPAD_SPECIAL_BORDER,
        padding=(4, 4),
    )
    _configure_button_style(
        style,
        "KeypadMiss.TButton",
        bg=KEYPAD_MISS_BG,
        hover=KEYPAD_MISS_HOVER,
        pressed=BTN_PRESSED,
        fg=FG_MUTED,
        border=BORDER,
        padding=(4, 4),
    )

    # Treeview
    style.configure(
        "Treeview",
        background=BG_INPUT,
        foreground=FG_PRIMARY,
        fieldbackground=BG_INPUT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        rowheight=24,
    )
    style.map(
        "Treeview",
        background=[("selected", ACCENT_PRIMARY)],
        foreground=[("selected", "#ffffff")],
    )
    style.configure(
        "Treeview.Heading",
        background=BG_SUBTLE,
        foreground=FG_PRIMARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        font=("TkDefaultFont", 9, "bold"),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", BTN_BG)],
    )

    # Scrollbars
    for orientation in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(
            orientation,
            background=BTN_BG,
            troughcolor=BG_INPUT,
            bordercolor=BORDER,
            arrowcolor=FG_SECONDARY,
        )
        style.map(
            orientation,
            background=[("active", BTN_HOVER)],
        )


def _configure_button_style(
    style: ttk.Style,
    name: str,
    *,
    bg: str,
    hover: str,
    pressed: str,
    fg: str,
    border: str,
    padding: tuple[int, int] = (10, 5),
) -> None:
    """Configure a button style with consistent hover, pressed, and disabled states."""
    style.configure(
        name,
        background=bg,
        foreground=fg,
        bordercolor=border,
        lightcolor=border,
        darkcolor=border,
        padding=padding,
    )
    style.map(
        name,
        background=[("disabled", BG_DISABLED), ("pressed", pressed), ("active", hover)],
        foreground=[("disabled", FG_DISABLED)],
        bordercolor=[("disabled", BORDER), ("focus", BORDER_FOCUS)],
    )
