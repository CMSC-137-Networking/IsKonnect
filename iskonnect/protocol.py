"""Shared communication protocol for the client and server.

TCP delivers a stream of bytes without message boundaries.
IsKonnect uses a newline to mark the end of each JSON message.
"""

import json
import re
from typing import BinaryIO, Any, Optional

# Shared settings
MAX_FRAME_BYTES = 16384  # 16 KiB per frame, including the newline
DEFAULT_PORT = 5050
ROOMS = ("Gaming Hub", "Music Lounge", "Book Corner")

# Input restrictions
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.-]{3,16}")
MAX_TEXT_CHARS = 500


class ProtocolError(ValueError):
    """Raised when a message cannot be encoded or a frame is invalid."""


def encode_frame(message: dict[str, Any]) -> bytes:
    """Encode a message as a newline-terminated JSON frame."""

    try:
        # Keep Unicode characters readable in the JSON text.
        json_text = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        json_bytes = json_text.encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ProtocolError("Message cannot be encoded as JSON") from error

    frame = json_bytes + b"\n"
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError("Message is too large")
    return frame


def read_frame(reader: BinaryIO) -> Optional[dict[str, Any]]:
    """Read one JSON frame or return None at the end of the stream."""

    # Read one extra byte to detect oversized frames.
    line = reader.readline(MAX_FRAME_BYTES + 1)

    if not line:
        return None
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("Frame is too large")
    if not line.endswith(b"\n"):
        raise ProtocolError("Connection closed in the middle of a frame")

    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ProtocolError("Frame is not valid UTF-8 JSON") from error

    # Only JSON objects can carry named message fields.
    if not isinstance(message, dict):
        raise ProtocolError("Frame must be a JSON object")
    return message
