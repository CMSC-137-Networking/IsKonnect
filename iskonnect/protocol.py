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
# json turns Python dictionaries into text and back. We use it because it is
# a simple, human-readable format that every language can read.
import json
import re
from typing import BinaryIO, Any, Optional

# maximum size of a message frame
# The biggest message we accept, in bytes (16 KB). A limit like this stops a
# bad or malicious client from making the server keep reading forever.
MAX_FRAME_BYTES = 16384

# shared settings so the server and the GUI client always agree
# Settings shared by the server and every client. Both sides import this file,
# so they always agree on the port, the room names and the username rules.
DEFAULT_PORT = 5050
ROOMS = ("Gaming Hub", "Music Lounge", "Book Corner")
# A regular expression is a small pattern language. This one says: 3 to 16
# characters, each one a letter, digit, underscore, dot or hyphen.
# re.fullmatch() requires the WHOLE string to match, not just part of it.
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.-]{3,16}")  # use .fullmatch()
# Longest chat message allowed, counted in characters (not bytes).
MAX_TEXT_CHARS = 500


class ProtocolError(ValueError):
    """Raised when a message cannot be encoded or received frame is invalid or too large."""

# Turn a Python dictionary into one 'frame' that can be sent over TCP.
# A frame is one JSON object followed by a newline character. The newline
# is the marker that tells the receiver where this message ends.
def encode_frame(message: dict[str, Any]) -> bytes:
    """Convert a message dictionary into a newline-terminated JSON byte frame"""

    # Everything that can go wrong while converting is caught below and turned
    # into our own ProtocolError, so callers only need to handle one error type.
    try:
        #convert message into JSON
        # serialize the dictionary as compact JSON
        # Pass 'ensure_ascii=False' so accented letters and emoji are written as
        # themselves rather than as \uXXXX escape codes.
        json_text = json.dumps(
            message,
            ensure_ascii=False,
            separators=(",", ":"),  #keep JSON compact.
        )

        # A TCP socket only understands bytes, not Python strings, so we encode.
        # UTF-8 is the standard encoding that can represent every language.
        # convert json text to bytes because TCP sockets send bytes
        json_bytes = json_text.encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ProtocolError("Message cannot be encoded as JSON") from error

    # add newline so receiver can detect where frame ends
    # b"\n" is the newline byte (value 10). It is the end-of-message marker.
    frame = json_bytes + b"\n"

    # reject frames larger than the protocol limit.
    # Check the size AFTER adding the newline, so the limit covers the whole frame.
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError("Message is too large")
    return frame

# Read one frame from the socket. The receiving side calls this in a loop.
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

    # Turn the bytes back into text, then parse the JSON. Several things can fail here
    # (for example the bytes are not valid UTF-8), so we catch them all together.
    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, RecursionError) as error:  # bad UTF-8, bad JSON, absurd nesting
        raise ProtocolError("Frame is not valid UTF-8 JSON") from error

    # We only accept JSON objects like {"type": "chat", ...}. A plain number or
    # a list is valid JSON but is not a message this program understands.
    if not isinstance(message, dict):
        raise ProtocolError("Frame must be a JSON object")
    return message
