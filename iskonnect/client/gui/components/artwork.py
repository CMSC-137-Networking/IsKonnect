# Room banner images.

from __future__ import annotations

import tkinter as tk

from ..resources.pillow import Image, ImageDraw, ImageOps, ImageTk

class RoomBanner(tk.Canvas):
    # Canvas that keeps a reference to its image so Tk does not discard it.
    image_ref: ImageTk.PhotoImage | tk.PhotoImage

def draw_room_image(canvas: RoomBanner, image: Image.Image | tk.PhotoImage | None,
                    width: int, height: int, corner_radius: int) -> None:
    # Fit a room image to the banner and round its top corners (basic scaling without Pillow).
    if image is None or width < 1 or height < 1:
        return
    if isinstance(image, tk.PhotoImage):
        scale = max(1, min(image.width() // width, image.height() // height))
        canvas.image_ref = image.subsample(scale)
        canvas.delete("all")
        canvas.create_image(width // 2, height // 2, image=canvas.image_ref)
        return
    fitted_image = ImageOps.fit(
        image, (width, height), method=Image.Resampling.LANCZOS)
    radius = min(corner_radius, (width - 1) // 2, (height - 1) // 2)
    if radius > 0:
        mask = Image.new("L", (width, height), 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle(
            (0, 0, width - 1, height - 1), radius=radius, fill=255)
        mask_draw.rectangle((0, radius, width - 1, height - 1), fill=255)
        fitted_image.putalpha(mask)
    photo = ImageTk.PhotoImage(fitted_image, master=canvas)
    canvas.delete("all")
    canvas.create_image(0, 0, image=photo, anchor="nw")
    canvas.image_ref = photo
