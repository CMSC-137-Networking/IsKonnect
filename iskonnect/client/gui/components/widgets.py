"""Rounded canvas widgets."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for the Canvas and Frame widgets that these classes are built from.
import tkinter as tk

# Colours and fonts from the theme. Each widget below picks the ones it needs.
from ..resources.theme import (
    ACCENT,
    ACCENT_DOWN,
    ACCENT_HOVER,
    ACCENT_TEXT,
    BORDER,
    DIM_TEXT,
    DISABLED,
    DOWN_FILL,
    FONT,
    GREEN,
    GREEN_DOWN,
    GREEN_HOVER,
    GREEN_TEXT,
    HOVER_FILL,
    INPUT_BG,
    ROOM_BUTTON_VARIANTS,
    TEXT,
)


# A rounded rectangle, drawn as one polygon. Tk has no built-in rounded rectangle, so we fake one.
def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
               r: float, **kw) -> int:
    """Draw a rounded rectangle as a smoothed polygon (Tk has no built-in one)."""
    # A corner cannot be bigger than half the width or height, otherwise the shape breaks.
    # the radius cannot exceed half the width or height
    # max(0, ...) stops a negative radius, and min(...) keeps it within the size limits.
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    # The polygon has many points. Repeating the corner points keeps the straight edges sharp
    # when 'smooth=True' rounds the shape.
    # repeated points keep the edges straight when smoothed
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
           x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
           x1, y1 + r, x1, y1]
    # create_polygon draws the shape. **kw passes on any extra options such as fill and outline.
    return canvas.create_polygon(pts, smooth=True, **kw)


# A rounded panel: a Canvas drawn as a rounded card, with a normal Frame placed on top of it.
class RoundedFrame(tk.Canvas):
    """A rounded panel. Put child widgets in `.inner`."""
# Child widgets go inside self.inner, which is a normal Frame inside the rounded card.

    # Keyword-only arguments (after *) have names, so calls are easy to read.
    def __init__(self, parent: tk.Misc, *, fill: str, outline: str, bg: str,
                 # pad is the space (x, y) between the card's edge and the inner frame.
                 radius: int = 16, pad: tuple[int, int] = (12, 12), **kw) -> None:
        """Create the canvas and the inner frame that holds child widgets."""
        # Create the canvas with no border and no highlight, so only our rounded shape shows.
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, **kw)
        # Save the settings, so _redraw can use them later.
        self.fill, self.outline, self.radius, self.pad = fill, outline, radius, pad
        # The inner Frame is filled with the card colour. Children are placed inside it.
        self.inner = tk.Frame(self, bg=fill)
        # create_window places a Frame inside the canvas, at the padding position.
        # embed a normal Frame inside the canvas
        self._window = self.create_window(pad[0], pad[1], window=self.inner, anchor="nw")
        # Whenever the card changes size, call _redraw to fit the shape to it.
        self.bind("<Configure>", self._redraw)

    def _redraw(self, event: tk.Event) -> None:
        # Called on every resize. event.width and event.height are the new size.
        """Redraw the outline and resize the inner frame on size changes."""
        w, h = event.width, event.height
        # Redraw the outline at the new size.
        # redraw the outline at the new size
        # Delete the old shape. 'shape' is a tag (a name) that marks the shape items.
        self.delete("shape")
        # Draw the new rounded rectangle, tagged so we can find it again.
        round_rect(self, 1, 1, w - 2, h - 2, self.radius, fill=self.fill,
                   outline=self.outline, width=1, tags="shape")
        # Move the shape to the back, so the inner widgets are drawn on top of it.
        self.tag_lower("shape")
        # Keep the inner frame at the padding position.
        self.coords(self._window, self.pad[0], self.pad[1])
        # Make the inner frame exactly the card size minus the padding. max(1, ...) prevents negatives.
        self.itemconfigure(self._window, width=max(1, w - 2 * self.pad[0]),
                           height=max(1, h - 2 * self.pad[1]))

    # Change just the border colour. Used when a text box gets or loses focus.
    def set_outline(self, color: str) -> None:
        """Change the border colour (used for focus)."""
        # Remember the new colour, in case something needs it later.
        self.outline = color
        # itemconfigure changes the existing shape's colour without redrawing it.
        self.itemconfigure("shape", outline=color)


# A rounded text box. Its real text field is the Entry at self.entry.
class RoundedEntry(RoundedFrame):
    """Rounded text input. The real tk.Entry is `.entry`."""

    # Accept a StringVar, so the text box and the variable always show the same text.
    def __init__(self, parent: tk.Misc, *, textvariable: tk.StringVar, bg: str,
                 width: int = 160, height: int = 36) -> None:
        # Create the rounded frame. Its fill is the input colour and its border is the normal border colour.
        """Place a borderless Entry inside a rounded frame."""
        super().__init__(parent, fill=INPUT_BG, outline=BORDER, bg=bg, radius=10,
                         pad=(12, 5), width=width, height=height)
        # The real text field, placed inside the rounded frame. bd=0 and highlightthickness=0 remove its own border.
        self.entry = tk.Entry(
            self.inner, textvariable=textvariable, bd=0, highlightthickness=0,
            bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, font=(FONT, 10),
            disabledbackground=INPUT_BG, disabledforeground=DIM_TEXT,
            # Colours for the text field: text, cursor, selection, and the disabled look.
            selectbackground=ACCENT, selectforeground=ACCENT_TEXT)
        # Fill the inner frame with the entry, so the rounded frame shows around it.
        self.entry.pack(fill="both", expand=True)
        # When the box gets focus, show the gold accent border. The lambda ignores the event details.
        self.entry.bind("<FocusIn>", lambda e: self.set_outline(ACCENT))
        # When focus leaves, go back to the normal border colour.
        self.entry.bind("<FocusOut>", lambda e: self.set_outline(BORDER))


# A rounded button. It is a Canvas, so it is drawn by hand and reacts to the mouse.
class RoundedButton(tk.Canvas):
    # Its 'kind' chooses a style (for example green or ghost).
    """Rounded button supporting configure(text=..., state=..., command=...)."""

    # text and command are the button's label and the function it runs when clicked.
    def __init__(self, parent: tk.Misc, *, text: str, command, bg: str,
                 kind: str = "accent", width: int = 100, height: int = 36) -> None:
        # Set up the canvas, then remember the settings the button needs later.
        """Store the label, action and style, and bind mouse events."""
        # No border, and a hand cursor to show that it can be clicked.
        super().__init__(parent, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        # Remember the label, the click function and the style.
        self._text, self._command, self._kind = text, command, kind
        # _state is 'normal' or 'disabled'. _hover and _down track mouse position and pressing.
        self._state, self._hover, self._down = "normal", False, False
        # Redraw when the size changes.
        self.bind("<Configure>", lambda e: self._draw())
        # Mouse enters: show the hover colours.
        self.bind("<Enter>", lambda e: self._set(hover=True))
        # Mouse leaves: stop hovering and stop pressing.
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        # Mouse button pressed inside: show the pressed colours.
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        # Mouse button released: decide whether it counts as a click.
        self.bind("<ButtonRelease-1>", self._release)

    # Change the hover or pressed flags, then redraw. flags.get(..., old) keeps the old value if not given.
    def _set(self, **flags: bool) -> None:
        """Update hover or pressed state and redraw."""
        # Only update the flags that were passed in. The others keep their current value.
        self._hover = flags.get("hover", self._hover)
        self._down = flags.get("down", self._down)
        self._draw()

    # Called when the mouse button is released.
    def _release(self, event: tk.Event) -> None:
        """Run the command only if released inside an enabled button."""
        # A click counts only if the press AND the release happened on the button.
        # Dragging out before releasing should not run the command.
        # a click counts only if pressed and released on the button
        # Read the pressed flag and clear it in one step.
        was_down, self._down = self._down, False
        self._draw()
        # Is the mouse still over the button? event.x and event.y are relative to the button.
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        # Run the command only if: it was pressed here, released here, the button is enabled, and a command exists.
        if was_down and inside and self._state == "normal" and self._command:
            self._command()

    # Tk calls configure() to change options. This version handles our own options first.
    # The '# type: ignore' comment tells type checkers that this override is intentional.
    def configure(self, cnf=None, **kw):  # type: ignore[override]
        """Handle text, command and state here; pass other options to Canvas."""
        # Accept options in a dictionary (cnf) too, by merging them into kw.
        if cnf:
            kw.update(cnf)
        # Take our own options out of kw. pop() removes the key and returns its value.
        if "text" in kw:
            self._text = kw.pop("text")
        # The button's command.
        if "command" in kw:
            self._command = kw.pop("command")
        # Changing the state also changes the mouse cursor: a hand for enabled, an arrow for disabled.
        if "state" in kw:
            self._state = kw.pop("state")
            super().configure(cursor="hand2" if self._state == "normal" else "arrow")
        if kw:
            # Pass any remaining options (like background colour) on to the normal Canvas.
            super().configure(**kw)
        # Redraw with the new settings.
        self._draw()

    # config is an alias: 'config' and 'configure' do exactly the same thing in Tk.
    config = configure  # type: ignore[assignment]

    # Work out the fill, outline and text colours for the current kind, state and mouse status.
    def _colors(self) -> tuple[str, str, str]:
        """Fill, outline and text colours for the current style and state."""
        # The background colour of the parent, used by the ghost style.
        bg = self.cget("bg")
        # Disabled buttons are greyed out, whatever their kind.
        # disabled buttons are greyed out
        if self._state != "normal":
            # Filled kinds use the disabled colour for both fill and outline.
            return (DISABLED, DISABLED, DIM_TEXT) if self._kind in (
                "accent", "green", "purple", "yellow") else (bg, DISABLED, DIM_TEXT)
        # Accent: darker when pressed, lighter when hovered, normal otherwise.
        if self._kind == "accent":
            fill = ACCENT_DOWN if self._down else ACCENT_HOVER if self._hover else ACCENT
            return fill, fill, ACCENT_TEXT
        # Green: the same pattern with the green colours.
        if self._kind == "green":
            fill = GREEN_DOWN if self._down else GREEN_HOVER if self._hover else GREEN
            return fill, fill, GREEN_TEXT
        # Room buttons have four colours in ROOM_BUTTON_VARIANTS: normal, hover, pressed and text.
        if self._kind in ROOM_BUTTON_VARIANTS:
            normal, hover, down, text = ROOM_BUTTON_VARIANTS[self._kind]
            fill = down if self._down else hover if self._hover else normal
            return fill, fill, text
        # Ghost (and other) buttons: a transparent-looking fill with a border that lights up on hover.
        fill = DOWN_FILL if self._down else HOVER_FILL if self._hover else bg
        return fill, ACCENT if self._hover else BORDER, TEXT

    # Draw the button again from scratch with its current colours.
    def _draw(self) -> None:
        """Repaint the button."""
        # Too small to draw yet (the window is still being built).
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        # Get the colours for the current state.
        fill, outline, text = self._colors()
        # Erase the old drawing.
        self.delete("all")
        # Draw the rounded background (a 10-pixel radius).
        round_rect(self, 1, 1, w - 2, h - 2, 10, fill=fill, outline=outline, width=1)
        # Draw the label in the middle of the button.
        self.create_text(w / 2, h / 2, text=self._text, fill=text,
                         # Coloured kinds get bold text; the ghost style uses normal weight.
                         font=(FONT, 10, "bold" if self._kind in (
                             "accent", "green", "purple", "yellow") else "normal"))
