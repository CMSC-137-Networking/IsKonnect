# test_features.py
# Tests for the heartbeat, shutdown notice, duplicate names and abrupt disconnects.
# run with:  python -m unittest -v

from __future__ import annotations

import threading
import time
import unittest
from unittest.mock import patch

from server import ChatServer
from test_server import Peer


def wait_for(peer: Peer, kind: str, timeout: float = 3.0) -> dict:
    """Read messages until one of the wanted type arrives."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        msg = peer.recv(0.2)
        if isinstance(msg, dict) and msg.get("type") == kind:
            return msg
        if msg == "EOF":
            break
    raise AssertionError(f"never received {kind!r}")


def wait_for_eof(peer: Peer, timeout: float = 4.0) -> bool:
    """Drain the socket until the server closes it."""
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
        for name, value in (("PING_INTERVAL", interval), ("IDLE_TIMEOUT", idle)):
            p = patch(f"server.{name}", value)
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

    # ---------------------------------------------------------------- heartbeat

    def test_silent_client_is_dropped_and_responsive_one_kept(self):
        self.fast_heartbeat()
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        self.answer_pings(ana)
        ghost = self.peer("ghost1", "Gaming Hub")      # never answers pings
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
        # ana's background thread is reading, so check the server's own state instead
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
        busy = self.peer("busy1")                      # never sends pong, but stays active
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
        self.assertEqual(p.recv_message()["type"], "rooms")   # no error in between

    def test_clients_receive_pings(self):
        self.fast_heartbeat(idle=5.0)
        self.start_server()
        p = self.peer("ana")
        self.assertEqual(wait_for(p, "ping")["type"], "ping")

    # --------------------------------------------------------------- shutdown

    def test_shutdown_notice_is_sent_before_closing(self):
        self.start_server()
        p = self.peer("ana", "Gaming Hub")
        self.server.shutdown()
        notice = wait_for(p, "error")
        self.assertEqual(notice["code"], "shutdown")
        self.assertTrue(wait_for_eof(p))

    # ------------------------------------------------------- names & disconnects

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
        ben.sock.close()                               # no quit message, just gone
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
        """The room can vanish between the first check and taking the lock."""
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        with self.server.lock:
            client = self.server.users["ana"]
        # runs between the unlocked check and the lock, like a heartbeat drop would
        client.allow_chat = lambda: (setattr(client, "room", None), True)[1]
        self.server._on_chat(client, {"text": "hi"})        # must not raise
        error = wait_for(ana, "error")
        self.assertEqual(error["code"], "not_in_room")

    def test_chat_while_being_dropped_does_not_crash(self):
        """The room can vanish between the first check and taking the lock."""
        self.start_server()
        ana = self.peer("ana", "Gaming Hub")
        with self.server.lock:
            client = self.server.users["ana"]
        # runs between the unlocked check and the lock, like a heartbeat drop would
        client.allow_chat = lambda: (setattr(client, "room", None), True)[1]
        self.server._on_chat(client, {"text": "hi"})        # must not raise
        error = wait_for(ana, "error")
        self.assertEqual(error["code"], "not_in_room")

if __name__ == "__main__":
    unittest.main()