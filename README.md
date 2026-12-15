# IsKonnect

IsKonnect is a multi-room TCP chat application developed in Python for our final project in **CMSC 137: Data Communication and Networking**.

The project allows users to join hobby-based chat rooms and communicate in real time through a client-server architecture. It was developed to demonstrate socket programming, TCP communication, concurrent client handling, and network-based messaging.


**Developers**
- Laserna, Andrea
- Magadan, Jasmine
- Verde, Myra

**Course:** CMSC 137 - Data Communication and Networking  
**Project:** Socket Programming Mini Project  
**Institution:** University of the Philippines Visayas

---

## Features

### Hobby-Based Chat Rooms

| Room | Description |
|--------|-------------|
| 🎮 Gaming Hub   | Discussions about video games, esports, gaming news, and recommendations   |
| 🎧 Music Lounge  | Discussions about artists, songs, playlists, and genres |
| 📖 Book Corner | Discussions about novels, manga, manhwa, reviews, and reading recommendations |

### Chat Features

- Messages are visible only to users in the same room
- Last 50 messages are displayed when joining a room
- Maximum message length of 500 characters
- Unique usernames (case-insensitive)
- Live room counts and online user lists

### User Interface

- Connect to a server screen
- Room selection screen
- Chat screen
- Chat bubbles with color-coded users
- Join and leave notifications
- Confirmation dialogs for leaving, logging out, and closing the application

### Reliability Features

- Heartbeat mechanism for detecting disconnected clients
- Login timeout
- Rate limiting
- Connection cap of 200 clients
- Server shutdown notifications

---

## Project Structure

```text
IsKonnect137/
├── server.py, client_gui.py, client_cli.py   launchers
├── iskonnect/
│   ├── protocol.py          message framing shared by both sides
│   ├── server/              core (design notes), handlers, broadcast, session, room
│   └── client/
│       ├── network/         connection
│       ├── terminal/        cli
│       └── gui/             app, __main__
│           ├── screens/     layout and the three screens
│           ├── components/  widgets, chat view, dialogs, artwork, splash
│           ├── controllers/ session, events, actions, presence
│           └── resources/   theme, paths, helpers, pillow
├── test_*.py
├── requirements.txt
└── images/
    ├── gaming.png, music.png, book.png
    └── IsKonnect.png
```

---

## Requirements

- Python 3.9 or newer
- Tkinter
  - Included with standard Python installations on Windows and macOS
  - Some Linux distributions may require `python3-tk`
- Pillow

Install the required dependency:

```bash
pip install -r requirements.txt
```

> The splash screen uses `-transparentcolor`, which only works on Windows. On other operating systems the splash screen may not display correctly.

---

## Running the Application

### Running the Server

Start the server:

```bash
python server.py
```

Available options:

| Option | Default | Description |
|----------|----------|-------------|
| `--host` | `0.0.0.0` | Address to bind |
| `--port` | `5050` | Port to listen on |

Example:

```bash
python server.py --host 127.0.0.1 --port 6000
```

When the server starts, it prints the address that clients should use when connecting.

Stop the server with:

```bash
Ctrl + C
```

Connected users receive a shutdown notification before being disconnected.

---

### Running the GUI Client

Connect to the default local server:

```bash
python client_gui.py
```

Connect to a specific host:

```bash
python client_gui.py 192.168.1.20
```

Connect to a specific host and port:

```bash
python client_gui.py 192.168.1.20 6000
```

You can also connect using the UI.
You can open multiple clients, each in a separate terminal window.

---

### Running the Terminal Client

A small terminal-based client is included for testing.

```bash
python client_cli.py [host] [port]
```

Available commands:

```text
/join <room>
/leave
/rooms
/quit
```

Any other input is sent as a chat message.

---

### Using Two or More Computers

To chat between different computers:

1. Make sure all devices are connected to the same network (or phone hotspot).
2. Run the server on one computer.
3. Note the IP address printed by the server.
4. Allow the chosen port through the firewall if necessary.
5. Connect the other clients using the server's IP address and port.

Example Windows Firewall rule:

```powershell
New-NetFirewallRule -DisplayName "IsKonnect" `
-Direction Inbound `
-Protocol TCP `
-LocalPort 5050 `
-Action Allow
```

Some campus and public Wi-Fi networks block device-to-device communication. If this happens, a phone hotspot will usually work.

---

## Using the Application

### Connect Screen

1. Enter the server address.
2. Enter the port number.
3. Enter a username.
4. Click **Connect**.

### Room Selection Screen

1. Choose a room.
2. Click **Join**.
3. Room counts update automatically.

### Chat Screen

- Send messages using **Enter** or the **Send** button
- Switch rooms using the left sidebar
- View online users on the right panel
- See join and leave notifications in the chat area
- Return to the room selection screen using **Leave Room**
- Return to the login screen using **Log Out**

---

## How It Works

### Message Format

TCP does not preserve message boundaries, meaning a message can arrive in multiple pieces or multiple messages can arrive together.

To handle this, IsKonnect uses newline-delimited JSON (NDJSON). Each message consists of:

- One JSON object
- One newline character (`\n`)
- Maximum size of 16 KB

Both the server and client use the functions below from `protocol.py`:

```python
encode_frame()
read_frame()
```

Invalid or oversized messages are rejected.

---

### Message Types

#### Client → Server

| Type | Purpose |
|--------|----------|
| `login` | Log in using a username |
| `join` | Join or switch rooms |
| `leave` | Leave the current room |
| `chat` | Send a message |
| `rooms` | Request room counts |
| `pong` | Heartbeat response |
| `quit` | Disconnect cleanly |

#### Server → Client

| Type | Purpose |
|--------|----------|
| `login_ok` | Login accepted |
| `joined` | Room joined successfully |
| `chat` | Chat message |
| `user_joined` | User joined a room |
| `user_left` | User left a room |
| `rooms` | Updated room counts |
| `ping` | Heartbeat request |
| `error` | Request rejected |

---

### Server Design

The server uses a threaded design.

Each client has:

- One reader thread
- One writer thread

This prevents slow clients from blocking other users.

Other additional design decisions:

- A single lock protects shared data
- Socket sends never occur while holding the lock
- Broadcast messages are encoded only once
- Room history is sent together with the room snapshot when joining
- The sender receives its own message back from the server

#### Heartbeat

- Heartbeat interval: 20 seconds
- Idle timeout: 60 seconds

The server periodically sends heartbeat requests. Clients that stop responding are removed and their usernames become available again.

#### Login Timeout

Connections that do not log in within 30 seconds are automatically closed.

#### Shutdown Handling

When the server is stopped using `Ctrl + C`:

1. A shutdown notification is sent.
2. Pending messages are flushed.
3. Client connections are closed.

---

### Client Design

- Network communication runs on background threads
- GUI updates are handled on the Tkinter main thread
- Events are passed through a queue because Tkinter is not thread-safe
- Heartbeat responses are sent automatically
- Chat bubbles, buttons, and panels are drawn using Canvas widgets

---

## Configuration

The following settings can be changed in `iskonnect/server/config.py`:

| Constant | Default | Description |
|-----------|-----------|-------------|
| `MAX_CLIENTS` | 200 | Maximum connections |
| `HISTORY_LIMIT` | 50 | Messages stored per room |
| `OUTBOX_SIZE` | 256 | Queue size before a client is dropped |
| `LOGIN_TIMEOUT` | 30 s | Login timeout |
| `PING_INTERVAL` | 20 s | Heartbeat interval |
| `IDLE_TIMEOUT` | 60 s | Silent client timeout |
| `RATE_MAX / RATE_WINDOW` | 10 / 5 s | Chat rate limit |

Shared settings in `iskonnect/protocol.py` include:

- `DEFAULT_PORT`
- `ROOMS`
- `USERNAME_PATTERN`
- `MAX_TEXT_CHARS`
- `MAX_FRAME_BYTES`

Additional rooms can be added by updating the room configuration in both `iskonnect/protocol.py` and `iskonnect/client/gui/resources/theme.py`.

---

## Testing

Run all tests using:

```bash
python -m unittest -v
```

The test suite starts a real server on an available port and verifies:

- Username validation
- Duplicate username detection
- Room isolation
- Message history
- Presence updates
- Message framing
- Malformed and oversized frame handling
- Rate limiting
- Heartbeat handling
- Shutdown notifications
- Concurrent client connections
- Race condition handling

> `test_client_gui.py` requires Tkinter.

---

## Troubleshooting

### Could Not Reach the Server

Make sure:

- The server is running
- The IP address is correct
- The port number matches the server configuration

### WinError 10061

Nothing is listening on the specified address and port.

Start the server first and verify the address being used.

### Works on the Server Computer but Not on Another Computer

- Verify both devices are on the same network
- Allow the port through the firewall
- Check the server's IP address
- If the network blocks local devices from communicating, try using a phone hotspot

### Username Already in Use

Usernames must be unique and are checked case-insensitively.

Choose another username.

### ModuleNotFoundError: PIL

Install Pillow:

```bash
pip install -r requirements.txt
```

### Disconnected Unexpectedly

The server disconnects clients that stop responding to heartbeat requests.

This usually indicates a network connection problem. Simply being idle will not disconnect a user.

---

## Acknowledgment

This project was developed as part of the requirements for **CMSC 137: Data Communication and Networking** at the **University of the Philippines Visayas**.