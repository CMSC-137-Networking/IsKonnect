import unittest

from client_gui import _user_color


class UserColorTests(unittest.TestCase):
    def test_many_usernames_receive_distinct_colors(self):
        used = set()
        colors = [_user_color(f"user{i:03}", used) for i in range(200)]
        self.assertEqual(len(colors), len(set(colors)))

    def test_username_color_is_deterministic(self):
        self.assertEqual(_user_color("alice", set()), _user_color("alice", set()))


if __name__ == "__main__":
    unittest.main()
