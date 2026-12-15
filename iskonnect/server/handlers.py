"""Handle client requests for the chat server."""

from __future__ import annotations

import logging
import time
from typing import Any, TYPE_CHECKING

from ..protocol import MAX_TEXT_CHARS, USERNAME_PATTERN, encode_frame
from .utils import clean_text, error_frame

if TYPE_CHECKING:
    from .session import Client

log = logging.getLogger("iskonnect")


class HandlersMixin:
    """Route requests and update shared login and room state."""

    def _dispatch(self, client: Client, message: dict[str, Any]) -> bool:
        """Dispatch one request. Return False to end the session."""
        kind = message.get("type")
        if kind == "login":
            self._on_login(client, message)
        elif kind == "join":
            self._on_join(client, message)
        elif kind == "leave":
            self._on_leave(client)
        elif kind == "chat":
            self._on_chat(client, message)
        elif kind == "rooms":
            self._on_rooms(client)
        elif kind == "pong":
            # The reader already updated last_seen for this frame.
            pass
        elif kind == "quit":
            if client.username is not None:
                log.info("logged out: %s", client.username)
            return False
        else:
            client.send(error_frame("unknown_type", "Unknown message type"))
        return True

    def _on_login(self, client: Client, message: dict[str, Any]) -> None:
        """Reserve a valid username and return the room counts."""
        name = message.get("username")
        if client.username is not None:
            client.send(error_frame("already_logged_in", "You are already logged in"))
            return
        if not isinstance(name, str) or not USERNAME_PATTERN.fullmatch(name):
            client.send(error_frame(
                "invalid_username",
                "Username must be 3-16 characters: letters, numbers, _ . -"))
            return

        # Check and claim the name under one lock so concurrent logins cannot share it.
        key = name.casefold()
        with self.lock:
            if key in self.users:
                client.send(error_frame("username_taken", "That username is already in use"))
                return
            client.username = name
            self.users[key] = client
            client.send(encode_frame(
                {"type": "login_ok", "username": name, "rooms": self._room_counts()}))
        log.info("login: %s", name)

    def _on_rooms(self, client: Client) -> None:
        """Send the current member count for each room."""
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return
        with self.lock:
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))

    def _on_join(self, client: Client, message: dict[str, Any]) -> None:
        """Join or switch rooms and send the member list and recent chats."""
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return

        name = message.get("room")
        room = self.rooms.get(name) if isinstance(name, str) else None
        if room is None:
            client.send(error_frame("unknown_room", "That room does not exist"))
            return

        with self.lock:
            if client.room is room:
                client.send(error_frame("already_in_room", "You are already in that room"))
                return

            previous_room = client.room
            self._leave_room(client)
            room.members.add(client)
            client.room = room
            users = room.usernames()

            # Queue the member list and history before any live chats can arrive.
            client.send(encode_frame({
                "type": "joined", "room": room.name,
                "users": users, "history": len(room.history)}))
            for frame in room.history:
                client.send(frame)

            self._broadcast(room, {
                "type": "user_joined", "room": room.name,
                "username": client.username, "users": users}, exclude=client)

            # On a first join, room members already have the new count from user_joined.
            if previous_room is None:
                self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            else:
                # Switching rooms changes both counts.
                self._broadcast_room_counts(exclude=client)
        log.info("%s joined %s", client.username, room.name)

    def _on_leave(self, client: Client) -> None:
        """Leave the room and return updated counts while keeping the login active."""
        if client.room is None:
            client.send(error_frame("not_in_room", "You are not in a room"))
            return

        with self.lock:
            # A timeout may have removed the client before we acquired the lock.
            room = client.room
            if room is None:
                client.send(error_frame("not_in_room", "You are not in a room"))
                return

            self._leave_room(client)
            self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))

    def _on_chat(self, client: Client, message: dict[str, Any]) -> None:
        """Validate, rate-limit and broadcast a chat to the current room."""
        if client.room is None:
            client.send(error_frame("not_in_room", "Join a room before chatting"))
            return

        text = message.get("text")
        if not isinstance(text, str):
            client.send(error_frame("invalid_message", "Chat needs a text string"))
            return

        text = clean_text(text)
        if not text:
            client.send(error_frame("empty_message", "Message is empty"))
            return
        if len(text) > MAX_TEXT_CHARS:
            client.send(error_frame(
                "too_long", f"Message is over {MAX_TEXT_CHARS} characters"))
            return

        # Invalid messages do not count toward the rate limit.
        if not client.allow_chat():
            client.send(error_frame("rate_limited", "You are sending messages too fast"))
            return

        # Recheck membership in case the client disconnected during validation.
        with self.lock:
            room = client.room
            if room is None:
                client.send(error_frame("not_in_room", "Join a room before chatting"))
                return

            chat = {"type": "chat", "room": room.name, "username": client.username,
                    "text": text, "ts": int(time.time())}
            # Only the stored copy is marked as history.
            room.history.append(encode_frame({**chat, "history": True}))
            # The sender displays the same server-confirmed chat as everyone else.
            self._broadcast(room, chat)
