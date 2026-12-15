# Connection handling for the window.

from __future__ import annotations

import tkinter as tk

from tkinter import StringVar, messagebox
from typing import Protocol

from ....protocol import USERNAME_PATTERN
from ..components.widgets import RoundedButton
from ...network.connection import Connection

class _SessionHost(Protocol):
    # Window attributes and helpers required by the session mixin.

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
    # Opening, using and closing the server connection. Mixed into ChatWindow.

    def _valid_username(self) -> str | None:
        # Return the trimmed username, or warn and return None if invalid.
        name = self.username.get().strip()
        if not USERNAME_PATTERN.fullmatch(name):
            self._invalid_username_dialog()
            return None
        return name

    def connect(self) -> None:
        # Connect to the server, or just log in again if already connected.
        name = self._valid_username()
        if name is None:
            return
        if self.connected:
            if self._send({"type": "login", "username": name}):
                self.status.set("Logging in...")
            return

        if self.connecting:
            return

        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid port", "Port must be a number from 1 to 65535.")
            return

        host = self.host.get().strip()
        self.connecting = True
        self.connect_button.configure(state="disabled")
        self.status.set(f"Connecting to {host}:{port}...")
        self.conn.open(host, port)

    def _on_connected(self, host: str, port: int) -> None:
        # Lock the server fields and send the login.
        self.connecting = False
        self.connected = True
        self.connect_button.configure(state="normal", text="Log in")
        self.host_entry.configure(state="disabled")
        self.port_entry.configure(state="disabled")
        self.status.set(f"Connected to {host}:{port}. Logging in...")
        self.connect()

    def _on_connect_failed(self, error: OSError) -> None:
        # Restore the button and explain why the connection failed.
        if isinstance(error, ConnectionRefusedError):
            text = ("Could not reach the server. Check that it is running "
                    "and that the IP and port are correct.")
        else:
            text = str(error)
        self.connecting = False
        self.connect_button.configure(state="normal", text="Connect")
        self.status.set("Could not connect.")
        self._notice_dialog(title="Connection failed",
                            heading="Couldn't connect",
                            message=text)

    def _send(self, message: dict) -> bool:
        # Send one message through the Connection. Returns success.
        return self.conn.send(message)

    def _disconnect(self, reason: str) -> None:
        # Close the connection and reset the interface to the connect screen.
        reason = self.shutdown_reason or reason
        self.shutdown_reason = ""
        self.connected = False
        self.logged_in = False
        self.current_room = None
        self._highlight_current_room()
        self.conn.close()
        self.connect_button.configure(state="normal", text="Connect")
        self.host_entry.configure(state="normal")
        self.port_entry.configure(state="normal")
        self.username_entry.configure(state="normal")
        self._set_chat_enabled(False)
        self._update_users([])
        self._set_room_header(None)
        self.room_desc.set("")
        self.status.set(f"Disconnected: {reason}" if reason else "Disconnected.")
        self._show_screen("connect")
