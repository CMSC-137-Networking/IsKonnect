# Network side of the client.

from __future__ import annotations

import queue
import socket
import threading
from typing import Any

from ...protocol import ProtocolError, encode_frame, read_frame

class Connection:
    """One TCP connection to the chat server

    Everything that happens (connected, a message arrived, the link dropped) is put on
    `events` as (kind, payload). The UI polls `events`; this class never touches a widget
    """

    def __init__(self) -> None:
        # Start disconnected with an empty event queue
        self.events: "queue.Queue[tuple[str, Any]]" = queue.Queue()
        self._sock: socket.socket | None = None
        self._reader = None
        self._send_lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        # True while a socket is held.
        return self._sock is not None

    def open(self, host: str, port: int) -> None:
        # Connect in the background; result arrives as 'connected' or 'connect_failed'.
        threading.Thread(target=self._open_worker, args=(host, port), daemon=True).start()

    def _open_worker(self, host: str, port: int) -> None:
        # Background thread: connect, announce the result, then start reading.
        try:
            sock = socket.create_connection((host, port), timeout=5)
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as error:
            self.events.put(("connect_failed", error))
            return
        self._sock, self._reader = sock, sock.makefile("rb")
        self.events.put(("connected", (host, port)))
        threading.Thread(target=self._read_loop, args=(self._reader,), daemon=True).start()

    def _read_loop(self, reader) -> None:
        # Background thread: queue incoming messages, answer pings, report disconnects.
        try:
            while True:
                message = read_frame(reader)
                if reader is not self._reader:
                    return
                if message is None:
                    self.events.put(("disconnected", None))
                    return
                if message.get("type") == "ping":
                    self.send({"type": "pong"})
                    continue
                self.events.put(("message", message))
        except (OSError, ProtocolError) as error:
            if reader is self._reader:
                self.events.put(("disconnected", error))
        finally:
            reader.close()

    def send(self, message: dict[str, Any]) -> bool:
        # Encode and send one message; a lock keeps frames from interleaving. Returns success.
        sock = self._sock
        if sock is None:
            return False
        try:
            frame = encode_frame(message)
            with self._send_lock:
                sock.sendall(frame)
            return True
        except (OSError, ProtocolError) as error:
            self.events.put(("disconnected", error))
            return False

    def close(self) -> None:
        # Shut down the socket. Events from this old connection are ignored afterwards.
        sock, self._sock, self._reader = self._sock, None, None
        if sock is None:
            return
        for step in (lambda: sock.shutdown(socket.SHUT_RDWR), sock.close):
            try:
                step()
            except OSError:
                pass
