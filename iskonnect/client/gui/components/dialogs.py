"""Confirmation and notice pop-ups."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter, for the pop-up windows and labels.
import tkinter as tk
from typing import Protocol

# Theme colours and fonts used by the dialogs.
from ..resources.theme import (
    ACCENT,
    ACCENT_TEXT,
    BORDER,
    CARD,
    FONT,
    MUTED,
    TEXT,
)
# Rounded button and card-shaped frame, defined in widgets.py.
from .widgets import RoundedButton, RoundedFrame


INVALID_USERNAME_TITLE = "Invalid username"
INVALID_USERNAME_SUBTITLE = "Choose a name to continue."
INVALID_USERNAME_GUIDANCE = "Use 3-16 characters: letters, numbers, _, . or -."
INVALID_USERNAME_DISMISS_TEXT = "OK"


class _DialogHost(Protocol):
    root: tk.Tk
    bg: str
    card: str
    username_entry: tk.Entry


# A 'dialog' is a pop-up window that asks a question or shows a message. This mixin
# builds those pop-ups for ChatWindow.
class DialogsMixin(_DialogHost):
    """Mixed into ChatWindow."""

    def _invalid_username_dialog(self) -> None:
        """Explain the username rules and return focus to the username field."""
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

    # Build the parts that every dialog shares: window, card, heading and message text.
    def _new_dialog(self, title: str, heading: str, message: str,
                    heading_color: str) -> tuple[tk.Toplevel, tk.Frame]:
        """Build the modal window, heading and message that both dialogs share."""
        # Toplevel is a new window that belongs to the main one.
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=CARD)
        # A fixed-size dialog. The user cannot resize it.
        dialog.resizable(False, False)
        dialog.transient(self.root)     # stay above the main window
        dialog.grab_set()               # modal: block clicks on the main window
# 'Modal' means the dialog must be answered before the user can use the main window.

        # A rounded white/dark card that holds the text and buttons.
        card = RoundedFrame(dialog, fill=CARD, outline=CARD, bg=CARD,
                            radius=18, pad=(24, 20), width=390, height=220)
        card.pack(fill="both", expand=True)
# The heading is larger and bold, and can have its own colour (for example red for errors).

        tk.Label(card.inner, text=heading, bg=self.card, fg=heading_color,
                 # pady adds space above and below. (30, 0) means 30 pixels above, none below.
                 font=(FONT, 15, "bold"), justify="center",
                 anchor="center").pack(fill="x", pady=(30, 0))
        tk.Label(card.inner, text=message, bg=self.card, fg=MUTED,
                 font=(FONT, 10), wraplength=330, justify="center",
                 # The message is smaller. wraplength makes long text wrap onto several lines.
                 anchor="center").pack(fill="x", pady=(8, 14))
        # Return the window and the inside of the card, so the caller can add buttons to it.
        return dialog, card.inner

    # Place the dialog in the middle of the main window.
    def _center_dialog(self, dialog: tk.Toplevel) -> None:
        """Place a dialog in the middle of the main window."""
        # The window size is not known until it is drawn, so draw it first.
        dialog.update_idletasks()       # compute the real size before reading it
        # Work out the top-left corner so the dialog is centred horizontally.
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        # The same calculation, vertically.
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        # Put the dialog at that position on the screen.
        dialog.geometry(f"+{x}+{y}")

    # Show a Cancel / confirm pop-up. It returns True only if the user confirms.
    def _confirm_dialog(self, *, title: str, heading: str, message: str,
                        confirm_text: str, confirm_kind: str = "accent") -> bool:
        """Modal Cancel/confirm box; returns True only if confirmed."""
        # A dictionary is used so the inner functions can change the result. Plain variables would not
        # be able to be changed from inside them.
        result = {"confirmed": False}
        # Build the window. The heading uses the normal text colour.
        dialog, content = self._new_dialog(title, heading, message, TEXT)

        # Runs if the user clicks the confirm button.
        def confirm() -> None:
            # Record that the user said yes.
            result["confirmed"] = True
            dialog.destroy()

        # Runs if the user clicks Cancel, presses Escape, or closes the window.
        def cancel() -> None:
            dialog.destroy()

        # A frame to hold the two buttons side by side.
        buttons = tk.Frame(content, bg=self.card)
        buttons.pack(fill="x", pady=(10, 0))
        # Cancel is the 'ghost' (outline-only) style so it is less eye-catching.
        RoundedButton(buttons, text="Cancel", command=cancel, bg=self.card,
                      kind="ghost", width=120, height=38).pack(side="left", expand=True)
        # The confirm button uses the colour the caller asked for (for example yellow for 'leave').
        RoundedButton(buttons, text=confirm_text, command=confirm, bg=self.card,
                      kind=confirm_kind, width=120, height=38).pack(
                          side="right", expand=True, padx=(10, 0))

        # Closing the window with its X button counts as Cancel.
        dialog.protocol("WM_DELETE_WINDOW", cancel)
        # Pressing Escape also counts as Cancel.
        dialog.bind("<Escape>", lambda event: cancel())
        # Put the dialog in the middle of the window, then give it keyboard focus.
        self._center_dialog(dialog)
        dialog.focus_set()
        # wait_window() pauses here until the dialog is destroyed. This makes the call work like a function
        # that returns an answer.
        dialog.wait_window()
        # Return whether the user confirmed.
        return result["confirmed"]

    # Shows a message with one OK button. Nothing is returned.
    def _notice_dialog(self, *, title: str, heading: str, message: str) -> None:
        """single-button message box"""
        # Build the window in the 'error/notice' colour (ACCENT).
        dialog, content = self._new_dialog(title, heading, message, ACCENT)

        # One OK button, which just closes the dialog.
        RoundedButton(content, text="OK", command=dialog.destroy, bg=self.card,
                      kind="green", width=120, height=38).pack(pady=(10, 0))

        # Escape, Enter and the window's X button all close the dialog.
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.bind("<Return>", lambda event: dialog.destroy())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

        # Place the dialog in the middle of the window.
        self._center_dialog(dialog)
