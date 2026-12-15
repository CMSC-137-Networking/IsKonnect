'''
Minimal terminal client for testing the server before the GUI exists.
The GUI can reuse the same pattern: one socket, a background thread that
calls read_frame() in a loop, and encode_frame() to send.

usage: python client_cli.py [host] [port]
commands: /join <number or room name>   /leave   /rooms   /quit   (anything else = chat)
'''

import socket
import sys
import threading
import time

from ...protocol import DEFAULT_PORT, ROOMS, ProtocolError, encode_frame, read_frame

def show(msg: dict) -> None:
    # Print one server message as a readable line.
    kind = msg.get("type")
    if kind == "chat":
        when = time.strftime("%H:%M", time.localtime(msg["ts"]))
        old = " (history)" if msg.get("history") else ""
        print(f"[{when}] {msg['username']}{old}: {msg['text']}")
    elif kind == "joined":
        print(f"-- joined {msg['room']} | online: {', '.join(msg['users'])}")
    elif kind == "user_joined":
        print(f"-- {msg['username']} joined | online: {', '.join(msg['users'])}")
    elif kind == "user_left":
        print(f"-- {msg['username']} left | online: {', '.join(msg['users'])}")
    elif kind == "rooms":
        print("-- rooms: " + ", ".join(f"{i}. {r['name']} ({r['count']})"
                                        for i, r in enumerate(msg["rooms"], 1)))
    elif kind == "error":
        print(f"!! {msg['message']}")
    else:
        print(msg)

send_lock = threading.Lock()

def receive_loop(sock: socket.socket, reader) -> None:
    # Background thread: print incoming messages, answer pings, exit on disconnect.
    try:
        while True:
            msg = read_frame(reader)
            if msg is None:
                break
            if msg.get("type") == "ping":
                send_message(sock, {"type": "pong"})
                continue
            show(msg)
    except (ProtocolError, OSError):
        pass
    print("-- disconnected")
    sys.stdout.flush()
    import os
    os._exit(0)

def send_message(sock: socket.socket, message: dict) -> bool:
    # Encode and send one message under a lock. Returns False if it cannot be encoded.
    try:
        frame = encode_frame(message)
    except ProtocolError as error:
        print(f"!! {error}")
        return False
    with send_lock:
        sock.sendall(frame)
    return True

def main() -> None:
    # Log in, then turn typed lines and /commands into protocol messages.
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_PORT
    sock = socket.create_connection((host, port))
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    reader = sock.makefile("rb")

    while True:
        name = input("Username: ").strip()
        if not send_message(sock, {"type": "login", "username": name}):
            continue
        reply = read_frame(reader)
        if reply is None:
            sys.exit("Server closed the connection")
        if reply["type"] == "login_ok":
            show({"type": "rooms", "rooms": reply["rooms"]})
            break
        show(reply)

    threading.Thread(target=receive_loop, args=(sock, reader), daemon=True).start()
    print("Type /join 1 to enter a room. /leave, /rooms, /quit also work.")
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            command, *arguments = line.split(maxsplit=1)
            if command == "/join":
                arg = arguments[0] if arguments else ""
                try:
                    index = int(arg) if arg.isdecimal() else 0
                except ValueError:
                    index = 0
                room = ROOMS[index - 1] if 0 < index <= len(ROOMS) else arg
                msg = {"type": "join", "room": room}
            elif line in ("/leave", "/rooms", "/quit"):
                msg = {"type": line[1:]}
            else:
                msg = {"type": "chat", "text": line}
            
            if not send_message(sock, msg):
                continue
            if msg["type"] == "quit":
                break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        time.sleep(0.2)
        sock.close()

if __name__ == "__main__":
    main()
