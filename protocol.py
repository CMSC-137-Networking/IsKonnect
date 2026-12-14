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

# imports: json for encoding/decoding messages and BinaryIO, Any for type hinting
import json
import re
from typing import BinaryIO, Any, Optional

# maximum size of a message frame
MAX_FRAME_BYTES = 16384

# shared settings so the server and the GUI client always agree
DEFAULT_PORT = 5050
ROOMS = ("Gaming Hub", "Music Lounge", "Book Corner")
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.-]{3,16}")  # use .fullmatch()
MAX_TEXT_CHARS = 500


class ProtocolError(ValueError):
    """Raised when a message cannot be encoded or received frame is invalid or too large."""

def encode_frame(message: dict[str, Any]) -> bytes:
    """Convert a message dictionary into a newline-terminated JSON byte frame"""

    try:
        #convert message into JSON
        json_text = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),  #keep JSON compact.
        )

        # convert json text to bytes because TCP sockets send bytes
        json_bytes = json_text.encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ProtocolError("Message cannot be encoded as JSON") from error

    # add newline so receiver can detect where frame ends
    frame = json_bytes + b"\n"

    # reject frames larger than the protocol limit.
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError("Message is too large")
    return frame

def read_frame(reader: BinaryIO) -> Optional[dict[str, Any]]:
    """Read ONE frame from a socket's file object (sock.makefile("rb")).

    Returns the decoded message dict, or None when the peer closed the
    connection cleanly. Raises ProtocolError for a bad frame; after that
    the stream can no longer be trusted, so the caller should disconnect.
    """

    # readline stops at the first newline, so it returns exactly one frame
    # no matter how TCP chunked or merged the bytes. The limit (+1) stops a
    # sender from making us buffer unlimited data without ever sending "\n".
    line = reader.readline(MAX_FRAME_BYTES + 1)

    if not line:                      # EOF: peer closed the connection
        return None
    if len(line) > MAX_FRAME_BYTES:
        raise ProtocolError("Frame is too large")
    if not line.endswith(b"\n"):      # EOF arrived before the frame ended
        raise ProtocolError("Connection closed in the middle of a frame")

    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, RecursionError) as error:  # bad UTF-8, bad JSON, absurd nesting
        raise ProtocolError("Frame is not valid UTF-8 JSON") from error

    if not isinstance(message, dict):
        raise ProtocolError("Frame must be a JSON object")
    return message
