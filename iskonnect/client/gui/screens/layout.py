"""Shared styling, building blocks and screen switching."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for widgets, and ttk for the themed scrollbar.
import tkinter as tk
from tkinter import ttk
# Colours and fonts from the theme.

# The rounded building blocks used to build panels and entry boxes.
from ..resources.theme import (
    ACCENT,
    ACCENT_TEXT,
    # LayoutMixin is the 'shared toolbox' for the screens. It holds styling helpers and the
    # code that switches between screens. Mixed into ChatWindow.
    BORDER,
    DIM_TEXT,
    FONT,
    GREEN,
    INPUT_BG,
    MUTED,
    ROOM_SELECTION_BG,
    TEXT,
)
from ..components.widgets import RoundedEntry, RoundedFrame


class LayoutMixin:
    """Mixed into ChatWindow."""

    # Styling: the colour and style of shared widgets.
    # ---------- styling
    # Setup the ttk style for the scrollbar. Must be done before the widgets are built.
    def _setup_styles(self) -> None:
        """Theme the ttk scrollbar."""
        # ttk.Style manages theme settings for every ttk widget in this window.
        s = ttk.Style(self.root)
        # 'clam' is a theme that allows its colours to be changed (some native themes cannot be).
        s.theme_use("clam")
        # Colour the scrollbar with our palette. Everything else is kept plain and flat.
        s.configure("Vertical.TScrollbar", background=BORDER, troughcolor=INPUT_BG,
                    bordercolor=INPUT_BG, lightcolor=BORDER, darkcolor=BORDER,
                    arrowcolor=MUTED, relief="flat", gripcount=0)
        # When the mouse hovers over the scrollbar ('active'), use the gold colour.
        s.map("Vertical.TScrollbar", background=[("active", ACCENT)])

    # A helper to make a label in the theme style. Most options have defaults so calls stay short.
    def _label(self, parent: tk.Misc, text: str = "", var: tk.StringVar | None = None,
               muted: bool = False, size: int = 10, bold: bool = False,
               bg: str | None = None) -> tk.Label:
        # Build a left-aligned label. 'muted' gives the secondary colour and 'bold' the heavier font.
        """Create a left-aligned themed label."""
        # bg=bg or self.card: use the given background, or the card colour if none was given.
        label = tk.Label(parent, text=text, bg=bg or self.card,
                         # fg = the text colour: the muted colour when muted=True, the normal text colour otherwise.
                         fg=MUTED if muted else TEXT, anchor="w",
                         # The font is a tuple (family, size, weight).
                         font=(FONT, size, "bold" if bold else "normal"))
        # If a StringVar was given, the label shows and updates the variable's text by itself.
        if var is not None:
            label.configure(textvariable=var)
        return label

    # A rounded panel that sits on the window background. Extra options (**kw) pass through to RoundedFrame.
    def _panel(self, parent: tk.Misc, *, fill: str | None = None, **kw) -> RoundedFrame:
        """Create a rounded panel on the window background."""
        # fill defaults to the card colour when the caller does not choose one.
        return RoundedFrame(parent, fill=fill if fill is not None else self.card,
                            outline=BORDER, bg=self.bg, **kw)

    # An inset rounded area, used around lists and the chat so they look like they sit in a well.
    def _well(self, parent: tk.Misc, **kw) -> RoundedFrame:
        """Inset area for lists / chat."""
        # Its background is the card colour, and its own fill is the input colour.
        return RoundedFrame(parent, fill=INPUT_BG, outline=BORDER, bg=self.card,
                            radius=12, pad=(5, 5), **kw)

    # Create the online-users list box, styled to match the theme.
    def _make_listbox(self, parent: tk.Misc) -> tk.Listbox:
        """Create a themed listbox (online users)."""
        # exportselection=False stops this list from clearing other selections in the window.
        return tk.Listbox(
            # Colours: the list background, normal text, and the highlight when a row is selected.
            parent, exportselection=False, bg=INPUT_BG, fg=TEXT, bd=0,
            selectbackground=ROOM_SELECTION_BG, selectforeground=ACCENT_TEXT,
            # 'none' removes the dotted focus outline on the active row.
            activestyle="none",
            # No highlight border and no outer border, so the list blends into its well.
            highlightthickness=0, font=(FONT, 10), disabledforeground=DIM_TEXT,
            relief="flat")

    # Screen switching and shared parts. All three screens are built once and shown one at a time.
    # ---------- screens and shared parts
    def _build_ui(self) -> None:
        # All three screens are stacked on top of each other in one container; the visible one is raised.
        # Three screens stacked in one container: connect -> rooms -> chat.
        # Build the three screens and the shared status indicator. Called once from app.py.
        """Stack the three screens in one container and show the connect screen."""
        # all screens share one grid cell; raising one hides the others
        # The container fills the window. Each screen is a Frame placed in the same grid cell.
        self.container = tk.Frame(self.root, bg=self.bg)
        # pack() makes the container fill all the space the window gives it.
        self.container.pack(fill="both", expand=True)
        # Grid weights of 1 let row 0 and column 0 grow with the window.
        self.container.rowconfigure(0, weight=1)
        # Same as above, for the columns.
        self.container.columnconfigure(0, weight=1)
        # build each screen once and remember its frame
        # Pairs of (screen name, function that builds its contents). The loop builds each in turn.
        for name, build in (("connect", self._build_connect_screen),
                            ("rooms", self._build_rooms_screen),
                            ("chat", self._build_chat_screen)):
            frame = tk.Frame(self.container, bg=self.bg)
            # All screens occupy the same grid cell (row 0, column 0), stretched to fill it ('nsew').
            frame.grid(row=0, column=0, sticky="nsew")
            # Store each frame under its name, so _show_screen can find it later.
            self.screens[name] = frame
            # Fill the frame with the widgets for that screen.
            build(frame)
        # recolour the dot whenever the status text changes
        # When the status text changes, _update_connection_indicator runs to colour the status dot.
        self.status.trace_add("write", self._update_connection_indicator)
        # Run it once now, to set the correct starting colour.
        self._update_connection_indicator()
        # The chat controls start disabled until we join a room.
        self._set_chat_enabled(False)
        # Show the connect screen first.
        self._show_screen("connect")

    # Show one screen by raising its frame to the top of the stack.
    def _show_screen(self, name: str) -> None:
        """Raise one screen to the front."""
        # Remember which screen is visible, so other code can check it.
        self.current_screen = name
        # tkraise moves this frame in front of the others, hiding the rest.
        self.screens[name].tkraise()
        # The rooms screen shows room cards, so they are redrawn each time it appears (counts may have changed).
        if name == "rooms":
            self._render_room_cards()

    # Build a rounded title bar and return its inner frame, so the caller can add buttons to it.
    def _top_bar(self, parent: tk.Misc, *, padx: int = 16,
                 pady: tuple[int, int] = (16, 10)) -> tk.Frame:
        # padx and pady set the outside spacing. Defaults are chosen to look neat.
        """Add the title bar and return its inner frame for buttons."""
        # A panel of height 60 pixels.
        bar = self._panel(parent, height=60)
        # Put the bar at the top, stretched across the window (fill='x').
        bar.pack(fill="x", padx=padx, pady=pady)
        # The app name in large bold text, with a little left padding.
        self._label(bar.inner, "IsKonnect", size=15, bold=True).pack(side="left", padx=(6, 0))
        # A short muted subtitle next to the name.
        self._label(bar.inner, "Hobby chat rooms", muted=True, size=9).pack(
            side="left", padx=(12, 0))
        # Return the inside of the bar so the caller can add its own buttons.
        return bar.inner

    def _status_row(self, parent: tk.Misc, bg: str, wrap: int = 360) -> tk.Frame:
        # A status dot and the status text in one row. All rows share the same self.status variable.
        """Status dot and text; every screen shares the same status variable."""
        row = tk.Frame(parent, bg=bg)
        # The coloured dot. Its colour is updated by _update_connection_indicator.
        dot = tk.Label(row, text="●", fg=ACCENT, bg=bg, font=(FONT, 8))
        # Put the dot at the left edge of the row.
        dot.pack(side="left")
        # The status text is a Label bound to the shared StringVar, so every row updates at once.
        tk.Label(row, textvariable=self.status, fg=MUTED, bg=bg, anchor="w",
                 font=(FONT, 9), wraplength=wrap, justify="left").pack(side="left", padx=6)
        # Remember this dot so its colour can be changed later.
        self.status_dots.append(dot)
        return row

    # A caption (small label) above a rounded text box. Returns both the box and the Entry.
    def _labeled_entry(self, parent: tk.Misc, caption: str,
                       var: tk.StringVar) -> tuple[tk.Frame, tk.Entry]:
        """Caption above a rounded input; returns the box and the Entry."""
        # The container for the caption and the box.
        box = tk.Frame(parent, bg=self.card)
        # The small caption text above the box.
        self._label(box, caption, muted=True, size=9).pack(anchor="w", pady=(0, 4))
        # The rounded text box, placed inside the container.
        entry = RoundedEntry(box, textvariable=var, bg=self.card, height=40)
        entry.pack(fill="x")
        # Return the container (to place it) and the real Entry (to bind keys to it).
        return box, entry.entry

    # Set the dot colour. It is green when status starts with 'Connected', and gold otherwise.
    def _update_connection_indicator(self, *_args: str) -> None:
        """Green dot while the status begins with "Connected"."""
        # Read the current status text.
        status = self.status.get()
        # Choose green for connected, gold for everything else.
        color = GREEN if status.startswith("Connected") else ACCENT
        # Update every status dot the screens have registered.
        for dot in self.status_dots:
            # Hide the dot when there is no status text; show it otherwise.
            dot.configure(text="●" if status else "", fg=color)
