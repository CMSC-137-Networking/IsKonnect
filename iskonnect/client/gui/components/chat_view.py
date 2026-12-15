# The scrollable chat bubble area.

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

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
from .widgets import round_rect

class ChatView(tk.Frame):
    # Scrollable chat drawn with rounded bubbles (yours on the right, others on the left).

    PADX, PADY, GAP, MARGIN, RADIUS = 14, 8, 10, 12, 16

    def __init__(self, parent: tk.Misc, *, color_for) -> None:
        # Create the canvas, scrollbar, fonts and message list.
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

    def add(self, name: str, text: str, time_text: str, mine: bool) -> None:
        # Add a user's bubble; scroll down if it is yours or you were at the bottom.
        message = {"name": name, "text": text, "time": time_text, "mine": mine}
        self._append(message, stick=mine or self._at_bottom())

    def add_system(self, text: str) -> None:
        # Add a centred notice such as a join or leave.
        self._append({"system": True, "text": text}, stick=self._at_bottom())

    def _append(self, message: dict, stick: bool) -> None:
        # Store and draw one entry, then scroll to it if `stick` is true.
        self._messages.append(message)
        self._draw(message)
        self._finish()
        if stick:
            self.canvas.yview_moveto(1)

    def clear(self) -> None:
        # Remove all messages.
        self._messages.clear()
        self.canvas.delete("all")
        self._y = self.MARGIN
        self._finish()

    def refresh(self) -> None:
        # Redraw everything (after a resize or a user colour change).
        stick = self._at_bottom()
        self.canvas.delete("all")
        self._y = self.MARGIN
        for message in self._messages:
            self._draw(message)
        self._finish()
        if stick:
            self.canvas.yview_moveto(1)

    def _at_bottom(self) -> bool:
        # True if scrolled to the newest message.
        return self.canvas.yview()[1] >= 0.999

    def _on_configure(self, event: tk.Event) -> None:
        # Re-wrap all messages when the width changes.
        if event.width != self._width:
            self._width = event.width
            self.refresh()

    def _finish(self) -> None:
        # Update the scrollable area.
        height = max(self._y + self.MARGIN - self.GAP, 1)
        self.canvas.configure(scrollregion=(0, 0, max(self._width, 1), height))

    def _bind_wheel(self, on: bool) -> None:
        # Capture the mouse wheel only while the pointer is over the chat.
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            if on:
                self.canvas.bind_all(sequence, self._on_wheel)
            else:
                self.canvas.unbind_all(sequence)

    def _on_wheel(self, event: tk.Event) -> None:
        # Scroll; handles Windows/macOS and Linux wheel events.
        num = getattr(event, "num", 0)
        if num == 4:
            step = -1
        elif num == 5:
            step = 1
        else:
            step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * 3, "units")

    def _draw(self, m: dict) -> None:
        # Measure the text first, then draw the bubble behind it (yours right, others left).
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
