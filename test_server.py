"""Protocol and server behaviour: login, rooms, history, bad input, limits."""

# tests for the chat server.
# run all tests with:  python -m unittest -v

from __future__ import annotations

# Standard-library tools used by the test client and server tests.
import json
import select
import socket
import threading
import unittest
from typing import Any, Literal

# Lets a test temporarily change a setting like the rate limit.
from unittest.mock import patch
from iskonnect.protocol import MAX_FRAME_BYTES, ROOMS, encode_frame
from iskonnect.server import ChatServer
from iskonnect.server.config import HISTORY_LIMIT


# A small test client with a buffer for messages that arrive in multiple TCP chunks.
class Peer:
    """Test client that can send and receive server messages."""

    # Connect to the local server and keep a buffer for incoming data.
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.buf = b""

    # Keyword arguments are sent as one protocol message.
    def send(self, **message):
        self.sock.sendall(encode_frame(message))

    def recv(self, timeout: float = 2.0) -> dict[str, Any] | None | Literal["EOF"]:
        """Return the next message, None on timeout, or EOF if the server disconnects."""
        while b"\n" not in self.buf:
            # Wait for data before trying to read from the socket.
            if not select.select([self.sock], [], [], timeout)[0]:
                return None
            data = self.sock.recv(4096)
            if not data:
                return "EOF"
            self.buf += data
        # Keep any later messages in the buffer for the next call.
        line, self.buf = self.buf.split(b"\n", 1)
        return json.loads(line)

    # Use this when the test requires a message rather than a timeout or disconnect.
    def recv_message(self, timeout: float = 2.0) -> dict[str, Any]:
        msg = self.recv(timeout)
        if not isinstance(msg, dict):
            raise AssertionError(f"expected a message, got {msg!r}")
        return msg

    # Read until the requested message arrives, skipping room-count updates if needed.
    def expect(self, kind: str) -> dict[str, Any]:
        msg = self.recv_message()
        while kind != "rooms" and msg["type"] == "rooms":
            msg = self.recv_message()
        assert msg["type"] == kind, f"wanted {kind}, got {msg}"
        return msg

    # Log in and return the successful reply.
    def login(self, name):
        self.send(type="login", username=name)
        return self.expect("login_ok")

    # Join a room and return the server's reply.
    def join(self, room):
        self.send(type="join", room=room)
        return self.expect("joined")

    # Close the connection to the server.
    def close(self):
        self.sock.close()


# Each test starts with its own server.
class ServerTest(unittest.TestCase):
    def setUp(self):
        # Port 0 asks the operating system to choose an available port.
        self.server = ChatServer("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.peers = []

    def tearDown(self):
        # Close clients before stopping the server.
        for p in self.peers:
            p.close()
        self.server.shutdown()
        self.thread.join(3)

    # Create a client and optionally log in and join a room.
    def peer(self, name=None, room=None):
        p = Peer(self.server.port)
        self.peers.append(p)
        if name:
            p.login(name)
        if room:
            p.join(room)
        return p

    # A successful login includes the available rooms and their member counts.
    def test_login_lists_rooms(self):
        ok = self.peer().login("alice")
        self.assertEqual([r["name"] for r in ok["rooms"]], list(ROOMS))
        self.assertTrue(all(r["count"] == 0 for r in ok["rooms"]))

    # Room-count updates should also reach logged-in users outside the changed room.
    def test_room_counts_push_to_clients_outside_changed_rooms(self):
        observer = self.peer("observer", "Book Corner")
        alice = self.peer("alice", "Gaming Hub")
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 1)

        bob = self.peer("bob", "Gaming Hub")
        alice.expect("user_joined")
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 2)

        bob.send(type="leave")
        bob.expect("rooms")
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 1)

    # Switching rooms updates counts for both rooms, including for outside observers.
    def test_room_switch_refreshes_counts_for_room_members(self):
        alice = self.peer("alice", "Gaming Hub")
        bob = self.peer("bob", "Music Lounge")
        observer = self.peer("observer", "Book Corner")
        # Clear earlier count updates so the next reads match the room switch.
        alice.expect("rooms")
        alice.expect("rooms")
        bob.expect("rooms")
        observer.send(type="rooms")
        observer.expect("rooms")

        bob.send(type="join", room="Gaming Hub")
        self.assertEqual(bob.expect("joined")["users"], ["alice", "bob"])
        alice.expect("user_joined")
        counts = {room["name"]: room["count"] for room in alice.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))
        bob.send(type="rooms")
        counts = {room["name"]: room["count"] for room in bob.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))

    # Invalid or already-used usernames are rejected without ending the session.
    def test_username_rules(self):
        self.peer("alice")
        p = self.peer()
        # Usernames are case-insensitive and must also meet the length and format rules.
        for bad in ("ALICE", "alice", "ab", "has space", "x" * 17, "", 5, None):
            p.send(type="login", username=bad)
            err = p.expect("error")
            self.assertIn(err["code"], ("username_taken", "invalid_username"), bad)
        p.login("bob")  # still usable after the failures

    # A disconnected user's username can be used again.
    def test_username_freed_on_disconnect(self):
        a = self.peer("alice")
        a.close()
        # Allow time for the server to detect the disconnect.
        for _ in range(50):
            p = Peer(self.server.port); self.peers.append(p)
            p.send(type="login", username="alice")
            message = p.recv()
            if isinstance(message, dict) and message.get("type") == "login_ok":
                return
            threading.Event().wait(0.05)
        self.fail("username never freed")

    # Chat messages should only reach users in the same room.
    def test_messages_stay_in_room(self):
        a = self.peer("alice", "Gaming Hub")
        b = self.peer("bob", "Gaming Hub")
        c = self.peer("carol", "Music Lounge")
        a.expect("user_joined")
        a.send(type="chat", text="hello gamers")
        for p in (a, b):
            m = p.expect("chat")
            self.assertEqual((m["username"], m["text"], m["room"]),
                             ("alice", "hello gamers", "Gaming Hub"))
        # Carol is in another room, so she should not receive the message.
        self.assertIsNone(c.recv(0.3))

    # A new room member receives the message history and presence updates.
    def test_join_snapshot_history_and_presence(self):
        a = self.peer("alice", "Book Corner")
        for i in range(3):
            a.send(type="chat", text=f"m{i}")
            a.expect("chat")
        b = Peer(self.server.port); self.peers.append(b)
        b.login("bob")
        joined = b.join("Book Corner")
        self.assertEqual(joined["users"], ["alice", "bob"])
        self.assertEqual(joined["history"], 3)
        hist = [b.expect("chat") for _ in range(3)]
        self.assertEqual([m["text"] for m in hist], ["m0", "m1", "m2"])
        self.assertTrue(all(m["history"] for m in hist))
        uj = a.expect("user_joined")
        self.assertEqual((uj["username"], uj["users"]), ("bob", ["alice", "bob"]))
        b.close()
        ul = a.expect("user_left")
        self.assertEqual((ul["username"], ul["users"]), ("bob", ["alice"]))

    # Rooms keep only the latest HISTORY_LIMIT messages.
    def test_history_keeps_latest_messages(self):
        room = "Book Corner"
        alice = self.peer("alice", room)
        messages = [f"message {i}" for i in range(HISTORY_LIMIT + 1)]

        # Raise the rate limit for this test so all messages can be sent.
        with patch("iskonnect.server.config.RATE_MAX", len(messages)):
            for message in messages:
                alice.send(type="chat", text=message)
                alice.expect("chat")

        bob = self.peer("bob")
        self.assertEqual(bob.join(room)["history"], HISTORY_LIMIT)

        history = [bob.expect("chat") for _ in range(HISTORY_LIMIT)]
        self.assertEqual([frame["text"] for frame in history], messages[1:])
        self.assertTrue(all(frame["history"] for frame in history))

    # Leaving or switching rooms affects where chat messages can be sent.
    def test_switch_and_leave(self):
        a = self.peer("alice", "Gaming Hub")
        b = self.peer("bob", "Gaming Hub"); a.recv()
        b.join("Music Lounge")
        self.assertEqual(a.expect("user_left")["users"], ["alice"])
        b.send(type="leave")
        rooms = b.expect("rooms")["rooms"]
        self.assertEqual({r["name"]: r["count"] for r in rooms},
                         {"Gaming Hub": 1, "Music Lounge": 0, "Book Corner": 0})
        b.send(type="chat", text="hi")
        self.assertEqual(b.expect("error")["code"], "not_in_room")
        b.send(type="join", room="Music Lounge")
        b.expect("joined")
        b.send(type="join", room="Music Lounge")
        self.assertEqual(b.expect("error")["code"], "already_in_room")

    # Invalid requests return errors without disconnecting the client.
    def test_bad_requests_are_not_fatal(self):
        p = self.peer()
        p.send(type="chat", text="x");  self.assertEqual(p.expect("error")["code"], "not_in_room")
        p.send(type="join", room="Gaming Hub"); self.assertEqual(p.expect("error")["code"], "not_logged_in")
        p.send(type="nonsense"); self.assertEqual(p.expect("error")["code"], "unknown_type")
        p.send(foo="bar");       self.assertEqual(p.expect("error")["code"], "unknown_type")
        p.login("alice")
        p.send(type="join", room=["x"]); self.assertEqual(p.expect("error")["code"], "unknown_room")
        p.send(type="join", room="Nope"); self.assertEqual(p.expect("error")["code"], "unknown_room")
        p.join("Gaming Hub")
        p.send(type="chat", text="   "); self.assertEqual(p.expect("error")["code"], "empty_message")
        p.send(type="chat", text=123);   self.assertEqual(p.expect("error")["code"], "invalid_message")
        p.send(type="chat", text="x" * 501); self.assertEqual(p.expect("error")["code"], "too_long")
        # Control characters are removed, while emoji stay unchanged.
        p.send(type="chat", text="ok \x00\x07 😀 👨‍👩‍👧")
        self.assertEqual(p.expect("chat")["text"], "ok  😀 👨‍👩‍👧")

    # TCP does not preserve message boundaries, so frames may arrive together or in pieces.
    def test_tcp_coalescing_and_splitting(self):
        p = self.peer("alice", "Gaming Hub")
        one, two = encode_frame({"type": "chat", "text": "one"}), encode_frame({"type": "chat", "text": "two"})
        # Both messages should arrive separately and in order.
        p.sock.sendall(one + two)
        self.assertEqual([p.expect("chat")["text"], p.expect("chat")["text"]], ["one", "two"])
        three = encode_frame({"type": "chat", "text": "three"})
        # Send one message in small pieces to check that the server rebuilds the frame.
        for i in range(0, len(three), 3):
            p.sock.sendall(three[i:i + 3]); threading.Event().wait(0.01)
        self.assertEqual(p.expect("chat")["text"], "three")

    # Malformed or oversized frames should return an error and close the connection.
    def test_garbage_and_oversize_close_connection(self):
        # Try invalid JSON, the wrong JSON shape, invalid UTF-8, deep nesting, and oversized frames.
        for payload in (b"not json\n", b"[1,2]\n", b"\xff\xfe\n", b"[" * 15000 + b"\n",
                        b"x" * (MAX_FRAME_BYTES + 100) + b"\n", b"x" * (MAX_FRAME_BYTES + 100)):
            p = self.peer()
            p.sock.sendall(payload)
            self.assertEqual(p.expect("error")["code"], "bad_frame")
            self.assertEqual(p.recv(), "EOF")
        # A bad connection should not affect new clients.
        self.peer("alice")

    # Sending more than the allowed number of messages should be rate-limited.
    def test_flood_is_rate_limited(self):
        p = self.peer("alice", "Gaming Hub")
        for _ in range(12):
            p.send(type="chat", text="spam")
        kinds = [p.recv_message()["type"] for _ in range(12)]
        self.assertEqual(kinds.count("chat"), 10)
        self.assertEqual(kinds.count("error"), 2)

    # Other room members are notified when a client quits.
    def test_quit_closes_cleanly(self):
        p = self.peer("alice", "Gaming Hub")
        q = self.peer("bob", "Gaming Hub"); p.recv()
        q.send(type="quit")
        self.assertEqual(p.expect("user_left")["username"], "bob")

    # Check that a room-wide message reaches all 60 clients.
    def test_many_clients_broadcast(self):
        peers = [self.peer(f"user{i:02d}", "Gaming Hub") for i in range(60)]
        peers[0].send(type="chat", text="everyone")
        for p in peers:
            while True:
                m = p.recv_message()
                if m["type"] == "chat":
                    self.assertEqual(m["text"], "everyone"); break


if __name__ == "__main__":
    unittest.main()
