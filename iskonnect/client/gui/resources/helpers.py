# Pure helper functions (no widgets).

from __future__ import annotations

import colorsys
import hashlib

from ....protocol import ProtocolError
from .theme import ROOM_EMOJIS

def describe_disconnect(error: BaseException) -> str:
    # Turn a socket error into a message a student can act on.
    if isinstance(error, ProtocolError):
        return "The server sent a message this client could not read."
    if isinstance(error, TimeoutError):
        return "The server stopped responding. Check your network and try again."
    if isinstance(error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
        return "The connection was lost. The server may have restarted, or your network dropped."
    return "The connection was lost. Check your network and try again."

def room_label(room: str) -> str:
    # Room name prefixed with its emoji.
    emoji = ROOM_EMOJIS.get(room)
    return f"{emoji} {room}" if emoji else room

def user_color(name: str, used: set[str]) -> str:
    # Deterministic pastel colour from the username, avoiding colours already used.
    key = name.casefold().encode("utf-8")
    candidate = 0
    while True:
        digest = hashlib.sha256(key + candidate.to_bytes(4, "big")).digest()
        hue = int.from_bytes(digest[:4], "big") / 2**32
        saturation = 0.68 + digest[4] / 255 * 0.12
        lightness = 0.68 + digest[5] / 255 * 0.08
        red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        color = f"#{round(red * 255):02X}{round(green * 255):02X}{round(blue * 255):02X}"
        if color not in used:
            return color
        candidate += 1
