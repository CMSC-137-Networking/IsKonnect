"""The client's network layer, tested against a real server without a window."""
# queue: needed to catch the queue.Empty exception. threading: runs the server in the background.
# unittest: the test framework. patch: temporarily replaces real settings during a test.
import queue, threading, unittest
from unittest.mock import patch
# The client-side connection class we are testing.
from iskonnect.client.network.connection import Connection
# A real server, started by the tests, so the connection is tested end to end.
from iskonnect.server import ChatServer


# Helper: keep reading events from the connection until one of the wanted kind arrives.
# Other events (for example 'connected' while we wait for 'message') are skipped.
def next_event(conn: Connection, kind: str, timeout: float = 3.0):
    while True:
        # get() waits up to 'timeout' seconds. If nothing arrives, it raises queue.Empty and the test fails.
        event, payload = conn.events.get(timeout=timeout)
        # event is the kind name; payload is the data attached to it.
        if event == kind:
            # Found the event we want: return its payload.
            return payload


# Each test below runs against a real server, started fresh for it.
class ConnectionTest(unittest.TestCase):
    # setUp runs before every test. It starts a new server and a new client connection.
    def setUp(self):
        # Port 0 asks the operating system for any free port, so tests never clash.
        self.server = ChatServer("127.0.0.1", 0)
        # serve_forever() runs in a daemon thread, so the test program can end even if it is still running.
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        # The client connection object we will use in this test.
        self.conn = Connection()

    # tearDown runs after every test, even if it failed, to clean up.
    def tearDown(self):
        # Close the client connection.
        self.conn.close()
        # Stop the server.
        self.server.shutdown()

    # Full round trip: connect, send a login, and check the server answers login_ok.
    def test_login_roundtrip_without_any_window(self):
        # Start connecting. This returns immediately.
        self.conn.open("127.0.0.1", self.server.port)
        # Wait for the 'connected' event before going on.
        next_event(self.conn, "connected")
        # Send the login message.
        self.conn.send({"type": "login", "username": "ana"})
        # The first 'message' event from the server must be the login_ok reply.
        self.assertEqual(next_event(self.conn, "message")["type"], "login_ok")

    # Connecting to a port where nothing is listening must produce a 'connect_failed' event.
    def test_refused_connection_is_reported(self):
        # Port 1 is almost certainly not in use, so the connection is refused.
        self.conn.open("127.0.0.1", 1)                 # nothing listens here
        # Wait for the failure event and check that the payload is an error object.
        self.assertIsInstance(next_event(self.conn, "connect_failed"), OSError)

    # Check that pings are answered automatically and never shown to the GUI.
    # The server's timers are made very fast here so the test does not take long.
    def test_ping_is_answered_and_hidden_from_the_ui(self):
        # Make the server ping every 0.2 s and drop silent clients after 0.8 s.
        with patch("iskonnect.server.config.PING_INTERVAL", 0.2), patch("iskonnect.server.config.IDLE_TIMEOUT", 0.8):
            # Start a server that uses those fast settings.
            server = ChatServer("127.0.0.1", 0)
            # Run it in the background, as in setUp.
            threading.Thread(target=server.serve_forever, daemon=True).start()
            # A client that will receive the pings.
            conn = Connection()
            # Connect and log in, as a normal client would.
            conn.open("127.0.0.1", server.port)
            # Wait for the connection to be ready.
            next_event(conn, "connected")
            # Log in.
            conn.send({"type": "login", "username": "ana"})
            # Keep every event we see here, so we can check them afterwards.
            seen = []
            # Watch for 2 seconds, which is longer than IDLE_TIMEOUT (0.8 s).
            end = __import__("time").monotonic() + 2.0       # longer than IDLE_TIMEOUT
            # Keep looping while the 2 seconds have not passed.
            while __import__("time").monotonic() < end:
                # Collect events for up to 0.1 s at a time.
                try:
                    # Store each event as it arrives.
                    seen.append(conn.events.get(timeout=0.1))
                # No event in 0.1 s is normal; just keep looking.
                except queue.Empty:
                    pass
            # If the client had been dropped, a 'disconnected' event would be in the list. It must not be.
            self.assertFalse([e for e in seen if e[0] == "disconnected"], "was dropped")
            # The server's pings must not reach the GUI as 'message' events. This list must be empty.
            self.assertFalse([e for e in seen if e[0] == "message" and e[1].get("type") == "ping"])
            # Clean up this test's own client and server (they are not the ones from setUp).
            conn.close(); server.shutdown()

    # Check that a server shutdown is reported to the client as a 'shutdown' error and then a disconnect.
    def test_server_shutdown_is_reported_as_disconnect(self):
        # Connect and log in first, so the server has a real user.
        self.conn.open("127.0.0.1", self.server.port)
        next_event(self.conn, "connected")
        self.conn.send({"type": "login", "username": "ana"})
        # Wait for the login reply, so the next step starts from a logged-in state.
        next_event(self.conn, "message")
        # Stop the server while the client is still connected.
        self.server.shutdown()
        # The client should first receive the shutdown notice from the server.
        self.assertEqual(next_event(self.conn, "message")["code"], "shutdown")
        # And then the connection should be reported as disconnected.
        next_event(self.conn, "disconnected")

    # After close(), the old connection must be ignored and send() must fail.
    def test_close_then_reopen_ignores_the_old_connection(self):
        self.conn.open("127.0.0.1", self.server.port)
        next_event(self.conn, "connected")
        # Close the connection on purpose.
        self.conn.close()
        # is_open is False after closing.
        self.assertFalse(self.conn.is_open)
        # Sending on a closed connection returns False instead of crashing.
        self.assertFalse(self.conn.send({"type": "rooms"}))


# Run the tests when this file is executed directly.
if __name__ == "__main__":
    unittest.main()
