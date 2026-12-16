# IsKonnect Client Flow

This guide summarizes how the IsKonnect client starts, connects to a server, joins a room, chats, and disconnects.

## 1. Start the client

Start the graphical client with:

```bash
python client_gui.py
```

Or run the GUI module directly:

```bash
python -m iskonnect.client.gui
```

The host and port are optional. The defaults are `127.0.0.1` and `5050`.

The entry point in [iskonnect/client/gui/__main__.py](iskonnect/client/gui/__main__.py) shows the splash screen, creates the main window, and starts Tkinter. [ChatWindow](iskonnect/client/gui/app.py) builds the connect, room-selection, and chat screens and initializes the shared client state.

## 2. Connect and log in

The user enters a server address, port, and username. The client checks that the username and port are valid, then starts the TCP connection in a background thread using [Connection](iskonnect/client/network/connection.py).

After connecting, the client sends a login message. Messages use newline-terminated JSON frames, defined in [iskonnect/protocol.py](iskonnect/protocol.py).

The network thread puts connection events and server messages into a queue. The Tkinter thread checks that queue every 100 milliseconds and updates the interface. This keeps network work separate from GUI updates. See [events.py](iskonnect/client/gui/controllers/events.py).

When the server accepts the login, the client records the username and displays the available rooms.

## 3. Join a room

The user selects a room card or room name. The client sends a `join` request. When the server confirms, the client:

- Shows the chat screen and room details.
- Displays the online users.
- Loads recent chat history.
- Enables the message field and Send button.

The room-selection and chat screens are built in [rooms_screen.py](iskonnect/client/gui/screens/rooms_screen.py) and [chat_screen.py](iskonnect/client/gui/screens/chat_screen.py).

## 4. Send and receive messages

The client ignores empty messages and limits chat text to 500 characters. It sends valid messages to the server as JSON. Messages from the server are displayed in the scrollable chat view, with the current user's messages shown separately from other users' messages.

The client also updates the online-user list and room counts when users join or leave. [presence.py](iskonnect/client/gui/controllers/presence.py) handles these updates.

## 5. Leave, log out, or disconnect

- **Leave room:** The client sends a `leave` request and returns to room selection.
- **Log out:** The client sends `quit`, closes the connection, and returns to the connect screen.
- **Connection lost:** The client resets its connection state and displays a status message so the user can reconnect.
- **Close window:** If logged in, the client asks for confirmation, then closes the connection and window.

These actions are handled in [actions.py](iskonnect/client/gui/controllers/actions.py) and [session.py](iskonnect/client/gui/controllers/session.py).

## 6. Main client files

| File | Purpose |
|---|---|
| [client/gui/__main__.py](iskonnect/client/gui/__main__.py) | Starts the graphical client. |
| [client/gui/app.py](iskonnect/client/gui/app.py) | Creates the main window and shared state. |
| [client/network/connection.py](iskonnect/client/network/connection.py) | Connects to the server and sends or receives messages. |
| [client/gui/controllers/events.py](iskonnect/client/gui/controllers/events.py) | Applies network events to the GUI. |
| [client/gui/controllers/session.py](iskonnect/client/gui/controllers/session.py) | Handles connection and login state. |
| [client/gui/controllers/actions.py](iskonnect/client/gui/controllers/actions.py) | Handles joining, chatting, leaving, logging out, and closing. |
| [client/gui/controllers/presence.py](iskonnect/client/gui/controllers/presence.py) | Updates rooms, member counts, and online users. |
| [client/gui/screens/connect_screen.py](iskonnect/client/gui/screens/connect_screen.py) | Builds the connect screen. |
| [client/gui/screens/rooms_screen.py](iskonnect/client/gui/screens/rooms_screen.py) | Builds the room-selection screen. |
| [client/gui/screens/chat_screen.py](iskonnect/client/gui/screens/chat_screen.py) | Builds the chat screen and message input. |
| [client/gui/components/chat_view.py](iskonnect/client/gui/components/chat_view.py) | Draws chat messages and system notices. |
| [protocol.py](iskonnect/protocol.py) | Defines the JSON message format and frame limits shared by client and server. |

## Terminal client

The text-based alternative is [iskonnect/client/terminal/cli.py](iskonnect/client/terminal/cli.py). It supports `/join`, `/leave`, `/rooms`, and `/quit`; any other entered text is sent as a chat message.
