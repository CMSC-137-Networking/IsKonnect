"""Screen 3: chat room layout, composer and messages."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# time formats the timestamp of each message.
import time
# tkinter for the window widgets.
import tkinter as tk

# The message limit, shared with the server, used to stop typing past it.
from ....protocol import MAX_TEXT_CHARS
# The chat bubble area (see chat_view.py).
from ..components.chat_view import ChatView
# Theme colours and fonts for this screen.
from ..resources.theme import ACCENT, CHAT_PANEL_BG, DIM_TEXT, GREEN, INPUT_BG, TEXT
# Rounded button and entry box, from widgets.py.
from ..components.widgets import RoundedButton, RoundedEntry


# The third screen: the room sidebar, the messages and the typing box, and the online list.
class ChatScreenMixin:
    """Mixed into ChatWindow."""

    # Build the chat screen. It has three columns: rooms on the left, chat in the middle, users on the right.
    def _build_chat_screen(self, parent: tk.Frame) -> None:
        """Room sidebar, message area with composer, and online list."""
        # A slimmer title bar than the other screens, so the chat has more room.
        bar = self._top_bar(parent, padx=4, pady=(4, 4))
        # Log out button on the right of the title bar.
        self.logout_button_chat = RoundedButton(
            bar, text="Log out", command=self.logout,
            bg=self.card, kind="ghost", width=100, height=32)
        self.logout_button_chat.pack(side="right", padx=(8, 0))
        # Leave-room button, next to the log out button.
        self.leave_button = RoundedButton(bar, text="Leave room", command=self.leave_room,
                                        bg=self.card, kind="ghost", width=110, height=32)
        # Pack from the right, so buttons line up from the edge inwards.
        self.leave_button.pack(side="right")
        # The status line sits to the left of the buttons.
        self._status_row(bar, self.card, wrap=420).pack(side="right", padx=(0, 4))
        
        body = tk.Frame(parent, bg=self.bg)
        # body holds the three columns, with a small gap around them.
        body.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        # Column 1 (the messages) gets all the extra width. Columns 0 and 2 keep their set widths.
        body.columnconfigure(1, weight=1)
        # Row 0 stretches to fill the height.
        body.rowconfigure(0, weight=1)

        # left: room switcher
        # left column: room switcher
        # The left sidebar: a dark panel 220 pixels wide.
        sidebar = self._panel(body, fill=CHAT_PANEL_BG, width=220, pad=(5, 5))
        # Stretch north-south ('ns') so it fills the height of the column.
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 2))
        si = sidebar.inner
        # The 'ROOMS' heading above the room list.
        self._label(si, "ROOMS", muted=True, size=8, bold=True, bg=CHAT_PANEL_BG).pack(
            anchor="w", pady=(0, 2))
        # A fixed-height inset well that holds the room labels.
        rooms_well = self._well(si, height=130)
        rooms_well.pack(fill="x")
        # rooms_list is the frame that _refresh_room_views fills with one label per room.
        self.rooms_list = tk.Frame(rooms_well.inner, bg=INPUT_BG)
        self.rooms_list.pack(fill="both", expand=True)

        # centre: messages + composer
        # middle column: messages and composer
        # The middle column: messages and typing box.
        center = tk.Frame(body, bg=self.bg)
        # Put the middle column in column 1 and let it stretch in every direction.
        center.grid(row=0, column=1, sticky="nsew")
        # Row 0 (the chat panel) takes all the height; the typing box below keeps its own size.
        center.rowconfigure(0, weight=1)
        # Column 0 (inside the middle column) takes all the width.
        center.columnconfigure(0, weight=1)
        # The chat panel holds the title, the description and the message list.
        chat = self._panel(center, fill=CHAT_PANEL_BG, pad=(5, 5))
        chat.grid(row=0, column=0, sticky="nsew")
        ci = chat.inner
        # A frame at the top of the chat panel, holding the room title.
        room_header = tk.Frame(ci, bg=CHAT_PANEL_BG)
        # anchor='w' keeps the header against the left side.
        room_header.pack(anchor="w", padx=4)
        # The room title. Its text comes from the room_title variable, so it updates automatically.
        self.room_title_label = self._label(
            room_header, var=self.room_title, size=13, bold=True, bg=CHAT_PANEL_BG)
        # Put the title at the left of its header frame.
        self.room_title_label.pack(side="left")
        # The room description, in smaller muted text, below the title.
        self._label(ci, var=self.room_desc, muted=True, size=9, bg=CHAT_PANEL_BG).pack(
            anchor="w", padx=4, pady=(0, 2))
        # The messages go in a rounded well that fills the remaining space.
        log_well = self._well(ci)
        log_well.pack(fill="both", expand=True)
        # The bubble area. color_for looks up each user's colour as messages are drawn.
        self.chat_view = ChatView(
            log_well.inner, color_for=lambda name: self.user_colors.get(name, ACCENT))
        # Fill the well with the chat view.
        self.chat_view.pack(fill="both", expand=True)

        # The typing box row, under the chat panel.
        composer = tk.Frame(center, bg=self.bg)
        # Row 1 of the middle column: the composer. It stays at its natural height.
        composer.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        # The text box stretches sideways; the Send button keeps its width.
        composer.columnconfigure(0, weight=1)
        # message is the text the user is typing. It is shared with the entry box.
        self.message = tk.StringVar()
        # A rounded entry box bound to the message variable.
        message_box = RoundedEntry(composer, textvariable=self.message, bg=self.bg,
                                   height=42)
        message_box.grid(row=0, column=0, sticky="ew")
        # Keep the real Entry, so keys can be bound to it.
        self.message_entry = message_box.entry
        # Enforce the message length limit as the user types.
        # reject keystrokes beyond the character limit
        # Called by Tk on each keystroke. Returning False rejects the key.
        def _limit(proposed: str) -> bool:
            # Accept the new text if it is within the limit, or if it is the placeholder hint.
            return len(proposed) <= MAX_TEXT_CHARS or proposed == self.message_placeholder
        # validate='key' tells Tk to call _limit for every key press.
        self.message_entry.configure(validate="key",
                                    # register() turns the Python function into something Tk can call. %P is the text after the key.
                                    validatecommand=(self.root.register(_limit), "%P"))
        # grey hint shown while the input is empty
        # The grey hint text that appears in an empty box.
        self.message_placeholder = "Enter message..."
        # True while the hint is showing, so it is not sent as a real message.
        self.message_placeholder_active = True
        # Put the hint text in the box, and colour it grey.
        self.message.set(self.message_placeholder)
        # Dim colour for the hint.
        self.message_entry.configure(fg=DIM_TEXT)
        # add='+' keeps any other FocusIn handlers, instead of replacing them.
        self.message_entry.bind("<FocusIn>", self._clear_message_placeholder, add="+")
        # Restore the hint when the box loses focus and is empty.
        self.message_entry.bind("<FocusOut>", self._show_message_placeholder, add="+")
        # Pressing Enter sends the message (see _send_on_return).
        self.message_entry.bind("<Return>", self._send_on_return)
        # The Send button calls send_chat in actions.py.
        self.send_button = RoundedButton(composer, text="Send", command=self.send_chat,
                                         bg=self.bg, kind="green", width=92, height=42)
        # Place the Send button in column 1, next to the text box.
        self.send_button.grid(row=0, column=1, padx=(2, 0))

        # right: online users
        # right column: who is online
        # The right-hand panel for the list of online users.
        users = self._panel(body, fill=CHAT_PANEL_BG, width=200, pad=(5, 5))
        users.grid(row=0, column=2, sticky="ns", padx=(2, 0))
        # inner frame of the users panel
        ui = users.inner
        # The 'ONLINE · n' heading, coloured green.
        online_title = self._label(ui, var=self.users_title, muted=True, size=8,
                                   bold=True, bg=CHAT_PANEL_BG)
        # Make the heading green.
        online_title.configure(fg=GREEN)
        # Place the heading at the top of the users panel.
        online_title.pack(anchor="w", pady=(0, 2))
        # A rounded well around the user list.
        users_well = self._well(ui)
        users_well.pack(fill="both", expand=True)
        # The listbox that shows the online user names.
        self.users_list = self._make_listbox(users_well.inner)
        # Fill the well so the list uses all the space.
        self.users_list.pack(fill="both", expand=True)

    # Add one message to the chat. Called from events.py when a 'chat' message arrives.
    def _append_chat(self, message: dict) -> None:
        # The time the server sent, shown as HH:MM in the user's local time zone.
        """Add a received chat message as a bubble with its local time."""
        # Note: message["ts"] is Unix time (seconds since 1970). localtime converts it to local time.
        timestamp = time.strftime("%H:%M", time.localtime(message["ts"]))
        # The sender's name.
        name = message["username"]
        # Make sure the sender has a colour assigned.
        self._note_user(name)
        # Draw the bubble. mine=True means it was sent by this user, so it goes on the right.
        self.chat_view.add(name, message["text"], timestamp,
                           # Compare the sender name with our own username.
                           mine=name == self.username.get())

    # Empty the chat when entering another room.
    def _clear_chat(self) -> None:
        """Empty the chat and forget sender colours."""
        # Remove all messages from the view.
        self.chat_view.clear()
        # Forget the names seen so far.
        self.chat_usernames.clear()
        # And their colours.
        self.user_colors.clear()

    # Turn the chat input and the Send button on or off.
    def _set_chat_enabled(self, enabled: bool) -> None:
        # A Tk state is 'normal' (usable) or 'disabled' (greyed out).
        """Enable or disable the input and Send button."""
        # Choose the state from the enabled flag.
        state = "normal" if enabled else "disabled"
        # Apply it to the text box...
        self.message_entry.configure(state=state)
        # ...and to the Send button.
        self.send_button.configure(state=state)

    # Called when Enter is pressed in the message box.
    def _send_on_return(self, event: tk.Event) -> str:
        """Send when Enter is pressed in the message box."""
        # Only send if the event came from the message box (not from some other widget).
        if event.widget is self.message_entry:
            # Send the message.
            self.send_chat()
        # 'break' stops Tk from also inserting a newline into the box.
        return "break"

    # Called when the message box gains focus: remove the grey hint text.
    def _clear_message_placeholder(self, event: tk.Event) -> None:
        """Remove the hint text when the input gains focus."""
        # Only clear it if the hint is currently showing, so typed text is never erased.
        if self.message_placeholder_active:
            # Empty the box...
            self.message.set("")
            # ...switch the text colour to normal...
            self.message_entry.configure(fg=TEXT)
            # ...and remember that the hint is gone.
            self.message_placeholder_active = False

    # Called when the box loses focus: show the hint again if the box is empty.
    def _show_message_placeholder(self, event: tk.Event) -> None:
        """Restore the hint text when the input is left empty."""
        # Only show the hint when the box is really empty.
        if not self.message.get():
            # Put the hint text back in the box.
            self.message.set(self.message_placeholder)
            # Make the hint grey again.
            self.message_entry.configure(fg=DIM_TEXT)
            # Remember that the hint is showing.
            self.message_placeholder_active = True
