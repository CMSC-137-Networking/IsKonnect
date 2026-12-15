"""Request handlers for each message type."""

from __future__ import annotations

import logging
import time
from typing import Any, TYPE_CHECKING

# MAX_TEXT_CHARS and USERNAME_PATTERN are the shared rules; encode_frame builds replies.
from ..protocol import MAX_TEXT_CHARS, USERNAME_PATTERN, encode_frame
# Small helper functions from utils.py.
from .utils import clean_text, error_frame


# Only imported for type checkers; see room.py for the reason.
if TYPE_CHECKING:
    from .session import Client

# The logger shared by all server modules.
log = logging.getLogger("iskonnect")


# This class holds the handler methods. ChatServer inherits them (see core.py).
class HandlersMixin:
    """Mixed into ChatServer."""

    # Route a message to the right handler, based on its 'type' field.
    # Return True to keep the connection open, or False to end it.
    def _dispatch(self, client: Client, message: dict[str, Any]) -> bool:
        """Handle one message. Returns False when the connection should end."""
        # the "type" field selects the handler
        # The 'type' value is the name of the message, for example "chat" or "join".
        kind = message.get("type")
        # Each if/elif handles one message type. Add a new type by adding a new branch here.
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
        # A 'pong' is the client answering our ping. We do not need to do anything,
        # because receiving any message already updated last_seen.
        elif kind == "pong":
            pass
        # The client asked to quit: write a log entry (if logged in) and return False to end the loop.
        elif kind == "quit":
            if client.username is not None:
                log.info("logged out: %s", client.username)
            return False
        # An unknown type gets an error reply, but the connection stays open.
        else:
            client.send(error_frame("unknown_type", "Unknown message type"))
        # Reaching this line means the message was handled, so keep the connection open.
        return True

    # Handle a 'login' message. Each user needs a unique name before they can chat.
    def _on_login(self, client: Client, message: dict[str, Any]) -> None:
        # Checks run in order: already logged in? valid format? name not taken?
        """Validate the username (format and uniqueness, ignoring case) and reply with room counts."""
        name = message.get("username")
        # A client can only log in once per connection.
        if client.username is not None:
            client.send(error_frame("already_logged_in", "You are already logged in"))
            return
        # Refuse anything that is not text or does not match the USERNAME_PATTERN rules.
        if not isinstance(name, str) or not USERNAME_PATTERN.fullmatch(name):
            client.send(error_frame(
                "invalid_username",
                "Username must be 3-16 characters: letters, numbers, _ . -"))
            return
        # casefold() is like lower() but better for comparing names. 'Ana' and 'ana' become the same key.
        # compare names without regard to case
        key = name.casefold()
        # The check for a taken name and the claim of the name must happen while holding the lock.
        # Otherwise two clients could both check, both see the name is free, and both take it.
        with self.lock:
            if key in self.users:
                client.send(error_frame("username_taken", "That username is already in use"))
                return
            # the uniqueness check and the claim happen under the same lock
            client.username = name
            self.users[key] = client
            # Confirm the login and send the list of rooms so the client can show them.
            client.send(encode_frame(
                {"type": "login_ok", "username": name, "rooms": self._room_counts()}))
        # Log the successful login on the server.
        log.info("login: %s", name)

    # Reply with the room list. Logged-in users only.
    def _on_rooms(self, client: Client) -> None:
        """Reply with the current member count of every room."""
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return
        # Hold the lock while reading the room list, so the numbers are consistent.
        with self.lock:
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))

    # Handle a 'join' message: the user wants to enter a chat room.
    def _on_join(self, client: Client, message: dict[str, Any]) -> None:
        """Move the client into a room, send its snapshot and history, and announce the arrival."""
        # Only logged-in users may join rooms.
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return
        # The room name comes from the client. Look it up in our room table and reject unknown names.
        name = message.get("room")
        room = self.rooms.get(name) if isinstance(name, str) else None
        # self.rooms.get() returns None when the name is not in the dictionary.
        if room is None:
            client.send(error_frame("unknown_room", "That room does not exist"))
            return
        # Lock while changing room membership, so the other clients see a consistent state.
        with self.lock:
            # Joining the room you are already in does nothing useful, so tell the client.
            if client.room is room:
                client.send(error_frame("already_in_room", "You are already in that room"))
                return
            # remember it to decide who needs new room counts
            previous_room = client.room
            # Switching rooms first leaves the old room, so the user is never in two rooms.
            self._leave_room(client)              # switching rooms leaves the old one
            # Add this client to the new room's set of members.
            room.members.add(client)
            # Remember which room the client is in now.
            client.room = room
            # The member list we will send to the new user and to the other members.
            users = room.usernames()
            # snapshot + live updates are atomic under the lock: no gaps, no duplicates
            # First message to the new member: the user list and how many old messages will follow.
            client.send(encode_frame({
                "type": "joined", "room": room.name,
                "users": users, "history": len(room.history)}))
            # Replay recent messages, already encoded
            # replay recent messages, already encoded
            for frame in room.history:
                client.send(frame)
            # Tell the other people in the room that someone arrived.
            self._broadcast(room, {
                "type": "user_joined", "room": room.name,
                "username": client.username, "users": users}, exclude=client)
            # Room counts change for the new room and for the old one (if there was one), so update everybody
            # except the rooms this user is already part of.
            if previous_room is None:
                self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            else:
                # Still in a room, only the count of the old one changed.
                self._broadcast_room_counts(exclude=client)
        # Write the join to the server log.
        log.info("%s joined %s", client.username, room.name)

    # Handle a 'leave' message: the user goes back to the room list without being in a room.
    def _on_leave(self, client: Client) -> None:
        """Take the client out of its room and send back fresh room counts."""
        # Can't leave a room you are not in.
        if client.room is None:
            client.send(error_frame("not_in_room", "You are not in a room"))
            return
        # Lock first, so we know the room is stable while we work with it.
        with self.lock:
            # read again under the lock: the client may have just left
            # Read again under the lock: the client may have been removed a moment ago.
            room = client.room
            if room is None:                      # already gone (for example dropped)
                client.send(error_frame("not_in_room", "You are not in a room"))
                return
            # Remove the user from the room, then update the counts and send the room list back to them.
            self._leave_room(client)
            # Update room counts for everyone else (the client has already left this room).
            self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))

    # Handle a 'chat' message: a user sends text to the room they are in.
    def _on_chat(self, client: Client, message: dict[str, Any]) -> None:
        """Clean, validate and rate-limit a message, then store it and broadcast it to the room."""
        # A chat message needs a room first.
        if client.room is None:
            client.send(error_frame("not_in_room", "Join a room before chatting"))
            return
        # The text must be a string. Anything else is a protocol mistake.
        text = message.get("text")
        if not isinstance(text, str):
            client.send(error_frame("invalid_message", "Chat needs a text string"))
            return
        # strip control characters before checking the length
        text = clean_text(text)
        if not text:
            client.send(error_frame("empty_message", "Message is empty"))
            # Empty after cleaning (for example, it was only spaces) is not a real message.
            return
        # Too long: reject. The check is after cleaning, so hidden characters do not count against the user.
        if len(text) > MAX_TEXT_CHARS:
            client.send(error_frame(
                "too_long", f"Message is over {MAX_TEXT_CHARS} characters"))
            return
        # flood control runs only for otherwise valid messages
        if not client.allow_chat():
            client.send(error_frame("rate_limited", "You are sending messages too fast"))
            return
        # The room could have changed during the checks above, so read it again under the lock.
        with self.lock:
            room = client.room
            if room is None:                      # dropped or left since the check above
                client.send(error_frame("not_in_room", "Join a room before chatting"))
                return
            # Build the chat message that every member will receive.
            chat = {"type": "chat", "room": room.name, "username": client.username,
                    "text": text, "ts": int(time.time())}
            # Save a copy in the room's history (as bytes) so people who join later can read it.
            # the stored copy is marked as history for later joiners
            room.history.append(encode_frame({**chat, "history": True}))
            # Send the message to everyone in the room, including the sender. Showing your own
            # message this way means every client displays messages the same way.
            self._broadcast(room, chat)           # sender gets it too (one source of truth)
