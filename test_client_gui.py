import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from client_gui import ChatWindow, _room_label, _user_color


class StartupTests(unittest.TestCase):
    def test_gui_imports_without_pillow(self):
        # Ignore site-packages so the test also covers machines without Pillow.
        subprocess.run(
            [sys.executable, "-S", "-c", "import client_gui"],
            cwd=Path(__file__).resolve().parent,
            check=True,
        )


class UserColorTests(unittest.TestCase):
    def test_many_usernames_receive_distinct_colors(self):
        used = set()
        colors = [_user_color(f"user{i:03}", used) for i in range(200)]
        self.assertEqual(len(colors), len(set(colors)))

    def test_username_color_is_deterministic(self):
        self.assertEqual(_user_color("alice", set()), _user_color("alice", set()))


class RoomLabelTests(unittest.TestCase):
    def test_room_labels_include_emojis(self):
        self.assertEqual(_room_label("Gaming Hub"), "🎮 Gaming Hub")
        self.assertEqual(_room_label("Music Lounge"), "🎵 Music Lounge")
        self.assertEqual(_room_label("Book Corner"), "📚 Book Corner")


class RoomSwitchTests(unittest.TestCase):
    @patch("client_gui.messagebox.askyesno")
    def test_switching_rooms_sends_join_without_confirmation(self, askyesno):
        client = ChatWindow.__new__(ChatWindow)
        client.logged_in = True
        client.current_room = "Gaming"
        client.status = SimpleNamespace(set=Mock())
        client._send = Mock(return_value=True)

        client.join_room("Music")

        askyesno.assert_not_called()
        client._send.assert_called_once_with({"type": "join", "room": "Music"})
        client.status.set.assert_called_once_with("Joining Music...")

    def test_cancel_leave_room_does_not_send_leave(self):
        client = ChatWindow.__new__(ChatWindow)
        client.current_room = "Gaming Hub"
        client._confirm_dialog = Mock(return_value=False)
        client._send = Mock(return_value=True)

        client.leave_room()

        client._send.assert_not_called()
        client._confirm_dialog.assert_called_once()

    def test_confirm_leave_room_returns_to_room_selection(self):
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

        client._send.assert_has_calls([
            unittest.mock.call({"type": "leave"}),
            unittest.mock.call({"type": "rooms"}),
        ])
        client.status.set.assert_called_once_with(
            "You left 🎮 Gaming Hub. Choose another room.")


if __name__ == "__main__":
    unittest.main()
