"""Server-side state and message delivery for one client."""

from __future__ import annotations

import logging
import queue
import socket
import threading
import time
from collections import deque
from typing import Any, Optional, TYPE_CHECKING

from . import config

if TYPE_CHECKING:
    from .room import Room

log = logging.getLogger("iskonnect")


class Client:
    """Manage one connection, its outgoing messages and its chat rate limit."""

    def __init__(self, sock: socket.socket, addr: Any) -> None:
        """Prepare the session. The server starts the writer after registration."""
        self.sock = sock
        self.addr = addr
        # The protocol reads one newline-delimited frame at a time.
        self.rfile = sock.makefile("rb")

        # Bound memory use when a client reads slowly.
        self.outbox: "queue.Queue[Optional[bytes]]" = queue.Queue(maxsize=config.OUTBOX_SIZE)
        self.writer = threading.Thread(target=self._write_loop, daemon=True)

        # The server lock protects username and room changes.
        self.username: Optional[str] = None
        self.room: Optional[Room] = None
        self.closed = False
        self.last_seen = time.monotonic()  # Used by the heartbeat check
        self._chat_times: deque[float] = deque()

    @property
    def label(self) -> str:
        """Identify the client in logs, even before login."""
        return self.username or str(self.addr)

    def send(self, frame: bytes) -> None:
        """Queue a frame or disconnect the client if its outbox is full."""
        if self.closed:
            return

        # Broadcasts may hold the server lock, so never wait for queue space.
        try:
            self.outbox.put_nowait(frame)
        except queue.Full:
            log.warning("%s is too slow, disconnecting", self.label)
            self.kill()

    def kill(self) -> None:
        """Stop socket reads and writes immediately."""
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def close(self) -> None:
        """Give the writer time to finish, then release the socket."""
        try:
            # None tells the writer to stop after earlier frames.
            self.outbox.put_nowait(None)
        except queue.Full:
            self.kill()

        self.writer.join(timeout=config.FLUSH_TIMEOUT)
        # Interrupt any stalled socket write before waiting again.
        self.kill()
        self.writer.join(timeout=config.FLUSH_TIMEOUT)
        try:
            self.rfile.close()
        finally:
            self.sock.close()

    def allow_chat(self) -> bool:
        """Apply a sliding window to this client's chat requests."""
        now = time.monotonic()
        # Discard expired timestamps before counting recent messages.
        while self._chat_times and now - self._chat_times[0] > config.RATE_WINDOW:
            self._chat_times.popleft()
        if len(self._chat_times) >= config.RATE_MAX:
            return False
        self._chat_times.append(now)
        return True

    def _write_loop(self) -> None:
        """Send queued frames in order on this client's writer thread."""
        try:
            while True:
                frame = self.outbox.get()
                if frame is None:
                    return
                self.sock.sendall(frame)
        except OSError:
            self.kill()
