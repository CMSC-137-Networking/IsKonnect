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


if __name__ == "__main__":
    unittest.main()
