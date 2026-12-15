"""Small helpers with no server state."""

from __future__ import annotations

import socket
import unicodedata

# encode_frame (from protocol) converts a dictionary into bytes ready to send.
from ..protocol import encode_frame


# Helper for error replies. The code is for programs to check; the message is for people.
def error_frame(code: str, message: str) -> bytes:
    """Build an encoded error message with a machine-readable code and readable text."""
    return encode_frame({"type": "error", "code": code, "message": message})


def clean_text(text: str) -> str:
    """Drop control characters (keep newline/tab) and surrogates, then trim."""
    # Build a new string from the characters we want to keep. The generator expression
    # checks each character one by one. Using a list of kept characters avoids repeated
    # string copying.
    kept = (
        # Category "Cc" is a control character (like a beep or backspace), "Cs" is a
        # broken half of a surrogate pair. Both can break display or logs, so they are removed.
        # Newlines and tabs are kept because they are normal in chat text.
        ch for ch in text
        if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cs")
    )
    return "".join(kept).strip()


# Find the IP address other computers on the same network should use to reach us.
# Students often wonder why this works without sending anything: connecting a UDP
# socket only asks the operating system which network interface it would use.
def lan_address() -> str:
    """Return the server's LAN IP. No packets are sent; the UDP connect only picks a route."""
    # If the network is unavailable we fall back to localhost (this computer only).
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
