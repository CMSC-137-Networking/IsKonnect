# Screen 3: chat room layout, composer and messages.

from __future__ import annotations

import time
import tkinter as tk

from ....protocol import MAX_TEXT_CHARS
from ..components.chat_view import ChatView
from ..resources.theme import ACCENT, CHAT_PANEL_BG, DIM_TEXT, GREEN, INPUT_BG, TEXT
from ..components.widgets import RoundedButton, RoundedEntry
from ._host import ScreenHost


class ChatScreenMixin:
    # Mixed into ChatWindow.

    def _build_chat_screen(self: ScreenHost, parent: tk.Frame) -> None:
        # Room sidebar, message area with composer, and online list.
        bar = self._top_bar(parent, padx=4, pady=(4, 4))
        self.logout_button_chat = RoundedButton(
            bar, text="Log out", command=self.logout,
            bg=self.card, kind="ghost", width=100, height=32)
        self.logout_button_chat.pack(side="right", padx=(8, 0))
        self.leave_button = RoundedButton(bar, text="Leave room", command=self.leave_room,
                                        bg=self.card, kind="ghost", width=110, height=32)
        self.leave_button.pack(side="right")
        self._status_row(bar, self.card, wrap=420).pack(side="right", padx=(0, 4))
        
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        sidebar = self._panel(body, fill=CHAT_PANEL_BG, width=220, pad=(5, 5))
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 2))
        si = sidebar.inner
        self._label(si, "ROOMS", muted=True, size=8, bold=True, bg=CHAT_PANEL_BG).pack(
            anchor="w", pady=(0, 2))
        rooms_well = self._well(si, height=130)
        rooms_well.pack(fill="x")
        self.rooms_list = tk.Frame(rooms_well.inner, bg=INPUT_BG)
        self.rooms_list.pack(fill="both", expand=True)

        center = tk.Frame(body, bg=self.bg)
        center.grid(row=0, column=1, sticky="nsew")
        center.rowconfigure(0, weight=1)
        center.columnconfigure(0, weight=1)
        chat = self._panel(center, fill=CHAT_PANEL_BG, pad=(5, 5))
        chat.grid(row=0, column=0, sticky="nsew")
        ci = chat.inner
        room_header = tk.Frame(ci, bg=CHAT_PANEL_BG)
        room_header.pack(anchor="w", padx=4)
        self.room_title_label = self._label(
            room_header, var=self.room_title, size=13, bold=True, bg=CHAT_PANEL_BG)
        self.room_title_label.pack(side="left")
        self._label(ci, var=self.room_desc, muted=True, size=9, bg=CHAT_PANEL_BG).pack(
            anchor="w", padx=4, pady=(0, 2))
        log_well = self._well(ci)
        log_well.pack(fill="both", expand=True)
        self.chat_view = ChatView(
            log_well.inner, color_for=lambda name: self.user_colors.get(name, ACCENT))
        self.chat_view.pack(fill="both", expand=True)

        composer = tk.Frame(center, bg=self.bg)
        composer.grid(row=1, column=0, sticky="ew", pady=(2, 0))
        composer.columnconfigure(0, weight=1)
        self.message = tk.StringVar()
        message_box = RoundedEntry(composer, textvariable=self.message, bg=self.bg,
                                   height=42)
        message_box.grid(row=0, column=0, sticky="ew")
        self.message_entry = message_box.entry

        def _limit(proposed: str) -> bool:
            # Accept input within the message limit or the placeholder.
            return len(proposed) <= MAX_TEXT_CHARS or proposed == self.message_placeholder

        self.message_entry.configure(validate="key",
                                    validatecommand=(self.root.register(_limit), "%P"))
        self.message_placeholder = "Enter message..."
        self.message_placeholder_active = True
        self.message.set(self.message_placeholder)
        self.message_entry.configure(fg=DIM_TEXT)
        self.message_entry.bind("<FocusIn>", self._clear_message_placeholder, add="+")
        self.message_entry.bind("<FocusOut>", self._show_message_placeholder, add="+")
        self.message_entry.bind("<Return>", self._send_on_return)
        self.send_button = RoundedButton(composer, text="Send", command=self.send_chat,
                                         bg=self.bg, kind="green", width=92, height=42)
        self.send_button.grid(row=0, column=1, padx=(2, 0))

        users = self._panel(body, fill=CHAT_PANEL_BG, width=200, pad=(5, 5))
        users.grid(row=0, column=2, sticky="ns", padx=(2, 0))
        ui = users.inner
        online_title = self._label(ui, var=self.users_title, muted=True, size=8,
                                   bold=True, bg=CHAT_PANEL_BG)
        online_title.configure(fg=GREEN)
        online_title.pack(anchor="w", pady=(0, 2))
        users_well = self._well(ui)
        users_well.pack(fill="both", expand=True)
        self.users_list = self._make_listbox(users_well.inner)
        self.users_list.pack(fill="both", expand=True)

    def _append_chat(self: ScreenHost, message: dict) -> None:
        # Add a received chat message as a bubble with its local time.
        timestamp = time.strftime("%H:%M", time.localtime(message["ts"]))
        name = message["username"]
        self._note_user(name)
        self.chat_view.add(name, message["text"], timestamp,
                           mine=name == self.username.get())

    def _clear_chat(self: ScreenHost) -> None:
        # Empty the chat and forget sender colours.
        self.chat_view.clear()
        self.chat_usernames.clear()
        self.user_colors.clear()

    def _set_chat_enabled(self: ScreenHost, enabled: bool) -> None:
        # Enable or disable the input and Send button.
        state = "normal" if enabled else "disabled"
        self.message_entry.configure(state=state)
        self.send_button.configure(state=state)

    def _send_on_return(self: ScreenHost, event: tk.Event) -> str:
        # Send when Enter is pressed in the message box.
        if event.widget is self.message_entry:
            self.send_chat()
        return "break"

    def _clear_message_placeholder(self: ScreenHost, event: tk.Event) -> None:
        # Remove the hint text when the input gains focus.
        if self.message_placeholder_active:
            self.message.set("")
            self.message_entry.configure(fg=TEXT)
            self.message_placeholder_active = False

    def _show_message_placeholder(self: ScreenHost, event: tk.Event) -> None:
        # Restore the hint text when the input is left empty.
        if not self.message.get():
            self.message.set(self.message_placeholder)
            self.message_entry.configure(fg=DIM_TEXT)
            self.message_placeholder_active = True
