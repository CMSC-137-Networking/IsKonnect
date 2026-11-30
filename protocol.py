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
from typing import BinaryIO, Any

# maximum size of a message frame
MAX_FRAME_BYTES = 16384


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