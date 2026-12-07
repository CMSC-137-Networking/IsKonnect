"""Tkinter client for the IsKonnect TCP chat server."""

from __future__ import annotations

import argparse
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from protocol import DEFAULT_PORT, ROOMS, ProtocolError, encode_frame, read_frame


class ChatWindow:
    def __init__(self, root: tk.Tk, host: str, port: int) -> None:
        self.root = root
        self.root.title("IsKonnect")
        self.root.geometry("900x600")
        self.root.minsize(700, 450)

        self.host = tk.StringVar(value=host)
        self.port = tk.StringVar(value=str(port))
        self.username = tk.StringVar()
        self.status = tk.StringVar(value="Enter a username and connect to a server.")
        self.room_status = tk.StringVar(value="Choose a room to start chatting.")

        self.sock: socket.socket | None = None
        self.reader = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.send_lock = threading.Lock()
        self.connected = False
        self.logged_in = False
        self.current_room: str | None = None
        self.room_names: list[str] = list(ROOMS)

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self._process_events)

    def _build_ui(self) -> None:
        connection = ttk.LabelFrame(self.root, text="Connection")
        connection.pack(fill="x", padx=10, pady=(10, 5))

        ttk.Label(connection, text="Server").grid(row=0, column=0, padx=(8, 4), pady=8)
        self.host_entry = ttk.Entry(connection, textvariable=self.host, width=20)
        self.host_entry.grid(row=0, column=1, padx=4, pady=8)
        ttk.Label(connection, text="Port").grid(row=0, column=2, padx=(8, 4), pady=8)
        self.port_entry = ttk.Entry(connection, textvariable=self.port, width=7)
        self.port_entry.grid(row=0, column=3, padx=4, pady=8)
        ttk.Label(connection, text="Username").grid(row=0, column=4, padx=(8, 4), pady=8)
        self.username_entry = ttk.Entry(connection, textvariable=self.username, width=18)
        self.username_entry.grid(row=0, column=5, padx=4, pady=8)
        self.connect_button = ttk.Button(connection, text="Connect", command=self.connect)
        self.connect_button.grid(row=0, column=6, padx=8, pady=8)
        connection.columnconfigure(7, weight=1)

        content = ttk.Frame(self.root)
        content.pack(fill="both", expand=True, padx=10, pady=5)

        sidebar = ttk.Frame(content, width=190)
        sidebar.pack(side="left", fill="y", padx=(0, 8))
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="Hobby rooms").pack(anchor="w")
        self.rooms_list = tk.Listbox(sidebar, height=7, exportselection=False)
        self.rooms_list.pack(fill="x", pady=(4, 6))
        self.rooms_list.bind("<Double-Button-1>", self._join_on_double_click)
        self.join_button = ttk.Button(sidebar, text="Join room", command=self.join_room)
        self.join_button.pack(fill="x", pady=2)
        self.leave_button = ttk.Button(sidebar, text="Leave room", command=self.leave_room)
        self.leave_button.pack(fill="x", pady=2)
        ttk.Label(sidebar, text="Online in this room").pack(anchor="w", pady=(16, 4))
        self.users_list = tk.Listbox(sidebar, height=10, exportselection=False)
        self.users_list.pack(fill="both", expand=True)

        chat = ttk.Frame(content)
        chat.pack(side="left", fill="both", expand=True)
        ttk.Label(chat, textvariable=self.room_status).pack(anchor="w", pady=(0, 5))
        self.chat_log = tk.Text(chat, wrap="word", state="disabled")
        scrollbar = ttk.Scrollbar(chat, orient="vertical", command=self.chat_log.yview)
        self.chat_log.configure(yscrollcommand=scrollbar.set)
        self.chat_log.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        composer = ttk.Frame(self.root)
        composer.pack(fill="x", padx=10, pady=5)
        self.message = tk.StringVar()
        self.message_entry = ttk.Entry(composer, textvariable=self.message)
        self.message_entry.pack(side="left", fill="x", expand=True)
        self.message_entry.bind("<Return>", self._send_on_return)
        self.send_button = ttk.Button(composer, text="Send", command=self.send_chat)
        self.send_button.pack(side="left", padx=(6, 0))

        ttk.Label(self.root, textvariable=self.status, anchor="w").pack(
            fill="x", padx=10, pady=(2, 8))
        self._set_room_controls(False)

    def connect(self) -> None:
        if self.connected:
            name = self.username.get().strip()
            if not name:
                messagebox.showwarning("Username required", "Enter a username to log in.")
                return
            if self._send({"type": "login", "username": name}):
                self.status.set("Logging in...")
            return

        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError
            sock = socket.create_connection((self.host.get().strip(), port), timeout=5)
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            reader = sock.makefile("rb")
        except (OSError, ValueError) as error:
            messagebox.showerror("Connection failed", str(error))
            return

        self.sock = sock
        self.reader = reader
        self.connected = True
        self.connect_button.configure(text="Log in")
        self.host_entry.configure(state="disabled")
        self.port_entry.configure(state="disabled")
        self.status.set(f"Connected to {self.host.get()}:{port}. Logging in...")
        threading.Thread(target=self._receive_loop, daemon=True).start()
        self.connect()

    def _receive_loop(self) -> None:
        reader = self.reader
        try:
            while reader is not None:
                message = read_frame(reader)
                if message is None:
                    self.events.put(("disconnected", "The server closed the connection."))
                    return
                self.events.put(("message", message))
        except (OSError, ProtocolError) as error:
            self.events.put(("disconnected", str(error)))
        finally:
            if reader is not None:
                reader.close()

    def _send(self, message: dict) -> bool:
        sock = self.sock
        if sock is None:
            return False
        try:
            frame = encode_frame(message)
            with self.send_lock:
                sock.sendall(frame)
            return True
        except (OSError, ProtocolError) as error:
            self.events.put(("disconnected", str(error)))
            return False

    def _process_events(self) -> None:
        while True:
            try:
                event, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if event == "message":
                self._handle_message(payload)
            else:
                self._disconnect(str(payload))
        if self.root.winfo_exists():
            self.root.after(100, self._process_events)

    def _handle_message(self, message: object) -> None:
        if not isinstance(message, dict):
            return
        kind = message.get("type")
        if kind == "login_ok":
            self.logged_in = True
            self.username.set(message["username"])
            self.connect_button.configure(state="disabled")
            self.username_entry.configure(state="disabled")
            self._update_rooms(message["rooms"])
            self._set_room_controls(True)
            self.status.set(f"Logged in as {message['username']}. Join a room to chat.")
        elif kind == "rooms":
            self._update_rooms(message["rooms"])
        elif kind == "joined":
            room = message["room"]
            if not isinstance(room, str):
                self.status.set("Received an invalid room response from the server.")
                return
            self._clear_chat()
            self.current_room = room
            self.room_status.set(f"{room} | {message['history']} previous messages")
            self._update_users(message["users"])
            self._update_room_count(room, len(message["users"]))
            self._set_chat_enabled(True)
            self._send({"type": "rooms"})
        elif kind == "chat":
            self._append_chat(message)
        elif kind in ("user_joined", "user_left"):
            self._update_users(message["users"])
            self._update_room_count(message["room"], len(message["users"]))
            verb = "joined" if kind == "user_joined" else "left"
            self.status.set(f"{message['username']} {verb} {message['room']}.")
        elif kind == "error":
            self.status.set(message.get("message", "The request was rejected."))
            if not self.logged_in:
                self.username_entry.configure(state="normal")
                self.connect_button.configure(state="normal", text="Log in")
        else:
            self.status.set(f"Server: {message}")

    def _update_rooms(self, rooms: list[dict]) -> None:
        state = self.rooms_list.cget("state")
        self.rooms_list.configure(state="normal")
        try:
            self.rooms_list.delete(0, tk.END)
            self.room_names = []
            for room in rooms:
                name = room["name"]
                self.room_names.append(name)
                self.rooms_list.insert(tk.END, f"{name} ({room['count']} online)")
        finally:
            self.rooms_list.configure(state=state)

    def _update_room_count(self, room: str, count: int) -> None:
        try:
            index = self.room_names.index(room)
        except ValueError:
            return

        state = self.rooms_list.cget("state")
        selected = index in self.rooms_list.curselection()
        self.rooms_list.configure(state="normal")
        try:
            self.rooms_list.delete(index)
            self.rooms_list.insert(index, f"{room} ({count} online)")
            if selected:
                self.rooms_list.selection_set(index)
        finally:
            self.rooms_list.configure(state=state)

    def _update_users(self, users: list[str]) -> None:
        self.users_list.delete(0, tk.END)
        for username in users:
            self.users_list.insert(tk.END, username)

    def _append_chat(self, message: dict) -> None:
        timestamp = time.strftime("%H:%M", time.localtime(message["ts"]))
        history = " (history)" if message.get("history") else ""
        self.chat_log.configure(state="normal")
        self.chat_log.insert(
            tk.END, f"[{timestamp}] {message['username']}{history}: {message['text']}\n")
        self.chat_log.configure(state="disabled")
        self.chat_log.see(tk.END)

    def _clear_chat(self) -> None:
        self.chat_log.configure(state="normal")
        self.chat_log.delete("1.0", tk.END)
        self.chat_log.configure(state="disabled")

    def _set_room_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.join_button.configure(state=state)
        self.leave_button.configure(state=state)
        self.rooms_list.configure(state=state)

    def _set_chat_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.message_entry.configure(state=state)
        self.send_button.configure(state=state)

    def join_room(self) -> None:
        selection = self.rooms_list.curselection()
        if not self.logged_in or not selection:
            return
        room = self.room_names[selection[0]]
        if self._send({"type": "join", "room": room}):
            self.status.set(f"Joining {room}...")

    def _join_on_double_click(self, event: tk.Event) -> None:
        if event.widget is self.rooms_list:
            self.join_room()

    def _send_on_return(self, event: tk.Event) -> str:
        if event.widget is self.message_entry:
            self.send_chat()
        return "break"

    def leave_room(self) -> None:
        if self.current_room is not None and self._send({"type": "leave"}):
            self.current_room = None
            self.room_status.set("Choose a room to start chatting.")
            self._update_users([])
            self._set_chat_enabled(False)

    def send_chat(self) -> None:
        text = self.message.get().strip()
        if text and self.current_room is not None and self._send(
                {"type": "chat", "text": text}):
            self.message.set("")

    def _disconnect(self, reason: str) -> None:
        self.connected = False
        self.logged_in = False
        self.current_room = None
        sock, self.sock = self.sock, None
        self.reader = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        self.connect_button.configure(state="normal", text="Connect")
        self.host_entry.configure(state="normal")
        self.port_entry.configure(state="normal")
        self.username_entry.configure(state="normal")
        self._set_room_controls(False)
        self._set_chat_enabled(False)
        self._update_users([])
        self.room_status.set("Choose a room to start chatting.")
        self.status.set(f"Disconnected: {reason}")

    def close(self) -> None:
        if self.sock is not None:
            self._send({"type": "quit"})
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
            self.sock = None
        self.root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser(description="IsKonnect graphical chat client")
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    root = tk.Tk()
    ChatWindow(root, args.host, args.port)
    root.mainloop()


if __name__ == "__main__":
    main()
