"""GUI helpers and room actions, with the network and dialogs mocked."""
# Standard library: subprocess starts another Python program, sys gives us its path,
# unittest is the test framework, Path finds files.
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any, cast
# SimpleNamespace is a tiny object we can give attributes to, used as a stand-in for widgets.
from types import SimpleNamespace
# Mock records how it was called; patch temporarily replaces a real function with a Mock.
from unittest.mock import Mock, call, patch

# The window class we are testing. It is imported, but no window is actually opened here.
from iskonnect.client.gui.app import ChatWindow
# Pure helper functions that can be tested without any window.
from iskonnect.client.gui.resources.helpers import room_label, user_color


# A group of tests. unittest runs every method whose name starts with 'test_'.
class StartupTests(unittest.TestCase):
    # Checks that the GUI can still be imported when Pillow (the image library) is not installed.
    def test_gui_imports_without_pillow(self):
        # Ignore site-packages so the test also covers machines without Pillow.
        # Ignore site-packages so the test also covers machines without Pillow.
        # Run 'python -S -c "import ..."' in a fresh process. -S skips installed third-party packages.
        # check=True makes the test fail if the import raises an error.
        subprocess.run(
            [sys.executable, "-S", "-c", "import iskonnect.client.gui.__main__"],
            cwd=Path(__file__).resolve().parent,
            check=True,
        )


# Tests for the function that gives each username its colour.
class UserColorTests(unittest.TestCase):
    # 200 different users should all get different colours.
    def test_many_usernames_receive_distinct_colors(self):
        # Collect the colours already used.
        used = set()
        # Make 200 colours, sharing the 'used' set so each one is unique.
        colors = [user_color(f"user{i:03}", used) for i in range(200)]
        # If two users shared a colour, the set would be smaller than the list, and this check would fail.
        self.assertEqual(len(colors), len(set(colors)))

    # The same name must always give the same colour, every time we ask.
    def test_username_color_is_deterministic(self):
        self.assertEqual(user_color("alice", set()), user_color("alice", set()))


# Tests that username validation uses the themed guidance dialog.
class UsernameValidationTests(unittest.TestCase):
    def test_invalid_username_shows_guidance_without_continuing(self):
        client = cast(Any, ChatWindow.__new__(ChatWindow))
        client.username = SimpleNamespace(get=Mock(return_value="bad name"))
        client._invalid_username_dialog = Mock()

        self.assertIsNone(client._valid_username())
        client._invalid_username_dialog.assert_called_once_with()


class ConnectionActionTests(unittest.TestCase):
    def test_connect_starts_connection(self):
        client = cast(Any, ChatWindow.__new__(ChatWindow))
        client.username = SimpleNamespace(get=Mock(return_value="alice"))
        client.connected = False
        client.connecting = False
        client.host = SimpleNamespace(get=Mock(return_value="127.0.0.1"))
        client.port = SimpleNamespace(get=Mock(return_value="5050"))
        client.connect_button = SimpleNamespace(configure=Mock())
        client.status = SimpleNamespace(set=Mock())
        client.conn = SimpleNamespace(open=Mock())

        client.connect()

        client.conn.open.assert_called_once_with("127.0.0.1", 5050)
        client.connect_button.configure.assert_called_once_with(state="disabled")
        client.status.set.assert_called_once_with("Connecting to 127.0.0.1:5050...")


# Tests that the room labels include the right emoji.
class RoomLabelTests(unittest.TestCase):
    def test_room_labels_include_emojis(self):
        self.assertEqual(room_label("Gaming Hub"), "🎮 Gaming Hub")
        self.assertEqual(room_label("Music Lounge"), "🎵 Music Lounge")
        self.assertEqual(room_label("Book Corner"), "📚 Book Corner")


# Tests what happens when the user switches rooms or leaves one.
class RoomSwitchTests(unittest.TestCase):
    # patch replaces the real askyesno pop-up with a Mock, so no window appears during the test.
    @patch("tkinter.messagebox.askyesno")
    # Joining a room should not ask for confirmation.
    def test_switching_rooms_sends_join_without_confirmation(self, askyesno):
        # Create a ChatWindow without calling its __init__, so no real window or socket is made.
        client = cast(Any, ChatWindow.__new__(ChatWindow))
        # Pretend the user is logged in and is currently in the Gaming room.
        client.logged_in = True
        # The status line is replaced by a Mock so we can check what it was set to.
        client.current_room = "Gaming"
        # SimpleNamespace(set=Mock()) gives us an object whose .set() can be checked.
        client.status = SimpleNamespace(set=Mock())
        # _send is replaced by a Mock that pretends the send succeeded.
        client._send = Mock(return_value=True)

        # Ask to join the Music room.
        client.join_room("Music")

        # Check: no confirmation pop-up was shown.
        askyesno.assert_not_called()
        # Check: exactly one 'join' message was sent, for the Music room.
        client._send.assert_called_once_with({"type": "join", "room": "Music"})
        # Check: the status line says we are joining it.
        client.status.set.assert_called_once_with("Joining Music...")

    # Tests that cancelling the leave-room confirmation does nothing.
    def test_cancel_leave_room_does_not_send_leave(self):
        client = cast(Any, ChatWindow.__new__(ChatWindow))
        client.current_room = "Gaming Hub"
        # Pretend the user clicked Cancel in the confirmation pop-up.
        client._confirm_dialog = Mock(return_value=False)
        client._send = Mock(return_value=True)

        # Ask to leave the room. The Mock confirm returns False, so the user said no.
        client.leave_room()

        # Check: no 'leave' message was sent.
        client._send.assert_not_called()
        # Check: the confirmation was shown exactly once.
        client._confirm_dialog.assert_called_once()

    # Tests that confirming the leave-room action returns the user to the room list.
    def test_confirm_leave_room_returns_to_room_selection(self):
        # A ChatWindow object without the real __init__ (no window is opened).
        client = cast(Any, ChatWindow.__new__(ChatWindow))
        # The room the user is leaving.
        client.current_room = "Gaming Hub"
        # The username is needed by the chat screen code, so give it a stand-in.
        client.username = SimpleNamespace(get=Mock(return_value="alice"))
        # Stand-ins for the status line and the room description.
        client.status = SimpleNamespace(set=Mock())
        # Stand-in for the room description, so we can check it is cleared.
        client.room_desc = SimpleNamespace(set=Mock())
        # The user confirms the leave: the Mock returns True.
        client._confirm_dialog = Mock(return_value=True)
        client._send = Mock(return_value=True)
        # Stand-ins for the screen-updating helpers. Each one is a Mock, so we only check the calls.
        client._highlight_current_room = Mock()
        client._set_room_header = Mock()
        client._update_users = Mock()
        client._set_chat_enabled = Mock()
        client._show_screen = Mock()

        # Call the real method. Everything it touches has been replaced above.
        client.leave_room()

        # assert_has_calls checks that these two calls happened, in this order:
        # first 'leave', then a refresh of the room counts with 'rooms'.
        client._send.assert_has_calls([
            # 'unittest.mock.call' describes one expected call and its arguments.
            call({"type": "leave"}),
            call({"type": "rooms"}),
        ])
        # Check the status line text, which includes the room's emoji (from room_label).
        client.status.set.assert_called_once_with(
            "You left 🎮 Gaming Hub. Choose another room.")


# Run the tests when this file is executed directly (python test_client_gui.py).
if __name__ == "__main__":
    unittest.main()
