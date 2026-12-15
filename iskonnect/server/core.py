"""IsKonnect chat server: lifecycle of the server and of each connection.

Design (kept deliberately simple and safe):
  - one thread per client reads frames           (blocking recv, no polling)
  - one writer thread per client sends frames    (a slow client can never
    stall the server or other users; if its queue fills up it is dropped)
  - ONE lock protects all shared state; nothing blocking happens under it,
    so every user sees messages in the same order
  - every broadcast is JSON-encoded once, then the same bytes are queued
    for each member (chat history is stored already-encoded)
"""

from __future__ import annotations

import logging
import queue
import socket
import threading
import time
from typing import Any

# 'from . import config' loads server/config.py. The dot means 'this package'.
from . import config
# Shared protocol pieces. The two dots (..) mean 'the parent package' (iskonnect).
from ..protocol import ProtocolError, ROOMS, encode_frame, read_frame
# The lines below import the parts of the server. Each part has one job:
#   broadcast -> send updates to many clients, handlers -> react to each message type,
#   room -> one chat room, session -> one connected user, utils -> small helpers.
from .broadcast import BroadcastMixin
from .handlers import HandlersMixin
from .room import Room
from .session import Client
from .utils import error_frame

# The logger for this module. See session.py for why every module uses the same name.
log = logging.getLogger("iskonnect")


# ChatServer gets its methods from three places: its own code (below), HandlersMixin
# (message handlers) and BroadcastMixin (sending). Python 'mixes' them into one class.
# This keeps each file small enough to read in one sitting.
class ChatServer(HandlersMixin, BroadcastMixin):
    """Accepts connections and owns all shared state (clients, usernames, rooms)."""
    # Runs once when we write ChatServer(host, port). 'self' is the new server object.
    def __init__(self, host: str, port: int) -> None:
        """Open the listening socket and create the empty rooms. Port 0 picks a free port."""
        # TCP listening socket: the door that waits for new clients to knock on.
        # TCP listening socket (create_server does socket, bind and listen)
        # create_server() creates the socket, binds it to host:port and starts listening.
        # backlog=128 means up to 128 connections can wait in line before being accepted.
        self.listener = socket.create_server((host, port), backlog=128)
        # accept() normally waits forever. A short timeout lets the loop check whether
        # shutdown() was called, which makes Ctrl+C work.
        self.listener.settimeout(0.25)        # lets Ctrl+C / shutdown work
        # Several threads touch the same data (clients, users, rooms). The lock makes sure
        # only one thread changes that data at a time, so nothing gets mixed up.
        # guards clients, users, rooms and history across all threads
        self.lock = threading.Lock()
        # Every Client that is currently connected (logged in or not).
        self.clients: set[Client] = set()
        # lowercase name -> client, so "Ana" and "ana" count as the same user
        self.users: dict[str, Client] = {}    # casefolded username -> client
        # One Room object for each name in ROOMS, for example 'Gaming Hub'.
        self.rooms = {name: Room(name) for name in ROOMS}
        # An Event is a flag that starts False and can be set to True. shutdown() sets it.
        self._stop = threading.Event()

    # The port is decided by the operating system when we asked for port 0, so we read it back.
    @property
    def port(self) -> int:
        """Port actually being listened on."""
        return self.listener.getsockname()[1]

    # ---------- lifecycle
    # serve_forever() is the main loop of the server. It runs until shutdown() is called.
    def serve_forever(self) -> None:
        """Accept clients until shutdown() is called, then notify everyone and close."""
        log.info("Listening on %s:%d", *self.listener.getsockname()[:2])
        # The heartbeat runs in its own background thread (see _heartbeat_loop below).
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        # The try/finally below makes sure cleanup runs even if the loop crashes or Ctrl+C is pressed.
        try:
            while not self._stop.is_set():
                try:
                    # blocks up to 0.25 s for the next TCP connection
                    conn, addr = self.listener.accept()
                # nothing arrived: loop again and re-check the stop flag
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    log.exception("accept failed")
                    time.sleep(0.1)
                    continue
                # Hand the new connection to _accept(), which sets it up and starts its own thread.
                self._accept(conn, addr)
        # finally always runs, even on Ctrl+C or an error, so cleanup always happens.
        finally:
            self.listener.close()
            self._notify_shutdown()

    def shutdown(self) -> None:
        """Ask serve_forever() to stop; safe to call from another thread."""
        # Setting the Event is enough: the serve_forever loop checks it and then cleans up.
        self._stop.set()

    def _notify_shutdown(self) -> None:
        # Notify all clients that the server is stopping, wait briefly for the messages to be
        # sent, and then close every connection.
        """Tell every client we are stopping, let the message flush, then disconnect."""
        # Copy the list while holding the lock. We do not want to hold the lock while sending.
        with self.lock:
            clients = list(self.clients)
        # Build the shutdown message once; it is the same for everyone.
        notice = error_frame("shutdown",
                             "The server was stopped. Try reconnecting in a moment.")
        for client in clients:
            # Put the notice in each client's outbox. Its writer thread will send it.
            client.send(notice)
            # Then queue the 'stop' marker (None) so each writer finishes after the notice.
            try:
                client.outbox.put_nowait(None)
            except queue.Full:
                pass
        # One shared deadline for all clients. Total waiting is at most FLUSH_TIMEOUT seconds,
        # not FLUSH_TIMEOUT for each client.
        deadline = time.monotonic() + config.FLUSH_TIMEOUT
        for client in clients:
            # Only wait for writers that are still running.
            if client.writer.is_alive():
                client.writer.join(timeout=max(0.0, deadline - time.monotonic()))
            # Close the socket. This also wakes the reader thread blocked in recv for that client.
            client.kill()

    def _heartbeat_loop(self) -> None:
        """Every PING_INTERVAL, ping logged-in clients and drop those silent past IDLE_TIMEOUT."""
        # A ping is the same for every client, so encode it once before the loop.
        ping = encode_frame({"type": "ping"})
        # wait() sleeps PING_INTERVAL seconds, but returns early if shutdown() is called.
        # That is why this uses an Event instead of time.sleep().
        while not self._stop.wait(config.PING_INTERVAL):
            now = time.monotonic()
            # Copy the logged-in clients while holding the lock, then do the slow work without it.
            with self.lock:
                clients = [c for c in self.clients if c.username is not None]
            for client in clients:
                # last_seen is updated every time a message arrives from this client.
                # If it has been too long, the client is considered dead and is dropped.
                if now - client.last_seen > config.IDLE_TIMEOUT:
                    log.info("%s timed out (no response)", client.label)
                    self._drop(client)
                else:
                    # Still alive: send a ping. A healthy client answers with a 'pong' message.
                    client.send(ping)

    def _accept(self, conn: socket.socket, addr: Any) -> None:
        # Runs in the accept loop for each new connection. The name starts with _ because
        # only ChatServer uses it (a convention meaning 'internal').
        """Configure a new socket and start its thread, or refuse it if the server is full."""
        # Set up the new socket. Any failure here means the connection is unusable, so close it.
        try:
            # None = no timeout: reads wait for as long as needed.
            conn.settimeout(None)
            # send small chat frames immediately (no Nagle delay)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # low latency
            # SO_KEEPALIVE asks the OS to probe silent connections, so dead ones are noticed.
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)   # detect dead peers
        except OSError:
            conn.close()
            return

        # client stays None unless we successfully register the new connection below.
        client = None
        # Lock the clients set while checking its size and adding to it. Doing these two steps
        # together means two connections cannot both squeeze in when only one slot is left.
        with self.lock:
            # check the limit and register in one locked step
            if len(self.clients) < config.MAX_CLIENTS:
                client = Client(conn, addr)
                self.clients.add(client)

        # client is None only when the server is already full. Tell the newcomer and close.
        if client is None:
            try:
                # Give the message a short time (1 second) to leave, then close. We do not want a
                # stuck newcomer to hold up the server.
                conn.settimeout(1.0)
                conn.sendall(error_frame("server_full", "Server is full, try again later"))
            except OSError:
                pass
            conn.close()
            return

        # Each client gets its own reader thread running _serve_client(). daemon=True means the
        # thread will not keep the program running after the main thread ends.
        threading.Thread(target=self._serve_client, args=(client,), daemon=True).start()

    # ---------- per-client loop: everything a single connection needs after it is accepted
    # ---------- per-client loop
    def _serve_client(self, client: Client) -> None:
        """Reader thread for one client: read frames and dispatch until the connection ends."""
        # Start the writer thread first, so anything sent to this client gets delivered.
        client.writer.start()
        # If a client connects but never logs in, a timer drops it after LOGIN_TIMEOUT seconds.
        # threading.Timer runs the function once after a delay, in its own thread.
        login_timer = threading.Timer(config.LOGIN_TIMEOUT, self._login_timeout, args=(client,))
        login_timer.daemon = True
        # Start the timer. login_timer.cancel() below stops it if the client logs in in time.
        login_timer.start()
        # Log the new connection and its address (useful when debugging).
        log.info("connected: %s", client.addr)
        # This loop reads and handles messages from this one client until the connection ends.
        try:
            # Each pass of this loop handles exactly one message.
            while True:
                # Inner try: only errors from reading the socket are caught here.
                try:
                    # blocks until one complete newline-terminated frame arrives
                    message = read_frame(client.rfile)
                except ProtocolError as error:
                    # The client sent something that is not a valid frame. Tell them and close the connection,
                    # because we no longer know where the next message starts.
                    client.send(error_frame("bad_frame", str(error)))
                    break
                # An OSError means the socket broke (for example the client disconnected). Stop the loop.
                except OSError:
                    break
                # None means the other side closed the connection
                if message is None:
                    break
                # any message proves the client is still alive
                client.last_seen = time.monotonic()
                if not self._dispatch(client, message):
                    break
        # Any other unexpected error is logged with its full traceback and then the loop ends.
        except Exception:
            log.exception("unexpected error with %s", client.label)
        # finally runs however the loop ended: normally, after an error, or by being dropped.
        finally:
            # The client has connected and been handled, so the login timer is no longer needed.
            login_timer.cancel()
            # always free the name and room, however the loop ended
            self._remove(client)
            # Close the socket and free the thread's resources.
            client.close()
            log.info("disconnected: %s", client.label)

    def _drop(self, client: Client) -> None:
        """Disconnect a client now and free its name and room immediately.

        kill() closes the connection, but on some systems (Windows) that does not
        wake the thread blocked reading from it, so we clean up here instead of
        waiting for that thread. _remove() is safe to run twice.
        """
        client.kill()
        self._remove(client)

    def _login_timeout(self, client: Client) -> None:
        """Drop a connection that never logged in within LOGIN_TIMEOUT."""
        if client.username is None:
            log.info("login timeout: %s", client.addr)
            self._drop(client)

    # This is also called by _drop() and by the login timeout. It can run more than once
    # for the same client, so each step checks first that there is still something to remove.
    def _remove(self, client: Client) -> None:
        """Free the client's room and username and update the others. Safe to call twice."""
        # Take the lock: removing a client changes shared data that other threads read.
        with self.lock:
            # Remove the client from the set of connected clients.
            self.clients.discard(client)
            # Remember the room before we clear it, so we can update its members afterwards.
            affected_room = client.room
            # Tell the room the user left, if they were in one.
            self._leave_room(client)
            # If they had logged in, release their username so someone else can use it.
            if client.username is not None:
                key = client.username.casefold()
                # Only delete the entry if it still points at THIS client. A newer client with the
                # same name must not be removed by mistake.
                if self.users.get(key) is client:
                    del self.users[key]
            # Room counts changed, so update everyone who is logged in.
            if affected_room is not None:
                self._broadcast_room_counts(exclude_rooms=(affected_room,))
