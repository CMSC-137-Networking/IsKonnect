"""Server-side chat rooms."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from . import config

if TYPE_CHECKING:
    from .session import Client


class Room:
    """Track a room's members and recent messages."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.members: set["Client"] = set()
        # When history is full, each new frame replaces the oldest one.
        self.history: deque[bytes] = deque(maxlen=config.HISTORY_LIMIT)

    def usernames(self) -> list[str]:
        """Return member names in alphabetical order, ignoring case."""
        return sorted((c.username for c in self.members), key=str.casefold)
