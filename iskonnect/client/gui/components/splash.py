# Splash screen and window icon.

from __future__ import annotations

import tkinter as tk

from ..resources.paths import LOGO_PATH
from ..resources.pillow import Image, ImageTk

def show_splashscreen(root, ms=2000):
    # Show the logo in a borderless window for `ms` milliseconds.
    if Image is None or not LOGO_PATH.exists():
        return

    img = Image.open(LOGO_PATH).convert("RGBA").resize((250, 250))
    photo = ImageTk.PhotoImage(img)

    splash = tk.Toplevel(root)
    splash.overrideredirect(True)

    bg = "#010101"
    splash.configure(bg=bg)
    splash.wm_attributes("-transparentcolor", bg)

    label = tk.Label(splash, image=photo, bg=bg, bd=0)
    setattr(label, "image", photo)
    label.pack()

    x = (splash.winfo_screenwidth() - img.width) // 2
    y = (splash.winfo_screenheight() - img.height) // 2

    splash.geometry(f"{img.width}x{img.height}+{x}+{y}")
    splash.after(ms, splash.destroy)

def set_window_icon(root: tk.Tk) -> None:
    # Use the logo as the window icon.
    if Image is None or not LOGO_PATH.exists():
        return
    icon = ImageTk.PhotoImage(Image.open(LOGO_PATH).resize((64, 64)))
    root.tk.call("wm", "iconphoto", str(root), "-default", icon)
    setattr(root, "icon", icon)
