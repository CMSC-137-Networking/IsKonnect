"""The scrollable chat bubble area."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter: the GUI toolkit. tkfont lets us make custom font objects.
import tkinter as tk
import tkinter.font as tkfont
# ttk is the 'themed' widget set. We use its scrollbar, which looks more modern.
from tkinter import ttk

# Colours and fonts from the theme module.
from ..resources.theme import (
    ACCENT,
    ACCENT_TEXT,
    DIM_TEXT,
    FONT,
    INPUT_BG,
    MUTED,
    OTHER_MESSAGE_BG,
    TEXT,
)
# round_rect draws the rounded message bubbles (from widgets.py).
from .widgets import round_rect


# ChatView is the box that shows the messages. It is a Frame (a plain container) that
# holds a Canvas, and the Canvas draws each message as a bubble.
class ChatView(tk.Frame):
    """Scrollable chat drawn with rounded bubbles (yours on the right, others on the left)."""

    # Class constants (shared by every ChatView). They are the spacings in pixels:
    #   PADX / PADY = space inside a bubble, GAP = space between bubbles,
    #   MARGIN = space from the edge, RADIUS = how round the bubble corners are.
    PADX, PADY, GAP, MARGIN, RADIUS = 14, 8, 10, 12, 16

    # color_for is a function that returns the colour for a user name. The * means
    # color_for can only be passed by name (keyword-only), which avoids mix-ups.
    def __init__(self, parent: tk.Misc, *, color_for) -> None:
        """Create the canvas, scrollbar, fonts and message list."""
        # Create the underlying Frame with the chat background colour.
        super().__init__(parent, bg=INPUT_BG)
        # Remember the colour function so we can use it when drawing names.
        self._color_for = color_for
        # The Canvas is the drawing area. highlightthickness=0 removes the focus border.
        self.canvas = tk.Canvas(self, bg=INPUT_BG, highlightthickness=0, bd=0,
                                yscrollincrement=16)
        # A vertical scrollbar. Its command moves the canvas view, and the canvas tells the
        # scrollbar where it is (yscrollcommand). They are connected in both directions.
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        # Put the scrollbar on the right and the canvas on the left, filling the space.
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        # Fonts for the message text, the name and the time. Creating them once is faster
        # than creating a new font for every bubble.
        self._body_font = tkfont.Font(family=FONT, size=10)
        self._name_font = tkfont.Font(family=FONT, size=9, weight="bold")
        self._time_font = tkfont.Font(family=FONT, size=8)
        # Keep every message as data, so we can redraw them all after a resize.
        # kept so bubbles can be redrawn after a resize
        self._messages: list[dict] = []
        # _y is the height where the next bubble will be drawn. It grows as we add bubbles.
        # vertical position of the next bubble
        # The starting height is the top margin.
        self._y = self.MARGIN
        # The width of the canvas, measured when it is resized.
        self._width = 0

        # When the canvas size changes, the messages must be re-wrapped to the new width.
        self.canvas.bind("<Configure>", self._on_configure)
        # When the mouse enters the chat, start listening for the scroll wheel.
        # The lambda is a tiny unnamed function: lambda e: ... means 'take e, do this'.
        self.canvas.bind("<Enter>", lambda e: self._bind_wheel(True))
        # When the mouse leaves the chat, stop listening, so other areas do not scroll it.
        self.canvas.bind("<Leave>", lambda e: self._bind_wheel(False))

    # ------------- public API: the methods the rest of the app calls -----------
    # -- public API
    def add(self, name: str, text: str, time_text: str, mine: bool) -> None:
        # Add a message from a user. Scroll to the bottom if it is ours, or if we were already at the bottom.
        """Add a user's bubble; scroll down if it is yours or you were at the bottom."""
        # Store the message as a small dictionary.
        message = {"name": name, "text": text, "time": time_text, "mine": mine}
        # 'stick' means: keep the view scrolled to the newest message.
        self._append(message, stick=mine or self._at_bottom())

    def add_system(self, text: str) -> None:
        # A system notice (for example 'Ana joined the room') is centred, with no bubble.
        """Add a centred notice such as a join or leave."""
        self._append({"system": True, "text": text}, stick=self._at_bottom())

    # Shared helper for add() and add_system(): store the message, draw it, and update the scroll area.
    def _append(self, message: dict, stick: bool) -> None:
        """Store and draw one entry, then scroll to it if `stick` is true."""
        # Save the message so refresh() can draw it again later.
        self._messages.append(message)
        # Draw only this new message.
        self._draw(message)
        # Update the scrollable height to fit the new content.
        self._finish()
        # Only scroll if asked to. Scrolling to the bottom with yview_moveto(1) means 'go to the end'.
        if stick:
            self.canvas.yview_moveto(1)

    # Clear the whole chat: forget the messages, erase the drawing and reset the height.
    def clear(self) -> None:
        """Remove all messages."""
        self._messages.clear()
        self.canvas.delete("all")
        self._y = self.MARGIN
        self._finish()

    # Draw every message again from the stored data (used after a resize or colour change).
    def refresh(self) -> None:
        """Redraw everything (after a resize or a user colour change)."""
        # Remember whether the user was at the bottom before we redraw, so we can restore that.
        stick = self._at_bottom()
        # Erase everything on the canvas first.
        self.canvas.delete("all")
        # Start drawing again from the top.
        self._y = self.MARGIN
        # Draw each stored message in order.
        for message in self._messages:
            self._draw(message)
        self._finish()
        # Only move back to the bottom if the user was already there.
        if stick:
            self.canvas.yview_moveto(1)

    # ------------- internal helpers: used only inside this class -----------
    # -- internals
    # Returns True when the scrollbar is at (or almost at) the bottom.
    def _at_bottom(self) -> bool:
        """True if scrolled to the newest message."""
        # yview() returns the visible part as two numbers from 0 to 1. The second number is the bottom.
        # 0.999 allows for tiny rounding differences.
        return self.canvas.yview()[1] >= 0.999

    # Called when the canvas is resized.
    def _on_configure(self, event: tk.Event) -> None:
        """Re-wrap all messages when the width changes."""
        # Redraw only if the width really changed. Height changes do not affect bubble wrapping.
        if event.width != self._width:
            # Remember the new width for the next layout.
            self._width = event.width
            # Redraw the messages so their text wraps to the new width.
            self.refresh()

    # Set the scrollable area so the scrollbar knows how much content there is.
    def _finish(self) -> None:
        """Update the scrollable area."""
        # The area is the drawn height, plus margins. max(..., 1) avoids a height of 0.
        height = max(self._y + self.MARGIN - self.GAP, 1)
        # scrollregion is (left, top, right, bottom) of everything that can be scrolled.
        self.canvas.configure(scrollregion=(0, 0, max(self._width, 1), height))

    # Mouse-wheel events are sent to the whole window. This binds them only while the pointer is over the chat.
    def _bind_wheel(self, on: bool) -> None:
        """Capture the mouse wheel only while the pointer is over the chat."""
        # Three kinds of wheel events exist on different systems: MouseWheel (Windows and macOS),
        # Button-4 and Button-5 (Linux).
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            # Add the wheel handler when entering the chat.
            if on:
                self.canvas.bind_all(sequence, self._on_wheel)
            # Remove it when leaving.
            else:
                self.canvas.unbind_all(sequence)

    # Turn one wheel movement into a scroll amount.
    def _on_wheel(self, event: tk.Event) -> None:
        """Scroll; handles Windows/macOS and Linux wheel events."""
        # getattr with a default: if the event has no 'num' attribute, use 0.
        num = getattr(event, "num", 0)
        # Linux reports the wheel as buttons 4 and 5, so check those numbers first.
        # Linux reports the wheel as buttons 4 and 5
        if num == 4:
            # Button 4 means scroll up (towards older messages).
            step = -1
        elif num == 5:
            # Button 5 means scroll down (towards newer messages).
            step = 1
        # Windows and macOS report event.delta: positive means scroll up, negative means down.
        else:
            step = -1 if event.delta > 0 else 1
        # Move the view by 3 'units' (lines) in the chosen direction.
        self.canvas.yview_scroll(step * 3, "units")

    def _draw(self, m: dict) -> None:
        # Draw one message. We first draw the text, measure it, and only then draw the bubble around it.
        # That way the bubble is exactly the right size.
        """Measure the text first, then draw the bubble behind it (yours right, others left)."""
        c = self.canvas
        # c is a short name for the canvas, to keep the lines below shorter.
        # notices are centred text without a bubble
        # System notices are drawn as plain centred text.
        if m.get("system"):
            # Use at least 320 pixels wide, so very small windows still look reasonable.
            cw = max(self._width, 320)
            # Draw the text centred horizontally (cw / 2), at the current height. width= makes it wrap.
            item = c.create_text(cw / 2, self._y, text=m["text"], width=int(cw * 0.8),
                                font=self._time_font, fill=DIM_TEXT,
                                anchor="n", justify="center")
            self._y = c.bbox(item)[3] + self.GAP
            # Move down below the notice, then stop: notices have no bubble.
            return
        # Width of the chat area, used for bubble sizes and positions.
        cw = max(self._width, 320)
        # bubbles use at most about 72% of the width
        # Limit how wide a bubble text can be: about 72% of the usable width, minus the padding.
        wrap = max(80, int((cw - 2 * self.MARGIN) * 0.72) - 2 * self.PADX)
        # True if this message was written by the current user.
        mine = m["mine"]
        # Your own messages: accent (gold) bubble with dark text.
        if mine:
            fill, body_fg, time_fg = ACCENT, ACCENT_TEXT, ACCENT_TEXT
        else:
            # Other people's messages: a darker bubble, with the cream text and a muted time.
            fill, body_fg, time_fg = OTHER_MESSAGE_BG, TEXT, MUTED

        # Measuring step: draw the text far away at (0, 0), then read its bounding box.
        # draw the text first to measure it
        # The text wraps at 'wrap' pixels wide. anchor='nw' means the top-left corner is the reference point.
        body = c.create_text(0, 0, text=m["text"], width=wrap, font=self._body_font,
                             fill=body_fg, anchor="nw")
        # bbox returns (left, top, right, bottom). Subtract to get the width and height.
        b = c.bbox(body)
        body_w, body_h = b[2] - b[0], b[3] - b[1]

        # Draw the time, anchored at its top-right corner, and measure it.
        time_id = c.create_text(0, 0, text=m["time"], font=self._time_font,
                                fill=time_fg, anchor="ne")
        t = c.bbox(time_id)
        time_w = t[2] - t[0]

        # The height of one line of the name font.
        header_h = self._name_font.metrics("linespace")
        # Start with no name; it is only drawn for other people's messages.
        name_id = None
        # The header (name and time) is at least as wide as the time.
        header_w = time_w
        # Other people's bubbles show their name, in the colour that was assigned to them.
        # other people's bubbles also show their name
        if not mine:
            name_id = c.create_text(0, 0, text=m["name"], font=self._name_font,
                                    fill=self._color_for(m["name"]), anchor="nw")
            n = c.bbox(name_id)
            # Header width: name, a 16-pixel gap, then the time.
            header_w = (n[2] - n[0]) + 16 + time_w

        # The bubble is wide enough for the text or the header, plus padding on both sides.
        bw = max(body_w, header_w) + 2 * self.PADX
        # The bubble is tall enough for the padding, the header, a 2-pixel gap and the text.
        bh = self.PADY + header_h + 2 + body_h + self.PADY
        # Own messages sit on the right edge; other messages sit on the left edge.
        # own messages align right, others left
        # The left/right decision in one line: x1 is where the bubble starts.
        x1 = cw - self.MARGIN - bw if mine else self.MARGIN
        # y1 is the top of the bubble, which is the current drawing height.
        y1 = self._y

        # Draw the rounded bubble background.
        bubble = round_rect(c, x1, y1, x1 + bw, y1 + bh, self.RADIUS, fill=fill, outline="")
        # Lower the bubble to the back, so the text is drawn on top of it.
        # move the bubble behind its text
        # Move the text items to their final positions inside the bubble.
        c.tag_lower(bubble)
        c.coords(body, x1 + self.PADX, y1 + self.PADY + header_h + 2)
        c.coords(time_id, x1 + bw - self.PADX, y1 + self.PADY)
        if name_id is not None:
            c.coords(name_id, x1 + self.PADX, y1 + self.PADY)
        # The next bubble starts below this one, plus the gap.
        self._y = y1 + bh + self.GAP
