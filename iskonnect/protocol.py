#protocol.py

'''
set of rules that both client and server follow for communication

TCP - TCP is stream-oriented protocol. 
    data -> continuous stream of bytes. 
    doesn't preserve message boundaries
        sending multiple messages in quick succession:
            messages may combine into a single chunk of data or 
            split across multiple chunks 
    issue: receiving end cannot determine where one message ends and another begins
    fix: length-limited newline-delimited JSON framing
'''

# JSON is used to turn messages into text and back. The typing imports are for hints.
import json
import re
from typing import BinaryIO, Any, Optional

# Maximum frame size in bytes.
MAX_FRAME_BYTES = 16384

# Shared settings so the server and clients use the same values.
DEFAULT_PORT = 5050
ROOMS = ("Gaming Hub", "Music Lounge", "Book Corner")
# Usernames must be 3–16 characters and use only these characters.
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.-]{3,16}")
# Longest chat message allowed (counted in characters).
MAX_TEXT_CHARS = 500


class ProtocolError(ValueError):
    """Raised when a message cannot be encoded or a received frame is invalid."""

# A frame is one JSON message followed by a newline that marks its end.
def encode_frame(message: dict[str, Any]) -> bytes:
    """Encode a message dictionary as a newline-terminated JSON frame."""

    # Give callers one consistent error type for messages that cannot be encoded.
    try:
        # Keep Unicode characters readable instead of converting them to escape codes.
        json_text = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        # Sockets send bytes so JSON text was encoded as UTF-8.
        json_bytes = json_text.encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ProtocolError("Message cannot be encoded as JSON") from error

    # Add a newline so the receiver can find the end of the message.
    frame = json_bytes + b"\n"

    # Count the newline as part of the frame size.
    # If the frame is too large, raise an error that message exceeded the limit.
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError("Message is too large")
    return frame

# Read one complete frame from the socket.
def read_frame(reader: BinaryIO) -> Optional[dict[str, Any]]:
    """Read one message from the socket connection.

        Returns the message as a dictionary.
        Returns None if the other side closes the connection.
        Raises ProtocolError if the received message is invalid.
    """
    # Read through the newline, but allow one extra byte to detect an oversized frame.
    line = reader.readline(MAX_FRAME_BYTES + 1)

    if not line:                      # The peer closed the connection.
        return None
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("Frame is too large")
    if not line.endswith(b"\n"):      # The frame ended before its newline.
        raise ProtocolError("Connection closed in the middle of a frame")

    # Decode the bytes and parse the JSON.
    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise ProtocolError("Frame is not valid UTF-8 JSON") from error

    # Messages must be JSON objects and not other valid JSON values like lists or numbers.
    if not isinstance(message, dict):
        raise ProtocolError("Frame must be a JSON object")
    return message
