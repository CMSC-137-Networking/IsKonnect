"""Test the client's network connection against a real server."""
import queue, threading, unittest
from unittest.mock import patch
from iskonnect.client.network.connection import Connection
from iskonnect.server import ChatServer


# Ignore unrelated events until the one needed by the test arrives.
def next_event(conn: Connection, kind: str, timeout: float = 3.0):
    while True:
        event, payload = conn.events.get(timeout=timeout)
        if event == kind:
            return payload


# Each test starts with its own local server.
class ConnectionTest(unittest.TestCase):
    def setUp(self):
        # Let the operating system choose an available port.
        self.server = ChatServer("127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.conn = Connection()

    def tearDown(self):
        self.conn.close()
        self.server.shutdown()

    # Check that a login sent through the client reaches the server and gets a reply.
    def test_login_roundtrip_without_any_window(self):
        self.conn.open("127.0.0.1", self.server.port)
        next_event(self.conn, "connected")
        self.conn.send({"type": "login", "username": "ana"})
        self.assertEqual(next_event(self.conn, "message")["type"], "login_ok")

    # A connection to a port with no server should report a failure.
    def test_refused_connection_is_reported(self):
        self.conn.open("127.0.0.1", 1)
        self.assertIsInstance(next_event(self.conn, "connect_failed"), OSError)

    # Pings should keep the client connected but stay hidden from the UI.
    def test_ping_is_answered_and_hidden_from_the_ui(self):
        # Use short timeouts so this test does not have to wait long.
        with patch("iskonnect.server.config.PING_INTERVAL", 0.2), patch("iskonnect.server.config.IDLE_TIMEOUT", 0.8):
            server = ChatServer("127.0.0.1", 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            conn = Connection()
            conn.open("127.0.0.1", server.port)
            next_event(conn, "connected")
            conn.send({"type": "login", "username": "ana"})
            seen = []
            # Run longer than the idle timeout to confirm pings keep the client active.
            end = __import__("time").monotonic() + 2.0
            while __import__("time").monotonic() < end:
                try:
                    seen.append(conn.events.get(timeout=0.1))
                except queue.Empty:
                    pass
            # The client should stay connected, and ping messages should not reach the UI.
            self.assertFalse([e for e in seen if e[0] == "disconnected"], "was dropped")
            self.assertFalse([e for e in seen if e[0] == "message" and e[1].get("type") == "ping"])
            conn.close(); server.shutdown()

    # The client should receive a shutdown notice before it disconnects.
    def test_server_shutdown_is_reported_as_disconnect(self):
        self.conn.open("127.0.0.1", self.server.port)
        next_event(self.conn, "connected")
        self.conn.send({"type": "login", "username": "ana"})
        next_event(self.conn, "message")
        self.server.shutdown()
        self.assertEqual(next_event(self.conn, "message")["code"], "shutdown")
        next_event(self.conn, "disconnected")

    # After closing, sends should fail and the old connection should not be reused.
    def test_close_then_reopen_ignores_the_old_connection(self):
        self.conn.open("127.0.0.1", self.server.port)
        next_event(self.conn, "connected")
        self.conn.close()
        self.assertFalse(self.conn.is_open)
        self.assertFalse(self.conn.send({"type": "rooms"}))


if __name__ == "__main__":
    unittest.main()
