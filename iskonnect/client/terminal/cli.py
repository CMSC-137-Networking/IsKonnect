'''
Minimal terminal client for testing the server before the GUI exists.
The GUI can reuse the same pattern: one socket, a background thread that
calls read_frame() in a loop, and encode_frame() to send.

usage: python client_cli.py [host] [port]
commands: /join <number or room name>   /leave   /rooms   /quit   (anything else = chat)
'''

# Standard library modules: socket (network), sys (exit and stdout), threading (background
# threads), time (timestamps and short pauses).
import socket
import sys
import threading
import time

# Shared settings and frame helpers (see iskonnect/protocol.py).
from ...protocol import DEFAULT_PORT, ROOMS, ProtocolError, encode_frame, read_frame


# Turn one message dictionary from the server into a line of text for the screen.
# Each message type has its own format.
def show(msg: dict) -> None:
    """Print one server message as a readable line."""
    # msg.get('type') reads the message type. get() returns None instead of raising an error
    # if the key is missing.
    kind = msg.get("type")
    # A chat line: '[14:05] Ana: hello'. The time is shown in the user's local time zone.
    if kind == "chat":
        when = time.strftime("%H:%M", time.localtime(msg["ts"]))
        # Messages replayed from history are marked so the user can tell them apart.
        old = " (history)" if msg.get("history") else ""
        # f-strings put variables straight into text. {msg['username']} reads the 'username' key.
        print(f"[{when}] {msg['username']}{old}: {msg['text']}")
    # A user joined the room you asked for. Show the full online list.
    elif kind == "joined":
        print(f"-- joined {msg['room']} | online: {', '.join(msg['users'])}")
    # Someone else joined the room you are in.
    elif kind == "user_joined":
        print(f"-- {msg['username']} joined | online: {', '.join(msg['users'])}")
    # Someone else left the room you are in.
    elif kind == "user_left":
        print(f"-- {msg['username']} left | online: {', '.join(msg['users'])}")
    # The room list: '1. Gaming Hub (3)' means room 1 has 3 people in it.
    elif kind == "rooms":
        print("-- rooms: " + ", ".join(f"{i}. {r['name']} ({r['count']})"
                                        for i, r in enumerate(msg["rooms"], 1)))
    # The server reported a problem with your request; show its message.
    elif kind == "error":
        print(f"!! {msg['message']}")
    # A message type we do not know: print it raw, so nothing is lost while we are developing.
    else:
        print(msg)

# One lock for sending. Two threads (the typing loop and the ping reply) might send at once.
send_lock = threading.Lock()

# Runs in a background thread. It prints everything that the server sends us.
def receive_loop(sock: socket.socket, reader) -> None:
    """Background thread: print incoming messages, answer pings, exit on disconnect."""
    # Keep reading until the connection ends or an error happens.
    try:
        while True:
            msg = read_frame(reader)
            # None means the server closed the connection.
            if msg is None:
                break
            # Answer the server's heartbeat ping, otherwise we would be dropped for being silent.
            if msg.get("type") == "ping":
                send_message(sock, {"type": "pong"})
                continue
            show(msg)
    # A network or protocol error means we can no longer talk to the server. Stop reading.
    except (ProtocolError, OSError):
        # 'pass' means 'do nothing'. We fall through to the disconnect message below.
        pass
    # Tell the user we lost the connection.
    print("-- disconnected")
    # Make sure the message is printed right away, before the program exits.
    sys.stdout.flush()
    # Imported here so it is only needed when we actually exit this way.
    import os
    # os._exit ends the whole program at once. The main thread may be stuck waiting for
    # typed input, so a normal return would not stop it. This is a simple way to quit.
    os._exit(0)

# Encode a message and send it. Returns True on success, False if the message could not be encoded.
def send_message(sock: socket.socket, message: dict) -> bool:
    """Encode and send one message under a lock. Returns False if it cannot be encoded."""
    # Encoding can fail (for example, the message is too large). Show the error and stop.
    try:
        frame = encode_frame(message)
    except ProtocolError as error:
        print(f"!! {error}")
        return False
    # Only one thread sends at a time, so frames do not get mixed up.
    with send_lock:
        # sendall keeps writing until every byte has been sent.
        sock.sendall(frame)
    return True

def main() -> None:
    # main() runs the whole terminal client: log in, then read lines from the keyboard.
    """Log in, then turn typed lines and /commands into protocol messages."""
    # Server address: the first command-line argument, or localhost (this same computer).
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    # Port: the second argument, or the default port from the protocol module.
    port = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PORT
    # Connect to the server. This happens in the main thread, so it stops if the server is down.
    sock = socket.create_connection((host, port))
    # Same low-latency setting as the GUI client: send small messages immediately.
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    # The reader lets us read one line (one frame) at a time.
    # buffered reader so frames can be read line by line
    reader = sock.makefile("rb")

    # Keep asking for a username until the server accepts one.
    # repeat until the server accepts a username
    # Each loop pass is one login attempt.
    while True:                                   # log in
        name = input("Username: ").strip()
        # If sending failed, try again.
        if not send_message(sock, {"type": "login", "username": name}):
            continue
        # Wait for the server's answer to this login attempt.
        reply = read_frame(reader)
        # No answer at all means the connection was closed.
        if reply is None:
            sys.exit("Server closed the connection")
        # login_ok means the name was accepted. Show the room list, then leave the login loop.
        if reply["type"] == "login_ok":
            show({"type": "rooms", "rooms": reply["rooms"]})
            break
        # Any other reply (for example username_taken) is shown, and the loop asks again.
        show(reply)

    # Start the background thread that prints incoming messages.
    threading.Thread(target=receive_loop, args=(sock, reader), daemon=True).start()
    # Tell the user what they can type.
    print("Type /join 1 to enter a room. /leave, /rooms, /quit also work.")
    # The main thread reads what the user types. Wrap it in try so Ctrl+C exits cleanly.
    try:
        # sys.stdin is the keyboard input, read one line at a time.
        for line in sys.stdin:
            # Remove the newline and spaces at the ends of the line.
            line = line.strip()
            # Ignore blank lines.
            if not line:
                continue
            # split "/join 2" into the command and its argument
            command, *arguments = line.split(maxsplit=1)
            if command == "/join":
                arg = arguments[0] if arguments else ""
                try:
                    index = int(arg) if arg.isdecimal() else 0
                except ValueError:
                    index = 0
                # accept either a room number or a room name
                room = ROOMS[index - 1] if 0 < index <= len(ROOMS) else arg
                msg = {"type": "join", "room": room}
            elif line in ("/leave", "/rooms", "/quit"):
                msg = {"type": line[1:]}
            else:
                msg = {"type": "chat", "text": line}
            # Anything else is a chat message to the current room.
            
            # Send the message. If it could not be encoded, skip to the next line.
            if not send_message(sock, msg):
                continue
            # After asking to quit, stop the input loop.
            if msg["type"] == "quit":
                break
    # Ctrl+C or end-of-input (Ctrl+D / Ctrl+Z) is a normal way to stop, not an error.
    except (KeyboardInterrupt, EOFError):
        pass
    # finally runs whatever happened above. The short pause gives the quit message time to be sent.
    finally:
        # Pause briefly so the last message leaves before the socket closes.
        time.sleep(0.2)
        # Close the socket. This also ends the receive thread.
        sock.close()


# Only run main() when this file is started directly (python -m ... or python client_cli.py).
if __name__ == "__main__":
    main()
