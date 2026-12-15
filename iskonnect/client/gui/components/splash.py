"""Splash screen and window icon."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for the windows used here.
import tkinter as tk

# LOGO_PATH is the location of the logo image on disk.
from ..resources.paths import LOGO_PATH
# Image and ImageTk come from Pillow. They are None or missing when Pillow is not installed.
from ..resources.pillow import Image, ImageTk


# Show the logo for 'ms' milliseconds (2000 = 2 seconds), then close it.
def show_splashscreen(root, ms=2000):
    """Show the logo in a borderless window for `ms` milliseconds."""
    # Skip the splash screen if Pillow is missing or the logo file is not there.
    if Image is None or not LOGO_PATH.exists():
        return
# Open the logo, make sure it has a transparency channel (RGBA), and resize it to 250 x 250 pixels.

    img = Image.open(LOGO_PATH).convert("RGBA").resize((250, 250))
    # Convert the picture into a format that Tk can display.
    photo = ImageTk.PhotoImage(img)

    # Toplevel is a new window that belongs to the main one.
    splash = tk.Toplevel(root)
    # no title bar or borders
    # Hide the title bar and window border so the logo looks like a floating image.
    splash.overrideredirect(True)

    # A special background colour that will be made invisible.
    bg = "#010101"
    splash.configure(bg=bg)
    # makes the background see-through (Windows only)
    # Windows can make one colour see-through. Other systems simply show the colour.
    splash.wm_attributes("-transparentcolor", bg)

    # Put the image inside a label, which is the widget that shows pictures.
    label = tk.Label(splash, image=photo, bg=bg, bd=0)
    # Keep a reference to the photo. Tk deletes images that nothing points to any more.
    setattr(label, "image", photo)
    # pack() places the label inside the window.
    label.pack()

    # Work out where the centre of the screen is, so the splash appears in the middle.
    x = (splash.winfo_screenwidth() - img.width) // 2
    y = (splash.winfo_screenheight() - img.height) // 2

    # geometry sets the window size and position in the form WIDTHxHEIGHT+X+Y.
    splash.geometry(f"{img.width}x{img.height}+{x}+{y}")
    # close the splash automatically
    # after(ms, function) runs splash.destroy after 'ms' milliseconds.
    splash.after(ms, splash.destroy)


# Set the small icon that appears in the title bar and taskbar.
def set_window_icon(root: tk.Tk) -> None:
    """Use the logo as the window icon."""
    # Same checks as the splash: skip if Pillow or the logo is missing.
    if Image is None or not LOGO_PATH.exists():
        return
    # Resize the logo to a 64 x 64 icon.
    icon = ImageTk.PhotoImage(Image.open(LOGO_PATH).resize((64, 64)))
    # Tell Tk to use the picture as this window's icon.
    root.tk.call("wm", "iconphoto", str(root), "-default", icon)
    # Keep a reference so the icon image is not removed from memory.
    setattr(root, "icon", icon)
