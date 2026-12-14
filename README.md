# IsKonnect

A multi-user TCP chat application with hobby-themed rooms, written in pure Python.
It has a threaded server, a Tkinter desktop client with a rounded dark theme, and a
minimal terminal client for testing.

## Features

- **Three hobby rooms**: Gaming Hub, Music Lounge, Book Corner
- **Live presence**: online users per room and live room counts, pushed by the server
- **Chat history**: the last 50 messages per room are replayed when you join
- **Unique usernames** (case-insensitive), 3-16 characters: letters, numbers, `_ . -`
- **Three-screen GUI**: connect, room selection, chat
- **Chat bubbles**: your messages on the right, others on the left, each user with a stable colour
- **Robust server**: one reader and one writer thread per client, so a slow client can never stall others
- **Built-in protection**: flood control, message length limit, heartbeat/idle timeout, login timeout, connection cap
- **Graceful shutdown**: clients are told when the server stops

## Project structure

```
IsKonnect/
├── protocol.py        # shared message format and constants
├── server.py          # chat server
├── client_gui.py      # Tkinter graphical client
├── client_cli.py      # minimal terminal client (for testing)
├── test_server.py     # unit tests for the server
└── images/
    ├── gaming.png     # room card artwork
    ├── music.png
    ├── book.png
    └── IsKonnect.png  # splash screen and window icon
```

## Requirements

- Python **3.9 or newer**
- Tkinter (included with the standard Python installers on Windows and macOS;
  on some Linux distributions install `python3-tk`)
- [Pillow](https://pypi.org/project/pillow/) is recommended for room artwork scaling,
  the splash screen and the window icon:

```bash
pip install pillow
```

> The splash screen uses a transparent colour key (`-transparentcolor`), which is
> supported on **Windows**. On other systems the splash is not guaranteed to work.

## Running

### 1. Start the server

```bash
python server.py
```

Options:

| Option | Default | Description |
|---|---|---|
| `--host` | `0.0.0.0` | Address to bind (all interfaces) |
| `--port` | `5050` | Port to listen on |

Example: `python server.py --host 127.0.0.1 --port 6000`

Stop it with `Ctrl+C`. Connected clients are notified before being disconnected.

### 2. Start a client

```bash
python client_gui.py                 # connects to 127.0.0.1:5050
python client_gui.py 192.168.1.20    # specify host
python client_gui.py 192.168.1.20 6000   # specify host and port
```

Run as many clients as you like, each in its own terminal.

To chat across different computers, run the server on one machine, make sure the
port is allowed through its firewall, and enter that machine's IP address in the
clients.

### Terminal client (optional)

```bash
python client_cli.py [host] [port]
```

Commands: `/join <number or room name>`, `/leave`, `/rooms`, `/quit`.
Anything else you type is sent as a chat message.

## Using the app

1. **Connect screen**: enter the server IP, port and a username, then click **Connect**.
2. **Room screen**: pick a room card and click **Join**. Counts update live.
3. **Chat screen**:
   - Type a message and press **Enter** or click **Send** (max 500 characters).
   - The left sidebar lets you switch rooms; the right panel lists who is online.
   - **Leave room** returns you to the room screen. **Log out** returns you to the connect screen.

## How it works

### Message format

TCP is a byte stream with no message boundaries, so every message is a single-line
JSON object terminated by `\n` (newline-delimited JSON), limited to 16 KB.
`protocol.py` provides `encode_frame()` and `read_frame()` for both sides.

### Messages

**Client to server**

| `type` | Fields | Purpose |
|---|---|---|
| `login` | `username` | Claim a username |
| `join` | `room` | Join (or switch to) a room |
| `leave` | | Leave the current room |
| `chat` | `text` | Send a message to the current room |
| `rooms` | | Request current room counts |
| `pong` | | Heartbeat reply |
| `quit` | | Disconnect cleanly |

**Server to client**

| `type` | Purpose |
|---|---|
| `login_ok` | Login accepted; includes the room list with counts |
| `joined` | Room joined; includes the user list and history count |
| `chat` | A message (`history: true` when replayed from history) |
| `user_joined` / `user_left` | Presence change with the updated user list |
| `rooms` | Updated room counts |
| `ping` | Heartbeat request |
| `error` | Request rejected; has a `code` and a `message` |

Error codes: `bad_frame`, `server_full`, `already_logged_in`, `invalid_username`,
`username_taken`, `not_logged_in`, `unknown_room`, `already_in_room`, `not_in_room`,
`invalid_message`, `empty_message`, `too_long`, `rate_limited`, `unknown_type`, `shutdown`.

### Server design

- A single lock protects all shared state, and nothing blocking happens while it is held,
  so every user sees messages in the same order.
- Each client has a **reader thread** (handles incoming messages) and a **writer thread**
  (sends from an outbox queue). If a client's outbox fills up, only that client is dropped.
- Broadcasts are JSON-encoded once, and the same bytes are queued for each member.
- Joining sends the room snapshot and history under the lock, so there are no gaps or duplicates.
- The sender receives their own chat message back from the server, which keeps the server
  as the single source of truth.

### Client design

- Network I/O runs on background threads, which only put events into a queue.
- The Tkinter main thread polls that queue every 100 ms and updates the UI, because
  Tkinter is not thread-safe.
- Rounded panels, buttons, inputs and chat bubbles are drawn on `Canvas` widgets.

## Configuration

Server limits are constants at the top of `server.py`:

| Constant | Default | Meaning |
|---|---|---|
| `MAX_CLIENTS` | 200 | Simultaneous connections |
| `HISTORY_LIMIT` | 50 | Messages remembered per room |
| `OUTBOX_SIZE` | 256 | Queued frames before a slow client is dropped |
| `LOGIN_TIMEOUT` | 30 s | Time allowed to log in |
| `PING_INTERVAL` | 20 s | Heartbeat interval |
| `IDLE_TIMEOUT` | 60 s | Drop clients silent for this long |
| `RATE_MAX` / `RATE_WINDOW` | 10 / 5 s | Max chat messages per window, per user |

Shared settings in `protocol.py`: `DEFAULT_PORT`, `ROOMS`, `USERNAME_PATTERN`,
`MAX_TEXT_CHARS` (500), `MAX_FRAME_BYTES` (16384). To add a room, add its name to `ROOMS`
(and optionally an entry in `ROOM_INFO`, `ROOM_IMAGE_FILES` and the other room dictionaries
in `client_gui.py` for its description and artwork).

## Tests

```bash
python -m unittest -v
```

The tests start a real server on a free port and cover login rules, room isolation,
history, presence, TCP coalescing/splitting, malformed and oversized frames, rate
limiting, clean quits, and 60 concurrent clients.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Could not reach the server" | Check the server is running and the IP/port match |
| Can't connect from another computer | Use the server machine's LAN IP and allow the port in its firewall |
| "That username is already in use" | Pick another name; names are case-insensitive |
| Missing image error on start | Make sure the `images/` folder sits next to `client_gui.py` with the four PNG files |
| `ModuleNotFoundError: PIL` | Run `pip install pillow` (recommended; the app has a fallback for room images only) |
| Disconnected after a minute of silence | The client failed to answer heartbeats; check the network connection |