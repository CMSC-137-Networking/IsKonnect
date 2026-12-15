# Entry point: python -m iskonnect.client.gui

from __future__ import annotations

import argparse
import tkinter as tk

from ...protocol import DEFAULT_PORT
from .app import ChatWindow
from .components.splash import set_window_icon, show_splashscreen

def main():
    # Parse host and port, show the splash screen, build the window and run Tk.
    parser = argparse.ArgumentParser(description="IsKonnect chat client")
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    root = tk.Tk()
    root.withdraw()

    show_splashscreen(root)
    set_window_icon(root)

    ChatWindow(root, args.host, args.port)

    root.after(2000, root.deiconify)
    root.mainloop()

if __name__ == "__main__":
    main()
