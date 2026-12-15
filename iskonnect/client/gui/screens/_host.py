# Shared interface used by the screen and layout mixins.

from __future__ import annotations

import tkinter as tk
from typing import Any, Protocol

from ..components.chat_view import ChatView
from ..components.widgets import RoundedButton, RoundedFrame


class ScreenHost(Protocol):
    # Window state and helpers required by the screen mixins.

    root: tk.Tk
    bg: str
    card: str
    host: tk.StringVar
    port: tk.StringVar
    username: tk.StringVar
    status: tk.StringVar
    room_title: tk.StringVar
    room_desc: tk.StringVar
    users_title: tk.StringVar
    status_dots: list[tk.Label]
    container: tk.Frame
    screens: dict[str, tk.Frame]
    current_screen: str
    room_names: list[str]
    room_counts: dict[str, int]
    room_art: dict[str, Any]
    room_cards: tk.Frame
    user_colors: dict[str, str]
    chat_usernames: set[str]
    chat_view: ChatView
    message: tk.StringVar
    message_entry: tk.Entry
    message_placeholder: str
    message_placeholder_active: bool
    logout_button_chat: RoundedButton
    leave_button: RoundedButton
    rooms_list: tk.Frame
    room_title_label: tk.Label | None
    send_button: RoundedButton
    users_list: tk.Listbox
    connect_button: RoundedButton
    logout_button_rooms: RoundedButton
    host_entry: tk.Entry
    port_entry: tk.Entry
    username_entry: tk.Entry

    def connect(self) -> None: ...

    def logout(self) -> None: ...

    def leave_room(self) -> None: ...

    def send_chat(self) -> None: ...

    def join_room(self, room: str) -> None: ...

    def _note_user(self, name: str) -> None: ...

    def _set_chat_enabled(self, enabled: bool) -> None: ...

    def _render_room_cards(self) -> None: ...

    def _build_connect_screen(self, parent: tk.Frame) -> None: ...

    def _build_rooms_screen(self, parent: tk.Frame) -> None: ...

    def _build_chat_screen(self, parent: tk.Frame) -> None: ...

    def _clear_message_placeholder(self, event: tk.Event) -> None: ...

    def _show_message_placeholder(self, event: tk.Event) -> None: ...

    def _send_on_return(self, event: tk.Event) -> str: ...

    def _show_screen(self, name: str) -> None: ...

    def _update_connection_indicator(self, *_args: str) -> None: ...

    def _top_bar(
        self, parent: tk.Misc, *, padx: int = 16, pady: tuple[int, int] = (16, 10)
    ) -> tk.Frame: ...

    def _status_row(self, parent: tk.Misc, bg: str, wrap: int = 360) -> tk.Frame: ...

    def _label(
        self,
        parent: tk.Misc,
        text: str = "",
        var: tk.StringVar | None = None,
        muted: bool = False,
        size: int = 10,
        bold: bool = False,
        bg: str | None = None,
    ) -> tk.Label: ...

    def _panel(
        self, parent: tk.Misc, *, fill: str | None = None, **kw: Any
    ) -> RoundedFrame: ...

    def _well(self, parent: tk.Misc, **kw: Any) -> RoundedFrame: ...

    def _make_listbox(self, parent: tk.Misc) -> tk.Listbox: ...

    def _labeled_entry(
        self, parent: tk.Misc, caption: str, var: tk.StringVar
    ) -> tuple[tk.Frame, tk.Entry]: ...
