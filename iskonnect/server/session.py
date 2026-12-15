"""One connected client as the server sees it."""

from __future__ import annotations

import logging
import queue
import socket
# Standard library modules: logging (messages), queue (thread-safe lists),
# socket (network), threading (multiple threads), time (clocks).
import threading
import time
from collections import deque
from typing import Any, Optional, TYPE_CHECKING

# Import the shared limits (OUTBOX_SIZE, RATE_MAX, ...) from config.py.
from . import config


# Only imported for type checkers, to avoid a circular import (see room.py).
if TYPE_CHECKING:
    from .room import Room

# A logger writes messages with a level (INFO, WARNING...). Every module uses the
# same name "iskonnect", so all server messages appear under one logger.
log = logging.getLogger("iskonnect")


class Client:
    """Socket, outgoing queue, writer thread and rate-limit record of one connection."""
    # Each connected user gets one Client object. It holds that user's socket, the
    # queue of messages still to be sent, and their current username and room.
    def __init__(self, sock: socket.socket, addr: Any) -> None:
        """Wrap an accepted socket. The writer thread is started later by the server."""
        # Keep the socket and its address so we can read from it and report who it is.
        self.sock = sock
        self.addr = addr
        # makefile('rb') gives a file-like object. readline() on it returns one whole line,
        # which is how we read one frame at a time from a TCP stream.
        self.rfile = sock.makefile("rb")
        # The outbox is a bounded queue (at most OUTBOX_SIZE frames waiting). Bounded means
        # a slow client cannot make the server use unlimited memory.
        self.outbox: "queue.Queue[Optional[bytes]]" = queue.Queue(maxsize=config.OUTBOX_SIZE)
        # Every client has its own writer thread. It is the only thread that sends to this
        # client's socket, so a slow receiver cannot block the rest of the server.
        # daemon=True means the thread will not keep the program alive on exit.
        self.writer = threading.Thread(target=self._write_loop, daemon=True)
        self.username: Optional[str] = None   # changed only under server lock
        self.room: Optional[Room] = None      # changed only under server lock
        self.closed = False
        # Remember when we last heard from this client. The heartbeat uses this to find
        # clients that have gone silent.
        self.last_seen = time.monotonic()
        # Timestamps (in seconds) of this client's recent chat messages, for rate limiting.
        self._chat_times: deque[float] = deque()

    # @property lets us write client.label instead of client.label().
    @property
    def label(self) -> str:
        """Username if logged in, otherwise the address (used in logs)."""
        return self.username or str(self.addr)

    # Put a frame in the outbox so the writer thread will send it later.
    # This method must never wait, because the server calls it while holding its lock.
    def send(self, frame: bytes) -> None:
        """Queue a frame. Never blocks; drops the client if it cannot keep up."""
        # Once the client is closed, silently ignore anything else meant for it.
        if self.closed:
            return
        # put_nowait raises queue.Full instead of waiting when the queue is full.
        try:
            self.outbox.put_nowait(frame)
        except queue.Full:
            log.warning("%s is too slow, disconnecting", self.label)
            self.kill()

    # kill() is the 'hard' stop: it shuts the socket down immediately, so reads and
    # writes in other threads fail and those threads can finish.
    def kill(self) -> None:
        """Abort the connection now. Wakes the reader and writer threads."""
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    # close() is the 'polite' stop: send what is still queued, then release the socket.
    def close(self) -> None:
        """Deliver whatever is already queued, then release the socket."""
        try:
            # The None value is a sentinel: a special marker that means 'no more frames'.
            # The writer thread stops when it reads None.
            self.outbox.put_nowait(None)      # tells the writer to finish
        except queue.Full:
            self.kill()                       # hopelessly behind: drop it
        # Wait a short time (FLUSH_TIMEOUT) for the writer to finish sending.
        self.writer.join(timeout=config.FLUSH_TIMEOUT)
        self.kill()
        self.writer.join(timeout=config.FLUSH_TIMEOUT)
        try:
            self.rfile.close()
        finally:
            self.sock.close()

    # Sliding window: keep only the chat timestamps from the last RATE_WINDOW seconds.
    # If we still have RATE_MAX of them, this client is sending too fast.
    def allow_chat(self) -> bool:
        """Sliding-window flood control: at most RATE_MAX chats per RATE_WINDOW seconds."""
        now = time.monotonic()
        while self._chat_times and now - self._chat_times[0] > config.RATE_WINDOW:
            self._chat_times.popleft()
        if len(self._chat_times) >= config.RATE_MAX:
            return False
        self._chat_times.append(now)
        return True

    # This method runs in its own thread. It is the only code that calls sendall().
    def _write_loop(self) -> None:
        """Writer thread: send queued frames until a None sentinel or a socket error."""
        try:
            while True:
                # Blocks here until something is in the outbox. Nothing is sent while the queue is empty.
                frame = self.outbox.get()
                # A None in the queue means the server asked us to stop.
                if frame is None:
                    return
                self.sock.sendall(frame)
        except OSError:
            self.kill()
