# IsKonnect Server Flow

This guide summarizes how the server starts, accepts clients, handles chat requests, and shuts down.

## 1. Start the server

Start the server with:

```bash
python server.py
```

Or run the server module directly:

```bash
python -m iskonnect.server
```

The server accepts optional `--host` and `--port` settings. By default it listens on `0.0.0.0:5050`, meaning it accepts connections on available network interfaces. See [server.py](server.py) and [iskonnect/server/__main__.py](iskonnect/server/__main__.py).

## 2. Listen for connections

[ChatServer](iskonnect/server/core.py) opens a TCP listening socket and creates the chat rooms. It accepts connections until shutdown. Each accepted client gets a session; the default maximum is 200 clients.

The server starts a reader and a writer for each client:

- The **reader** receives newline-delimited JSON frames and sends requests to the message handler.
- The **writer** sends queued frames to that client in order.

The client session and outgoing queue are implemented in [session.py](iskonnect/server/session.py). Message framing is shared with clients through [iskonnect/protocol.py](iskonnect/protocol.py).

## 3. Handle client requests

[HandlersMixin](iskonnect/server/handlers.py) routes requests:

- **Login:** validates the username and ensures it is not already in use.
- **Rooms:** returns the current member count for each room.
- **Join / leave:** updates room membership and sends updated user lists.
- **Chat:** checks membership, message contents, length, and rate limit before broadcasting.
- **Quit:** ends the client session.

Shared client, user, and room state is protected by a lock so concurrent requests do not conflict.

## 4. Deliver messages

[BroadcastMixin](iskonnect/server/broadcast.py) sends chat and room updates to the relevant clients. It places each frame in the recipient's outgoing queue rather than writing to the socket directly.

Each queue has a fixed size. If a client cannot receive messages quickly enough and its queue fills, the server disconnects it to avoid unbounded memory use or slowing down other clients.

Each [Room](iskonnect/server/room.py) tracks its members and keeps up to 50 recent messages for users who join.

## 5. Keep connections alive

The server periodically sends ping messages. Clients respond with pong messages. Clients that remain inactive beyond the idle timeout are disconnected. The timing limits, login timeout, message rate limit, and other capacity settings are defined in [config.py](iskonnect/server/config.py).

[utils.py](iskonnect/server/utils.py) provides helpers for error replies, cleaning chat text, and finding the server's local network address.

## 6. Shut down

When the server is stopped, it closes the listening socket, queues a shutdown notice for connected clients, allows a short time for messages to be sent, and then closes the client sessions.

## Main server files

| File | Purpose |
|---|---|
| [server.py](server.py) | Top-level script for starting the server. |
| [iskonnect/server/__main__.py](iskonnect/server/__main__.py) | Parses command-line options and runs the server. |
| [iskonnect/server/core.py](iskonnect/server/core.py) | Accepts connections and manages the server lifecycle. |
| [iskonnect/server/session.py](iskonnect/server/session.py) | Stores per-client state and sends queued messages. |
| [iskonnect/server/handlers.py](iskonnect/server/handlers.py) | Validates and handles client requests. |
| [iskonnect/server/broadcast.py](iskonnect/server/broadcast.py) | Broadcasts room messages and membership updates. |
| [iskonnect/server/room.py](iskonnect/server/room.py) | Tracks room members and recent chat history. |
| [iskonnect/server/config.py](iskonnect/server/config.py) | Defines server limits and timeouts. |
| [iskonnect/server/utils.py](iskonnect/server/utils.py) | Provides error, text-cleaning, and network-address helpers. |
| [iskonnect/protocol.py](iskonnect/protocol.py) | Defines JSON framing shared by the client and server. |
