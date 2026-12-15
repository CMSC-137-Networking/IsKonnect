# Network event handling.

from __future__ import annotations

import queue
import tkinter as tk
from typing import Protocol

from ..components.chat_view import ChatView
from ..components.widgets import RoundedButton
from ...network.connection import Connection
from ..resources.helpers import describe_disconnect
from ..resources.theme import ROOM_INFO


class _EventsHost(Protocol):
    conn: Connection
    root: tk.Tk
    status: tk.StringVar
    logged_in: bool
    username: tk.StringVar
    connect_button: RoundedButton
    username_entry: tk.Entry
    current_room: str | None
    shutdown_reason: str
    room_desc: tk.StringVar
    chat_view: ChatView
    message_entry: tk.Entry

    def _process_events(self) -> None: ...

    def _handle_message(self, message: object) -> None: ...

    def _on_connected(self, host: str, port: int) -> None: ...

    def _on_connect_failed(self, error: OSError) -> None: ...

    def _disconnect(self, reason: str) -> None: ...

    def _update_rooms(self, rooms: list[dict]) -> None: ...

    def _show_screen(self, name: str) -> None: ...

    def _clear_chat(self) -> None: ...

    def _highlight_current_room(self) -> None: ...

    def _set_room_header(self, room: str | None) -> None: ...

    def _update_users(self, users: list[str]) -> None: ...

    def _update_room_count(self, room: str, count: int) -> None: ...

    def _set_chat_enabled(self, enabled: bool) -> None: ...

    def _send(self, message: dict) -> bool: ...

    def _append_chat(self, message: dict) -> None: ...


class EventsMixin:
    # Applies network events on the Tk main thread. Mixed into ChatWindow.

    def _process_events(self: _EventsHost) -> None:
        # Drain the network queue on the Tk thread, then reschedule in 100 ms. Tkinter is not thread-safe.
        while True:
            try:
                event, payload = self.conn.events.get_nowait()
            except queue.Empty:
                break
            try:
                if event == "message":
                    self._handle_message(payload)
                elif event == "connected":
                    self._on_connected(*payload)
                elif event == "connect_failed":
                    self._on_connect_failed(payload)
                else:
                    self._disconnect(
                        describe_disconnect(payload) if payload is not None else
                        "The server closed the connection. It may have shut down, "
                        "or dropped you for being inactive.")
            except Exception as error:
                self.status.set(f"Client error: {error}")
        if self.root.winfo_exists():
            self.root.after(100, self._process_events)

    def _handle_message(self: _EventsHost, message: object) -> None:
        # Update the interface according to the message type sent by the server.
        if not isinstance(message, dict):
            return
        kind = message.get("type")
        if kind == "login_ok":
            self.logged_in = True
            self.username.set(message["username"])
            self.connect_button.configure(state="disabled")
            self.username_entry.configure(state="disabled")
            self._update_rooms(message["rooms"])
            self.status.set(f"Logged in as {message['username']}. Join a room to chat.")
            self._show_screen("rooms")
        elif kind == "rooms":
            self._update_rooms(message["rooms"])
        elif kind == "joined":
            room = message["room"]
            if not isinstance(room, str):
                self.status.set("Received an invalid room response from the server.")
                return
            self._clear_chat()
            self.current_room = room
            self.status.set(f"Connected in {room}")
            self._highlight_current_room()
            self._set_room_header(room)
            self.room_desc.set(ROOM_INFO.get(room, ""))
            self._update_users(message["users"])
            self._update_room_count(room, len(message["users"]))
            self._set_chat_enabled(True)
            self._show_screen("chat")
            self.message_entry.focus_set()
            self._send({"type": "rooms"})
        elif kind == "chat":
            self._append_chat(message)
        elif kind in ("user_joined", "user_left"):
            self._update_users(message["users"])
            self._update_room_count(message["room"], len(message["users"]))
            verb = "joined" if kind == "user_joined" else "left"
            self.status.set(f"{message['username']} {verb} {message['room']}.")
            if message["room"] == self.current_room:
                self.chat_view.add_system(f"{message['username']} {verb} the room")
        elif kind == "error":
            text = message.get("message", "The request was rejected.")
            if message.get("code") == "shutdown":
                self.shutdown_reason = text
            self.status.set(text)
            if self.current_room is not None:
                self.chat_view.add_system(f"⚠ {text}")
            if not self.logged_in:
                self.username_entry.configure(state="normal")
                self.connect_button.configure(state="normal", text="Log in")
        else:
            self.status.set(f"Server: {message}")
