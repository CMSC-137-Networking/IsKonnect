#server.py

'''
IsKonnect chat server.

Design (kept deliberately simple and safe):
  - one thread per client reads frames           (blocking recv, no polling)
  - one writer thread per client sends frames    (a slow client can never
    stall the server or other users; if its queue fills up it is dropped)
  - ONE lock protects all shared state; nothing blocking happens under it,
    so every user sees messages in the same order
  - every broadcast is JSON-encoded once, then the same bytes are queued
    for each member (chat history is stored already-encoded)
'''

import argparse
import logging
import queue
import socket
import sys
import threading
import time
import unicodedata
from collections import deque
from typing import Any, Optional

from protocol import (
    DEFAULT_PORT,
    MAX_TEXT_CHARS,
    ROOMS,
    USERNAME_PATTERN,
    ProtocolError,
    encode_frame,
    read_frame,
)

log = logging.getLogger("iskonnect")

MAX_CLIENTS = 200        # connections allowed at once
HISTORY_LIMIT = 50       # messages remembered per room
OUTBOX_SIZE = 256        # frames queued per client before it is dropped
LOGIN_TIMEOUT = 30.0     # seconds a new connection has to log in
FLUSH_TIMEOUT = 2.0      # seconds to deliver queued frames when closing
PING_INTERVAL = 20.0     # seconds between heartbeat pings
IDLE_TIMEOUT = 60.0      # drop a logged-in client silent for this long
RATE_WINDOW = 5.0        # flood control: at most RATE_MAX chats ...
RATE_MAX = 10            # ... per RATE_WINDOW seconds, per user


def error_frame(code: str, message: str) -> bytes:
    return encode_frame({"type": "error", "code": code, "message": message})


def clean_text(text: str) -> str:
    """Drop control characters (keep newline/tab) and surrogates, then trim."""
    kept = (
        ch for ch in text
        if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cs")
    )
    return "".join(kept).strip()


class Room:
    def __init__(self, name: str) -> None:
        self.name = name
        self.members: set["Client"] = set()
        self.history: deque[bytes] = deque(maxlen=HISTORY_LIMIT)  # encoded frames

    def usernames(self) -> list[str]:
        return sorted((c.username for c in self.members), key=str.casefold)

def lan_address() -> str:
    """Return the server's LAN IP. No packets are sent; the UDP connect only picks a route."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    
class Client:
    def __init__(self, sock: socket.socket, addr: Any) -> None:
        self.sock = sock
        self.addr = addr
        self.rfile = sock.makefile("rb")
        self.outbox: "queue.Queue[Optional[bytes]]" = queue.Queue(maxsize=OUTBOX_SIZE)
        self.writer = threading.Thread(target=self._write_loop, daemon=True)
        self.username: Optional[str] = None   # changed only under server lock
        self.room: Optional[Room] = None      # changed only under server lock
        self.closed = False
        self.last_seen = time.monotonic()
        self._chat_times: deque[float] = deque()

    @property
    def label(self) -> str:
        return self.username or str(self.addr)

    def send(self, frame: bytes) -> None:
        """Queue a frame. Never blocks; drops the client if it cannot keep up."""
        if self.closed:
            return
        try:
            self.outbox.put_nowait(frame)
        except queue.Full:
            log.warning("%s is too slow, disconnecting", self.label)
            self.kill()

    def kill(self) -> None:
        """Abort the connection now. Wakes the reader and writer threads."""
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def close(self) -> None:
        """Deliver whatever is already queued, then release the socket."""
        try:
            self.outbox.put_nowait(None)      # tells the writer to finish
        except queue.Full:
            self.kill()                       # hopelessly behind: drop it
        self.writer.join(timeout=FLUSH_TIMEOUT)
        self.kill()
        self.writer.join(timeout=FLUSH_TIMEOUT)
        try:
            self.rfile.close()
        finally:
            self.sock.close()

    def allow_chat(self) -> bool:
        now = time.monotonic()
        while self._chat_times and now - self._chat_times[0] > RATE_WINDOW:
            self._chat_times.popleft()
        if len(self._chat_times) >= RATE_MAX:
            return False
        self._chat_times.append(now)
        return True

    def _write_loop(self) -> None:
        try:
            while True:
                frame = self.outbox.get()
                if frame is None:
                    return
                self.sock.sendall(frame)
        except OSError:
            self.kill()


class ChatServer:
    def __init__(self, host: str, port: int) -> None:
        self.listener = socket.create_server((host, port), backlog=128)
        self.listener.settimeout(0.25)        # lets Ctrl+C / shutdown work
        self.lock = threading.Lock()
        self.clients: set[Client] = set()
        self.users: dict[str, Client] = {}    # casefolded username -> client
        self.rooms = {name: Room(name) for name in ROOMS}
        self._stop = threading.Event()

    @property
    def port(self) -> int:
        return self.listener.getsockname()[1]

    # ---------------------------------------------------------- lifecycle

    def serve_forever(self) -> None:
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
        self._stop.set()

    def _notify_shutdown(self) -> None:
        """Tell every client we are stopping, let the message flush, then disconnect."""
        with self.lock:
            clients = list(self.clients)
        notice = error_frame("shutdown",
                             "The server was stopped. Try reconnecting in a moment.")
        for client in clients:
            client.send(notice)
            try:
                client.outbox.put_nowait(None)
            except queue.Full:
                pass
        deadline = time.monotonic() + FLUSH_TIMEOUT
        for client in clients:
            if client.writer.is_alive():
                client.writer.join(timeout=max(0.0, deadline - time.monotonic()))
            client.kill()

    def _heartbeat_loop(self) -> None:
        ping = encode_frame({"type": "ping"})
        while not self._stop.wait(PING_INTERVAL):
            now = time.monotonic()
            with self.lock:
                clients = [c for c in self.clients if c.username is not None]
            for client in clients:
                if now - client.last_seen > IDLE_TIMEOUT:
                    log.info("%s timed out (no response)", client.label)
                    self._drop(client)
                else:
                    client.send(ping)

    def _accept(self, conn: socket.socket, addr: Any) -> None:
        try:
            conn.settimeout(None)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # low latency
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)   # detect dead peers
        except OSError:
            conn.close()
            return

        client = None
        with self.lock:
            if len(self.clients) < MAX_CLIENTS:
                client = Client(conn, addr)
                self.clients.add(client)

        if client is None:
            try:
                conn.settimeout(1.0)
                conn.sendall(error_frame("server_full", "Server is full, try again later"))
            except OSError:
                pass
            conn.close()
            return

        threading.Thread(target=self._serve_client, args=(client,), daemon=True).start()

    # ------------------------------------------------------ per-client loop

    def _serve_client(self, client: Client) -> None:
        client.writer.start()
        login_timer = threading.Timer(LOGIN_TIMEOUT, self._login_timeout, args=(client,))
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
        """Disconnect a client now and free its name and room immediately.

        kill() closes the connection, but on some systems (Windows) that does not
        wake the thread blocked reading from it, so we clean up here instead of
        waiting for that thread. _remove() is safe to run twice.
        """
        client.kill()
        self._remove(client)
        
    def _login_timeout(self, client: Client) -> None:
        if client.username is None:
            log.info("login timeout: %s", client.addr)
            self._drop(client)

    def _remove(self, client: Client) -> None:
        with self.lock:
            self.clients.discard(client)
            affected_room = client.room
            self._leave_room(client)
            if client.username is not None:
                key = client.username.casefold()
                if self.users.get(key) is client:
                    del self.users[key]
            if affected_room is not None:
                self._broadcast_room_counts(exclude_rooms=(affected_room,))

    # ------------------------------------------------------------ handlers

    def _dispatch(self, client: Client, message: dict[str, Any]) -> bool:
        """Handle one message. Returns False when the connection should end."""
        kind = message.get("type")
        if kind == "login":
            self._on_login(client, message)
        elif kind == "join":
            self._on_join(client, message)
        elif kind == "leave":
            self._on_leave(client)
        elif kind == "chat":
            self._on_chat(client, message)
        elif kind == "rooms":
            self._on_rooms(client)
        elif kind == "pong":
            pass
        elif kind == "quit":
            if client.username is not None:
                log.info("logged out: %s", client.username)
            return False
        else:
            client.send(error_frame("unknown_type", "Unknown message type"))
        return True

    def _room_counts(self) -> list[dict[str, Any]]:      # call with lock held
        return [{"name": r.name, "count": len(r.members)} for r in self.rooms.values()]

    def _on_login(self, client: Client, message: dict[str, Any]) -> None:
        name = message.get("username")
        if client.username is not None:
            client.send(error_frame("already_logged_in", "You are already logged in"))
            return
        if not isinstance(name, str) or not USERNAME_PATTERN.fullmatch(name):
            client.send(error_frame(
                "invalid_username",
                "Username must be 3-16 characters: letters, numbers, _ . -"))
            return
        key = name.casefold()
        with self.lock:
            if key in self.users:
                client.send(error_frame("username_taken", "That username is already in use"))
                return
            client.username = name
            self.users[key] = client
            client.send(encode_frame(
                {"type": "login_ok", "username": name, "rooms": self._room_counts()}))
        log.info("login: %s", name)

    def _on_rooms(self, client: Client) -> None:
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return
        with self.lock:
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))

    def _on_join(self, client: Client, message: dict[str, Any]) -> None:
        if client.username is None:
            client.send(error_frame("not_logged_in", "Log in first"))
            return
        name = message.get("room")
        room = self.rooms.get(name) if isinstance(name, str) else None
        if room is None:
            client.send(error_frame("unknown_room", "That room does not exist"))
            return
        with self.lock:
            if client.room is room:
                client.send(error_frame("already_in_room", "You are already in that room"))
                return
            previous_room = client.room
            self._leave_room(client)              # switching rooms leaves the old one
            room.members.add(client)
            client.room = room
            users = room.usernames()
            # snapshot + live updates are atomic under the lock: no gaps, no duplicates
            client.send(encode_frame({
                "type": "joined", "room": room.name,
                "users": users, "history": len(room.history)}))
            for frame in room.history:
                client.send(frame)
            self._broadcast(room, {
                "type": "user_joined", "room": room.name,
                "username": client.username, "users": users}, exclude=client)
            if previous_room is None:
                self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            else:
                self._broadcast_room_counts(exclude=client)
        log.info("%s joined %s", client.username, room.name)

    def _on_leave(self, client: Client) -> None:
        if client.room is None:
            client.send(error_frame("not_in_room", "You are not in a room"))
            return
        with self.lock:
            room = client.room
            if room is None:                      # already gone (for example dropped)
                client.send(error_frame("not_in_room", "You are not in a room"))
                return
            self._leave_room(client)
            self._broadcast_room_counts(exclude=client, exclude_rooms=(room,))
            client.send(encode_frame({"type": "rooms", "rooms": self._room_counts()}))
            
    def _on_chat(self, client: Client, message: dict[str, Any]) -> None:
        if client.room is None:
            client.send(error_frame("not_in_room", "Join a room before chatting"))
            return
        text = message.get("text")
        if not isinstance(text, str):
            client.send(error_frame("invalid_message", "Chat needs a text string"))
            return
        text = clean_text(text)
        if not text:
            client.send(error_frame("empty_message", "Message is empty"))
            return
        if len(text) > MAX_TEXT_CHARS:
            client.send(error_frame(
                "too_long", f"Message is over {MAX_TEXT_CHARS} characters"))
            return
        if not client.allow_chat():
            client.send(error_frame("rate_limited", "You are sending messages too fast"))
            return
        with self.lock:
            room = client.room
            if room is None:                      # dropped or left since the check above
                client.send(error_frame("not_in_room", "Join a room before chatting"))
                return
            chat = {"type": "chat", "room": room.name, "username": client.username,
                    "text": text, "ts": int(time.time())}
            room.history.append(encode_frame({**chat, "history": True}))
            self._broadcast(room, chat)           # sender gets it too (one source of truth)

    # ------------------------------------------- helpers (lock must be held)

    def _leave_room(self, client: Client) -> None:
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
        frame = encode_frame(message)             # encode once, send to everyone
        for member in room.members:
            if member is not exclude:
                member.send(frame)

    def _broadcast_room_counts(self, exclude: Optional[Client] = None,
                               exclude_rooms: tuple[Room, ...] = ()) -> None:
        """Push room counts to clients not already receiving affected-room presence."""
        frame = encode_frame({"type": "rooms", "rooms": self._room_counts()})
        for member in self.users.values():
            if member is not exclude and member.room not in exclude_rooms:
                member.send(frame)


def main() -> None:
    parser = argparse.ArgumentParser(description="IsKonnect chat server")
    parser.add_argument("--host", default="0.0.0.0", help="address to bind (default: all)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")
    try:
        server = ChatServer(args.host, args.port)
        shown_host = lan_address() if args.host == "0.0.0.0" else args.host
        log.info("Clients connect to %s:%d", shown_host, server.port)
    except OSError as error:
        log.error("Cannot start server on %s:%d: %s", args.host, args.port, error)
        sys.exit(1)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down")


if __name__ == "__main__":
    main()
