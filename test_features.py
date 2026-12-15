"""Tests for heartbeats, shutdown notices, usernames, and disconnects."""
# run with:  python -m unittest -v

from __future__ import annotations

import threading
import time
import unittest
from unittest.mock import patch

from iskonnect.server import ChatServer
# Reuse the test client from test_server.py.
from test_server import Peer


def wait_for(peer: Peer, kind: str, timeout: float = 3.0) -> dict:
    """Wait for a message of the requested type, or fail when the time runs out."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        msg = peer.recv(0.2)
        if isinstance(msg, dict) and msg.get("type") == kind:
            return msg
        if msg == "EOF":
            break
    raise AssertionError(f"never received {kind!r}")


def wait_for_eof(peer: Peer, timeout: float = 4.0) -> bool:
    """Wait for the server to close the client's connection."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if peer.recv(0.2) == "EOF":
            return True
    return False


class FeatureTest(unittest.TestCase):
    def start_server(self) -> None:
        self.server = ChatServer("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def setUp(self) -> None:
        self.peers: list[Peer] = []
        self.stop = threading.Event()
        self.patches = []
        self.server = None

    def tearDown(self) -> None:
        self.stop.set()
        for p in self.peers:
            p.close()
        if self.server is not None:
            self.server.shutdown()
            self.thread.join(3)
        for p in self.patches:
            p.stop()

    def fast_heartbeat(self, interval: float = 0.2, idle: float = 0.8) -> None:
        # Short intervals keep heartbeat tests quick.
        for name, value in (("PING_INTERVAL", interval), ("IDLE_TIMEOUT", idle)):
            p = patch(f"iskonnect.server.config.{name}", value)
            p.start()
            self.patches.append(p)

    def peer(self, name: str | None = None, room: str | None = None) -> Peer:
        p = Peer(self.server.port)
        self.peers.append(p)
        if name:
            p.login(name)
        if room:
            p.join(room)
        return p

    def answer_pings(self, peer: Peer) -> None:
        # Reply in the background so the test can check that this client stays connected.
        def loop() -> None:
            while not self.stop.is_set():
                try:
                    msg = peer.recv(0.1)
                    if isinstance(msg, dict) and msg.get("type") == "ping":
                        peer.send(type="pong")
                    elif msg == "EOF":
                        return
                except OSError:
                    return
        threading.Thread(target=loop, daemon=True).start()

    def online(self) -> set[str]:
        with self.server.lock:
            return set(self.server.users)

    # Heartbeat and timeout behavior

    def test_silent_client_is_dropped_and_responsive_one_kept(self):
        self.fast_heartbeat()
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        self.answer_pings(ana)
        ghost = self.peer("ghost1", "Gaming Hub")
        self.assertTrue(wait_for_eof(ghost), "silent client was never disconnected")
        time.sleep(0.3)
        self.assertEqual(self.online(), {"ana"})

    def test_username_is_freed_after_timeout(self):
        self.fast_heartbeat()
        self.start_server()
        ghost = self.peer("ghost1")
        self.assertTrue(wait_for_eof(ghost))
        time.sleep(0.3)
        again = self.peer()
        again.send(type="login", username="ghost1")
        self.assertEqual(again.expect("login_ok")["username"], "ghost1")

    def test_room_is_told_when_a_silent_client_times_out(self):
        self.fast_heartbeat()
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        self.answer_pings(ana)
        self.peer("ghost1", "Gaming Hub")
        # The ping-reply thread reads Ana's messages, so check the server state directly.
        end = time.monotonic() + 4
        while time.monotonic() < end and "ghost1" in self.online():
            time.sleep(0.1)
        self.assertNotIn("ghost1", self.online())
        with self.server.lock:
            room = self.server.rooms["Gaming Hub"]
            self.assertEqual(room.usernames(), ["ana"])

    def test_any_activity_counts_as_alive(self):
        self.fast_heartbeat()
        self.start_server()
        # Regular requests count as activity, even without pong replies.
        busy = self.peer("busy1")
        end = time.monotonic() + 1.8
        while time.monotonic() < end:
            busy.send(type="rooms")
            time.sleep(0.1)
        self.assertIn("busy1", self.online())

    def test_pong_is_accepted_silently(self):
        self.start_server()
        p = self.peer("ana")
        p.send(type="pong")
        p.send(type="rooms")
        # The pong should be ignored, leaving the rooms reply as the next message.
        self.assertEqual(p.recv_message()["type"], "rooms")

    def test_clients_receive_pings(self):
        self.fast_heartbeat(idle=5.0)
        self.start_server()
        p = self.peer("ana")
        self.assertEqual(wait_for(p, "ping")["type"], "ping")

    # Shutdown behavior

    def test_shutdown_notice_is_sent_before_closing(self):
        self.start_server()
        p = self.peer("ana", "Gaming Hub")
        self.server.shutdown()
        notice = wait_for(p, "error")
        self.assertEqual(notice["code"], "shutdown")
        self.assertTrue(wait_for_eof(p))

    # Username and disconnect behavior

    def test_usernames_differing_only_in_case_are_duplicates(self):
        self.start_server()
        self.peer("Ana")
        other = self.peer()
        other.send(type="login", username="ana")
        reply = other.recv_message()
        self.assertEqual(reply["type"], "error")
        self.assertEqual(reply["code"], "username_taken")

    def test_abrupt_disconnect_notifies_the_room(self):
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        ben = self.peer("ben", "Gaming Hub")
        wait_for(ana, "user_joined")
        # Closing the socket directly simulates a disconnect without a quit message.
        ben.sock.close()
        left = wait_for(ana, "user_left")
        self.assertEqual(left["username"], "ben")
        self.assertEqual(left["users"], ["ana"])

    def test_switching_rooms_notifies_the_old_room(self):
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        ben = self.peer("ben", "Gaming Hub")
        wait_for(ana, "user_joined")
        ben.send(type="join", room="Music Lounge")
        left = wait_for(ana, "user_left")
        self.assertEqual(left["username"], "ben")
        self.assertEqual(wait_for(ben, "joined")["room"], "Music Lounge")

    def test_chat_while_being_dropped_does_not_crash(self):
        """A room disappearing during a chat should return an error, not crash."""
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        with self.server.lock:
            client = self.server.users["ana"]
        # Simulate the client leaving just before the chat handler gets the lock.
        client.allow_chat = lambda: (setattr(client, "room", None), True)[1]
        self.server._on_chat(client, {"text": "hi"})
        error = wait_for(ana, "error")
        self.assertEqual(error["code"], "not_in_room")

if __name__ == "__main__":
    unittest.main()
