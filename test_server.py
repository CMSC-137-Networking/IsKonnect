"""Protocol and server behaviour: login, rooms, history, bad input, limits."""
#test_server.py
# run with:  python -m unittest -v

# 'from __future__ import annotations' lets the type hints below be written as plain names.
from __future__ import annotations

# Standard library: json (decode replies), select (wait for data with a timeout),
# socket (the network), threading (run the server in the background), unittest (the test framework).
import json
import select
import socket
import threading
import unittest
# typing helpers: Any means 'any type', Literal means one of the listed values.
from typing import Any, Literal

# patch temporarily changes a setting (for example RATE_MAX) during one test.
from unittest.mock import patch
# The protocol pieces the tests use: the frame size limit, the room names, and the encoder.
from iskonnect.protocol import MAX_FRAME_BYTES, ROOMS, encode_frame
# The server under test.
from iskonnect.server import ChatServer
# The history size, used to check that old messages are dropped in the right way.
from iskonnect.server.config import HISTORY_LIMIT


# Peer is a minimal test client. It has its own receive buffer so the tests can check
# TCP behaviour such as messages arriving in pieces.
class Peer:
    """Bare-bones test client with its own buffer (so we can test TCP chunking)."""

    # Connect to the server on this computer at the given port, with a 3-second limit.
    def __init__(self, port):
        # Store bytes that arrived but have not been turned into a message yet.
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.buf = b""
# Send a message. Keyword arguments become the dictionary, e.g. send(type='login', username='ana').

    def send(self, **message):
        self.sock.sendall(encode_frame(message))
# Helper for the methods below, see recv() for the important logic.

    def recv(self, timeout: float = 2.0) -> dict[str, Any] | None | Literal["EOF"]:
        # Return the next message: a dict, None on timeout, or 'EOF' if the server closed the connection.
        """Next message as dict, None on timeout, 'EOF' when the server closed."""
        # Keep reading until the buffer holds a complete line (one that ends with a newline).
        while b"\n" not in self.buf:
            # Wait up to 'timeout' seconds for data to arrive. An empty result means nothing came.
            if not select.select([self.sock], [], [], timeout)[0]:
                # Nothing arrived in time: return None so the test can decide what that means.
                return None
            # Read up to 4096 bytes. The data may hold a partial message, a full one, or several.
            data = self.sock.recv(4096)
            # An empty read means the other side closed the connection.
            if not data:
                return "EOF"
            # Add the new bytes to the buffer, then go back and check for a complete line.
            self.buf += data
        # Cut off the first complete line. split(..., 1) splits only once, at the first newline.
        line, self.buf = self.buf.split(b"\n", 1)
        # Turn the line of bytes into a Python dictionary.
        return json.loads(line)

    # Like recv(), but it must return a message. If it cannot, the test fails with a clear message.
    def recv_message(self, timeout: float = 2.0) -> dict[str, Any]:
        msg = self.recv(timeout)
        if not isinstance(msg, dict):
            raise AssertionError(f"expected a message, got {msg!r}")
        return msg

    # Read messages until the one we want arrives. Each expect() call checks its type.
    def expect(self, kind: str) -> dict[str, Any]:
        msg = self.recv_message()
        # Room-count updates ('rooms') can arrive at any time. Skip them unless the test asked for them.
        while kind != "rooms" and msg["type"] == "rooms":
            msg = self.recv_message()
        # If the type is wrong, the message shows exactly what arrived instead.
        assert msg["type"] == kind, f"wanted {kind}, got {msg}"
        return msg

    # Helper: send a login and return the reply, which must be login_ok.
    def login(self, name):
        self.send(type="login", username=name)
        return self.expect("login_ok")

    # Helper: send a join and return the reply, which must be 'joined'.
    def join(self, room):
        self.send(type="join", room=room)
        return self.expect("joined")

    # Close the socket. The server then sees the client disconnect.
    def close(self):
        self.sock.close()


# Tests for the whole server. Each test gets a fresh server in setUp.
class ServerTest(unittest.TestCase):
    # setUp runs before every test.
    def setUp(self):
        # Port 0 lets the operating system pick any free port, so tests never clash with each other.
        self.server = ChatServer("127.0.0.1", 0)
        # Run serve_forever in a background thread, so the test code can keep running.
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        # A list of every Peer this test made, so tearDown can close them all.
        self.peers = []

    # tearDown runs after every test, pass or fail, to clean up.
    def tearDown(self):
        # Close each client socket first.
        for p in self.peers:
            p.close()
        # Stop the server, then wait up to 3 seconds for its thread to finish.
        self.server.shutdown()
        self.thread.join(3)

    # Helper for the tests: make a new client and optionally log in and join a room.
    def peer(self, name=None, room=None):
        p = Peer(self.server.port)
        self.peers.append(p)
        # Only log in when a name is given.
        if name:
            p.login(name)
        # Only join when a room is given.
        if room:
            p.join(room)
        return p

    # A successful login returns the list of rooms. Every room starts with 0 members.
    def test_login_lists_rooms(self):
        # Log in as alice.
        ok = self.peer().login("alice")
        # The rooms must come back in the same order as ROOMS in the protocol.
        self.assertEqual([r["name"] for r in ok["rooms"]], list(ROOMS))
        # A brand-new server has nobody in any room.
        self.assertTrue(all(r["count"] == 0 for r in ok["rooms"]))

    # When someone joins or leaves a room, the other logged-in people must get new room counts.
    # This test checks that the counts reach a user who is NOT in the changed room.
    def test_room_counts_push_to_clients_outside_changed_rooms(self):
        # observer is in Book Corner, which is not the room that will change.
        observer = self.peer("observer", "Book Corner")
        # alice joins Gaming Hub, so Gaming Hub's count becomes 1.
        alice = self.peer("alice", "Gaming Hub")
        # The observer receives the room list and sees Gaming Hub has 1 member.
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 1)

        # bob also joins Gaming Hub. Alice gets a 'user_joined' message.
        bob = self.peer("bob", "Gaming Hub")
        # Alice's client receives the join. We wait for it so the next read is in order.
        alice.expect("user_joined")
        # The observer now sees Gaming Hub with 2 members.
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 2)

        # bob leaves. He gets a 'rooms' reply to his leave request.
        bob.send(type="leave")
        # Wait for bob's reply first.
        bob.expect("rooms")
        # The observer sees the count drop back to 1.
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual(counts["Gaming Hub"], 1)

    # Switching rooms updates the counts in BOTH rooms, for everyone who needs to know.
    def test_room_switch_refreshes_counts_for_room_members(self):
        # alice is in Gaming Hub.
        alice = self.peer("alice", "Gaming Hub")
        # bob is in Music Lounge.
        bob = self.peer("bob", "Music Lounge")
        # observer is in Book Corner.
        observer = self.peer("observer", "Book Corner")
        # Read the room-count messages that the join caused, so later reads start clean.
        alice.expect("rooms")
        # A second read takes the next count message.
        alice.expect("rooms")
        # bob's own join reply.
        bob.expect("rooms")
        # The observer asks for the rooms directly.
        observer.send(type="rooms")
        # Read the reply.
        observer.expect("rooms")

        # bob switches from Music Lounge to Gaming Hub.
        bob.send(type="join", room="Gaming Hub")
        # bob's 'joined' reply lists the users now in Gaming Hub, in alphabetical order.
        self.assertEqual(bob.expect("joined")["users"], ["alice", "bob"])
        # alice receives the join notice.
        alice.expect("user_joined")
        # alice sees Gaming Hub with 2 members and Music Lounge with 0 (bob has left it).
        counts = {room["name"]: room["count"] for room in alice.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))
        # The observer sees the same numbers.
        counts = {room["name"]: room["count"] for room in observer.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))
        # bob also asks for the room list himself and sees the same numbers.
        bob.send(type="rooms")
        counts = {room["name"]: room["count"] for room in bob.expect("rooms")["rooms"]}
        self.assertEqual((counts["Gaming Hub"], counts["Music Lounge"]), (2, 0))

    # Username rules: these must all be rejected, while a valid name still works afterwards.
    def test_username_rules(self):
        # alice takes her name first.
        self.peer("alice")
        # p is a second client that has not logged in yet.
        p = self.peer()
        # Each of these is invalid: uppercase or taken names, too short, spaces, too long, empty, not text.
        # ('ALICE' is taken because usernames ignore case: it is the same name as 'alice'.)
        for bad in ("ALICE", "alice", "ab", "has space", "x" * 17, "", 5, None):
            # Try the login. The server must refuse it with an error.
            p.send(type="login", username=bad)
            # The reply must be an error message.
            err = p.expect("error")
            # Check the error code is one of the two expected ones. The 'bad' value is shown if this fails.
            self.assertIn(err["code"], ("username_taken", "invalid_username"), bad)
        # The failures did not break the connection: a valid name still works.
        p.login("bob")  # still usable after the failures

    # After a client disconnects, its username should become free again.
    def test_username_freed_on_disconnect(self):
        # alice logs in, then disconnects.
        a = self.peer("alice")
        # Close her socket.
        a.close()
        # The server does not notice instantly, so try for up to 50 times, 0.05 s apart (about 2.5 s).
        for _ in range(50):          # wait for server to notice
            # A new client tries to take the name 'alice'.
            p = Peer(self.server.port); self.peers.append(p)
            # Send the login request.
            p.send(type="login", username="alice")
            # Read the reply.
            message = p.recv()
            # A login_ok means the name is free again. The test passes.
            if isinstance(message, dict) and message.get("type") == "login_ok":
                # Returning here ends the test early on success.
                return
            # Not free yet: wait a moment and try again.
            threading.Event().wait(0.05)
        # All 50 tries failed, so fail the test with a message.
        self.fail("username never freed")

    # Messages sent to a room must reach only the people in that room.
    def test_messages_stay_in_room(self):
        # alice and bob are in Gaming Hub.
        a = self.peer("alice", "Gaming Hub")
        b = self.peer("bob", "Gaming Hub")
        # carol is in Music Lounge, a different room.
        c = self.peer("carol", "Music Lounge")
        # Wait until bob's arrival is announced, so the next message is only about the chat.
        a.expect("user_joined")                   # bob arrived
        # alice sends a chat message.
        a.send(type="chat", text="hello gamers")
        # alice and bob (both in the room) must receive it.
        for p in (a, b):
            # Read the chat message from each of them.
            m = p.expect("chat")
            # Check the sender, text and room are all correct.
            self.assertEqual((m["username"], m["text"], m["room"]),
                             ("alice", "hello gamers", "Gaming Hub"))
        # carol must receive nothing. A short wait (0.3 s) returns None if no message arrived.
        self.assertIsNone(c.recv(0.3))

    # A new member who joins a room must receive the room's history, then the live messages.
    def test_join_snapshot_history_and_presence(self):
        # alice sends three messages to Book Corner, and waits for each to be echoed back.
        a = self.peer("alice", "Book Corner")
        for i in range(3):
            a.send(type="chat", text=f"m{i}")
            # Each chat is echoed back to the sender as well.
            a.expect("chat")
        # bob connects and logs in, but does not join yet.
        b = Peer(self.server.port); self.peers.append(b)
        b.login("bob")
        # bob joins Book Corner. The reply says how many history messages will follow.
        joined = b.join("Book Corner")
        # Only alice is in the room before bob joins.
        self.assertEqual(joined["users"], ["alice", "bob"])
        # The reply reports 3 messages of history.
        self.assertEqual(joined["history"], 3)
        # Read the three history messages.
        hist = [b.expect("chat") for _ in range(3)]
        # They must come back in the same order they were sent.
        self.assertEqual([m["text"] for m in hist], ["m0", "m1", "m2"])
        # Each replayed message is marked as history, so the GUI can label it.
        self.assertTrue(all(m["history"] for m in hist))
        # alice sees bob arrive.
        uj = a.expect("user_joined")
        # The notice contains bob's name and the full list of users.
        self.assertEqual((uj["username"], uj["users"]), ("bob", ["alice", "bob"]))
        # bob disconnects.
        b.close()
        # alice sees bob leave.
        ul = a.expect("user_left")
        # And only alice is left in the list.
        self.assertEqual((ul["username"], ul["users"]), ("bob", ["alice"]))

    # The room keeps only the most recent HISTORY_LIMIT messages. Older ones are dropped.
    def test_history_keeps_latest_messages(self):
        # Use a room that has no other people in it.
        room = "Book Corner"
        # alice joins it and sends one message more than the history can hold.
        alice = self.peer("alice", room)
        # The messages to send: 'message 0' through 'message 50', one more than the limit.
        messages = [f"message {i}" for i in range(HISTORY_LIMIT + 1)]

        # Temporarily raise the flood-control limit, so sending 51 messages quickly is not blocked.
        with patch("iskonnect.server.config.RATE_MAX", len(messages)):
            # Send each message and wait for its echo before sending the next.
            for message in messages:
                alice.send(type="chat", text=message)
                alice.expect("chat")

        # bob joins the same room later.
        bob = self.peer("bob")
        # The history count must be capped at HISTORY_LIMIT, not the full 51.
        self.assertEqual(bob.join(room)["history"], HISTORY_LIMIT)

        # Read the history. Only the most recent HISTORY_LIMIT messages should be here.
        history = [bob.expect("chat") for _ in range(HISTORY_LIMIT)]
        # The first message ('message 0') was dropped; the rest are kept in order.
        self.assertEqual([frame["text"] for frame in history], messages[1:])
        # Every replayed message is marked as history.
        self.assertTrue(all(frame["history"] for frame in history))

    # Leaving and switching rooms, and the errors that follow.
    def test_switch_and_leave(self):
        # alice is in Gaming Hub.
        a = self.peer("alice", "Gaming Hub")
        # bob is in Gaming Hub too. a.recv() clears a pending message so later reads line up.
        b = self.peer("bob", "Gaming Hub"); a.recv()
        # bob switches to Music Lounge.
        b.join("Music Lounge")
        # alice sees bob leave Gaming Hub, and only alice is left there.
        self.assertEqual(a.expect("user_left")["users"], ["alice"])
        # bob leaves the room altogether.
        b.send(type="leave")
        # The reply lists the room counts, and bob is in none of them.
        rooms = b.expect("rooms")["rooms"]
        self.assertEqual({r["name"]: r["count"] for r in rooms},
                         {"Gaming Hub": 1, "Music Lounge": 0, "Book Corner": 0})
        # Sending a chat while in no room must fail with 'not_in_room'.
        b.send(type="chat", text="hi")
        # The error code confirms the rule.
        self.assertEqual(b.expect("error")["code"], "not_in_room")
        # bob joins Music Lounge again.
        b.send(type="join", room="Music Lounge")
        # Wait for the join to succeed.
        b.expect("joined")
        # Joining the room you are already in must fail with 'already_in_room'.
        b.send(type="join", room="Music Lounge")
        # Check the error code.
        self.assertEqual(b.expect("error")["code"], "already_in_room")

    # Bad requests should produce an error reply, never a crash or a disconnect.
    def test_bad_requests_are_not_fatal(self):
        # p has not logged in yet.
        p = self.peer()
        # Chatting before joining a room is not allowed.
        p.send(type="chat", text="x");  self.assertEqual(p.expect("error")["code"], "not_in_room")
        # Joining before logging in is not allowed.
        p.send(type="join", room="Gaming Hub"); self.assertEqual(p.expect("error")["code"], "not_logged_in")
        # An unknown message type gets an 'unknown_type' error.
        p.send(type="nonsense"); self.assertEqual(p.expect("error")["code"], "unknown_type")
        # A message with no 'type' field at all is also unknown.
        p.send(foo="bar");       self.assertEqual(p.expect("error")["code"], "unknown_type")
        # From now on, p is logged in as alice, so the rest of the checks use a real session.
        p.login("alice")
        # A list is not a valid room name, so the server must say the room is unknown.
        p.send(type="join", room=["x"]); self.assertEqual(p.expect("error")["code"], "unknown_room")
        # A name that is not one of the rooms is also unknown.
        p.send(type="join", room="Nope"); self.assertEqual(p.expect("error")["code"], "unknown_room")
        # A real join, so the next checks run while the user is inside a room.
        p.join("Gaming Hub")
        # A message containing only spaces is treated as empty and rejected.
        p.send(type="chat", text="   "); self.assertEqual(p.expect("error")["code"], "empty_message")
        # A number is not text, so it is an 'invalid_message'.
        p.send(type="chat", text=123);   self.assertEqual(p.expect("error")["code"], "invalid_message")
        # 'x' * 501 is one character too long for the limit of 500, so it is rejected.
        p.send(type="chat", text="x" * 501); self.assertEqual(p.expect("error")["code"], "too_long")
        # Control characters (\x00 and \x07) are removed. Emoji and a family emoji (joined with
        # invisible joiners) are kept unchanged.
        p.send(type="chat", text="ok \x00\x07 😀 👨‍👩‍👧")
        # The cleaned text: the control characters are gone and the emoji remain.
        self.assertEqual(p.expect("chat")["text"], "ok  😀 👨‍👩‍👧")

    # TCP is a stream: it does not keep message boundaries. These tests check that the server
    # still reads each frame correctly when several frames arrive together, or one frame arrives in pieces.
    def test_tcp_coalescing_and_splitting(self):
        # alice joins Gaming Hub, so she can chat.
        p = self.peer("alice", "Gaming Hub")
        # Two complete frames, prepared as bytes.
        one, two = encode_frame({"type": "chat", "text": "one"}), encode_frame({"type": "chat", "text": "two"})
        # Send both frames in one write. The server may receive them in a single chunk.
        p.sock.sendall(one + two)                       # two frames, one segment
        # The server must still split them and deliver them in order: 'one', then 'two'.
        self.assertEqual([p.expect("chat")["text"], p.expect("chat")["text"]], ["one", "two"])
        # A third frame to be sent in tiny pieces.
        three = encode_frame({"type": "chat", "text": "three"})
        # Send it 3 bytes at a time, with a short pause, so the server gets many small chunks.
        for i in range(0, len(three), 3):               # one frame, many tiny segments
            # A small wait between pieces makes it more likely the server sees them separately.
            p.sock.sendall(three[i:i + 3]); threading.Event().wait(0.01)
        # Even split into many pieces, the frame must be read as one complete message.
        self.assertEqual(p.expect("chat")["text"], "three")

    # Bad input must close the connection, because the server can no longer tell where the next message starts.
    def test_garbage_and_oversize_close_connection(self):
        # Several bad payloads: not JSON, a list instead of an object, invalid UTF-8, too deeply nested,
        # a line longer than the limit, and one with no newline at all.
        for payload in (b"not json\n", b"[1,2]\n", b"\xff\xfe\n", b"[" * 15000 + b"\n",
                        b"x" * (MAX_FRAME_BYTES + 100) + b"\n", b"x" * (MAX_FRAME_BYTES + 100)):
            # Each payload gets a new client.
            p = self.peer()
            # Send the bad data.
            p.sock.sendall(payload)
            # The server must reply with a 'bad_frame' error first...
            self.assertEqual(p.expect("error")["code"], "bad_frame")
            # ...and then close the connection (EOF).
            self.assertEqual(p.recv(), "EOF")
        # After all those bad clients, a normal client must still be able to log in.
        # server still healthy
        self.peer("alice")

    # Flood control: sending too many messages in a short time must be rate-limited.
    def test_flood_is_rate_limited(self):
        # alice is in Gaming Hub.
        p = self.peer("alice", "Gaming Hub")
        # Send 12 messages as fast as possible.
        for _ in range(12):
            p.send(type="chat", text="spam")
        # Read the 12 replies, and note the type of each one.
        kinds = [p.recv_message()["type"] for _ in range(12)]
        # Only the first 10 (RATE_MAX) are accepted as chat.
        self.assertEqual(kinds.count("chat"), 10)
        # The other 2 are rejected with a 'rate_limited' error.
        self.assertEqual(kinds.count("error"), 2)

    # When someone sends 'quit', the other people in the room must be told they left.
    def test_quit_closes_cleanly(self):
        # alice is in Gaming Hub.
        p = self.peer("alice", "Gaming Hub")
        # bob joins Gaming Hub. p.recv() clears alice's join notice.
        q = self.peer("bob", "Gaming Hub"); p.recv()
        # bob quits politely.
        q.send(type="quit")
        # alice must be told bob left.
        self.assertEqual(p.expect("user_left")["username"], "bob")

    # A stress test: 60 clients in one room, and one message must reach every one of them.
    def test_many_clients_broadcast(self):
        # Log in and join 60 users, named user00 to user59.
        peers = [self.peer(f"user{i:02d}", "Gaming Hub") for i in range(60)]
        # user00 sends one message to everyone in the room.
        peers[0].send(type="chat", text="everyone")
        # Check every client in turn.
        for p in peers:
            # Keep reading until the chat message arrives (other messages, like join notices, are skipped).
            while True:
                m = p.recv_message()
                # This is the chat message we are waiting for.
                if m["type"] == "chat":
                    # It must say 'everyone', and then the loop for this client stops.
                    self.assertEqual(m["text"], "everyone"); break


# Run the tests when this file is executed directly.
if __name__ == "__main__":
    unittest.main()
