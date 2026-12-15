# How the IsKonnect System Works

IsKonnect is a **multi-room TCP chat application** built with Python. It uses a central server and one or more GUI or terminal clients. The server stores active users, room memberships, and recent chat history while it is running.

## 1. Start the Server

Run:

```bash
python server.py
```

The server:

1. Reads the host and port.
2. Uses `0.0.0.0:5050` by default.
3. Creates a TCP listening socket.
4. Creates these rooms:
   - Gaming Hub
   - Music Lounge
   - Book Corner
5. Starts accepting client connections.

The server entry point is [server.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/server.py). The main server implementation is [iskonnect/server/core.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/server/core.py).

## 2. Start a GUI Client

Run:

```bash
python client_gui.py
```

The client:

1. Opens the Tkinter splash screen.
2. Creates the main chat window.
3. Displays fields for the server IP, port, and username.

The GUI entry point is [iskonnect/client/gui/__main__.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/client/gui/__main__.py).

## 3. Connect to the Server

The user enters:

- Server IP address
- Port number
- Username

When **Connect** is selected:

1. The client validates the port and username.
2. It creates a TCP connection in a background thread.
3. It sends a login request containing the username.

Connection handling is implemented in [iskonnect/client/network/connection.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/client/network/connection.py).

## 4. Send Messages Using the Protocol

TCP sends a stream of bytes, not clearly separated messages. IsKonnect solves this using newline-delimited JSON (NDJSON).

Example message:

```json
{"type":"chat","text":"Hello"}
```

Each JSON object is followed by a newline character. The shared protocol is defined in [iskonnect/protocol.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/protocol.py).

The protocol limits frames to 16 KiB and also defines:

- Maximum username length
- Maximum chat length
- Default port
- Available room names

## 5. Accept the Client on the Server

For every TCP connection, the server:

1. Checks that the server has not reached 200 clients.
2. Creates a server-side client session.
3. Starts a reader thread for incoming messages.
4. Starts a writer thread for outgoing messages.
5. Starts a 30-second timer for login.

If a client does not log in within 30 seconds, the server disconnects it.

## 6. Validate and Reserve the Username

The server processes the `login` message.

Username rules:

- 3–16 characters
- Letters, numbers, `_`, `.`, and `-` only
- Unique, regardless of capitalization

If valid and available:

1. The server reserves the username.
2. It sends `login_ok`.
3. It sends the current member counts for all rooms.

If invalid or already used, it sends an error message instead.

Login and request handling are implemented in [iskonnect/server/handlers.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/server/handlers.py).

## 7. Choose a Room

After login, the GUI displays the room-selection screen.

The user chooses a room, and the client sends:

```json
{"type":"join","room":"Gaming Hub"}
```

The server:

1. Removes the client from a previous room if necessary.
2. Adds the client to the selected room.
3. Sends the current member list.
4. Sends up to 50 recent messages.
5. Sends a join notification to existing room members.
6. Updates room counts.

Messages are visible only to members of the same room.

## 8. Send a Chat Message

When the user clicks **Send** or presses Enter:

1. The GUI removes unnecessary surrounding whitespace.
2. It rejects empty messages.
3. It rejects messages over 500 characters.
4. It sends a `chat` message to the server.
5. It clears the input field after successful sending.

The server then:

1. Confirms that the client is in a room.
2. Validates the message.
3. Applies a rate limit of 10 messages per 5 seconds.
4. Adds the sender username and timestamp.
5. Stores a copy in the room's 50-message history.
6. Broadcasts the chat to every member of that room.

The broadcast is encoded once and queued for each recipient.

## 9. Receive and Display Messages

The client uses two processing areas:

- A background network reader receives server frames.
- The Tkinter main thread updates the GUI.

Incoming messages are placed in a thread-safe event queue. The GUI checks the queue every 100 milliseconds and processes events such as:

- `chat`
- `joined`
- `user_joined`
- `user_left`
- `rooms`
- `ping`
- `error`
- `disconnected`

This prevents Tkinter widgets from being modified by network threads.

GUI event handling is implemented in [iskonnect/client/gui/controllers/events.py](C:/Users/ASUS/Desktop/BSCS%205%20-%201st%20Sem/CMSC%20137/IsKonnect/iskonnect/client/gui/controllers/events.py).

## 10. Keep Connections Alive

The server runs a heartbeat loop every 20 seconds:

1. Clients that remain silent for more than 60 seconds are disconnected.
2. Other clients receive a `ping`.
3. Clients automatically send `pong`.
4. Any valid incoming frame also counts as activity.

This means a client can remain idle and read messages without being disconnected.

## 11. Leave or Switch Rooms

### Leave a Room

When **Leave Room** is selected:

1. The client sends `leave`.
2. The server removes it from the room.
3. Other members receive `user_left`.
4. The client returns to the room-selection screen.

### Switch Rooms

To switch rooms:

1. The client leaves the current room.
2. The client joins the selected room.
3. The server sends new room history and member information.
4. Room counts are updated.

## 12. Log Out or Close the Application

When logging out:

1. The client sends `quit`.
2. The server removes the client from its room.
3. The server releases the username.
4. The TCP connection closes.
5. The GUI returns to the connect screen.

Closing the window follows the same clean-disconnection process.

## 13. Server Shutdown

When the server is stopped with `Ctrl+C`:

1. It stops accepting new connections.
2. It sends a `shutdown` notification to existing clients.
3. It gives pending outgoing messages a two-second flush period.
4. It closes all remaining client connections.