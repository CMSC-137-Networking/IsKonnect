# IsKonnect
CMSC 137 Networking Mini-project: A Multi-Room Hobby-Based Real-Time Chat System Using TCP Socket Programming

IsKonnect lets UPV students chat in hobby-based rooms in real time:
**Gaming Hub**, **Music Lounge**, and **Book Corner**. One central server accepts
many TCP clients, tracks who is online in each room, and forwards each message
only to the members of the sender's room.
 
**Group members:** Laserna, Andrea · Magadan, Jasmine · Verde, Myra
 
## Status
 
- [x] TCP server, concurrent clients, unique usernames
- [x] Three chat rooms, room-only broadcasting, room switching
- [x] Online user list per room (kept up to date on join/leave/disconnect)
- [x] Chat history (last 50 messages per room, replayed on join)
- [x] Automated tests and a terminal test client
- [x] Graphical user interface
## Requirements

Python 3.9+ and Pillow 9.1+ for the GUI room banners. Install dependencies with:

```bash
python -m pip install -r requirements.txt
```
 
## Running
 
```bash
# 1. start the server (listens on all interfaces, port 5050)
python server.py                      # options: --host 0.0.0.0 --port 5050
 
# 2. connect a client (use the server's LAN IP when on another computer)
python client_cli.py 127.0.0.1 5050
 
# Or use the graphical client
python client_gui.py 127.0.0.1 5050

# 3. run the tests
python -m unittest -v
```
 
To let classmates connect over the network, find the server's IP
(`ipconfig` on Windows, `ip addr` / `ifconfig` elsewhere) and allow
Python / port 5050 through the firewall.
 
## How it works
 
| File | Purpose |
|---|---|
| `protocol.py` | Shared rules: message framing, limits, room names, username rules |
| `server.py` | The chat server |
| `client_cli.py` | Terminal client for testing |
| `client_gui.py` | Tkinter graphical client |
| `test_server.py` | Automated tests |
 
**Framing.** TCP is a byte stream with no message boundaries, so every message
is one compact JSON object followed by `\n` (max 16 KB). `read_frame()` reads
exactly one line at a time, so merged or split TCP segments are handled correctly.
 
**Server design.** One thread per client reads messages; a second thread per
client writes them, so one slow client can never block the others (it is
disconnected if its send queue overflows). A single lock guards shared state,
which gives every user the same message order. Each broadcast is encoded once.
 
## Protocol
 
Usernames: 3-16 characters from `A-Z a-z 0-9 _ . -`, unique (case-insensitive).
Chat text: up to 500 characters, at most 10 messages per 5 seconds per user.
 
**Client → server**
 
| Message | Meaning |
|---|---|
| `{"type":"login","username":"andrea"}` | Must be the first message |
| `{"type":"join","room":"Gaming Hub"}` | Enter a room (leaves the current one) |
| `{"type":"chat","text":"hello"}` | Send to your current room |
| `{"type":"leave"}` | Leave the room, back to room selection |
| `{"type":"rooms"}` | Ask for room list with member counts |
| `{"type":"quit"}` | Disconnect cleanly |
 
**Server → client**
 
| Message | Meaning |
|---|---|
| `login_ok` `{username, rooms:[{name,count}]}` | Login accepted |
| `joined` `{room, users, history}` | You entered a room; `history` chat frames follow |
| `chat` `{room, username, text, ts, history?}` | A message (also sent back to the sender; `history:true` when replayed) |
| `user_joined` / `user_left` `{room, username, users}` | Someone arrived or left; `users` is the full updated list |
| `rooms` `{rooms:[{name,count}]}` | Reply to `rooms` / `leave`; also updates counts when room membership changes |
| `error` `{code, message}` | Request refused; the connection stays open except for `bad_frame` / `server_full` |
 
Error codes: `invalid_username`, `username_taken`, `already_logged_in`, `not_logged_in`,
`unknown_room`, `already_in_room`, `not_in_room`, `invalid_message`, `empty_message`,
`too_long`, `rate_limited`, `unknown_type`, `bad_frame`, `server_full`.
 
## Communication flow
 
1. Server starts and listens for TCP connections.
2. Client connects to the server's IP and port.
3. Client sends `login` with a unique username.
4. Client sends `join` for Gaming Hub, Music Lounge, or Book Corner.
5. Messages go to the server, which broadcasts them only to that room.
6. On disconnect, the server removes the user and updates everyone left in the room.
