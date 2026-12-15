"""The main window: state plus one mixin per responsibility."""

# Lets type hints like 'tk.Label | None' work on older Python versions.
from __future__ import annotations

# tkinter: the GUI toolkit that draws windows, buttons and text.
import tkinter as tk

# The room names, from the shared protocol module.
from ...protocol import ROOMS
# The socket layer. The window uses it, but never touches sockets directly.
from ..network.connection import Connection
# The next imports are 'mixins': each module adds one group of methods to ChatWindow.
# Its file names say what the group does: actions (button handlers), events (messages
# from the server), presence (who is online), session (login/logout), and screens.
from .controllers.actions import ActionsMixin
from .screens.chat_screen import ChatScreenMixin
from .screens.connect_screen import ConnectScreenMixin
from .components.dialogs import DialogsMixin
from .controllers.events import EventsMixin
from .screens.layout import LayoutMixin
# Where the room images are kept on disk.
from .resources.paths import IMAGE_DIR
# Pillow (PIL) is an optional library for better images. 'Image' is None if it is missing.
from .resources.pillow import Image
from .controllers.presence import PresenceMixin
from .screens.rooms_screen import RoomsScreenMixin
from .controllers.session import SessionMixin
# Colours and room settings from the theme module.
from .resources.theme import CARD, ROOM_IMAGE_FILES, WIN_BG

# The big class is built by combining many small mixins. Read the list below to see which
# responsibilities the window has.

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
    # Each mixin adds methods; the window itself stores the state that all of them share.
    """Main window. Each mixin adds one responsibility; all state is created here."""
    def __init__(self, root: tk.Tk, host: str, port: int) -> None:
        # __init__ runs when ChatWindow(...) is created. It sets up the state and builds the screens.
        """Set up window state, load room images, build the screens and start event polling."""
        # main window title and size
        # Store the root window so other methods can use it.
        self.root = root
        self.root.title("IsKonnect")
        self.root.geometry("980x660")
        # The window cannot be shrunk below 780x520, so the layout always fits.
        self.root.minsize(780, 520)

        # Remember the background colours so other methods can reuse them.
        self.bg = WIN_BG
        self.card = CARD
        self.root.configure(bg=self.bg)

        # Tk variables are special objects. When one changes, every widget showing it updates by itself.
        # Tk variables update their widgets automatically
        # The host and port typed on the connect screen (stored as text, because entries show text).
        self.host = tk.StringVar(value=host)
        self.port = tk.StringVar(value=str(port))
        self.username = tk.StringVar()
        # The status line and the title above the chat, shown as text on screen.
        self.status = tk.StringVar(value="Enter a username and connect to a server.")
        self.room_title = tk.StringVar(value="Choose a room to start chatting.")
        # The label for the room title is created later; None means 'not created yet'.
        self.room_title_label: tk.Label | None = None

        # Create the connection object (see connection.py). All network work goes through it.
        # all socket work goes through this object
        self.conn = Connection()
        # These flags describe where the user is in the process: connecting, connected, logged in.
        # session state: what stage the user is at
        # True while a connect attempt is in progress, so we do not start two at once.
        self.connecting = False
        # Holds the reason the server shut down, if it did, so the message can be shown.
        self.shutdown_reason = ""
        self.connected = False
        self.logged_in = False
        # The room the user is currently in. None means no room yet.
        self.current_room: str | None = None
        # The room names in the same order as the server sends them.
        self.room_names: list[str] = list(ROOMS)
        # users online now, and senders seen in the chat
        # A set has no duplicates and fast 'is it there?' checks, which suits online names.
        self.room_usernames: set[str] = set()
        self.chat_usernames: set[str] = set()
        # Maps each username to its colour, so the same person always has the same colour.
        self.user_colors: dict[str, str] = {}
        # How many people are in each room, as last reported by the server.
        self.room_counts: dict[str, int] = {}
        # The list of small labels that show the rooms on the room screen.
        self.room_list_items: list[tk.Label] = []
        # banner image for each room
        # A dictionary from room name to its banner picture. 'Image.Image | tk.PhotoImage' means
        # either a Pillow image or a plain Tk image.
        self.room_art: dict[str, Image.Image | tk.PhotoImage] = {}
        
        # Load every room banner once at start-up, so switching rooms is fast.
        for room_name, filename in ROOM_IMAGE_FILES.items():
            # Build the full path to the image file.
            path = IMAGE_DIR / filename
            # Without Pillow we can only load PNG/GIF with tkinter's own PhotoImage.
            if Image is None:
                # Tk's PhotoImage needs a 'master' window, which is why we pass root.
                self.room_art[room_name] = tk.PhotoImage(master=root, file=str(path))
            else:
                # With Pillow, open the file, convert it to plain RGB colours, and keep that copy.
                # 'with' closes the file automatically when the block ends.
                with Image.open(path) as image:
                    self.room_art[room_name] = image.convert("RGB")
        # Text shown above the room description on the chat screen.
        self.room_desc = tk.StringVar()
        # 'ONLINE · 0' is the heading for the user list. The number is updated later.
        self.users_title = tk.StringVar(value="ONLINE · 0")
        # Holds the three main screens by name, so the window can show one at a time.
        self.screens: dict[str, tk.Frame] = {}
        # The screen shown first is the connect screen.
        self.current_screen = "connect"
        # The coloured dots that show connection status.
        self.status_dots: list[tk.Label] = []

        # Build the interface first. Only then start checking for events from the server.
        # build the interface, then start polling for network events
        # Set up colours and fonts used by the widgets.
        self._setup_styles()
        # Create all the screens and widgets.
        self._build_ui()
        # the window's close button goes through the confirmation
        # Clicking the window's X button calls self.close(), so we can ask before quitting.
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        # Every 100 ms, look at the events queue for news from the server (see events.py).
        self.root.after(100, self._process_events)
