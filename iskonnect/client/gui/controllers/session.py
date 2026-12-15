"""Connection handling for the window."""

from __future__ import annotations

import tkinter as tk

# messagebox shows the small pop-up windows for errors and warnings.
from tkinter import StringVar, messagebox
from typing import Protocol

# USERNAME_PATTERN is the same username rule the server checks.
from ....protocol import USERNAME_PATTERN
from ..components.widgets import RoundedButton
from ...network.connection import Connection


class _SessionHost(Protocol):
    host: StringVar
    port: StringVar
    username: StringVar
    status: StringVar
    room_desc: StringVar
    conn: Connection
    connect_button: RoundedButton
    host_entry: tk.Entry
    port_entry: tk.Entry
    username_entry: tk.Entry
    connected: bool
    connecting: bool
    logged_in: bool
    current_room: str | None
    shutdown_reason: str

    def _invalid_username_dialog(self) -> None:
        raise NotImplementedError

    def _notice_dialog(self, *, title: str, heading: str, message: str) -> None:
        raise NotImplementedError

    def _highlight_current_room(self) -> None:
        raise NotImplementedError

    def _set_chat_enabled(self, enabled: bool) -> None:
        raise NotImplementedError

    def _update_users(self, users: list[str]) -> None:
        raise NotImplementedError

    def _set_room_header(self, room: str | None) -> None:
        raise NotImplementedError

    def _show_screen(self, name: str) -> None:
        raise NotImplementedError


class SessionMixin(_SessionHost):
    # 'Session' means the connection to the server and what happens while it is open.
    """Opening, using and closing the server connection. Mixed into ChatWindow."""

    # Return the username without extra spaces, or None if it is not valid.
    def _valid_username(self) -> str | None:
        """Return the trimmed username, or warn and return None if invalid."""
        # .strip() removes spaces at both ends before checking.
        name = self.username.get().strip()
        # Same rule as the server: 3 to 16 letters, digits, '_', '.' or '-'.
        if not USERNAME_PATTERN.fullmatch(name):
            # Show the themed guidance dialog before trying to connect.
            self._invalid_username_dialog()
            # Return None to tell the caller 'do not continue'.
            return None
        return name

    # Called by the Connect/Log in button. It does one of two jobs depending on the state.
    def connect(self) -> None:
        """Connect to the server, or just log in again if already connected."""
        # Check the name before doing anything else.
        name = self._valid_username()
        # Invalid name: stop here (the warning was already shown).
        if name is None:
            return
        # the socket is already open (for example the name was taken)
        # Already connected: the user is just trying a different name, so send only the login.
        if self.connected:
            # Send the login message. The server answers with login_ok or an error.
            if self._send({"type": "login", "username": name}):
                self.status.set("Logging in...")
            return
# Stop after handling the login, so we do not also start a new connection.

        # ignore repeated clicks while connecting
        # Ignore extra clicks while a connection attempt is still in progress.
        if self.connecting:
            return

        # The port is typed by the user, so it may not be a number. Check it carefully.
        try:
            # a port must be a number from 1 to 65535
            # Convert the text box value to a whole number.
            port = int(self.port.get())
            # A TCP port must be between 1 and 65535. Anything else is invalid.
            if not 1 <= port <= 65535:
                # Jump to the 'except' below, which shows the error message.
                raise ValueError
        # int() raised ValueError for text that is not a number, or we raised it ourselves above.
        except ValueError:
            # Show the error in a pop-up.
            messagebox.showerror("Invalid port", "Port must be a number from 1 to 65535.")
            return

        # Read the host address the user typed.
        host = self.host.get().strip()
        # Remember that a connection attempt has started.
        self.connecting = True
        # Disable the button so the user cannot click it again while we connect.
        self.connect_button.configure(state="disabled")
        # Show the progress in the status line.
        self.status.set(f"Connecting to {host}:{port}...")
        # The actual connection happens on a background thread (see connection.py), so the window stays responsive.
        # connects on a background thread so the window stays responsive
        self.conn.open(host, port)

    # Called from events.py when the background connect succeeded.
    def _on_connected(self, host: str, port: int) -> None:
        # The connection is open, so the server fields must not change now.
        """Lock the server fields and send the login."""
        # Mark the connection as open.
        self.connecting = False
        self.connected = True
        # The button is used for login now, so change its text.
        self.connect_button.configure(state="normal", text="Log in")
        # Lock the host and port boxes while connected.
        self.host_entry.configure(state="disabled")
        self.port_entry.configure(state="disabled")
        self.status.set(f"Connected to {host}:{port}. Logging in...")
        # Connect() sees that we are connected and sends the login for the typed name.
        self.connect()                           # sends the login
# Called from events.py when a connection attempt fails.

    def _on_connect_failed(self, error: OSError) -> None:
        # 'ConnectionRefusedError' usually means the server is not running or the port is wrong.
        """Restore the button and explain why the connection failed."""
        # Give a clear, friendly hint for the most common problem.
        if isinstance(error, ConnectionRefusedError):
            text = ("Could not reach the server. Check that it is running "
                    "and that the IP and port are correct.")
        else:
            # For any other error, show the technical message.
            text = str(error)
        # Reset the connecting flag and button so the user can try again.
        self.connecting = False
        self.connect_button.configure(state="normal", text="Connect")
        self.status.set("Could not connect.")
        # Show the failure in a pop-up. _notice_dialog is in dialogs.py.
        self._notice_dialog(title="Connection failed",
                            heading="Couldn't connect",
                            message=text)

    # Sends one message through the Connection object. Returns True if it was sent.
    def _send(self, message: dict) -> bool:
        """Send one message through the Connection. Returns success."""
        return self.conn.send(message)

    # Closes the connection and resets the screen. Called when the user logs out or the server stops.
    def _disconnect(self, reason: str) -> None:
        """Close the connection and reset the interface to the connect screen."""
        # The server's own shutdown message is clearer than a generic socket error, so prefer it.
        # the server's own shutdown notice explains more than the socket error
        # Use the server's reason if we have one, otherwise the reason we were given.
        reason = self.shutdown_reason or reason
        # Clear the saved server message so it is not reused next time.
        self.shutdown_reason = ""
        # Reset the login state.
        self.connected = False
        self.logged_in = False
        self.current_room = None
        self._highlight_current_room()
        # release the socket, then reset every widget
        self.conn.close()
        # Turn the connect button back on and let the server fields be edited again.
        self.connect_button.configure(state="normal", text="Connect")
        self.host_entry.configure(state="normal")
        self.port_entry.configure(state="normal")
        self.username_entry.configure(state="normal")
        # Chat is no longer available, so disable the chat box.
        self._set_chat_enabled(False)
        # Remove the online list and the room title.
        self._update_users([])
        self._set_room_header(None)
        self.room_desc.set("")
        # Show a short message in the status line. An empty reason means a normal disconnect.
        self.status.set(f"Disconnected: {reason}" if reason else "Disconnected.")
        # Go back to the connect screen.
        self._show_screen("connect")
