"""Pure helper functions (no widgets)."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# colorsys converts colours between HSL (hue, saturation, lightness) and RGB.
import colorsys
# hashlib gives us SHA-256, a fixed 'fingerprint' function. The same input always gives the same output.
import hashlib

# ProtocolError is the error type for bad messages. It is one of the errors we explain below.
from ....protocol import ProtocolError
# ROOM_EMOJIS maps each room name to its emoji (from the theme).
from .theme import ROOM_EMOJIS


# Turn a network error into a sentence a student can understand and act on.
# The checks run from most specific to most general, so the first match wins.
def describe_disconnect(error: BaseException) -> str:
    """Turn a socket error into a message a student can act on."""
    # A bad message from the server (not a network problem, but a protocol problem).
    if isinstance(error, ProtocolError):
        return "The server sent a message this client could not read."
    # The server took too long to reply.
    if isinstance(error, TimeoutError):
        return "The server stopped responding. Check your network and try again."
    # The connection was cut off. The server may have restarted, or the Wi-Fi may have dropped.
    if isinstance(error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
        return "The connection was lost. The server may have restarted, or your network dropped."
    # Any other error gets a general message.
    return "The connection was lost. Check your network and try again."


# Add the room's emoji in front of its name. If there is no emoji, return the name as it is.
def room_label(room: str) -> str:
    """Room name prefixed with its emoji."""
    # dict.get returns None if the room has no emoji, instead of raising an error.
    emoji = ROOM_EMOJIS.get(room)
    # A conditional expression: 'if emoji' is False for None or empty text.
    return f"{emoji} {room}" if emoji else room


# Pick a colour for a username. The same name always gets the same colour.
# 'used' holds colours already given to other people, so two users do not look the same.
def user_color(name: str, used: set[str]) -> str:
    """Deterministic pastel colour from the username, avoiding colours already used."""
    # Use the lowercase version, so 'Ana' and 'ana' get the same colour. Convert to bytes for hashing.
    key = name.casefold().encode("utf-8")
    # candidate counts up: 0, 1, 2... It changes the hash, giving a new colour if the first is taken.
    candidate = 0
    # Keep trying until we find a colour nobody has.
    while True:
        # hashing gives the same colour for the same name
        # sha256 mixes the name with the candidate number. to_bytes(4, 'big') writes the number as 4 bytes.
        digest = hashlib.sha256(key + candidate.to_bytes(4, "big")).digest()
        # Use the first 4 bytes as a number from 0 to 1 for the hue (the colour wheel position).
        hue = int.from_bytes(digest[:4], "big") / 2**32
        # Use one byte to choose saturation: a value between about 0.68 and 0.80.
        saturation = 0.68 + digest[4] / 255 * 0.12
        # Use another byte to choose lightness: between about 0.68 and 0.76. Lighter colours read well on dark backgrounds.
        lightness = 0.68 + digest[5] / 255 * 0.08
        # Convert HLS to RGB. Note the order of the last two values: colorsys expects lightness before saturation.
        red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        # Turn the 0-1 RGB values into the familiar #RRGGBB hex text.
        color = f"#{round(red * 255):02X}{round(green * 255):02X}{round(blue * 255):02X}"
        # if taken, try the next candidate
        # Use this colour only if nobody else has it.
        if color not in used:
            # Return the first free colour.
            return color
        # Try the next candidate on the next pass of the loop.
        candidate += 1
