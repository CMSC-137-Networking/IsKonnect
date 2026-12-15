"""Screen 1: connect to a server."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for the window widgets.
import tkinter as tk

# The border colour from the theme.
from ..resources.theme import BORDER
# Rounded card and button, defined in widgets.py.
from ..components.widgets import RoundedButton, RoundedFrame


# The first screen: where the user types the server address and a username.
class ConnectScreenMixin:
    """Mixed into ChatWindow."""

    # Build everything on the connect screen. parent is the frame created in layout.py.
    def _build_connect_screen(self, parent: tk.Frame) -> None:
        """Server IP, port, username and Connect button."""
        # The title bar at the top of the screen.
        self._top_bar(parent)
        # body fills the space below the title bar.
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True)
        # The main card is 440 by 360 pixels with a rounded border.
        card = RoundedFrame(body, fill=self.card, outline=BORDER, bg=self.bg, radius=16,
                            pad=(28, 24), width=440, height=360)
        # place() puts the card in the middle: relx/rely=0.5 are half the width and height, and
        # anchor='center' means the card's centre is at that point.
        card.place(relx=0.5, rely=0.45, anchor="center")
        # ci is the inside of the card, where the widgets go.
        ci = card.inner
        # Big heading text, then a smaller muted instruction below it.
        self._label(ci, "Connect to server", size=18, bold=True).pack(anchor="w")
        self._label(ci, "Enter the server details and pick a unique username.",
                    muted=True, size=9).pack(anchor="w", pady=(2, 14))
        # A row holds the server IP and the port side by side.
        row = tk.Frame(ci, bg=self.card)
        row.pack(fill="x")
        # Give the IP column twice the weight of the port column, so the IP box is wider.
        row.columnconfigure(0, weight=2)
        row.columnconfigure(1, weight=1)
        # Create the 'Server IP' box. The function returns the box and the Entry; we keep the Entry.
        host_box, self.host_entry = self._labeled_entry(row, "Server IP", self.host)
        # Place the IP box in column 0. padx leaves a gap before the port box.
        host_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        # The same for the port box, in column 1.
        port_box, self.port_entry = self._labeled_entry(row, "Port", self.port)
        port_box.grid(row=0, column=1, sticky="ew")
        # The username box is placed below the row, with extra space above it.
        user_box, self.username_entry = self._labeled_entry(ci, "Username", self.username)
        user_box.pack(fill="x", pady=(14, 0))
        # Pressing Enter in the username box does the same as clicking Connect.
        self.username_entry.bind("<Return>", lambda e: self.connect())
        # The status line sits just above the button.
        self._status_row(ci, self.card, wrap=340).pack(anchor="w", pady=(14, 10))
        # Keep a reference to the button, so the rest of the app can disable or relabel it.
        self.connect_button = RoundedButton(ci, text="Connect", command=self.connect,
                                            # The Connect button calls self.connect (in session.py) when clicked.
                                            bg=self.card, kind="green", height=42)
        # Fill the width of the card.
        self.connect_button.pack(fill="x")
