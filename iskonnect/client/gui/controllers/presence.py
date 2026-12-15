"""Keeps room counts, headers, online users and their colours up to date."""

# Lets type hints such as 'str | None' work on older Python versions.
from __future__ import annotations

# tkinter, for drawing the labels in the room list and the user list.
import tkinter as tk

# room_label and user_color are small helpers from the resources folder.
from ..resources.helpers import room_label, user_color
# Colours and fonts from the theme. Importing names one by one shows exactly what is used.
from ..resources.theme import (
    FONT,
    INPUT_BG,
    # 'Presence' means 'who is here'. This mixin keeps the room counts, the user list and the
    # colours in step with what the server has told us.
    JOINED_ROOM_BG,
    JOINED_ROOM_FG,
    ROOM_TITLE_COLORS,
    TEXT,
)


class PresenceMixin:
    """Mixed into ChatWindow."""

    # The server sends each room as {'name': ..., 'count': ...}. Split those into two easy-to-use forms.
    def _update_rooms(self, rooms: list[dict]) -> None:
        """Store the room names and counts from the server and redraw."""
        # A list of room names, in order: ['Gaming Hub', 'Music Lounge', 'Book Corner'].
        self.room_names = [room["name"] for room in rooms]
        # A dictionary from room name to member count, for quick look-ups.
        self.room_counts = {room["name"]: room["count"] for room in rooms}
        # Redraw everything that shows room information.
        self._refresh_room_views()

    # Update the title above the chat. None means 'no room'.
    def _set_room_header(self, room: str | None) -> None:
        """Show the room title in its colour, or the placeholder when in no room."""
        # No room: show the default prompt in the normal text colour.
        if room is None:
            self.room_title.set("Choose a room to start chatting.")
            color = TEXT
        else:
            # Use the room's nicer label, and its own colour from the theme.
            self.room_title.set(room_label(room))
            color = ROOM_TITLE_COLORS.get(room, TEXT)
        # The title label only exists after the chat screen is built. Check it before changing it.
        if self.room_title_label is not None:
            self.room_title_label.configure(fg=color)

    # Rebuild the room list from scratch. This is simpler than trying to update each row.
    def _refresh_room_views(self) -> None:
        """Rebuild the sidebar room list and, if visible, the room cards."""
        # Delete the old row widgets first, or they would stay on screen.
        # remove the old sidebar rows before rebuilding
        # Remove the old row widgets from the list.
        for item in self.room_list_items:
            # Forget the old row objects as well.
            item.destroy()
        # Create one clickable label per room.
        self.room_list_items.clear()
        for name in self.room_names:
            # Each row shows the room name and the number of people in brackets, for example '(3)'.
            item = tk.Label(
                self.rooms_list, text=f"  {room_label(name)}  ({self.room_counts.get(name, 0)})",
                bg=INPUT_BG, fg=TEXT, anchor="w", font=(FONT, 10), padx=8, pady=8,
                cursor="hand2")
            item.pack(fill="x", pady=(0, 4))
            # clicking a row joins that room
            item.bind("<ButtonRelease-1>", lambda event, room=name: self.join_room(room))
            # Remember the row so it can be highlighted later.
            self.room_list_items.append(item)
        # Mark the current room as highlighted.
        self._highlight_current_room()
        # If the room cards are visible too, update them.
        if self.current_screen == "rooms":
            self._render_room_cards()

    # Called when one room's count changes, for example when someone joins.
    def _update_room_count(self, room: str, count: int) -> None:
        # Only change rooms we know about.
        """Change one room's member count and redraw."""
        if room in self.room_counts:
            # Store the new count, then redraw the room list.
            self.room_counts[room] = count
            self._refresh_room_views()

    # Give the joined room a special background and text colour, and the others the normal ones.
    def _highlight_current_room(self) -> None:
        """Highlight the joined room in the sidebar."""
        # zip() pairs each room name with its row label. The two lists are kept in the same order.
        # rows are in the same order as room_names
        for room, item in zip(self.room_names, self.room_list_items):
            # True for the room the user is in, otherwise False.
            active = room == self.current_room
            # Choose the background colour: highlighted or normal.
            item.configure(
                # 'a if condition else b' is a short way of writing an if/else choice.
                background=JOINED_ROOM_BG if active else INPUT_BG,
                foreground=JOINED_ROOM_FG if active else TEXT)

    # Show the online users, each in their own colour.
    def _update_users(self, users: list[str]) -> None:
        """Fill the online list with each name in its colour."""
        # Keep the set of online users. A set makes checking membership fast.
        self.room_usernames = set(users)
        # The heading shows the count, for example 'ONLINE · 4'.
        self.users_title.set(f"ONLINE · {len(users)}")
        # Colours depend on the user list, so recompute them first.
        self._refresh_user_colors()
        # Clear the old list before adding the new rows.
        self.users_list.delete(0, tk.END)
        # one row per online user, in that user's colour
        for index, username in enumerate(users):
            # Each row starts with a dot symbol and the name.
            self.users_list.insert(tk.END, f"  ● {username}")
            # Give this row the colour that was assigned to this user.
            self.users_list.itemconfig(index, foreground=self.user_colors[username])

    # Give every user a colour. Logged-in users are handled first, so they get the best colours.
    def _refresh_user_colors(self) -> None:
        """Assign distinct colours, online users first, and redraw the chat."""
        # sorted input keeps colour assignment stable
        # Users who are online right now.
        active = sorted(self.room_usernames, key=str.casefold)
        # Users seen earlier in the chat who have since left. 'a - b' keeps names in a but not in b.
        historical = sorted(self.chat_usernames - self.room_usernames, key=str.casefold)
        # Start again with an empty colour table.
        self.user_colors = {}
        # 'used' remembers the colours already given out, so no two people share one.
        used: set[str] = set()
        # Online users first, then the historical ones.
        for name in active + historical:
            # user_color picks a colour for this name that is not in 'used'.
            color = user_color(name, used)
            # Mark the colour as taken.
            used.add(color)
            # Save the name and its colour.
            self.user_colors[name] = color
        # If the chat screen exists, redraw it so the names take their new colours.
        if hasattr(self, "chat_view"):
            self.chat_view.refresh()

    # Called when a message arrives from someone we have not seen in this session.
    def _note_user(self, name: str) -> None:
        """Give a colour to a sender not seen before."""
        # Only add and redraw if this is a new name.
        if name not in self.chat_usernames:
            # Remember the name.
            self.chat_usernames.add(name)
            # A new sender needs a colour, so recompute the colours.
            self._refresh_user_colors()
