"""Tkinter client for the IsKonnect TCP chat server (3-screen layout, rounded dark theme)."""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import queue
import socket
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk
from pathlib import Path

from protocol import (DEFAULT_PORT, MAX_TEXT_CHARS, ROOMS, USERNAME_PATTERN,
                      ProtocolError, encode_frame, read_frame)

try:
    from PIL import Image, ImageDraw, ImageOps, ImageTk
except ModuleNotFoundError as error:
    if error.name != "PIL":
        raise
    Image = None

# ---------------------------------------------------------------- theme ----
# Palette: Lavender #A587FF, Sage green #B8CDB5, Cream #FFF4E6, Dark plum gray #554C63
WIN_BG = "#121212"        # window (dark plum gray)
CARD = "#50354d"          # panels
INPUT_BG = "#16111D"      # inputs, lists, chat area
CHAT_PANEL_BG = "#251522"
BORDER = "#7b68b8"
TEXT = "#FFF4E6"          # cream
MUTED = "#EFFFED"         # sage green
ACCENT = "#FFCF70"     # lavender
ACCENT_HOVER = "#785DC8"
ACCENT_DOWN = "#BD76FF"
ACCENT_TEXT = "#2f2a3a"   # text on lavender buttons / selections
GREEN = "#76C77C"
GREEN_HOVER = "#4FA952"
GREEN_DOWN = "#5DAF67"
GREEN_TEXT = "#1F2B22"
JOINED_ROOM_BG = "#C9A45C"
JOINED_ROOM_FG = WIN_BG
ROOM_SELECTION_BG = "#D782FF"
ROOM_BUTTON_VARIANTS = {
    "purple": (ROOM_SELECTION_BG, ACCENT_HOVER, "#7C61C5", ACCENT_TEXT),
    "yellow": (ACCENT, "#C39D43", "#C89F4E", ACCENT_TEXT),
}
OTHER_MESSAGE_BG = "#784572"
DISABLED = "#6b6179"
DIM_TEXT = "#9d94aa"
HOVER_FILL = "#6d6380"
DOWN_FILL = "#766c8a"
FONT = "Helvetica"

ROOM_INFO = {
    "Gaming Hub": "Video games, esports, gaming news and recommendations.",
    "Music Lounge": "OPM and international artists, songs, playlists and genres.",
    "Book Corner": "Novels, books, manga, manhwa, reading tips and reviews.",
}
ROOM_IMAGE_FILES = {
    "Gaming Hub": "gaming.png",
    "Music Lounge": "music.png",
    "Book Corner": "book.png",
}
ROOM_EMOJIS = {
    "Gaming Hub": "🎮",
    "Music Lounge": "🎵",
    "Book Corner": "📚",
}
ROOM_BUTTON_KINDS = {
    "Gaming Hub": "green",
    "Music Lounge": "purple",
    "Book Corner": "yellow",
}
ROOM_TITLE_COLORS = {
    "Gaming Hub": GREEN,
    "Music Lounge": ROOM_SELECTION_BG,
    "Book Corner": ACCENT,
}
ROOM_ACCENTS = [GREEN, ACCENT, ROOM_SELECTION_BG]  # card strip colours (from the palette)
ROOM_CARD = "#3B3B3F"          # dark grey room cards
ROOM_CARD_BORDER = "#55555A"
ROOM_CARD_TEXT = "#E2DDDD"
ROOM_CARD_RADIUS = 24


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)

def describe_disconnect(error: BaseException) -> str:
    """Turn a socket error into a message a student can act on."""
    if isinstance(error, ProtocolError):
        return "The server sent a message this client could not read."
    if isinstance(error, TimeoutError):
        return "The server stopped responding. Check your network and try again."
    if isinstance(error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
        return "The connection was lost. The server may have restarted, or your network dropped."
    return "The connection was lost. Check your network and try again."


def _room_label(room: str) -> str:
    emoji = ROOM_EMOJIS.get(room)
    return f"{emoji} {room}" if emoji else room


def _user_color(name: str, used: set[str]) -> str:
    key = name.casefold().encode("utf-8")
    candidate = 0
    while True:
        digest = hashlib.sha256(key + candidate.to_bytes(4, "big")).digest()
        hue = int.from_bytes(digest[:4], "big") / 2**32
        saturation = 0.68 + digest[4] / 255 * 0.12
        lightness = 0.68 + digest[5] / 255 * 0.08
        red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        color = f"#{round(red * 255):02X}{round(green * 255):02X}{round(blue * 255):02X}"
        if color not in used:
            return color
        candidate += 1


# ------------------------------------------------------ rounded widgets ----
def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
               r: float, **kw) -> int:
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
           x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
           x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


class RoundedFrame(tk.Canvas):
    """A rounded panel. Put child widgets in `.inner`."""

    def __init__(self, parent: tk.Misc, *, fill: str, outline: str, bg: str,
                 radius: int = 16, pad: tuple[int, int] = (12, 12), **kw) -> None:
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, **kw)
        self.fill, self.outline, self.radius, self.pad = fill, outline, radius, pad
        self.inner = tk.Frame(self, bg=fill)
        self._window = self.create_window(pad[0], pad[1], window=self.inner, anchor="nw")
        self.bind("<Configure>", self._redraw)

    def _redraw(self, event: tk.Event) -> None:
        w, h = event.width, event.height
        self.delete("shape")
        round_rect(self, 1, 1, w - 2, h - 2, self.radius, fill=self.fill,
                   outline=self.outline, width=1, tags="shape")
        self.tag_lower("shape")
        self.coords(self._window, self.pad[0], self.pad[1])
        self.itemconfigure(self._window, width=max(1, w - 2 * self.pad[0]),
                           height=max(1, h - 2 * self.pad[1]))

    def set_outline(self, color: str) -> None:
        self.outline = color
        self.itemconfigure("shape", outline=color)


class RoundedEntry(RoundedFrame):
    """Rounded text input. The real tk.Entry is `.entry`."""

    def __init__(self, parent: tk.Misc, *, textvariable: tk.StringVar, bg: str,
                 width: int = 160, height: int = 36) -> None:
        super().__init__(parent, fill=INPUT_BG, outline=BORDER, bg=bg, radius=10,
                         pad=(12, 5), width=width, height=height)
        self.entry = tk.Entry(
            self.inner, textvariable=textvariable, bd=0, highlightthickness=0,
            bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, font=(FONT, 10),
            disabledbackground=INPUT_BG, disabledforeground=DIM_TEXT,
            selectbackground=ACCENT, selectforeground=ACCENT_TEXT)
        self.entry.pack(fill="both", expand=True)
        self.entry.bind("<FocusIn>", lambda e: self.set_outline(ACCENT))
        self.entry.bind("<FocusOut>", lambda e: self.set_outline(BORDER))


class RoundedButton(tk.Canvas):
    """Rounded button supporting configure(text=..., state=..., command=...)."""

    def __init__(self, parent: tk.Misc, *, text: str, command, bg: str,
                 kind: str = "accent", width: int = 100, height: int = 36) -> None:
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._text, self._command, self._kind = text, command, kind
        self._state, self._hover, self._down = "normal", False, False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)

    def _set(self, **flags: bool) -> None:
        self._hover = flags.get("hover", self._hover)
        self._down = flags.get("down", self._down)
        self._draw()

    def _release(self, event: tk.Event) -> None:
        was_down, self._down = self._down, False
        self._draw()
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        if was_down and inside and self._state == "normal" and self._command:
            self._command()

    def configure(self, cnf=None, **kw):  # type: ignore[override]
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            self._text = kw.pop("text")
        if "command" in kw:
            self._command = kw.pop("command")
        if "state" in kw:
            self._state = kw.pop("state")
            super().configure(cursor="hand2" if self._state == "normal" else "arrow")
        if kw:
            super().configure(**kw)
        self._draw()

    config = configure  # type: ignore[assignment]

    def _colors(self) -> tuple[str, str, str]:
        bg = self.cget("bg")
        if self._state != "normal":
            return (DISABLED, DISABLED, DIM_TEXT) if self._kind in (
                "accent", "green", "purple", "yellow") else (bg, DISABLED, DIM_TEXT)
        if self._kind == "accent":
            fill = ACCENT_DOWN if self._down else ACCENT_HOVER if self._hover else ACCENT
            return fill, fill, ACCENT_TEXT
        if self._kind == "green":
            fill = GREEN_DOWN if self._down else GREEN_HOVER if self._hover else GREEN
            return fill, fill, GREEN_TEXT
        if self._kind in ROOM_BUTTON_VARIANTS:
            normal, hover, down, text = ROOM_BUTTON_VARIANTS[self._kind]
            fill = down if self._down else hover if self._hover else normal
            return fill, fill, text
        fill = DOWN_FILL if self._down else HOVER_FILL if self._hover else bg
        return fill, ACCENT if self._hover else BORDER, TEXT

    def _draw(self) -> None:
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        fill, outline, text = self._colors()
        self.delete("all")
        round_rect(self, 1, 1, w - 2, h - 2, 10, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text, fill=text,
                         font=(FONT, 10, "bold" if self._kind in (
                             "accent", "green", "purple", "yellow") else "normal"))

# ------------------------------------------------------- room artwork ----
class RoomBanner(tk.Canvas):
    image_ref: ImageTk.PhotoImage | tk.PhotoImage


def draw_room_image(canvas: RoomBanner, image: Image.Image | tk.PhotoImage | None,
                    width: int, height: int, corner_radius: int) -> None:
    if image is None or width < 1 or height < 1:
        return
    if isinstance(image, tk.PhotoImage):
        # Tk supports integer scaling. Center the image and let the canvas crop it.
        scale = max(1, min(image.width() // width, image.height() // height))
        canvas.image_ref = image.subsample(scale)
        canvas.delete("all")
        canvas.create_image(width // 2, height // 2, image=canvas.image_ref)
        return
    fitted_image = ImageOps.fit(
        image, (width, height), method=Image.Resampling.LANCZOS)
    radius = min(corner_radius, (width - 1) // 2, (height - 1) // 2)
    if radius > 0:
        mask = Image.new("L", (width, height), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle(
            (0, 0, width - 1, height - 1), radius=radius, fill=255)
        mask_draw.rectangle((0, radius, width - 1, height - 1), fill=255)
        fitted_image.putalpha(mask)
    photo = ImageTk.PhotoImage(fitted_image, master=canvas)
    canvas.delete("all")
    canvas.create_image(0, 0, image=photo, anchor="nw")
    canvas.image_ref = photo


class ChatView(tk.Frame):
    """Scrollable chat drawn with rounded bubbles (yours on the right, others on the left)."""

    PADX, PADY, GAP, MARGIN, RADIUS = 14, 8, 10, 12, 16

    def __init__(self, parent: tk.Misc, *, color_for) -> None:
        super().__init__(parent, bg=INPUT_BG)
        self._color_for = color_for
        self.canvas = tk.Canvas(self, bg=INPUT_BG, highlightthickness=0, bd=0,
                                yscrollincrement=16)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self._body_font = tkfont.Font(family=FONT, size=10)
        self._name_font = tkfont.Font(family=FONT, size=9, weight="bold")
        self._time_font = tkfont.Font(family=FONT, size=8)
        self._messages: list[dict] = []
        self._y = self.MARGIN
        self._width = 0

        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Enter>", lambda e: self._bind_wheel(True))
        self.canvas.bind("<Leave>", lambda e: self._bind_wheel(False))

    # -- public API
    def add(self, name: str, text: str, time_text: str, mine: bool) -> None:
        message = {"name": name, "text": text, "time": time_text, "mine": mine}
        stick = mine or self._at_bottom()
        self._messages.append(message)
        self._draw(message)
        self._finish()
        if stick:
            self.canvas.yview_moveto(1)

    def add_system(self, text: str) -> None:
        message = {"system": True, "text": text}
        stick = self._at_bottom()
        self._messages.append(message)
        self._draw(message)
        self._finish()
        if stick:
            self.canvas.yview_moveto(1)

    def clear(self) -> None:
        self._messages.clear()
        self.canvas.delete("all")
        self._y = self.MARGIN
        self._finish()

    def refresh(self) -> None:
        """Redraw everything (after a resize or a user colour change)."""
        stick = self._at_bottom()
        self.canvas.delete("all")
        self._y = self.MARGIN
        for message in self._messages:
            self._draw(message)
        self._finish()
        if stick:
            self.canvas.yview_moveto(1)

    # -- internals
    def _at_bottom(self) -> bool:
        return self.canvas.yview()[1] >= 0.999

    def _on_configure(self, event: tk.Event) -> None:
        if event.width != self._width:
            self._width = event.width
            self.refresh()

    def _finish(self) -> None:
        height = max(self._y + self.MARGIN - self.GAP, 1)
        self.canvas.configure(scrollregion=(0, 0, max(self._width, 1), height))

    def _bind_wheel(self, on: bool) -> None:
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            if on:
                self.canvas.bind_all(sequence, self._on_wheel)
            else:
                self.canvas.unbind_all(sequence)

    def _on_wheel(self, event: tk.Event) -> None:
        num = getattr(event, "num", 0)
        if num == 4:
            step = -1
        elif num == 5:
            step = 1
        else:
            step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * 3, "units")

    def _draw(self, m: dict) -> None:
        c = self.canvas
        if m.get("system"):
            cw = max(self._width, 320)
            item = c.create_text(cw / 2, self._y, text=m["text"], width=int(cw * 0.8),
                                font=self._time_font, fill=DIM_TEXT,
                                anchor="n", justify="center")
            self._y = c.bbox(item)[3] + self.GAP
            return
        cw = max(self._width, 320)
        wrap = max(80, int((cw - 2 * self.MARGIN) * 0.72) - 2 * self.PADX)
        mine = m["mine"]
        if mine:
            fill, body_fg, time_fg = ACCENT, ACCENT_TEXT, ACCENT_TEXT
        else:
            fill, body_fg, time_fg = OTHER_MESSAGE_BG, TEXT, MUTED

        body = c.create_text(0, 0, text=m["text"], width=wrap, font=self._body_font,
                             fill=body_fg, anchor="nw")
        b = c.bbox(body)
        body_w, body_h = b[2] - b[0], b[3] - b[1]

        time_id = c.create_text(0, 0, text=m["time"], font=self._time_font,
                                fill=time_fg, anchor="ne")
        t = c.bbox(time_id)
        time_w = t[2] - t[0]

        header_h = self._name_font.metrics("linespace")
        name_id = None
        header_w = time_w
        if not mine:
            name_id = c.create_text(0, 0, text=m["name"], font=self._name_font,
                                    fill=self._color_for(m["name"]), anchor="nw")
            n = c.bbox(name_id)
            header_w = (n[2] - n[0]) + 16 + time_w

        bw = max(body_w, header_w) + 2 * self.PADX
        bh = self.PADY + header_h + 2 + body_h + self.PADY
        x1 = cw - self.MARGIN - bw if mine else self.MARGIN
        y1 = self._y

        bubble = round_rect(c, x1, y1, x1 + bw, y1 + bh, self.RADIUS, fill=fill, outline="")
        c.tag_lower(bubble)
        c.coords(body, x1 + self.PADX, y1 + self.PADY + header_h + 2)
        c.coords(time_id, x1 + bw - self.PADX, y1 + self.PADY)
        if name_id is not None:
            c.coords(name_id, x1 + self.PADX, y1 + self.PADY)
        self._y = y1 + bh + self.GAP


# ----------------------------------------------------------------- app ----
class ChatWindow:
    def __init__(self, root: tk.Tk, host: str, port: int) -> None:
        self.root = root
        self.root.title("IsKonnect")
        self.root.geometry("980x660")
        self.root.minsize(780, 520)

        self.bg = WIN_BG
        self.card = CARD
        self.root.configure(bg=self.bg)

        self.host = tk.StringVar(value=host)
        self.port = tk.StringVar(value=str(port))
        self.username = tk.StringVar()
        self.status = tk.StringVar(value="Enter a username and connect to a server.")
        self.room_title = tk.StringVar(value="Choose a room to start chatting.")
        self.room_title_label: tk.Label | None = None

        self.sock: socket.socket | None = None
        self.reader = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.send_lock = threading.Lock()
        self.connecting = False
        self.shutdown_reason = ""
        self.connected = False
        self.logged_in = False
        self.current_room: str | None = None
        self.room_names: list[str] = list(ROOMS)
        self.room_usernames: set[str] = set()
        self.chat_usernames: set[str] = set()
        self.user_colors: dict[str, str] = {}
        self.room_counts: dict[str, int] = {}
        self.room_list_items: list[tk.Label] = []
        self.room_art: dict[str, Image.Image | tk.PhotoImage] = {}
        
        image_dir = Path(__file__).resolve().parent / "images"
        for room_name, filename in ROOM_IMAGE_FILES.items():
            path = image_dir / filename
            if Image is None:
                self.room_art[room_name] = tk.PhotoImage(master=root, file=str(path))
            else:
                with Image.open(path) as image:
                    self.room_art[room_name] = image.convert("RGB")
        self.room_desc = tk.StringVar()
        self.users_title = tk.StringVar(value="ONLINE · 0")
        self.screens: dict[str, tk.Frame] = {}
        self.current_screen = "connect"
        self.status_dots: list[tk.Label] = []

        self._setup_styles()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self._process_events)

    def _valid_username(self) -> str | None:
        name = self.username.get().strip()
        if not USERNAME_PATTERN.fullmatch(name):
            messagebox.showwarning(
                "Invalid username",
                "Username must be 3-16 characters: letters, numbers, _ . -")
            return None
        return name

    # ------------------------------------------------------------ styling --
    def _setup_styles(self) -> None:
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("Vertical.TScrollbar", background=BORDER, troughcolor=INPUT_BG,
                    bordercolor=INPUT_BG, lightcolor=BORDER, darkcolor=BORDER,
                    arrowcolor=MUTED, relief="flat", gripcount=0)
        s.map("Vertical.TScrollbar", background=[("active", ACCENT)])

    def _label(self, parent: tk.Misc, text: str = "", var: tk.StringVar | None = None,
               muted: bool = False, size: int = 10, bold: bool = False,
               bg: str | None = None) -> tk.Label:
        label = tk.Label(parent, text=text, bg=bg or self.card,
                         fg=MUTED if muted else TEXT, anchor="w",
                         font=(FONT, size, "bold" if bold else "normal"))
        if var is not None:
            label.configure(textvariable=var)
        return label

    def _panel(self, parent: tk.Misc, *, fill: str | None = None, **kw) -> RoundedFrame:
        return RoundedFrame(parent, fill=fill if fill is not None else self.card,
                            outline=BORDER, bg=self.bg, **kw)

    def _confirm_dialog(self, *, title: str, heading: str, message: str,
                        confirm_text: str, confirm_kind: str = "accent") -> bool:
        result = {"confirmed": False}
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=CARD)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        card = RoundedFrame(dialog, fill=CARD, outline=CARD, bg=CARD,
                            radius=18, pad=(24, 20), width=390, height=220)
        card.pack(fill="both", expand=True)

        tk.Label(card.inner, text=heading, bg=self.card, fg=TEXT,
                 font=(FONT, 15, "bold"), justify="center",
                 anchor="center").pack(fill="x", pady=(30, 0))
        tk.Label(card.inner, text=message, bg=self.card, fg=MUTED,
                 font=(FONT, 10), wraplength=330, justify="center",
                 anchor="center").pack(fill="x", pady=(8, 14))

        def confirm() -> None:
            result["confirmed"] = True
            dialog.destroy()

        def cancel() -> None:
            dialog.destroy()

        buttons = tk.Frame(card.inner, bg=self.card)
        buttons.pack(fill="x", pady=(10, 0))
        RoundedButton(buttons, text="Cancel", command=cancel, bg=self.card,
                      kind="ghost", width=120, height=38).pack(side="left", expand=True)
        RoundedButton(buttons, text=confirm_text, command=confirm, bg=self.card,
                      kind=confirm_kind, width=120, height=38).pack(
                          side="right", expand=True, padx=(10, 0))

        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.bind("<Escape>", lambda event: cancel())
        dialog.update_idletasks()
        width = dialog.winfo_width()
        height = dialog.winfo_height()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        dialog.geometry(f"+{x}+{y}")
        dialog.focus_set()
        dialog.wait_window()
        return result["confirmed"]

    def _well(self, parent: tk.Misc, **kw) -> RoundedFrame:
        """Inset area for lists / chat."""
        return RoundedFrame(parent, fill=INPUT_BG, outline=BORDER, bg=self.card,
                            radius=12, pad=(5, 5), **kw)

    def _make_listbox(self, parent: tk.Misc) -> tk.Listbox:
        return tk.Listbox(
            parent, exportselection=False, bg=INPUT_BG, fg=TEXT, bd=0,
            selectbackground=ROOM_SELECTION_BG, selectforeground=ACCENT_TEXT,
            activestyle="none",
            highlightthickness=0, font=(FONT, 10), disabledforeground=DIM_TEXT,
            relief="flat")

    # ----------------------------------------------------------------- UI --
    def _build_ui(self) -> None:
        # Three screens stacked in one container: connect -> rooms -> chat.
        self.container = tk.Frame(self.root, bg=self.bg)
        self.container.pack(fill="both", expand=True)
        self.container.rowconfigure(0, weight=1)
        self.container.columnconfigure(0, weight=1)
        for name, build in (("connect", self._build_connect_screen),
                            ("rooms", self._build_rooms_screen),
                            ("chat", self._build_chat_screen)):
            frame = tk.Frame(self.container, bg=self.bg)
            frame.grid(row=0, column=0, sticky="nsew")
            self.screens[name] = frame
            build(frame)
        self.status.trace_add("write", self._update_connection_indicator)
        self._update_connection_indicator()
        self._set_chat_enabled(False)
        self._show_screen("connect")

    def _show_screen(self, name: str) -> None:
        self.current_screen = name
        self.screens[name].tkraise()
        if name == "rooms":
            self._render_room_cards()

    def _top_bar(self, parent: tk.Misc, *, padx: int = 16,
                 pady: tuple[int, int] = (16, 10)) -> tk.Frame:
        bar = self._panel(parent, height=60)
        bar.pack(fill="x", padx=padx, pady=pady)
        self._label(bar.inner, "IsKonnect", size=15, bold=True).pack(side="left", padx=(6, 0))
        self._label(bar.inner, "Hobby chat rooms", muted=True, size=9).pack(
            side="left", padx=(12, 0))
        return bar.inner

    def _status_row(self, parent: tk.Misc, bg: str, wrap: int = 360) -> tk.Frame:
        row = tk.Frame(parent, bg=bg)
        dot = tk.Label(row, text="●", fg=ACCENT, bg=bg, font=(FONT, 8))
        dot.pack(side="left")
        tk.Label(row, textvariable=self.status, fg=MUTED, bg=bg, anchor="w",
                 font=(FONT, 9), wraplength=wrap, justify="left").pack(side="left", padx=6)
        self.status_dots.append(dot)
        return row

    def _labeled_entry(self, parent: tk.Misc, caption: str,
                       var: tk.StringVar) -> tuple[tk.Frame, tk.Entry]:
        box = tk.Frame(parent, bg=self.card)
        self._label(box, caption, muted=True, size=9).pack(anchor="w", pady=(0, 4))
        entry = RoundedEntry(box, textvariable=var, bg=self.card, height=40)
        entry.pack(fill="x")
        return box, entry.entry

    # ---- screen 1: connect
    def _build_connect_screen(self, parent: tk.Frame) -> None:
        self._top_bar(parent)
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True)
        card = RoundedFrame(body, fill=self.card, outline=BORDER, bg=self.bg, radius=16,
                            pad=(28, 24), width=440, height=360)
        card.place(relx=0.5, rely=0.45, anchor="center")
        ci = card.inner
        self._label(ci, "Connect to server", size=18, bold=True).pack(anchor="w")
        self._label(ci, "Enter the server details and pick a unique username.",
                    muted=True, size=9).pack(anchor="w", pady=(2, 14))
        row = tk.Frame(ci, bg=self.card)
        row.pack(fill="x")
        row.columnconfigure(0, weight=2)
        row.columnconfigure(1, weight=1)
        host_box, self.host_entry = self._labeled_entry(row, "Server IP", self.host)
        host_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        port_box, self.port_entry = self._labeled_entry(row, "Port", self.port)
        port_box.grid(row=0, column=1, sticky="ew")
        user_box, self.username_entry = self._labeled_entry(ci, "Username", self.username)
        user_box.pack(fill="x", pady=(14, 0))
        self.username_entry.bind("<Return>", lambda e: self.connect())
        self._status_row(ci, self.card, wrap=340).pack(anchor="w", pady=(14, 10))
        self.connect_button = RoundedButton(ci, text="Connect", command=self.connect,
                                            bg=self.card, kind="green", height=42)
        self.connect_button.pack(fill="x")

    # ---- screen 2: room selection
    def _build_rooms_screen(self, parent: tk.Frame) -> None:
        bar = self._top_bar(parent)
        self.logout_button_rooms = RoundedButton(
            bar, text="Log out", command=self.logout,
            bg=self.card, kind="ghost", width=100, height=32)
        self.logout_button_rooms.pack(side="right", padx=(8, 0))
        self._status_row(bar, self.card, wrap=420).pack(side="right")
        body = tk.Frame(parent, bg=self.bg)
        body.pack(fill="both", expand=True, padx=24, pady=(10, 24))
        self._label(body, "Choose a hobby room", size=18, bold=True, bg=self.bg).pack(anchor="w")
        self._label(body, "Messages are visible only to members of the room you join.",
                    muted=True, size=9, bg=self.bg).pack(anchor="w", pady=(2, 14))
        self.room_cards = tk.Frame(body, bg=self.bg)
        self.room_cards.pack(fill="both", expand=True)
        self.room_cards.rowconfigure(0, weight=1)

    def _render_room_cards(self) -> None:
        for child in self.room_cards.winfo_children():
            child.destroy()
        for index, name in enumerate(self.room_names):
            self.room_cards.columnconfigure(index, weight=1, uniform="room")
            card = RoundedFrame(self.room_cards, fill=ROOM_CARD, outline=ROOM_CARD_BORDER,
                                bg=self.bg, radius=ROOM_CARD_RADIUS, pad=(3, 3))
            card.grid(row=0, column=index, sticky="nsew", padx=8)
            ci = card.inner
            banner = RoomBanner(ci, height=110, bg=ROOM_CARD,
                                highlightthickness=0, bd=0)
            banner.pack(fill="x")
            banner.bind("<Configure>", lambda e, c=banner, n=name:
                        draw_room_image(
                            c, self.room_art.get(n), e.width, e.height,
                            ROOM_CARD_RADIUS - 3))
            body = tk.Frame(ci, bg=ROOM_CARD)
            body.pack(fill="both", expand=True, padx=14, pady=14)
            tk.Label(body, text=_room_label(name), bg=ROOM_CARD, fg=TEXT, anchor="w",
                     font=(FONT, 14, "bold")).pack(anchor="w")
            tk.Label(body, text=ROOM_INFO.get(name, ""), bg=ROOM_CARD, fg=ROOM_CARD_TEXT,
                     font=(FONT, 10), wraplength=190, justify="left", anchor="nw").pack(
                         fill="x", pady=(8, 0))
            RoundedButton(
                body, text=f"Join {_room_label(name)}", command=lambda n=name: self.join_room(n),
                bg=ROOM_CARD, kind=ROOM_BUTTON_KINDS.get(name, "green"), height=40
            ).pack(side="bottom", fill="x")
            tk.Label(body, text=f"● {self.room_counts.get(name, 0)} online", bg=ROOM_CARD,
                     fg=GREEN, font=(FONT, 9), anchor="w").pack(
                         side="bottom", anchor="w", pady=(0, 10))

    # ---- screen 3: chat room
    def _build_chat_screen(self, parent: tk.Frame) -> None:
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

        # left: room switcher
        sidebar = self._panel(body, fill=CHAT_PANEL_BG, width=220, pad=(5, 5))
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 2))
        si = sidebar.inner
        self._label(si, "ROOMS", muted=True, size=8, bold=True, bg=CHAT_PANEL_BG).pack(
            anchor="w", pady=(0, 2))
        rooms_well = self._well(si, height=130)
        rooms_well.pack(fill="x")
        self.rooms_list = tk.Frame(rooms_well.inner, bg=INPUT_BG)
        self.rooms_list.pack(fill="both", expand=True)

        # centre: messages + composer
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

        # right: online users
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


    def connect(self) -> None:
        name = self._valid_username()
        if name is None:
            return
        if self.connected:
            if self._send({"type": "login", "username": name}):
                self.status.set("Logging in...")
            return

        if self.connecting:
            return

        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid port", "Port must be a number from 1 to 65535.")
            return

        host = self.host.get().strip()
        self.connecting = True
        self.connect_button.configure(state="disabled")
        self.status.set(f"Connecting to {host}:{port}...")
        threading.Thread(target=self._connect_worker, args=(host, port), daemon=True).start()

    def _connect_worker(self, host: str, port: int) -> None:
        try:
            sock = socket.create_connection((host, port), timeout=5)
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            reader = sock.makefile("rb")
        except ConnectionRefusedError:
            self.events.put(("connect_failed",
                "Could not reach the server. Check that it is running and that the IP and port are correct."))
        except OSError as error:
            self.events.put(("connect_failed", str(error)))
        else:
            self.events.put(("connected", (sock, reader, host, port)))

    def _on_connected(self, sock, reader, host: str, port: int) -> None:
        self.connecting = False
        self.sock = sock
        self.reader = reader
        self.connected = True
        self.connect_button.configure(state="normal", text="Log in")
        self.host_entry.configure(state="disabled")
        self.port_entry.configure(state="disabled")
        self.status.set(f"Connected to {host}:{port}. Logging in...")
        threading.Thread(target=self._receive_loop, daemon=True).start()
        self.connect()                           # sends the login

    def _notice_dialog(self, *, title: str, heading: str, message: str) -> None:
        """single-button message box"""
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=CARD)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        card = RoundedFrame(dialog, fill=CARD, outline=CARD, bg=CARD,
                            radius=18, pad=(24, 20), width=390, height=220)
        card.pack(fill="both", expand=True)

        tk.Label(card.inner, text=heading, bg=self.card, fg=ACCENT,
                 font=(FONT, 15, "bold"), justify="center",
                 anchor="center").pack(fill="x", pady=(30, 0))
        tk.Label(card.inner, text=message, bg=self.card, fg=MUTED,
                 font=(FONT, 10), wraplength=330, justify="center",
                 anchor="center").pack(fill="x", pady=(8, 14))

        RoundedButton(card.inner, text="OK", command=dialog.destroy, bg=self.card,
                      kind="green", width=120, height=38).pack(pady=(10, 0))

        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.bind("<Return>", lambda event: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

        # Centre the dialog over the main window
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")

    def _on_connect_failed(self, text: str) -> None:
        self.connecting = False
        self.connect_button.configure(state="normal", text="Connect")
        self.status.set("Could not connect.")
        self._notice_dialog(title="Connection failed",
                            heading="Couldn't connect",
                            message=text)

    def _receive_loop(self) -> None:
        reader = self.reader
        try:
            while reader is not None:
                message = read_frame(reader)
                if reader is not self.reader:
                    return
                if message is None:
                    self.events.put(("disconnected", "The server closed the connection. It may have shut down, "
                                     "or dropped you for being inactive."))
                    return
                if message.get("type") == "ping":
                    self._send({"type": "pong"})
                    continue
                self.events.put(("message", message))
        except (OSError, ProtocolError) as error:
            if reader is self.reader:
                self.events.put(("disconnected", describe_disconnect(error)))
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
            self.events.put(("disconnected", describe_disconnect(error)))
            return False

    def _process_events(self) -> None:
        while True:
            try:
                event, payload = self.events.get_nowait()
            except queue.Empty:
                break
            try:
                if event == "message":
                    self._handle_message(payload)
                elif event == "connected":
                    self._on_connected(*payload)
                elif event == "connect_failed":
                    self._on_connect_failed(str(payload))
                else:
                    self._disconnect(str(payload))
            except Exception as error:
                self.status.set(f"Client error: {error}")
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
            self.status.set(f"Logged in as {message['username']}. Join a room to chat.")
            self._show_screen("rooms")
        elif kind == "rooms":
            self._update_rooms(message["rooms"])
        elif kind == "joined":
            room = message["room"]
            if not isinstance(room, str):
                self.status.set("Received an invalid room response from the server.")
                return
            self._clear_chat()
            self.current_room = room
            self.status.set(f"Connected in {room}")
            self._highlight_current_room()
            self._set_room_header(room)
            self.room_desc.set(ROOM_INFO.get(room, ""))
            self._update_users(message["users"])
            self._update_room_count(room, len(message["users"]))
            self._set_chat_enabled(True)
            self._show_screen("chat")
            self.message_entry.focus_set()
            self._send({"type": "rooms"})
        elif kind == "chat":
            self._append_chat(message)
        elif kind in ("user_joined", "user_left"):
            self._update_users(message["users"])
            self._update_room_count(message["room"], len(message["users"]))
            verb = "joined" if kind == "user_joined" else "left"
            self.status.set(f"{message['username']} {verb} {message['room']}.")
            if message["room"] == self.current_room:
                self.chat_view.add_system(f"{message['username']} {verb} the room")
        elif kind == "error":
            text = message.get("message", "The request was rejected.")
            if message.get("code") == "shutdown":
                self.shutdown_reason = text
            self.status.set(text)
            if self.current_room is not None:
                self.chat_view.add_system(f"⚠ {text}")
            if not self.logged_in:
                self.username_entry.configure(state="normal")
                self.connect_button.configure(state="normal", text="Log in")
        else:
            self.status.set(f"Server: {message}")

    def _update_rooms(self, rooms: list[dict]) -> None:
        self.room_names = [room["name"] for room in rooms]
        self.room_counts = {room["name"]: room["count"] for room in rooms}
        self._refresh_room_views()

    def _set_room_header(self, room: str | None) -> None:
        if room is None:
            self.room_title.set("Choose a room to start chatting.")
            color = TEXT
        else:
            self.room_title.set(_room_label(room))
            color = ROOM_TITLE_COLORS.get(room, TEXT)
        if self.room_title_label is not None:
            self.room_title_label.configure(fg=color)

    def _refresh_room_views(self) -> None:
        for item in self.room_list_items:
            item.destroy()
        self.room_list_items.clear()
        for name in self.room_names:
            item = tk.Label(
                self.rooms_list, text=f"  {_room_label(name)}  ({self.room_counts.get(name, 0)})",
                bg=INPUT_BG, fg=TEXT, anchor="w", font=(FONT, 10), padx=8, pady=8,
                cursor="hand2")
            item.pack(fill="x", pady=(0, 4))
            item.bind("<ButtonRelease-1>", lambda event, room=name: self.join_room(room))
            self.room_list_items.append(item)
        self._highlight_current_room()
        if self.current_screen == "rooms":
            self._render_room_cards()

    def _update_room_count(self, room: str, count: int) -> None:
        if room in self.room_counts:
            self.room_counts[room] = count
            self._refresh_room_views()

    def _highlight_current_room(self) -> None:
        for room, item in zip(self.room_names, self.room_list_items):
            active = room == self.current_room
            item.configure(
                background=JOINED_ROOM_BG if active else INPUT_BG,
                foreground=JOINED_ROOM_FG if active else TEXT)

    def _update_users(self, users: list[str]) -> None:
        self.room_usernames = set(users)
        self.users_title.set(f"ONLINE · {len(users)}")
        self._refresh_user_colors()
        self.users_list.delete(0, tk.END)
        for index, username in enumerate(users):
            self.users_list.insert(tk.END, f"  ● {username}")
            self.users_list.itemconfig(index, foreground=self.user_colors[username])

    def _refresh_user_colors(self) -> None:
        active = sorted(self.room_usernames, key=str.casefold)
        historical = sorted(self.chat_usernames - self.room_usernames, key=str.casefold)
        self.user_colors = {}
        used: set[str] = set()
        for name in active + historical:
            color = _user_color(name, used)
            used.add(color)
            self.user_colors[name] = color
        if hasattr(self, "chat_view"):
            self.chat_view.refresh()

    def _note_user(self, name: str) -> None:
        if name not in self.chat_usernames:
            self.chat_usernames.add(name)
            self._refresh_user_colors()

    def _append_chat(self, message: dict) -> None:
        timestamp = time.strftime("%H:%M", time.localtime(message["ts"]))
        name = message["username"]
        self._note_user(name)
        self.chat_view.add(name, message["text"], timestamp,
                           mine=name == self.username.get())

    def _clear_chat(self) -> None:
        self.chat_view.clear()
        self.chat_usernames.clear()
        self.user_colors.clear()


    def _set_chat_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.message_entry.configure(state=state)
        self.send_button.configure(state=state)

    def join_room(self, room: str) -> None:
        if not self.logged_in or room == self.current_room:
            return
        if self._send({"type": "join", "room": room}):
            self.status.set(f"Joining {room}...")

    def _send_on_return(self, event: tk.Event) -> str:
        if event.widget is self.message_entry:
            self.send_chat()
        return "break"

    def _clear_message_placeholder(self, event: tk.Event) -> None:
        if self.message_placeholder_active:
            self.message.set("")
            self.message_entry.configure(fg=TEXT)
            self.message_placeholder_active = False

    def _show_message_placeholder(self, event: tk.Event) -> None:
        if not self.message.get():
            self.message.set(self.message_placeholder)
            self.message_entry.configure(fg=DIM_TEXT)
            self.message_placeholder_active = True

    def _update_connection_indicator(self, *_args: str) -> None:
        status = self.status.get()
        color = GREEN if status.startswith("Connected") else ACCENT
        for dot in self.status_dots:
            dot.configure(text="●" if status else "", fg=color)

    def leave_room(self) -> None:
        if self.current_room is None:
            return
        room = self.current_room
        if not self._confirm_dialog(
            title="Leave room",
            heading=f"Leave {_room_label(room)}?",
            message="You will exit this room and return to room selection.",
            confirm_text="Leave room",
            confirm_kind="yellow"):
            return
        if self._send({"type": "leave"}):
            self.current_room = None
            self._highlight_current_room()
            self.status.set(f"You left {_room_label(room)}. Choose another room.")
            self._set_room_header(None)
            self.room_desc.set("")
            self._update_users([])
            self._set_chat_enabled(False)
            self._show_screen("rooms")
            self._send({"type": "rooms"})

    def logout(self) -> None:
        if not self.connected:
            return
        if not self._confirm_dialog(
            title="Log out",
            heading="Log out of IsKonnect?",
            message="You will disconnect from the server and return to the login screen.",
            confirm_text="Log out",
            confirm_kind="yellow"):
            return
        self._send({"type": "quit"})
        self._disconnect("")                      #close socket and reset UI
        self.status.set("You have been logged out.")

    def send_chat(self) -> None:
        text = self.message.get().strip()
        if self.message_placeholder_active or not text or self.current_room is None:
            return
        if len(text) > MAX_TEXT_CHARS:
            self.status.set(
                f"Message too long ({len(text)}/{MAX_TEXT_CHARS} characters). Please shorten it.")
            return
        if self._send({"type": "chat", "text": text}):
            self.message.set("")
    
    def _disconnect(self, reason: str) -> None:
        reason = self.shutdown_reason or reason
        self.shutdown_reason = ""
        self.connected = False
        self.logged_in = False
        self.current_room = None
        self._highlight_current_room()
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
        self._set_chat_enabled(False)
        self._update_users([])
        self._set_room_header(None)
        self.room_desc.set("")
        self.status.set(f"Disconnected: {reason}" if reason else "Disconnected.")
        self._show_screen("connect")

    def close(self) -> None:
        if self.logged_in and not self._confirm_dialog(
            title="Quit IsKonnect",
            heading="Log out and close IsKonnect?",
            message="Your current chat session will end.",
            confirm_text="Quit",
            confirm_kind="yellow"):
            return
        if self.sock is not None:
            self._send({"type": "quit"})
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
            self.sock = None
        self.root.destroy()

def show_splashscreen(root, ms=2000):
    path = Path(__file__).parent / "images" / "IsKonnect.png"

    if Image is None or not path.exists():
        return

    img = Image.open(path).convert("RGBA").resize((250, 250))
    photo = ImageTk.PhotoImage(img)

    splash = tk.Toplevel(root)
    splash.overrideredirect(True)

    bg = "#010101"
    splash.configure(bg=bg)
    splash.wm_attributes("-transparentcolor", bg)

    label = tk.Label(splash, image=photo, bg=bg, bd=0)
    label.image = photo
    label.pack()

    x = (splash.winfo_screenwidth() - img.width) // 2
    y = (splash.winfo_screenheight() - img.height) // 2

    splash.geometry(f"{img.width}x{img.height}+{x}+{y}")
    splash.after(ms, splash.destroy)


def main():
    parser = argparse.ArgumentParser(description="IsKonnect chat client")
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    parser.add_argument("port", nargs="?", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    root = tk.Tk()
    root.withdraw()

    image_path = Path(__file__).parent / "images" / "IsKonnect.png"

    show_splashscreen(root)

    if Image is not None and image_path.exists():
        icon = ImageTk.PhotoImage(Image.open(image_path).resize((64, 64)))
        root.iconphoto(True, icon)
        root.icon = icon

    ChatWindow(root, args.host, args.port)

    root.after(2000, root.deiconify)
    root.mainloop()

if __name__ == "__main__":
    main()
