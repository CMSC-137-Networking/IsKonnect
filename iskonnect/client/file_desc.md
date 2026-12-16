# Client and server file descriptions

This inventory covers the maintained Python source files under `iskonnect/client` and `iskonnect/server`. Generated `__pycache__` bytecode files are omitted.

## Client side

| File name | Description or what it does |
|---|---|
| `__init__.py` | Marks the client package. |
| `network/__init__.py` | Describes the client’s TCP networking package. |
| `network/connection.py` | Manages the TCP connection: connects in a background thread, sends and receives protocol messages, responds to pings, and queues connection events. |
| `terminal/__init__.py` | Describes the text-based terminal client package. |
| `terminal/cli.py` | Implements the terminal chat client, including login, room commands, sending messages, and receiving server updates. |
| `gui/__init__.py` | Marks the Tkinter GUI package. |
| `gui/__main__.py` | GUI entry point; parses host and port, shows the splash screen, creates the window, and starts Tkinter’s event loop. |
| `gui/app.py` | Defines the main chat window, initializes shared state and room images, and combines the GUI’s screen and behavior mixins. |
| `gui/components/__init__.py` | Marks the reusable GUI components package. |
| `gui/components/artwork.py` | Displays room banner images, resizing and rounding them for the room cards. |
| `gui/components/chat_view.py` | Draws the scrollable chat history, including message bubbles and system notices. |
| `gui/components/dialogs.py` | Implements confirmation, notice, and invalid-username dialogs. |
| `gui/components/splash.py` | Shows the startup splash screen and sets the application window icon. |
| `gui/components/widgets.py` | Provides reusable rounded frames, entries, buttons, and a rounded-rectangle drawing helper. |
| `gui/controllers/__init__.py` | Describes the GUI controller package. |
| `gui/controllers/actions.py` | Handles user actions such as joining or leaving rooms, sending chat messages, logging out, and closing the app. |
| `gui/controllers/events.py` | Processes queued network events on the Tkinter thread and updates the interface for server messages. |
| `gui/controllers/presence.py` | Updates room lists, member counts, room headers, online users, and chat-user colors. |
| `gui/controllers/session.py` | Handles connecting, username and port validation, login, sending through the connection, and disconnecting. |
| `gui/resources/__init__.py` | Describes the GUI resources package. |
| `gui/resources/helpers.py` | Provides non-widget helpers for disconnect messages, room labels, and deterministic user colors. |
| `gui/resources/paths.py` | Defines paths to the client’s image directory and logo. |
| `gui/resources/pillow.py` | Imports Pillow image utilities when available, while allowing the GUI to run without Pillow. |
| `gui/resources/theme.py` | Defines the GUI’s colors, fonts, room descriptions, image filenames, and room-specific styles. |
| `gui/screens/__init__.py` | Describes the GUI screens package. |
| `gui/screens/_host.py` | Defines the shared interface and required state/helpers used by the screen and layout mixins. |
| `gui/screens/chat_screen.py` | Builds the chat screen and handles message display, input, placeholder text, and chat controls. |
| `gui/screens/connect_screen.py` | Builds the screen for entering server details and a username before connecting. |
| `gui/screens/layout.py` | Defines shared GUI styling, common layout helpers, and switching between screens. |
| `gui/screens/rooms_screen.py` | Builds the room-selection screen and renders room cards with banners, descriptions, member counts, and Join buttons. |

## Server side

| File name | Description or what it does |
|---|---|
| `server/__init__.py` | Exposes `ChatServer` from the server package. |
| `server/__main__.py` | Command-line entry point; parses host and port, configures logging, starts the server, and handles startup errors or interruption. |
| `server/config.py` | Defines server limits and timing settings, including client capacity, message history, login and idle timeouts, heartbeat intervals, and rate limits. |
| `server/core.py` | Implements `ChatServer`: accepts connections, tracks clients/users/rooms, runs heartbeat and client-reader loops, and shuts down cleanly. |
| `server/session.py` | Defines per-client connection state, outgoing message queue and writer thread, chat rate limiting, and socket cleanup. |
| `server/utils.py` | Provides helpers for encoding error replies, cleaning chat text, and discovering the local network address. |
| `server/handlers.py` | Validates and handles client requests for login, room listing/join/leave, chat, and quitting. |
| `server/broadcast.py` | Broadcasts room messages and membership updates, manages room departures, and sends updated room counts. |
| `server/room.py` | Tracks a chat room’s members and bounded recent-message history. |


## TCP Use
IsKonnect uses TCP to create a reliable connection between a client and the server. TCP delivers an ordered stream of bytes, but it does not mark where one chat message ends and the next begins, so IsKonnect adds its own message framing.

Connection and message flow
The server listens on its configured host and port (defaults are 0.0.0.0:5050). The operating system handles the TCP connection handshake when a client connects. See server/core.py and server/__main__.py.

The client connects in a background thread, so the GUI remains responsive. It uses a five-second connection timeout and enables TCP_NODELAY to reduce small-message delay. See client/network/connection.py.

Messages are framed as JSON. The sender encodes a JSON object as UTF-8 and appends a newline. The receiver reads through that newline to recover one message. Frames are limited to 16 KiB. See protocol.py.

The server handles each client concurrently. A reader receives and dispatches requests such as login, join, and chat; a separate writer sends queued responses. See server/core.py, server/handlers.py, and server/session.py.

Room messages are broadcast by placing the encoded frame in each member’s outgoing queue. If a client’s queue fills because it cannot keep up, the server disconnects it rather than blocking other clients. See server/broadcast.py and server/session.py.

The client processes network events on the UI thread. Its reader puts received messages into an event queue; the GUI polls that queue and updates Tkinter widgets safely. See client/network/connection.py and client/gui/controllers/events.py.

The server also sends periodic pings; clients answer with pongs. If a logged-in client stays silent beyond the idle timeout, the server drops its connection. TCP provides reliable, ordered delivery, but the application protocol does not encrypt traffic.

## Queues
There are two queues in this system:

Server-side client outbox: Each connected client has a bounded queue for messages the server needs to send to it. Client.send() adds frames to the queue, and that client’s writer thread sends them over TCP in order. This lets broadcasts queue messages without waiting for each socket write. If a client is too slow and its queue fills, the server disconnects it rather than letting the queue grow indefinitely. See server/session.py and server/broadcast.py.

Client GUI event queue: The client’s network thread puts received events there; the GUI thread drains them and updates the interface. This keeps Tkinter updates on its main thread. See client/network/connection.py and client/gui/controllers/events.py.
