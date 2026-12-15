# Confirmation and notice pop-ups.

from __future__ import annotations

import tkinter as tk
from typing import Protocol

from ..resources.theme import (
    ACCENT,
    ACCENT_TEXT,
    BORDER,
    CARD,
    FONT,
    MUTED,
    TEXT,
)
from .widgets import RoundedButton, RoundedFrame

INVALID_USERNAME_TITLE = "Invalid username"
INVALID_USERNAME_SUBTITLE = "Choose a name to continue."
INVALID_USERNAME_GUIDANCE = "Use 3-16 characters: letters, numbers, _, . or -."
INVALID_USERNAME_DISMISS_TEXT = "OK"

class _DialogHost(Protocol):
    # Window attributes required by the dialog mixin.

    root: tk.Tk
    bg: str
    card: str
    username_entry: tk.Entry

class DialogsMixin(_DialogHost):
    # Mixed into ChatWindow.

    def _invalid_username_dialog(self) -> None:
        # Explain the username rules and return focus to the username field.
        dialog = tk.Toplevel(self.root)
        dialog.title(INVALID_USERNAME_TITLE)
        dialog.configure(bg=self.bg)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        card = RoundedFrame(dialog, fill=self.card, outline=ACCENT, bg=self.bg,
                            radius=18, pad=(22, 18), width=380, height=205)
        card.pack(fill="both", expand=True)
        content = card.inner

        header = tk.Frame(content, bg=self.card)
        header.pack(fill="x")
        icon = tk.Canvas(header, width=36, height=36, bg=self.card,
                         highlightthickness=0, bd=0)
        icon.create_oval(2, 2, 34, 34, fill=ACCENT, outline="")
        icon.create_text(18, 18, text="!", fill=ACCENT_TEXT,
                         font=(FONT, 16, "bold"))
        icon.pack(side="left")

        title_block = tk.Frame(header, bg=self.card)
        title_block.pack(side="left", padx=(12, 0))
        tk.Label(title_block, text=INVALID_USERNAME_TITLE,
                 bg=self.card, fg=TEXT, font=(FONT, 13, "bold"),
                 anchor="w").pack(anchor="w")
        tk.Label(title_block, text=INVALID_USERNAME_SUBTITLE,
                 bg=self.card, fg=MUTED, font=(FONT, 9),
                 anchor="w").pack(anchor="w", pady=(3, 0))

        tk.Frame(content, bg=BORDER, height=1).pack(fill="x", pady=(12, 10))
        tk.Label(content,
                 text=INVALID_USERNAME_GUIDANCE,
                 bg=self.card, fg=MUTED, font=(FONT, 9), anchor="w",
                 justify="left", wraplength=310).pack(fill="x", pady=(0, 12))

        def close() -> None:
            # Close the dialog and refocus the username field.
            dialog.destroy()
            self.username_entry.focus_set()
            self.username_entry.selection_range(0, tk.END)

        button = RoundedButton(content, text=INVALID_USERNAME_DISMISS_TEXT, command=close,
                               bg=self.card, kind="green", width=90, height=34)
        button.pack(anchor="e")
        dialog.bind("<Escape>", lambda event: close())
        dialog.bind("<Return>", lambda event: close())
        dialog.protocol("WM_DELETE_WINDOW", close)
        self._center_dialog(dialog)
        button.focus_set()

    def _new_dialog(self, title: str, heading: str, message: str,
                    heading_color: str) -> tuple[tk.Toplevel, tk.Frame]:
        # Build the modal window, heading and message that both dialogs share.
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=CARD)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        card = RoundedFrame(dialog, fill=CARD, outline=CARD, bg=CARD,
                            radius=18, pad=(24, 20), width=390, height=220)
        card.pack(fill="both", expand=True)

        tk.Label(card.inner, text=heading, bg=self.card, fg=heading_color,
                 font=(FONT, 15, "bold"), justify="center",
                 anchor="center").pack(fill="x", pady=(30, 0))
        tk.Label(card.inner, text=message, bg=self.card, fg=MUTED,
                 font=(FONT, 10), wraplength=330, justify="center",
                 anchor="center").pack(fill="x", pady=(8, 14))
        return dialog, card.inner

    def _center_dialog(self, dialog: tk.Toplevel) -> None:
        # Place a dialog in the middle of the main window.
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")

    def _confirm_dialog(self, *, title: str, heading: str, message: str,
                        confirm_text: str, confirm_kind: str = "accent") -> bool:
        # Modal Cancel/confirm box; returns True only if confirmed.
        result = {"confirmed": False}
        dialog, content = self._new_dialog(title, heading, message, TEXT)

        def confirm() -> None:
            # Record confirmation and close the dialog.
            result["confirmed"] = True
            dialog.destroy()

        def cancel() -> None:
            # Close the dialog without confirming.
            dialog.destroy()

        buttons = tk.Frame(content, bg=self.card)
        buttons.pack(fill="x", pady=(10, 0))
        RoundedButton(buttons, text="Cancel", command=cancel, bg=self.card,
                      kind="ghost", width=120, height=38).pack(side="left", expand=True)
        RoundedButton(buttons, text=confirm_text, command=confirm, bg=self.card,
                      kind=confirm_kind, width=120, height=38).pack(
                          side="right", expand=True, padx=(10, 0))

        dialog.protocol("WM_DELETE_WINDOW", cancel)
        dialog.bind("<Escape>", lambda event: cancel())
        self._center_dialog(dialog)
        dialog.focus_set()
        dialog.wait_window()
        return result["confirmed"]

    def _notice_dialog(self, *, title: str, heading: str, message: str) -> None:
        # single-button message box
        dialog, content = self._new_dialog(title, heading, message, ACCENT)

        RoundedButton(content, text="OK", command=dialog.destroy, bg=self.card,
                      kind="green", width=120, height=38).pack(pady=(10, 0))

        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.bind("<Return>", lambda event: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

        self._center_dialog(dialog)
