"""Screen 2: room selection."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for the window widgets.
import tkinter as tk

# RoomBanner is the picture canvas; draw_room_image fits a picture into it.
from ..components.artwork import RoomBanner, draw_room_image
# room_label adds the emoji in front of a room name.
from ..resources.helpers import room_label
# The theme colours, fonts and per-room settings used on this screen.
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
# The rounded card and button, from widgets.py.
from ..components.widgets import RoundedButton, RoundedFrame


# The second screen: the grid of room cards the user chooses from.
class RoomsScreenMixin:
    """Mixed into ChatWindow."""

    # Build the static parts of the rooms screen. The room cards are added later by _render_room_cards.
    def _build_rooms_screen(self, parent: tk.Frame) -> None:
        """Heading, Log out button and the container for room cards."""
        # The title bar, with the Log out button and the status line on its right side.
        bar = self._top_bar(parent)
        # A Log out button on the right side of the title bar.
        self.logout_button_rooms = RoundedButton(
            bar, text="Log out", command=self.logout,
            bg=self.card, kind="ghost", width=100, height=32)
        self.logout_button_rooms.pack(side="right", padx=(8, 0))
        # The status row goes on the right too, so messages like 'Joining...' are visible here.
        self._status_row(bar, self.card, wrap=420).pack(side="right")
        # body holds the heading and the cards, below the title bar.
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True, padx=24, pady=(10, 24))
        # The large heading of the screen.
        self._label(body, "Choose a hobby room", size=18, bold=True, bg=self.bg).pack(anchor="w")
        # A short explanation below the heading.
        self._label(body, "Messages are visible only to members of the room you join.",
                    muted=True, size=9, bg=self.bg).pack(anchor="w", pady=(2, 14))
        # room_cards is a frame that will hold one card per room.
        self.room_cards = tk.Frame(body, bg=self.bg)
        self.room_cards.pack(fill="both", expand=True)
        # Give the first row a weight so the cards stretch to fill the height.
        self.room_cards.rowconfigure(0, weight=1)

    # Clears and redraws the room cards. Called whenever the room list or counts change.
    def _render_room_cards(self) -> None:
        """Redraw one card per room: banner, description, online count, Join button."""
        # Destroy the old cards first, so the counts and room list stay current.
        # clear old cards so counts are current
        for child in self.room_cards.winfo_children():
            child.destroy()
        # Each room gets its own column. uniform='room' makes all the columns the same width.
        # one equal-width column per room
        for index, name in enumerate(self.room_names):
            # Make column 'index' stretch equally with the other room columns.
            self.room_cards.columnconfigure(index, weight=1, uniform="room")
            # One rounded card per room.
            card = RoundedFrame(self.room_cards, fill=ROOM_CARD, outline=ROOM_CARD_BORDER,
                                bg=self.bg, radius=ROOM_CARD_RADIUS, pad=(3, 3))
            # Put the card in row 0 of its column, stretching in all directions ('nsew'), with 8 pixels on each side.
            card.grid(row=0, column=index, sticky="nsew", padx=8)
            # ci is the inside of the card.
            ci = card.inner
            # The room picture, 110 pixels tall, that fills the top of the card.
            banner = RoomBanner(ci, height=110, bg=ROOM_CARD,
                                highlightthickness=0, bd=0)
            # The banner is stretched across the card's full width.
            banner.pack(fill="x")
            # Redraw the picture whenever the banner changes size. The 'n=name' default captures the current room name.
            # redraw the image whenever the banner is resized
            banner.bind("<Configure>", lambda e, c=banner, n=name:
                        draw_room_image(
                            c, self.room_art.get(n), e.width, e.height,
                            # The radius is slightly smaller than the card's so the picture sits neatly inside its rounded corners.
                            ROOM_CARD_RADIUS - 3))
            # A frame for the text and the Join button under the picture.
            body = tk.Frame(ci, bg=ROOM_CARD)
            # Space around the text inside the card.
            body.pack(fill="both", expand=True, padx=14, pady=14)
            # The room name in large bold text.
            tk.Label(body, text=room_label(name), bg=ROOM_CARD, fg=TEXT, anchor="w",
                     font=(FONT, 14, "bold")).pack(anchor="w")
            # The room's description, wrapped at 190 pixels so it stays inside the card.
            tk.Label(body, text=ROOM_INFO.get(name, ""), bg=ROOM_CARD, fg=ROOM_CARD_TEXT,
                     font=(FONT, 10), wraplength=190, justify="left", anchor="nw").pack(
                         fill="x", pady=(8, 0))
            # The Join button. 'lambda n=name' captures this card's room name, so each button joins its own room.
            RoundedButton(
                body, text=f"Join {room_label(name)}", command=lambda n=name: self.join_room(n),
                bg=ROOM_CARD, kind=ROOM_BUTTON_KINDS.get(name, "green"), height=40
            # Place the button at the bottom of the card, stretched across it.
            ).pack(side="bottom", fill="x")
            # The online count, for example '● 3 online', placed just above the button.
            tk.Label(body, text=f"● {self.room_counts.get(name, 0)} online", bg=ROOM_CARD,
                     fg=GREEN, font=(FONT, 9), anchor="w").pack(
                         # side='bottom' places it at the bottom of the card, above the button.
                         side="bottom", anchor="w", pady=(0, 10))
