"""Test GUI room actions and helper functions without opening a real window."""
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock, patch

# Import the GUI code and helper functions used in these tests.
from iskonnect.client.gui.app import ChatWindow
from iskonnect.client.gui.resources.helpers import room_label, user_color


# Check that the GUI can start in different environments.
class StartupTests(unittest.TestCase):
    def test_gui_imports_without_pillow(self):
        # -S skips third-party packages, so this checks that Pillow is not required.
        subprocess.run(
            [sys.executable, "-S", "-c", "import iskonnect.client.gui.__main__"],
            cwd=Path(__file__).resolve().parent,
            check=True,
        )


# Check that usernames get consistent and distinct colors.
class UserColorTests(unittest.TestCase):
    def test_many_usernames_receive_distinct_colors(self):
        used = set()
        colors = [user_color(f"user{i:03}", used) for i in range(200)]
        self.assertEqual(len(colors), len(set(colors)))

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


# Check that each room label uses the right emoji.
class RoomLabelTests(unittest.TestCase):
    def test_room_labels_include_emojis(self):
        self.assertEqual(room_label("Gaming Hub"), "🎮 Gaming Hub")
        self.assertEqual(room_label("Music Lounge"), "🎵 Music Lounge")
        self.assertEqual(room_label("Book Corner"), "📚 Book Corner")


# Check the actions for switching rooms and leaving a room.
class RoomSwitchTests(unittest.TestCase):
    # Replace the confirmation dialog so the test does not open a real popup.
    @patch("tkinter.messagebox.askyesno")
    def test_switching_rooms_sends_join_without_confirmation(self, askyesno):
        # Skip GUI setup and provide mocks for the parts this method uses.
        client = ChatWindow.__new__(ChatWindow)
        client.logged_in = True
        client.current_room = "Gaming"
        client.status = SimpleNamespace(set=Mock())
        client._send = Mock(return_value=True)

        client.join_room("Music")

        # Joining another room should not ask for confirmation.
        askyesno.assert_not_called()
        client._send.assert_called_once_with({"type": "join", "room": "Music"})
        client.status.set.assert_called_once_with("Joining Music...")

    # Cancelling the confirmation should not send a leave request.
    def test_cancel_leave_room_does_not_send_leave(self):
        client = ChatWindow.__new__(ChatWindow)
        client.current_room = "Gaming Hub"
        client._confirm_dialog = Mock(return_value=False)
        client._send = Mock(return_value=True)

        client.leave_room()

        client._send.assert_not_called()
        client._confirm_dialog.assert_called_once()

    # Confirming a leave should update the status and return to room selection.
    def test_confirm_leave_room_returns_to_room_selection(self):
        # Skip GUI setup and replace the widgets and helpers used by leave_room().
        client = ChatWindow.__new__(ChatWindow)
        client.current_room = "Gaming Hub"
        client.username = SimpleNamespace(get=Mock(return_value="alice"))
        client.status = SimpleNamespace(set=Mock())
        client.room_desc = SimpleNamespace(set=Mock())
        client._confirm_dialog = Mock(return_value=True)
        client._send = Mock(return_value=True)
        client._highlight_current_room = Mock()
        client._set_room_header = Mock()
        client._update_users = Mock()
        client._set_chat_enabled = Mock()
        client._show_screen = Mock()

        client.leave_room()

        # Leaving sends a leave request, then asks for the updated room counts.
        client._send.assert_has_calls([
            unittest.mock.call({"type": "leave"}),
            unittest.mock.call({"type": "rooms"}),
        ])
        client.status.set.assert_called_once_with(
            "You left 🎮 Gaming Hub. Choose another room.")


if __name__ == "__main__":
    unittest.main()
