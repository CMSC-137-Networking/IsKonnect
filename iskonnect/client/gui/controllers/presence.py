# Keeps room counts, headers, online users and their colours up to date.

from __future__ import annotations

import tkinter as tk

from ..resources.helpers import room_label, user_color
from ..resources.theme import (
    FONT,
    INPUT_BG,
    JOINED_ROOM_BG,
    JOINED_ROOM_FG,
    ROOM_TITLE_COLORS,
    TEXT,
)

class PresenceMixin:
    # Mixed into ChatWindow.

    def _update_rooms(self, rooms: list[dict]) -> None:
        # Store the room names and counts from the server and redraw.
        self.room_names = [room["name"] for room in rooms]
        self.room_counts = {room["name"]: room["count"] for room in rooms}
        self._refresh_room_views()

    def _set_room_header(self, room: str | None) -> None:
        # Show the room title in its colour, or the placeholder when in no room.
        if room is None:
            self.room_title.set("Choose a room to start chatting.")
            color = TEXT
        else:
            self.room_title.set(room_label(room))
            color = ROOM_TITLE_COLORS.get(room, TEXT)
        if self.room_title_label is not None:
            self.room_title_label.configure(fg=color)

    def _refresh_room_views(self) -> None:
        # Rebuild the sidebar room list and, if visible, the room cards.
        for item in self.room_list_items:
            item.destroy()
        self.room_list_items.clear()
        for name in self.room_names:
            item = tk.Label(
                self.rooms_list, text=f"  {room_label(name)}  ({self.room_counts.get(name, 0)})",
                bg=INPUT_BG, fg=TEXT, anchor="w", font=(FONT, 10), padx=8, pady=8,
                cursor="hand2")
            item.pack(fill="x", pady=(0, 4))
            item.bind("<ButtonRelease-1>", lambda event, room=name: self.join_room(room))
            self.room_list_items.append(item)
        self._highlight_current_room()
        if self.current_screen == "rooms":
            self._render_room_cards()

    def _update_room_count(self, room: str, count: int) -> None:
        # Change one room's member count and redraw.
        if room in self.room_counts:
            self.room_counts[room] = count
            self._refresh_room_views()

    def _highlight_current_room(self) -> None:
        # Highlight the joined room in the sidebar.
        for room, item in zip(self.room_names, self.room_list_items):
            active = room == self.current_room
            item.configure(
                background=JOINED_ROOM_BG if active else INPUT_BG,
                foreground=JOINED_ROOM_FG if active else TEXT)

    def _update_users(self, users: list[str]) -> None:
        # Fill the online list with each name in its colour.
        self.room_usernames = set(users)
        self.users_title.set(f"ONLINE · {len(users)}")
        self._refresh_user_colors()
        self.users_list.delete(0, tk.END)
        for index, username in enumerate(users):
            self.users_list.insert(tk.END, f"  ● {username}")
            self.users_list.itemconfig(index, foreground=self.user_colors[username])

    def _refresh_user_colors(self) -> None:
        # Assign distinct colours, online users first, and redraw the chat.
        active = sorted(self.room_usernames, key=str.casefold)
        historical = sorted(self.chat_usernames - self.room_usernames, key=str.casefold)
        self.user_colors = {}
        used: set[str] = set()
        for name in active + historical:
            color = user_color(name, used)
            used.add(color)
            self.user_colors[name] = color
        if hasattr(self, "chat_view"):
            self.chat_view.refresh()

    def _note_user(self, name: str) -> None:
        # Give a colour to a sender not seen before.
        if name not in self.chat_usernames:
            self.chat_usernames.add(name)
            self._refresh_user_colors()
