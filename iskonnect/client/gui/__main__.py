"""Entry point: python -m iskonnect.client.gui"""

# Makes annotations such as 'tk.Tk' work without quotes on older Python versions.
from __future__ import annotations

# argparse reads the host and port from the command line.
import argparse
# tkinter is Python's built-in library for windows and buttons.
import tkinter as tk

# The default port, shared with the server.
from ...protocol import DEFAULT_PORT
# ChatWindow is the main window class (in app.py).
from .app import ChatWindow
# The splash screen (the logo shown while the app starts) and the window icon helper.
from .components.splash import set_window_icon, show_splashscreen


def main():
    # This function is the start-up sequence for the GUI. Read it from top to bottom.
    """Parse host and port, show the splash screen, build the window and run Tk."""
    parser = argparse.ArgumentParser(description="IsKonnect chat client")
    # Optional positional arguments: 'python -m iskonnect.client.gui 192.168.1.5 5050'.
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    # Port arguments are converted to numbers. The default is the shared DEFAULT_PORT.
    parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)
    # Parse the typed arguments into args.host and args.port.
    args = parser.parse_args()

    # Create the main Tk object. It is the root of every window and widget in the app.
    root = tk.Tk()
    # Hide the main window while we set things up, so the user does not see it half-built.
    root.withdraw()

    # Show the splash screen first.
    show_splashscreen(root)
    # Give the window the IsKonnect icon.
    set_window_icon(root)

    # Build the main window. It registers itself with root, so we do not need to keep the result.
    ChatWindow(root, args.host, args.port)

    # After 2 seconds (2000 ms) show the main window. This lets the splash screen be seen.
    root.after(2000, root.deiconify)
    # mainloop() hands control to Tk. It runs until the window is closed.
    root.mainloop()


# Run main() only when this file is started directly.
if __name__ == "__main__":
    main()
