"""Helpers for error replies, chat text and LAN address lookup."""

from __future__ import annotations

import socket
import unicodedata

from ..protocol import encode_frame


def error_frame(code: str, message: str) -> bytes:
    """Encode an error code and a message for the user."""
    return encode_frame({"type": "error", "code": code, "message": message})


def clean_text(text: str) -> str:
    """Trim chat text while preserving internal newlines and tabs."""
    # Filter other control characters (Cc) and Unicode surrogates (Cs).
    kept = (
        ch for ch in text
        if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cs")
    )
    return "".join(kept).strip()


def lan_address() -> str:
    """Return the local IPv4 address for the selected route or fall back to localhost."""
    try:
        # UDP connect asks the OS to select a local address without sending data.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
