import subprocess
import sys
import unittest
from pathlib import Path

from client_gui import _user_color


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


if __name__ == "__main__":
    unittest.main()
