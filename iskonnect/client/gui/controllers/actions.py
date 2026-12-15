"""Things the user does: join, chat, leave, log out, quit."""

from __future__ import annotations

# MAX_TEXT_CHARS is the same message length limit the server enforces.
from ....protocol import MAX_TEXT_CHARS
# room_label turns an internal room name into the text shown on screen.
from ..resources.helpers import room_label


# 'Actions' are what the user does with buttons and keys. Each method here is a handler
# that a button or key calls. They only send requests; the server's answer is handled in events.py.
class ActionsMixin:
    """Mixed into ChatWindow."""

    # Ask to join a room. The server replies with a 'joined' message, which is handled elsewhere.
    def join_room(self, room: str) -> None:
        """Ask the server to join a room (ignored if logged out or already in it)."""
        # Joining while logged out, or joining the room we are already in, makes no sense.
        # nothing to do when logged out or already there
        if not self.logged_in or room == self.current_room:
            return
        # self._send returns True only if the bytes were sent. Only then do we show 'Joining...'.
        if self._send({"type": "join", "room": room}):
            self.status.set(f"Joining {room}...")

    # Called when the user presses Enter or the Send button.
    def send_chat(self) -> None:
        """Send the typed message if it is non-empty, within the limit and a room is joined."""
        # .strip() removes spaces at both ends, so a message of only spaces counts as empty.
        text = self.message.get().strip()
        # A placeholder is the grey hint text in an empty box. It is not a real message, so we
        # check for it before sending.
        # never send the hint text or an empty message
        if self.message_placeholder_active or not text or self.current_room is None:
            return
        # Check the length here as well as on the server, so the user gets quick feedback.
        if len(text) > MAX_TEXT_CHARS:
            self.status.set(
                # An f-string builds the text, filling in the actual length and the limit.
                f"Message too long ({len(text)}/{MAX_TEXT_CHARS} characters). Please shorten it.")
            return
        # Only clear the box if the message really left. Otherwise the user keeps their text.
        if self._send({"type": "chat", "text": text}):
            self.message.set("")

    # Called when the user clicks 'Leave room'. Asks first, because leaving is easy to do by accident.
    def leave_room(self) -> None:
        """Confirm, leave the room and return to room selection."""
        # Not in a room, so there is nothing to leave.
        if self.current_room is None:
            return
        # Remember the name first, because the room is cleared below and we still want to show it.
        room = self.current_room
        # _confirm_dialog shows a popup and waits for the user to click Yes or No.
        if not self._confirm_dialog(
            title="Leave room",
            heading=f"Leave {room_label(room)}?",
            message="You will exit this room and return to room selection.",
            confirm_text="Leave room",
            confirm_kind="yellow"):
            # The user chose Cancel (or closed the popup), so stop here.
            return
        # Only change the screen after the server has been told. If sending failed, nothing changes.
        # update the screen only if the request was sent
        if self._send({"type": "leave"}):
            self.current_room = None
            # Update the sidebar so the old room is no longer highlighted.
            self._highlight_current_room()
            self.status.set(f"You left {room_label(room)}. Choose another room.")
            # Clear the room header and description, because we are not in a room any more.
            self._set_room_header(None)
            self.room_desc.set("")
            # No users are shown while we are outside a room.
            self._update_users([])
            # Disable the chat box while we are outside a room.
            self._set_chat_enabled(False)
            # Show the room selection screen.
            self._show_screen("rooms")
            # Ask the server for fresh room counts, because they may have changed.
            self._send({"type": "rooms"})

    def logout(self) -> None:
        # Called when the user clicks 'Log out'. Like leaving, it asks first.
        """Confirm, send quit and return to the connect screen."""
        # Logging out only makes sense when connected.
        if not self.connected:
            return
        if not self._confirm_dialog(
            title="Log out",
            heading="Log out of IsKonnect?",
            message="You will disconnect from the server and return to the login screen.",
            confirm_text="Log out",
            confirm_kind="yellow"):
            return
        # Tell the server politely that we are quitting. The server then frees our name at once.
        # tell the server so it frees the username at once
        # Close the connection and reset the screen (the _disconnect method is in session.py).
        self._send({"type": "quit"})
        self._disconnect("")                      #close socket and reset UI
        self.status.set("You have been logged out.")

    def close(self) -> None:
        # Called when the user clicks the window's X button (see app.py).
        """Window close button: confirm if logged in, quit cleanly and destroy the window."""
        # If logged in, ask first. 'and not' means: only show the popup when the user is logged in,
        # and stop if they press Cancel.
        if self.logged_in and not self._confirm_dialog(
            title="Quit IsKonnect",
            heading="Log out and close IsKonnect?",
            message="Your current chat session will end.",
            confirm_text="Quit",
            confirm_kind="yellow"):
            return
        # Tell the server we are leaving, then close the socket.
        if self.conn.is_open:
            # Say goodbye to the server first (only if the socket is still open).
            self._send({"type": "quit"})
            # Close the socket and stop its background threads.
            self.conn.close()
        # Finally, close the Tk window. This also ends mainloop(), so the program exits.
        self.root.destroy()
