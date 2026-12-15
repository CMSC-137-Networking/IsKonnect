# Rounded canvas widgets.

from __future__ import annotations

import tkinter as tk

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

def round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
               r: float, **kw) -> int:
    # Draw a rounded rectangle as a smoothed polygon (Tk has no built-in one).
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
           x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
           x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)

class RoundedFrame(tk.Canvas):
    # A rounded panel. Put child widgets in `.inner`.

    def __init__(self, parent: tk.Misc, *, fill: str, outline: str, bg: str,
                 radius: int = 16, pad: tuple[int, int] = (12, 12), **kw) -> None:
        # Create the canvas and the inner frame that holds child widgets.
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, **kw)
        self.fill, self.outline, self.radius, self.pad = fill, outline, radius, pad
        self.inner = tk.Frame(self, bg=fill)
        self._window = self.create_window(pad[0], pad[1], window=self.inner, anchor="nw")
        self.bind("<Configure>", self._redraw)

    def _redraw(self, event: tk.Event) -> None:
        # Redraw the outline and resize the inner frame on size changes.
        w, h = event.width, event.height
        self.delete("shape")
        round_rect(self, 1, 1, w - 2, h - 2, self.radius, fill=self.fill,
                   outline=self.outline, width=1, tags="shape")
        self.tag_lower("shape")
        self.coords(self._window, self.pad[0], self.pad[1])
        self.itemconfigure(self._window, width=max(1, w - 2 * self.pad[0]),
                           height=max(1, h - 2 * self.pad[1]))

    def set_outline(self, color: str) -> None:
        # Change the border colour (used for focus).
        self.outline = color
        self.itemconfigure("shape", outline=color)

class RoundedEntry(RoundedFrame):
    # Rounded text input. The real tk.Entry is `.entry`.

    def __init__(self, parent: tk.Misc, *, textvariable: tk.StringVar, bg: str,
                 width: int = 160, height: int = 36) -> None:
        # Place a borderless Entry inside a rounded frame.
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
    # Rounded button supporting configure(text=..., state=..., command=...).

    def __init__(self, parent: tk.Misc, *, text: str, command, bg: str,
                 kind: str = "accent", width: int = 100, height: int = 36) -> None:
        # Store the label, action and style, and bind mouse events.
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
        # Update hover or pressed state and redraw.
        self._hover = flags.get("hover", self._hover)
        self._down = flags.get("down", self._down)
        self._draw()

    def _release(self, event: tk.Event) -> None:
        # Run the command only if released inside an enabled button.
        was_down, self._down = self._down, False
        self._draw()
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        if was_down and inside and self._state == "normal" and self._command:
            self._command()

    def configure(self, cnf=None, **kw):  # type: ignore[override]
        # Handle text, command and state here; pass other options to Canvas.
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
        # Fill, outline and text colours for the current style and state.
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
        # Repaint the button.
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        fill, outline, text = self._colors()
        self.delete("all")
        round_rect(self, 1, 1, w - 2, h - 2, 10, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text, fill=text,
                         font=(FONT, 10, "bold" if self._kind in (
                             "accent", "green", "purple", "yellow") else "normal"))
