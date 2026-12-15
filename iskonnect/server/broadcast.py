"""Broadcast chat and room updates. Callers must hold the server lock."""

from __future__ import annotations

import logging
from typing import Any, Optional, TYPE_CHECKING

from ..protocol import encode_frame

if TYPE_CHECKING:
    from .room import Room
    from .session import Client

log = logging.getLogger("iskonnect")


class BroadcastMixin:
    """Handle room notifications and message delivery for ChatServer."""

    def _room_counts(self) -> list[dict[str, Any]]:
        """Return each room's name and member count."""
        return [{"name": r.name, "count": len(r.members)} for r in self.rooms.values()]

    def _leave_room(self, client: Client) -> None:
        """Remove the client and notify the remaining room members."""
        room = client.room
        if room is None:
            return

        username = client.username
        room.members.discard(client)
        client.room = None
        if username is not None:
            log.info("%s left %s", username, room.name)

        self._broadcast(room, {
            "type": "user_left", "room": room.name,
            "username": client.username, "users": room.usernames()})

    def _broadcast(self, room: Room, message: dict[str, Any],
                   exclude: Optional[Client] = None) -> None:
        """Encode once and queue the same frame for each intended recipient."""
        frame = encode_frame(message)
        for member in room.members:
            if member is not exclude:
                member.send(frame)

    def _broadcast_room_counts(self, exclude: Optional[Client] = None,
                               exclude_rooms: tuple[Room, ...] = ()) -> None:
        """Send updated counts to logged-in clients."""
        # Join and leave notices already give some rooms an updated member list.
        frame = encode_frame({"type": "rooms", "rooms": self._room_counts()})
        for member in self.users.values():
            if member is not exclude and member.room not in exclude_rooms:
                member.send(frame)
