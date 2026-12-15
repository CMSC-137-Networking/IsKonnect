"""Network event handling."""

# Lets type hints such as 'str | None' work on older Python versions.
from __future__ import annotations

# queue is used only for its 'Empty' exception: get_nowait() raises it when nothing is waiting.
import queue

# describe_disconnect turns a network error into a friendly sentence.
from ..resources.helpers import describe_disconnect
# ROOM_INFO holds the short description shown for each room.
from ..resources.theme import ROOM_INFO


# This class handles what happens when the server talks to us. Like the other mixins,
# it adds methods to ChatWindow.
class EventsMixin:
    """Applies network events on the Tk main thread. Mixed into ChatWindow."""

    def _process_events(self) -> None:
        # The network thread cannot change widgets. Instead, every 100 ms this Tk-thread method
        # checks the events queue (in connection.py) and updates the screen itself.
        """Drain the network queue on the Tk thread, then reschedule in 100 ms. Tkinter is not thread-safe."""
        # handle everything waiting, without blocking the interface
        # 'while True' repeats until we break out. Each pass handles one event.
        while True:
            # get_nowait() takes an event if there is one, and raises queue.Empty if not.
            try:
                # Each event is a pair: (kind, payload). For example ('message', {...}).
                event, payload = self.conn.events.get_nowait()
            # The queue is empty: nothing more to do for now.
            except queue.Empty:
                break
            # A try here means one bad event cannot crash the whole polling loop (see below).
            try:
                # route each event kind to its handler
                # Route each event to the method that knows how to handle it.
                if event == "message":
                    # A message from the server, for example a chat line or a room list.
                    self._handle_message(payload)
                # The connection was made. payload holds (host, port).
                elif event == "connected":
                    self._on_connected(*payload)
                # The connection attempt failed. payload holds the error.
                elif event == "connect_failed":
                    self._on_connect_failed(payload)
                # Anything else means we were disconnected. Show the reason to the user.
                else:
                    self._disconnect(
                        describe_disconnect(payload) if payload is not None else
                        "The server closed the connection. It may have shut down, "
                        "or dropped you for being inactive.")
            # If this event fails, the except below shows the problem; the polling loop keeps going.
            # one bad message must not stop the polling loop
            except Exception as error:
                self.status.set(f"Client error: {error}")
        # Schedule the next check in 100 ms, but only if the window still exists.
        # schedule the next check while the window exists
        # After the window is closed, stop scheduling so there are no errors.
        if self.root.winfo_exists():
            self.root.after(100, self._process_events)

    # Update the screen for one message from the server. Each 'kind' has its own branch.
    def _handle_message(self, message: object) -> None:
        """Update the interface according to the message type sent by the server."""
        # Only dictionaries are valid messages. Anything else is ignored.
        if not isinstance(message, dict):
            return
        # The 'type' field decides which branch of this method runs.
        kind = message.get("type")
        # login accepted: lock the name and show the rooms
        if kind == "login_ok":
            # Now logged in. Keep the name, lock the username box, and show the rooms.
            self.logged_in = True
            self.username.set(message["username"])
            # Disable the button and username box so the user cannot change the name now.
            self.connect_button.configure(state="disabled")
            self.username_entry.configure(state="disabled")
            # Store the room list from the server and draw it.
            self._update_rooms(message["rooms"])
            self.status.set(f"Logged in as {message['username']}. Join a room to chat.")
            # Go to the room selection screen.
            self._show_screen("rooms")
        elif kind == "rooms":
            # A room count changed. Redraw the room list with the new numbers.
            # updated member counts
            self._update_rooms(message["rooms"])
        # The server confirmed that we joined a room. Set up the chat screen for it.
        elif kind == "joined":
            # we entered a room: reset the chat and header
            # The server's room name, which we use from now on.
            room = message["room"]
            # Check the data is a string. If not, the server sent something we do not expect.
            if not isinstance(room, str):
                self.status.set("Received an invalid room response from the server.")
                return
            # Clear messages from the previous room before showing the new room's history.
            self._clear_chat()
            # Remember which room we are in. Actions such as 'send' use this value.
            self.current_room = room
            # Show a short status line.
            self.status.set(f"Connected in {room}")
            self._highlight_current_room()
            self._set_room_header(room)
            # Show the room's description, or nothing if we do not have one.
            self.room_desc.set(ROOM_INFO.get(room, ""))
            # Fill the online list with the users the server sent.
            self._update_users(message["users"])
            # Update this room's count on the room list as well.
            self._update_room_count(room, len(message["users"]))
            # Enable the chat box, now that we are in a room.
            self._set_chat_enabled(True)
            # Switch to the chat screen.
            self._show_screen("chat")
            # Put the cursor in the message box so the user can type straight away.
            self.message_entry.focus_set()
            # Ask for fresh room counts. Other rooms may have changed while we were away.
            self._send({"type": "rooms"})
        elif kind == "chat":
            # A chat message, either live or replayed from history. _append_chat shows it.
            # a live or history message
            self._append_chat(message)
        elif kind in ("user_joined", "user_left"):
            # Someone joined or left the room we are looking at (or another room).
            # someone else entered or left
            # Both kinds include the full current user list, so we can simply replace the list.
            self._update_users(message["users"])
            self._update_room_count(message["room"], len(message["users"]))
            # Choose the word for the status line: 'joined' or 'left'.
            verb = "joined" if kind == "user_joined" else "left"
            self.status.set(f"{message['username']} {verb} {message['room']}.")
            # Only print a line in the chat if the event happened in the room we are viewing.
            if message["room"] == self.current_room:
                self.chat_view.add_system(f"{message['username']} {verb} the room")
        elif kind == "error":
            # An error reply from the server (for example, username taken). Show the reason to the user.
            # show the reason; re-enable login if it failed
            text = message.get("message", "The request was rejected.")
            # A 'shutdown' error means the server is stopping. Keep the reason for the disconnect message.
            if message.get("code") == "shutdown":
                self.shutdown_reason = text
            self.status.set(text)
            if self.current_room is not None:
                # The ⚠ symbol is a warning sign, so the error stands out in the chat.
                self.chat_view.add_system(f"⚠ {text}")
            # Errors during login are shown so the user can try again: re-enable the name box and button.
            if not self.logged_in:
                self.username_entry.configure(state="normal")
                self.connect_button.configure(state="normal", text="Log in")
        # Unknown message types are still shown, so nothing is silently lost.
        else:
            self.status.set(f"Server: {message}")
