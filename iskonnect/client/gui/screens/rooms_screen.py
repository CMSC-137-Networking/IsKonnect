# Screen 2: room selection.

from __future__ import annotations

import tkinter as tk

from ..components.artwork import RoomBanner, draw_room_image
from ..resources.helpers import room_label
from ..resources.theme import (
    FONT,
    GREEN,
    ROOM_BUTTON_KINDS,
    ROOM_CARD,
    ROOM_CARD_BORDER,
    ROOM_CARD_RADIUS,
    ROOM_CARD_TEXT,
    ROOM_INFO,
    TEXT,
)
from ..components.widgets import RoundedButton, RoundedFrame
from ._host import ScreenHost

class RoomsScreenMixin:
    # Mixed into ChatWindow.

    def _build_rooms_screen(self: ScreenHost, parent: tk.Frame) -> None:
        # Heading, Log out button and the container for room cards.
        bar = self._top_bar(parent)
        self.logout_button_rooms = RoundedButton(
            bar, text="Log out", command=self.logout,
            bg=self.card, kind="ghost", width=100, height=32)
        self.logout_button_rooms.pack(side="right", padx=(8, 0))
        self._status_row(bar, self.card, wrap=420).pack(side="right")
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True, padx=24, pady=(10, 24))
        self._label(body, "Choose a hobby room", size=18, bold=True, bg=self.bg).pack(anchor="w")
        self._label(body, "Messages are visible only to members of the room you join.",
                    muted=True, size=9, bg=self.bg).pack(anchor="w", pady=(2, 14))
        self.room_cards = tk.Frame(body, bg=self.bg)
        self.room_cards.pack(fill="both", expand=True)
        self.room_cards.rowconfigure(0, weight=1)

    def _render_room_cards(self: ScreenHost) -> None:
        # Redraw one card per room: banner, description, online count, Join button.
        for child in self.room_cards.winfo_children():
            child.destroy()
        for index, name in enumerate(self.room_names):
            self.room_cards.columnconfigure(index, weight=1, uniform="room")
            card = RoundedFrame(self.room_cards, fill=ROOM_CARD, outline=ROOM_CARD_BORDER,
                                bg=self.bg, radius=ROOM_CARD_RADIUS, pad=(3, 3))
            card.grid(row=0, column=index, sticky="nsew", padx=8)
            ci = card.inner
            banner = RoomBanner(ci, height=110, bg=ROOM_CARD,
                                highlightthickness=0, bd=0)
            banner.pack(fill="x")
            banner.bind("<Configure>", lambda e, c=banner, n=name:
                        draw_room_image(
                            c, self.room_art.get(n), e.width, e.height,
                            ROOM_CARD_RADIUS - 3))
            body = tk.Frame(ci, bg=ROOM_CARD)
            body.pack(fill="both", expand=True, padx=14, pady=14)
            tk.Label(body, text=room_label(name), bg=ROOM_CARD, fg=TEXT, anchor="w",
                     font=(FONT, 14, "bold")).pack(anchor="w")
            tk.Label(body, text=ROOM_INFO.get(name, ""), bg=ROOM_CARD, fg=ROOM_CARD_TEXT,
                     font=(FONT, 10), wraplength=190, justify="left", anchor="nw").pack(
                         fill="x", pady=(8, 0))
            RoundedButton(
                body, text=f"Join {room_label(name)}", command=lambda n=name: self.join_room(n),
                bg=ROOM_CARD, kind=ROOM_BUTTON_KINDS.get(name, "green"), height=40
            ).pack(side="bottom", fill="x")
            tk.Label(body, text=f"● {self.room_counts.get(name, 0)} online", bg=ROOM_CARD,
                     fg=GREEN, font=(FONT, 9), anchor="w").pack(
                         side="bottom", anchor="w", pady=(0, 10))
