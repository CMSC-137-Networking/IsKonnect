# Things the user does: join, chat, leave, log out, quit.

from __future__ import annotations

from ....protocol import MAX_TEXT_CHARS
from ..resources.helpers import room_label

class ActionsMixin:
    # Mixed into ChatWindow.

    def join_room(self, room: str) -> None:
        # Ask the server to join a room (ignored if logged out or already in it).
        if not self.logged_in or room == self.current_room:
            return
        if self._send({"type": "join", "room": room}):
            self.status.set(f"Joining {room}...")

    def send_chat(self) -> None:
        # Send the typed message if it is non-empty, within the limit and a room is joined.
        text = self.message.get().strip()
        if self.message_placeholder_active or not text or self.current_room is None:
            return
        if len(text) > MAX_TEXT_CHARS:
            self.status.set(
                f"Message too long ({len(text)}/{MAX_TEXT_CHARS} characters). Please shorten it.")
            return
        if self._send({"type": "chat", "text": text}):
            self.message.set("")

    def leave_room(self) -> None:
        # Confirm, leave the room and return to room selection.
        if self.current_room is None:
            return
        room = self.current_room
        if not self._confirm_dialog(
            title="Leave room",
            heading=f"Leave {room_label(room)}?",
            message="You will exit this room and return to room selection.",
            confirm_text="Leave room",
            confirm_kind="yellow"):
            return
        if self._send({"type": "leave"}):
            self.current_room = None
            self._highlight_current_room()
            self.status.set(f"You left {room_label(room)}. Choose another room.")
            self._set_room_header(None)
            self.room_desc.set("")
            self._update_users([])
            self._set_chat_enabled(False)
            self._show_screen("rooms")
            self._send({"type": "rooms"})

    def logout(self) -> None:
        # Confirm, send quit and return to the connect screen.
        if not self.connected:
            return
        if not self._confirm_dialog(
            title="Log out",
            heading="Log out of IsKonnect?",
            message="You will disconnect from the server and return to the login screen.",
            confirm_text="Log out",
            confirm_kind="yellow"):
            return
        self._send({"type": "quit"})
        self._disconnect("")
        self.status.set("You have been logged out.")

    def close(self) -> None:
        # Window close button: confirm if logged in, quit cleanly and destroy the window.
        if self.logged_in and not self._confirm_dialog(
            title="Quit IsKonnect",
            heading="Log out and close IsKonnect?",
            message="Your current chat session will end.",
            confirm_text="Quit",
            confirm_kind="yellow"):
            return
        if self.conn.is_open:
            self._send({"type": "quit"})
            self.conn.close()
        self.root.destroy()
