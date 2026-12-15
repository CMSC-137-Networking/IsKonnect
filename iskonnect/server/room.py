"""A chat room: its members and recent history."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

# Read the limits (like HISTORY_LIMIT) from the shared config module.
from . import config


# TYPE_CHECKING is False while the program runs. It is True only for type checkers
# (tools that check annotations). Importing Client only in that case avoids a loop:
# session.py also imports room.py, so importing each other at run time would fail.
if TYPE_CHECKING:
    from .session import Client


class Room:
    """A hobby room: current members and the last HISTORY_LIMIT messages."""
    def __init__(self, name: str) -> None:
        """Create an empty room."""
        self.name = name
        # A set holds each member once and makes 'is this client here?' checks fast.
        # The quotes around "Client" make it a string so it is not looked up at run time.
        self.members: set["Client"] = set()
        # A deque is a double-ended queue. With maxlen set, adding a new message when the
        # room is full automatically throws away the oldest one. That gives us a rolling history.
        self.history: deque[bytes] = deque(maxlen=config.HISTORY_LIMIT)  # encoded frames

    def usernames(self) -> list[str]:
        """Member names sorted without regard to case."""
        # Sort the names alphabetically. key=str.casefold ignores upper/lower case, so
        # 'anna' and 'Ben' sort the way a person would expect.
        return sorted((c.username for c in self.members), key=str.casefold)
