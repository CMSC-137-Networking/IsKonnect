"""Sending updates to many clients. Call these with the server lock held."""

# 'from __future__ import annotations' lets us write type hints like list[str] and
# refer to classes before they are defined, on any Python 3 version.
from __future__ import annotations

import logging
from typing import Any, Optional, TYPE_CHECKING

# encode_frame is needed to convert messages into bytes before sending them.
from ..protocol import encode_frame


# Same trick as in session.py: only imported for type checkers to avoid a loop.
if TYPE_CHECKING:
    from .room import Room
    from .session import Client

# The shared logger, the same one used in the other server modules.
log = logging.getLogger("iskonnect")


# A mixin is a class that adds methods to another class. ChatServer inherits these
# methods, so they can use self.rooms, self.users and the other server state.
class BroadcastMixin:
    """Mixed into ChatServer."""

    # Build a list such as [{"name": "Gaming Hub", "count": 3}, ...] for the clients.
    def _room_counts(self) -> list[dict[str, Any]]:      # call with lock held
        """Name and member count of each room. Caller holds the lock."""
        return [{"name": r.name, "count": len(r.members)} for r in self.rooms.values()]

    # Remove a client from its room. The 'self' inside the method is the ChatServer.
    def _leave_room(self, client: Client) -> None:
        """Remove the client from its room and tell the remaining members. Caller holds the lock."""
        # Look at the room the client is in, using a local name to keep the code short.
        room = client.room
        # Not in a room: nothing to do.
        if room is None:
            return
        username = client.username
        # Take the client out of the room's member set.
        room.members.discard(client)
        # Also forget the room on the client's side.
        client.room = None
        # Only logged-in clients have a name to show in the log.
        if username is not None:
            log.info("%s left %s", username, room.name)
        # Tell the people still in the room that this user left, and send the new user list.
        self._broadcast(room, {
            "type": "user_left", "room": room.name,
            "username": client.username, "users": room.usernames()})

    def _broadcast(self, room: Room, message: dict[str, Any],
                   exclude: Optional[Client] = None) -> None:
        """Encode a message once and queue it for every room member except `exclude`. Caller holds the lock."""
        # Converting to bytes is slow compared with sending, so do it once and reuse the bytes
        # for every member.
        frame = encode_frame(message)             # encode once, send to everyone
        # Loop over everyone in the room, skipping the one we were told to exclude
        # (usually the person who caused the event).
        for member in room.members:
            if member is not exclude:
                member.send(frame)

    # Room counts are shown on the room list, which can be open for any logged-in user,
    # so we tell everyone whose room changed or who is not in a room.
    def _broadcast_room_counts(self, exclude: Optional[Client] = None,
                               exclude_rooms: tuple[Room, ...] = ()) -> None:
        # Note: 'exclude_rooms' lists rooms whose members already got fresher information
        # and therefore should not be sent the counts again.
        """Push room counts to clients not already receiving affected-room presence."""
        frame = encode_frame({"type": "rooms", "rooms": self._room_counts()})
        for member in self.users.values():
            if member is not exclude and member.room not in exclude_rooms:
                member.send(frame)
