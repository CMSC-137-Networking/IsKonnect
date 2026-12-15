# Screen 1: connect to a server.

from __future__ import annotations

import tkinter as tk

from ..resources.theme import BORDER
from ..components.widgets import RoundedButton, RoundedFrame
from ._host import ScreenHost

class ConnectScreenMixin:
    # Mixed into ChatWindow.

    def _build_connect_screen(self: ScreenHost, parent: tk.Frame) -> None:
        # Server IP, port, username and Connect button.
        self._top_bar(parent)
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True)
        card = RoundedFrame(body, fill=self.card, outline=BORDER, bg=self.bg, radius=16,
                            pad=(28, 24), width=440, height=360)
        card.place(relx=0.5, rely=0.45, anchor="center")
        ci = card.inner
        self._label(ci, "Connect to server", size=18, bold=True).pack(anchor="w")
        self._label(ci, "Enter the server details and pick a unique username.",
                    muted=True, size=9).pack(anchor="w", pady=(2, 14))
        row = tk.Frame(ci, bg=self.card)
        row.pack(fill="x")
        row.columnconfigure(0, weight=2)
        row.columnconfigure(1, weight=1)
        host_box, self.host_entry = self._labeled_entry(row, "Server IP", self.host)
        host_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        port_box, self.port_entry = self._labeled_entry(row, "Port", self.port)
        port_box.grid(row=0, column=1, sticky="ew")
        user_box, self.username_entry = self._labeled_entry(ci, "Username", self.username)
        user_box.pack(fill="x", pady=(14, 0))
        self.username_entry.bind(
            "<Return>",
            lambda event: self.connect() if event.widget is self.username_entry else None)
        self._status_row(ci, self.card, wrap=340).pack(anchor="w", pady=(14, 10))
        self.connect_button = RoundedButton(ci, text="Connect", command=self.connect,
                                            bg=self.card, kind="green", height=42)
        self.connect_button.pack(fill="x")
