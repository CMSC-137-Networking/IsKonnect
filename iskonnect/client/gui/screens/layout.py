# Shared styling, building blocks and screen switching.

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..resources.theme import (
    ACCENT,
    ACCENT_TEXT,
    BORDER,
    DIM_TEXT,
    FONT,
    GREEN,
    INPUT_BG,
    MUTED,
    ROOM_SELECTION_BG,
    TEXT,
)
from ..components.widgets import RoundedEntry, RoundedFrame
from ._host import ScreenHost

class LayoutMixin:
    # Mixed into ChatWindow.

    def _setup_styles(self: ScreenHost) -> None:
        # Theme the ttk scrollbar.
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("Vertical.TScrollbar", background=BORDER, troughcolor=INPUT_BG,
                    bordercolor=INPUT_BG, lightcolor=BORDER, darkcolor=BORDER,
                    arrowcolor=MUTED, relief="flat", gripcount=0)
        s.map("Vertical.TScrollbar", background=[("active", ACCENT)])

    def _label(self: ScreenHost, parent: tk.Misc, text: str = "", var: tk.StringVar | None = None,
               muted: bool = False, size: int = 10, bold: bool = False,
               bg: str | None = None) -> tk.Label:
        # Create a left-aligned themed label.
        label = tk.Label(parent, text=text, bg=bg or self.card,
                         fg=MUTED if muted else TEXT, anchor="w",
                         font=(FONT, size, "bold" if bold else "normal"))
        if var is not None:
            label.configure(textvariable=var)
        return label

    def _panel(self: ScreenHost, parent: tk.Misc, *, fill: str | None = None, **kw) -> RoundedFrame:
        # Create a rounded panel on the window background.
        return RoundedFrame(parent, fill=fill if fill is not None else self.card,
                            outline=BORDER, bg=self.bg, **kw)

    def _well(self: ScreenHost, parent: tk.Misc, **kw) -> RoundedFrame:
        # Inset area for lists / chat.
        return RoundedFrame(parent, fill=INPUT_BG, outline=BORDER, bg=self.card,
                            radius=12, pad=(5, 5), **kw)

    def _make_listbox(self: ScreenHost, parent: tk.Misc) -> tk.Listbox:
        # Create a themed listbox (online users).
        return tk.Listbox(
            parent, exportselection=False, bg=INPUT_BG, fg=TEXT, bd=0,
            selectbackground=ROOM_SELECTION_BG, selectforeground=ACCENT_TEXT,
            activestyle="none",
            highlightthickness=0, font=(FONT, 10), disabledforeground=DIM_TEXT,
            relief="flat")

    def _build_ui(self: ScreenHost) -> None:
        # Stack the three screens in one container and show the connect screen.
        self.container = tk.Frame(self.root, bg=self.bg)
        self.container.pack(fill="both", expand=True)
        self.container.rowconfigure(0, weight=1)
        self.container.columnconfigure(0, weight=1)
        for name, build in (("connect", self._build_connect_screen),
                            ("rooms", self._build_rooms_screen),
                            ("chat", self._build_chat_screen)):
            frame = tk.Frame(self.container, bg=self.bg)
            frame.grid(row=0, column=0, sticky="nsew")
            self.screens[name] = frame
            build(frame)
        self.status.trace_add("write", self._update_connection_indicator)
        self._update_connection_indicator()
        self._set_chat_enabled(False)
        self._show_screen("connect")

    def _show_screen(self: ScreenHost, name: str) -> None:
        # Raise one screen to the front.
        self.current_screen = name
        self.screens[name].tkraise()
        if name == "rooms":
            self._render_room_cards()

    def _top_bar(self: ScreenHost, parent: tk.Misc, *, padx: int = 16,
                 pady: tuple[int, int] = (16, 10)) -> tk.Frame:
        # Add the title bar and return its inner frame for buttons.
        bar = self._panel(parent, height=60)
        bar.pack(fill="x", padx=padx, pady=pady)
        self._label(bar.inner, "IsKonnect", size=15, bold=True).pack(side="left", padx=(6, 0))
        self._label(bar.inner, "Hobby chat rooms", muted=True, size=9).pack(
            side="left", padx=(12, 0))
        return bar.inner

    def _status_row(self: ScreenHost, parent: tk.Misc, bg: str, wrap: int = 360) -> tk.Frame:
        # Status dot and text; every screen shares the same status variable.
        row = tk.Frame(parent, bg=bg)
        dot = tk.Label(row, text="●", fg=ACCENT, bg=bg, font=(FONT, 8))
        dot.pack(side="left")
        tk.Label(row, textvariable=self.status, fg=MUTED, bg=bg, anchor="w",
                 font=(FONT, 9), wraplength=wrap, justify="left").pack(side="left", padx=6)
        self.status_dots.append(dot)
        return row

    def _labeled_entry(self: ScreenHost, parent: tk.Misc, caption: str,
                       var: tk.StringVar) -> tuple[tk.Frame, tk.Entry]:
        # Caption above a rounded input; returns the box and the Entry.
        box = tk.Frame(parent, bg=self.card)
        self._label(box, caption, muted=True, size=9).pack(anchor="w", pady=(0, 4))
        entry = RoundedEntry(box, textvariable=var, bg=self.card, height=40)
        entry.pack(fill="x")
        return box, entry.entry

    def _update_connection_indicator(self: ScreenHost, *_args: str) -> None:
        # Green dot while the status begins with "Connected".
        status = self.status.get()
        color = GREEN if status.startswith("Connected") else ACCENT
        for dot in self.status_dots:
            dot.configure(text="●" if status else "", fg=color)
