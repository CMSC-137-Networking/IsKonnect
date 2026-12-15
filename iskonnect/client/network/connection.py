"""Network side of the client. No Tkinter in here, so it can be tested without a window."""

# 'from __future__ import annotations' lets us use modern type hints on older Pythons.
from __future__ import annotations

# queue: thread-safe list for passing events. socket: the network connection.
# threading: background threads. Any: 'any type' for loose type hints.
import queue
import socket
import threading
from typing import Any

# The three protocol helpers from the shared protocol module. Each leading dot is one step up:
# '.' is this package (network), '..' is client, and '...' is iskonnect.
from ...protocol import ProtocolError, encode_frame, read_frame


# This class is the only place in the client that talks to the network. The GUI only
# looks at the events queue, so the window never waits for a socket.
class Connection:
    """One TCP connection to the chat server.

    Everything that happens (connected, a message arrived, the link dropped) is put on
    `events` as (kind, payload). The UI polls `events`; this class never touches a widget.
    """

    def __init__(self) -> None:
        # Creates the object in its 'not connected yet' state.
        """Start disconnected with an empty event queue."""
        # thread-safe hand-off from network threads to the UI
        # The events queue is how this class talks to the GUI: it puts (kind, payload) pairs
        # here, and the GUI reads them later. This is the 'producer / consumer' pattern.
        self.events: "queue.Queue[tuple[str, Any]]" = queue.Queue()
        # None means 'not connected'. A real socket object replaces it after a successful connect.
        self._sock: socket.socket | None = None
        # The file-like reader that read_frame() uses. Also None until connected.
        self._reader = None
        # Lock used when sending, so two threads cannot write to the socket at the same time.
        # stops two threads interleaving bytes of different frames
        self._send_lock = threading.Lock()

    # @property lets the GUI write connection.is_open like a plain attribute.
    @property
    def is_open(self) -> bool:
        """True while a socket is held."""
        return self._sock is not None

    # Start connecting. This returns straight away; the GUI is not frozen while we wait.
    def open(self, host: str, port: int) -> None:
        """Connect in the background; result arrives as 'connected' or 'connect_failed'."""
        # Start a background thread that does the real work.
        threading.Thread(target=self._open_worker, args=(host, port), daemon=True).start()

    # Runs in the background thread. It must never touch the GUI directly; it only
    # reports results through self.events.
    def _open_worker(self, host: str, port: int) -> None:
        """Background thread: connect, announce the result, then start reading."""
        # Try to connect. Any network error is reported as 'connect_failed' and stops here.
        try:
            # Opening a TCP connection starts with a 'handshake' between the two computers. We give it
            # 5 seconds, so a missing server does not wait forever.
            # TCP handshake with the server, 5 s limit
            sock = socket.create_connection((host, port), timeout=5)
            # Remove the 5-second limit now that we are connected, so normal reads can wait.
            # after connecting, reads block until data arrives
            sock.settimeout(None)
            # Send small messages immediately instead of waiting to combine them (low latency).
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # Something went wrong while connecting (for example the server is not running).
        except OSError as error:
            # Report the error to the GUI and finish this thread.
            self.events.put(("connect_failed", error))
            return
        # makefile('rb') gives a reader that returns one line at a time, which is how frames are read.
        # makefile gives a buffered reader for line-based framing
        # Store the socket and reader. Assigning both in one line keeps them in step.
        self._sock, self._reader = sock, sock.makefile("rb")
        # Announce first, so the GUI knows we are connected before any server message arrives.
        # announce first, so no server message can be queued ahead of "connected"
        self.events.put(("connected", (host, port)))
        # Start the reader thread. It runs _read_loop() until the connection ends.
        threading.Thread(target=self._read_loop, args=(self._reader,), daemon=True).start()

    # Reader thread. It takes 'reader' as a parameter so an old reader can be told apart
    # from the current one (see the check below).
    def _read_loop(self, reader) -> None:
        """Background thread: queue incoming messages, answer pings, report disconnects."""
        # Keep reading frames until something ends the loop.
        try:
            while True:
                # Blocks until one whole frame arrives (or the connection closes).
                message = read_frame(reader)
                # If this reader belongs to an older connection (we have since closed or reconnected),
                # stop without reporting anything, so the GUI does not react to old events.
                if reader is not self._reader:          # an old connection: stay quiet
                    return
                # None means the server closed the connection politely.
                if message is None:
                    # Tell the GUI that we have been disconnected.
                    self.events.put(("disconnected", None))
                    return
                # Pings come from the server's heartbeat. Answer them here so the GUI never sees them.
                # Otherwise the server would think this client has gone silent and drop it.
                if message.get("type") == "ping":       # heartbeat is not the UI's business
                    # Reply with a pong, then go back to read the next frame.
                    self.send({"type": "pong"})
                    continue
                # Any other message is passed to the GUI through the events queue.
                self.events.put(("message", message))
        # OSError: the network failed. ProtocolError: the server sent something invalid.
        except (OSError, ProtocolError) as error:
            # Only report the disconnect if this is still the current connection.
            if reader is self._reader:
                self.events.put(("disconnected", error))
        # No matter how the loop ended, close the reader so its file handle is released.
        finally:
            reader.close()

    # Send one message to the server. It returns True if the bytes were sent, False otherwise.
    def send(self, message: dict[str, Any]) -> bool:
        """Encode and send one message; a lock keeps frames from interleaving. Returns success."""
        # Copy the socket into a local variable first: another thread might set self._sock to None
        # while we are working.
        sock = self._sock
        # Not connected yet: nothing to send.
        if sock is None:
            return False
        try:
            # Convert the dictionary to bytes first. This happens outside the lock to keep the lock short.
            frame = encode_frame(message)
            # The lock makes sure only one thread writes at a time, so frames never get mixed together.
            with self._send_lock:
                # sendall keeps writing until every byte is sent
                sock.sendall(frame)
            # Sending worked.
            return True
        except (OSError, ProtocolError) as error:
            # A failed send means the connection is broken. Tell the GUI.
            self.events.put(("disconnected", error))
            return False

    # Close the connection. The GUI calls this when the user disconnects or closes the window.
    def close(self) -> None:
        """Shut down the socket. Events from this old connection are ignored afterwards."""
        # Clear the fields first, so the old reader thread sees that it is no longer current
        # and stops quietly.
        # clear first so the old reader thread stays quiet
        sock, self._sock, self._reader = self._sock, None, None
        # Nothing to close if we were never connected.
        if sock is None:
            return
        # A short list of the two close steps. Each is wrapped in try/except below, so one
        # failing does not stop the other.
        for step in (lambda: sock.shutdown(socket.SHUT_RDWR), sock.close):
            try:
                # Some close steps fail if the socket is already closed. That is harmless, so ignore it.
                step()
            except OSError:
                pass
