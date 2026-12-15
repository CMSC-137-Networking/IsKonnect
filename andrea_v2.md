# IsKonnect Client Side: Function and Code Flow

This document explains the graphical client from the moment the program is started through connecting, logging in, joining rooms, sending messages, disconnecting, and closing. It follows the order in which the client code is executed.

## 1. Program Entry

The easiest way to start the GUI is:

```bash
python client_gui.py
```

In [client_gui.py](client_gui.py), the first statement imports `main` from `iskonnect.client.gui.__main__`:

```python
from iskonnect.client.gui.__main__ import main
```

The `if __name__ == "__main__"` block calls `main()` only when the file is run directly. It does not call `main()` when the module is imported.

The module entry point for `python -m iskonnect.client.gui` is [iskonnect/client/gui/__main__.py](iskonnect/client/gui/__main__.py).

### `main()`

The GUI entry point performs these steps in order:

```python
parser = argparse.ArgumentParser(...)
parser.add_argument("host", nargs="?", default="127.0.0.1")
parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)
args = parser.parse_args()
```

- `argparse` reads an optional host and port from the command line.
- The default host is `127.0.0.1`.
- `DEFAULT_PORT` is `5050`, as defined in [iskonnect/protocol.py](iskonnect/protocol.py).

Examples:

```bash
python client_gui.py
python client_gui.py 127.0.0.1
python client_gui.py 192.168.1.20 6000
```

Next, the code creates the Tkinter root window:

```python
root = tk.Tk()
root.withdraw()
```

- `tk.Tk()` creates the main application window.
- `withdraw()` hides it temporarily while the splash screen is shown.

### `show_splashscreen(root)`

This function is in [iskonnect/client/gui/components/splash.py](iskonnect/client/gui/components/splash.py).

It:

1. Checks whether Pillow is available and whether the logo exists.
2. Opens `images/IsKonnect.png`.
3. Converts it to RGBA.
4. Resizes it to 250 by 250 pixels.
5. Creates a borderless `Toplevel` window.
6. Makes the black background transparent on Windows.
7. Centers the splash screen on the monitor.
8. Destroys the splash window after 2000 milliseconds.

`set_window_icon(root)` then loads a 64-by-64 copy of the logo and assigns it as the application window icon.

### Create `ChatWindow`

The entry point calls:

```python
ChatWindow(root, args.host, args.port)
```

This executes [ChatWindow.__init__](iskonnect/client/gui/app.py).

## 2. Initialize `ChatWindow`

`ChatWindow` combines several mixins:

- `DialogsMixin`: confirmation and notice dialogs
- `LayoutMixin`: window layout and shared UI helpers
- `ConnectScreenMixin`: server connection screen
- `RoomsScreenMixin`: room-selection cards
- `ChatScreenMixin`: chat screen
- `PresenceMixin`: room counts and online users
- `SessionMixin`: connection and login state
- `EventsMixin`: incoming network events
- `ActionsMixin`: join, send, leave, logout, and close actions

### Window setup

`ChatWindow.__init__`:

1. Stores the root window.
2. Sets the title to `IsKonnect`.
3. Sets the window size to 980 by 660.
4. Sets the minimum size to 780 by 520.
5. Applies the application background and card colours.

### Tkinter variables

The constructor creates state variables that update widgets automatically:

- `host`: server IP address
- `port`: server port
- `username`: selected username
- `status`: text displayed throughout the application
- `room_title`: title of the current room
- `room_desc`: description of the current room
- `users_title`: online-user count
- `message`: text in the chat composer

These are `tk.StringVar` objects, so connected labels and entries update from the variable values.

### Network state

The constructor creates:

```python
self.conn = Connection()
self.connecting = False
self.connected = False
self.logged_in = False
self.current_room = None
```

The meanings are:

- `connecting`: a TCP connection is currently being attempted.
- `connected`: the TCP connection exists.
- `logged_in`: the server accepted the username.
- `current_room`: the room currently entered by the client.

### Room and user state

The constructor stores:

- `room_names`: available room names
- `room_counts`: online count for each room
- `room_usernames`: users currently in the active room
- `chat_usernames`: users that have appeared in the chat
- `user_colors`: a unique display colour for each chat sender

The room artwork is loaded from `ROOM_IMAGE_FILES`, and Pillow is used when it is available.

### `self._setup_styles()`

This method is in [iskonnect/client/gui/screens/layout.py](iskonnect/client/gui/screens/layout.py).

It uses `ttk.Style` to configure the vertical scrollbar with the application's:

- Accent colour
- Border colour
- Background colour
- Relief and grip style

### `self._build_ui()`

`_build_ui()` creates all three application screens in one shared container:

1. Connect screen
2. Room-selection screen
3. Chat screen

```python
for name, build in (
    ("connect", self._build_connect_screen),
    ("rooms", self._build_rooms_screen),
    ("chat", self._build_chat_screen),
):
    frame = tk.Frame(...)
    self.screens[name] = frame
    build(frame)
```

Each frame is placed over the other frames. `_show_screen(name)` uses `tkraise()` to display the selected frame.

The method also:

1. Watches `status` for connection-indicator changes.
2. Disables chat controls initially.
3. Displays the connect screen.

### `root.protocol("WM_DELETE_WINDOW", self.close)`

This replaces the normal window-close behavior. Closing the window now calls `ChatWindow.close()` instead of immediately destroying the process.

Finally, the constructor schedules:

```python
self.root.after(100, self._process_events)
```

Every 100 milliseconds, the Tkinter thread polls network events.

## 3. Build the Connect Screen

`_build_connect_screen()` is in [iskonnect/client/gui/screens/connect_screen.py](iskonnect/client/gui/screens/connect_screen.py).

It performs these operations:

1. Creates the top bar.
2. Creates the central connection card.
3. Adds server IP, port, and username entry fields.
4. Adds a status line.
5. Adds the **Connect** button.
6. Binds Enter in the username field to `connect()`.

`_labeled_entry()` in `LayoutMixin` creates each labeled input. `_labeled_entry()` returns both the surrounding frame and the actual `tk.Entry`.

The Connect button calls:

```python
command=self.connect
```

## 4. Press Connect or Enter the Username

The call occurs through `SessionMixin.connect()`, in [iskonnect/client/gui/controllers/session.py](iskonnect/client/gui/controllers/session.py).

### `_valid_username()`

This function runs first:

1. Reads `self.username`.
2. Removes leading and trailing whitespace.
3. Checks it against `USERNAME_PATTERN`.
4. Opens an invalid-username dialog if it does not match.
5. Returns `None` for invalid input.

The regular expression requires 3–16 characters containing only:

- Letters
- Numbers
- `_`
- `.`
- `-`

### If the client is already connected

When `self.connected` is true, `connect()` sends:

```python
{"type": "login", "username": name}
```

This is useful if a later login attempt is needed.

### Validate the port

For a new connection, `connect()`:

1. Converts the port text to an integer.
2. Checks that it is between 1 and 65535.
3. Shows an error dialog if it is invalid.
4. Trims the host name.
5. Sets `connecting` to `True`.
6. Disables the Connect button.
7. Changes the status to `Connecting...`.

It then calls:

```python
self.conn.open(host, port)
```

## 5. Open the TCP Socket

`Connection` is defined in [iskonnect/client/network/connection.py](iskonnect/client/network/connection.py).

### `Connection.__init__()`

It creates:

- `events`: a thread-safe queue for network events
- `_sock`: the TCP socket or `None`
- `_reader`: the binary socket reader
- `_send_lock`: prevents simultaneous writes from interleaving

### `Connection.open(host, port)`

This starts `_open_worker()` as a daemon thread so it does not block the Tkinter interface.

### `Connection._open_worker(host, port)`

The worker:

1. Calls `socket.create_connection(..., timeout=5)`.
2. Removes the socket timeout after connecting.
3. Enables TCP_NODELAY to reduce chat-message delay.
4. Creates a binary file reader with `sock.makefile("rb")`.
5. Places `("connected", (host, port))` in the event queue.
6. Starts `_read_loop()` as another daemon thread.

If `socket.create_connection()` fails, it places `("connect_failed", error)` in the event queue.

The `_sock` and `_reader` values are changed only in the network worker, while GUI changes are handled later by the main Tkinter thread.

## 6. Process Connection Events on the Tkinter Thread

`ChatWindow.__init__()` schedules `_process_events()` every 100 milliseconds.

This method is in [iskonnect/client/gui/controllers/events.py](iskonnect/client/gui/controllers/events.py).

### `_process_events()`

It repeatedly removes events from `self.conn.events`:

```python
event, payload = self.conn.events.get_nowait()
```

The event is then handled in the Tkinter main thread:

- `message`: server data
- `connected`: connection established
- `connect_failed`: connection failed
- any other event: connection closed or dropped

The method reschedules itself with `root.after(100, ...)`.

This design exists because Tkinter widgets should not be modified directly by network threads.

## 7. Handle a Successful TCP Connection

If `_process_events()` receives `connected`, it calls `_on_connected(host, port)`.

### `_on_connected(host, port)`

This method in `SessionMixin`:

1. Sets `connecting` to `False`.
2. Sets `connected` to `True`.
3. Changes the button text to `Log in`.
4. Disables the host and port entries.
5. Updates the status to say that login is beginning.
6. Calls `connect()` again.

The second `connect()` call sees `self.connected` and sends:

```python
{"type": "login", "username": name}
```

## 8. Encode and Send the Login Frame

Login is sent through `_send()`:

```python
return self.conn.send(message)
```

### `Connection.send(message)`

This method:

1. Checks for an open socket.
2. Calls `encode_frame(message)`.
3. Converts the dictionary to newline-delimited JSON.
4. Acquires `_send_lock`.
5. Uses `sock.sendall(frame)` to transmit all bytes.
6. Returns `True` if sending succeeds.

`encode_frame()` is defined in [iskonnect/protocol.py](iskonnect/protocol.py). It:

1. Converts the dictionary to JSON.
2. Keeps Unicode characters readable.
3. Encodes the JSON as UTF-8.
4. Appends `\n`.
5. Rejects frames larger than 16 KiB.

If encoding or sending fails, `send()` places a disconnected event in the queue.

## 9. Read Server Responses

### `Connection._read_loop(reader)`

The network reader thread continuously calls:

```python
message = read_frame(reader)
```

`read_frame()`:

1. Reads one line from the TCP stream.
2. Checks the 16 KiB frame limit.
3. Requires a trailing newline.
4. Decodes it as UTF-8 JSON.
5. Confirms that the result is a JSON object.
6. Returns `None` when the server connection reaches EOF.

For the special `ping` message:

1. The reader does not place it in the GUI event queue.
2. It immediately calls `self.send({"type": "pong"})`.

All other server messages are added as:

```python
("message", message)
```

The GUI event loop later calls `_handle_message(message)`.

## 10. Process `login_ok`

When the server accepts the username, `_handle_message()` receives:

```python
{"type": "login_ok", "username": ..., "rooms": ...}
```

It performs these actions:

1. Sets `logged_in` to `True`.
2. Stores the accepted username.
3. Disables the username entry.
4. Disables the Connect button.
5. Updates room counts with `_update_rooms()`.
6. Changes the status to tell the user to join a room.
7. Raises the room-selection screen.

### `_update_rooms(rooms)`

This method is in `PresenceMixin`:

1. Replaces `room_names` with names returned by the server.
2. Builds `room_counts` from each room and count.
3. Calls `_refresh_room_views()`.

### `_refresh_room_views()`

It:

1. Removes old sidebar room labels.
2. Recreates a label for every room.
3. Displays the room label and current count.
4. Adds a click handler that calls `join_room(room)`.
5. Reapplies the highlight for the currently selected room.
6. Redraws room cards if the room-selection screen is visible.

## 11. Build the Room-Selection Screen

`_build_rooms_screen()` is in [iskonnect/client/gui/screens/rooms_screen.py](iskonnect/client/gui/screens/rooms_screen.py).

The screen includes:

- The top bar
- A **Log out** button
- A status row
- A title
- A container for one card per room

`_render_room_cards()` creates a card for every room and adds:

- The room banner
- Room name
- Room description
- Online count
- A **Join** button

The banner calls `draw_room_image()` whenever the card is resized.

## 12. Join a Room

When a room card or sidebar room is selected, `join_room(room)` from `ActionsMixin` runs.

It:

1. Rejects the request if the client is not logged in.
2. Rejects the request if the client is already in that room.
3. Sends:

```python
{"type": "join", "room": room}
```

4. Updates the status to `Joining <room>...`.

## 13. Process `joined`

When the server approves the room join, `_handle_message()` receives `joined`:

```python
{"type": "joined", "room": ..., "users": ..., "history": ...}
```

The client:

1. Clears the previous chat.
2. Stores `current_room`.
3. Updates the room status.
4. Highlights the room in the sidebar.
5. Sets the room title.
6. Sets the room description.
7. Updates the online-user list.
8. Updates the room count.
9. Enables chat controls.
10. Raises the chat screen.
11. Moves keyboard focus to the message box.
12. Requests a fresh room-count update.

The server sends recent history immediately after `joined`. `_append_chat()` is used for each historical chat frame.

## 14. Build the Chat Screen

`_build_chat_screen()` is in [iskonnect/client/gui/screens/chat_screen.py](iskonnect/client/gui/screens/chat_screen.py).

The chat screen creates three main areas:

### Left sidebar

- Room heading
- Current room counts
- Clickable room names

### Center panel

- Room title
- Room description
- Scrollable `ChatView`
- Message input
- Send button

### Right sidebar

- `ONLINE · <count>` heading
- Scrollable online-user list

It also creates:

- **Leave room** button
- **Log out** button
- Enter-key behavior for the message box
- A 500-character input validator
- Placeholder text `Enter message...`

## 15. Initialize `ChatView`

`ChatView` is defined in [iskonnect/client/gui/components/chat_view.py](iskonnect/client/gui/components/chat_view.py).

`ChatView.__init__()`:

1. Creates a Tkinter canvas.
2. Creates a vertical scrollbar.
3. Creates body, name, and time fonts.
4. Stores all messages in `_messages`.
5. Tracks the current drawing position.
6. Binds resize, enter, and leave events.

The canvas stores the messages so it can redraw them after resizing or changing user colours.

### `_append_chat(message)`

For each received chat, the client:

1. Converts the Unix timestamp into `HH:MM`.
2. Records the sender name.
3. Calls `chat_view.add(...)`.

`mine` is `True` when the sender name matches the logged-in username.

### `ChatView.add(...)`

It creates a message dictionary and calls `_append(...)`.

The method keeps the view at the bottom if:

- The message is the user's own message
- The view was already scrolled to the bottom

This avoids surprising a user who is reading older messages.

### `ChatView._draw(...)`

This method:

1. Measures message and name text.
2. Calculates the bubble width and height.
3. Places the user's messages on the right.
4. Places other users' messages on the left.
5. Draws the bubble using `round_rect()`.
6. Adds the username and local time.

System join and leave notices are centred instead of displayed as user bubbles.

### Mouse-wheel and resize behavior

`ChatView`:

- Binds mouse wheel events while the pointer is over the chat.
- Handles Windows/macOS and Linux wheel values.
- Redraws and re-wraps messages when the canvas width changes.

## 16. Enter and Send a Message

The message entry has two focus handlers:

### `_clear_message_placeholder(event)`

When the user clicks the message box:

1. It removes `Enter message...`.
2. It changes the text from dim to normal.
3. Marks placeholder mode as inactive.

### `_show_message_placeholder(event)`

When the input loses focus and is empty:

1. It restores `Enter message...`.
2. It changes the text colour to dim.
3. Marks placeholder mode as active.

### Enter key

The message entry is bound to `_send_on_return()`. The method calls `send_chat()` and returns `"break"` to prevent Tkinter from inserting a new line.

The Send button calls `send_chat()` directly.

### `send_chat()`

The function in `ActionsMixin`:

1. Reads `self.message`.
2. Trims surrounding whitespace.
3. Stops if placeholder text is active.
4. Stops if the message is empty.
5. Stops if the client is not in a room.
6. Checks the 500-character limit.
7. Sends:

```python
{"type": "chat", "text": text}
```

8. Clears the input field after successful transmission.

The sending operation is performed by `Connection.send()`, which encodes and transmits the frame.

## 17. Receive a Chat Frame

When `_handle_message()` receives:

```python
{"type":"chat","room":...,"username":...,"text":...,"ts":...}
```

it calls `_append_chat(message)`.

`_append_chat()` in `ChatScreenMixin`:

1. Converts the server timestamp to a local time string.
2. Calls `_note_user(name)` to store the sender.
3. Adds the chat to `ChatView`.

`mine=name == self.username.get()` makes the sender's own messages appear on the right.

## 18. Receive Join, Leave, and Room-Count Updates

For `user_joined` or `user_left`, `_handle_message()`:

1. Updates the online-user list.
2. Updates the room count.
3. Sets a status message.
4. Adds a system notice if the event belongs to the current room.

For `rooms`, `_handle_message()` calls `_update_rooms()` to update:

- Sidebar room counts
- Room-selection cards
- Any highlighted room

For a generic `error`, `_handle_message()`:

1. Reads the server error message.
2. Stores the reason if it is a server shutdown.
3. Updates the status.
4. Adds a warning to the active chat.
5. Re-enables login controls if login was not completed.

## 19. Update User Presence and Colours

`PresenceMixin` manages online users and room labels.

### `_update_users(users)`

It:

1. Replaces the set of users in the current room.
2. Updates `users_title`.
3. Recalculates all user colours.
4. Deletes and recreates the Tkinter `Listbox` entries.
5. Applies each user's colour to the online-list entry.

### `_refresh_user_colors()`

It gives colours first to active room users and then to historical chat senders.

The `used` set prevents repeated users from receiving the same colour.

### `_note_user(name)`

It registers a sender that has appeared in chat but is not already known. It then recalculates colours and refreshes chat bubbles.

## 20. Leave a Room

`leave_room()` in `ActionsMixin`:

1. Stops if no room is active.
2. Stores the current room name.
3. Opens a confirmation dialog.
4. Stops if the user chooses not to leave.
5. Sends:

```python
{"type": "leave"}
```

After success, the client:

1. Sets `current_room` to `None`.
2. Removes the room highlight.
3. Restores the default room header.
4. Clears the room description.
5. Clears the online list.
6. Disables chat controls.
7. Returns to the room-selection screen.
8. Requests updated room counts.

## 21. Log Out

`logout()` in `ActionsMixin`:

1. Stops if the TCP connection is closed.
2. Opens a confirmation dialog.
3. Stops if the user cancels.
4. Sends:

```python
{"type": "quit"}
```

5. Calls `_disconnect("")`.

### `_disconnect(reason)`

This method in `SessionMixin` resets the client state:

1. Keeps a server shutdown reason if one exists.
2. Sets `connected` to `False`.
3. Sets `logged_in` to `False`.
4. Sets `current_room` to `None`.
5. Removes the room highlight.
6. Calls `Connection.close()`.
7. Re-enables the server fields.
8. Changes the button back to **Connect**.
9. Disables chat controls.
10. Clears the online list and room header.
11. Raises the connect screen.
12. Updates the status message.

### `Connection.close()`

It:

1. Clears `_sock` and `_reader`.
2. Calls `shutdown(SHUT_RDWR)`.
3. Calls `close()`.
4. Prevents events from an old connection from affecting a future connection.

## 22. Close the Window

`close()` in `ActionsMixin`:

1. If currently logged in, it opens a quit confirmation dialog.
2. Stops if the user cancels.
3. Sends `{"type": "quit"}` if the socket is open.
4. Calls `conn.close()`.
5. Calls `root.destroy()`.

Destroying the root window ends the Tkinter event loop and closes the GUI process.

## 23. Handle a Disconnection

A disconnection event can come from:

- Server EOF
- An error in `read_frame()`
- A socket send failure
- Server shutdown
- Server timeout

The network thread places this event in `Connection.events`.

The Tkinter event loop calls `_disconnect()` and passes either:

- A human-readable socket error
- The server's shutdown reason
- A default message explaining inactivity or server closure

The connection state is reset to the connect screen, allowing the user to reconnect.

## Terminal Client Alternative

The terminal client also implements the client side, but as console input/output. Its entry point is [iskonnect/client/terminal/cli.py](iskonnect/client/terminal/cli.py).

The most important functions are:

- `show(msg)`: formats server messages for the terminal.
- `receive_loop(sock, reader)`: reads server frames in a background thread.
- `send_message(sock, message)`: encodes and sends protocol messages.
- `main()`: logs in and converts terminal commands into protocol messages.

Supported commands are:

- `/join <room>` or `/join <number>`
- `/leave`
- `/rooms`
- `/quit`

Anything else is sent as a chat message.
