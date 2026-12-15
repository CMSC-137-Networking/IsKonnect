"""Manage TCP connections and client sessions for IsKonnect."""

from __future__ import annotations

import logging
import queue
import socket
import threading
import time
from typing import Any

from . import config
from ..protocol import ProtocolError, ROOMS, encode_frame, read_frame
from .broadcast import BroadcastMixin
from .handlers import HandlersMixin
from .room import Room
from .session import Client
from .utils import error_frame

log = logging.getLogger("iskonnect")


class ChatServer(HandlersMixin, BroadcastMixin):
    """Track connected clients, logged-in users and chat rooms."""

    def __init__(self, host: str, port: int) -> None:
        """Open the listening socket and create the rooms."""
        # The backlog limits pending connections waiting for accept().
        self.listener = socket.create_server((host, port), backlog=128)
        self.listener.settimeout(0.25)  # Recheck the stop flag while idle.

        # One lock protects changes to clients, usernames and room state.
        self.lock = threading.Lock()
        self.clients: set[Client] = set()  # Includes clients awaiting login
        self.users: dict[str, Client] = {}  # Keyed by casefolded username
        self.rooms = {name: Room(name) for name in ROOMS}
        self._stop = threading.Event()

    @property
    def port(self) -> int:
        """Return the bound port, including the one chosen by the OS for port 0."""
        return self.listener.getsockname()[1]

    def serve_forever(self) -> None:
        """Accept new connections until shutdown, then notify clients."""
        log.info("Listening on %s:%d", *self.listener.getsockname()[:2])
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

        try:
            while not self._stop.is_set():
                try:
                    conn, addr = self.listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    log.exception("accept failed")
                    time.sleep(0.1)
                    continue
                self._accept(conn, addr)
        finally:
            self.listener.close()
            self._notify_shutdown()

    def shutdown(self) -> None:
        """Signal the accept and heartbeat loops to stop."""
        self._stop.set()

    def _notify_shutdown(self) -> None:
        """Queue a shutdown notice and give writers time to send it."""
        # Copy the clients so we can wait for writers outside the lock.
        with self.lock:
            clients = list(self.clients)

        notice = error_frame("shutdown",
                             "The server was stopped. Try reconnecting in a moment.")
        for client in clients:
            client.send(notice)
            # None tells the writer to stop after sending queued frames.
            try:
                client.outbox.put_nowait(None)
            except queue.Full:
                pass

        # All writers share one deadline, regardless of the client count.
        deadline = time.monotonic() + config.FLUSH_TIMEOUT
        for client in clients:
            if client.writer.is_alive():
                client.writer.join(timeout=max(0.0, deadline - time.monotonic()))
            client.kill()

    def _heartbeat_loop(self) -> None:
        """Ping logged-in clients and disconnect those silent past the timeout."""
        ping = encode_frame({"type": "ping"})
        # A shutdown request wakes the heartbeat thread immediately.
        while not self._stop.wait(config.PING_INTERVAL):
            now = time.monotonic()
            with self.lock:
                clients = [c for c in self.clients if c.username is not None]
            for client in clients:
                if now - client.last_seen > config.IDLE_TIMEOUT:
                    log.info("%s timed out (no response)", client.label)
                    self._drop(client)
                else:
                    client.send(ping)

    def _accept(self, conn: socket.socket, addr: Any) -> None:
        """Register the connection or reject it if the server is full."""
        try:
            conn.settimeout(None)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Reduce chat latency
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)  # Probe idle connections
        except OSError:
            conn.close()
            return

        # Check capacity and register the client under the same lock.
        client = None
        with self.lock:
            if len(self.clients) < config.MAX_CLIENTS:
                client = Client(conn, addr)
                self.clients.add(client)

        if client is None:
            try:
                # Limit how long a slow connection can delay the accept loop.
                conn.settimeout(1.0)
                conn.sendall(error_frame("server_full", "Server is full, try again later"))
            except OSError:
                pass
            conn.close()
            return

        # A separate reader lets the server keep accepting connections.
        threading.Thread(target=self._serve_client, args=(client,), daemon=True).start()

    def _serve_client(self, client: Client) -> None:
        """Read and dispatch frames while a separate writer sends replies."""
        client.writer.start()
        # Enforce the login deadline even if the reader is waiting for data.
        login_timer = threading.Timer(config.LOGIN_TIMEOUT, self._login_timeout, args=(client,))
        login_timer.daemon = True
        login_timer.start()
        log.info("connected: %s", client.addr)

        try:
            while True:
                try:
                    message = read_frame(client.rfile)
                except ProtocolError as error:
                    client.send(error_frame("bad_frame", str(error)))
                    break
                except OSError:
                    break

                if message is None:
                    break
                # Any valid frame counts as activity, including a pong.
                client.last_seen = time.monotonic()
                if not self._dispatch(client, message):
                    break
        except Exception:
            log.exception("unexpected error with %s", client.label)
        finally:
            login_timer.cancel()
            self._remove(client)
            client.close()
            log.info("disconnected: %s", client.label)

    def _drop(self, client: Client) -> None:
        """Release the session immediately, even if the reader is still blocked."""
        client.kill()
        self._remove(client)

    def _login_timeout(self, client: Client) -> None:
        """Disconnect clients still awaiting login when the timer fires."""
        if client.username is None:
            log.info("login timeout: %s", client.addr)
            self._drop(client)

    def _remove(self, client: Client) -> None:
        """Release room membership and username. Safe to call twice."""
        with self.lock:
            self.clients.discard(client)
            affected_room = client.room
            self._leave_room(client)

            if client.username is not None:
                key = client.username.casefold()
                # A new connection may already have claimed the same name.
                if self.users.get(key) is client:
                    del self.users[key]

            if affected_room is not None:
                self._broadcast_room_counts(exclude_rooms=(affected_room,))
