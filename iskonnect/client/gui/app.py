# The main window: state plus one mixin per responsibility.

from __future__ import annotations

import tkinter as tk

from ...protocol import ROOMS
from ..network.connection import Connection
from .controllers.actions import ActionsMixin
from .screens.chat_screen import ChatScreenMixin
from .screens.connect_screen import ConnectScreenMixin
from .components.dialogs import DialogsMixin
from .controllers.events import EventsMixin
from .screens.layout import LayoutMixin
from .resources.paths import IMAGE_DIR
from .resources.pillow import Image
from .controllers.presence import PresenceMixin
from .screens.rooms_screen import RoomsScreenMixin
from .controllers.session import SessionMixin
from .resources.theme import CARD, ROOM_IMAGE_FILES, WIN_BG

class ChatWindow(
    DialogsMixin,
    LayoutMixin,
    ConnectScreenMixin,
    RoomsScreenMixin,
    ChatScreenMixin,
    PresenceMixin,
    SessionMixin,
    EventsMixin,
    ActionsMixin,
):
    # Main window. Each mixin adds one responsibility; all state is created here.
    def __init__(self, root: tk.Tk, host: str, port: int) -> None:
        # Set up window state, load room images, build the screens and start event polling.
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

        self.conn = Connection()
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
        
        for room_name, filename in ROOM_IMAGE_FILES.items():
            path = IMAGE_DIR / filename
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
