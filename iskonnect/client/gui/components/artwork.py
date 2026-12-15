"""Room banner images."""

# Lets type hints work on older Python versions.
from __future__ import annotations

# tkinter for the canvas (drawing area) and the basic image type.
import tkinter as tk

# Pillow pieces: Image (open/convert pictures), ImageDraw (draw shapes onto them),
# ImageOps (crop/fit tools), ImageTk (convert to a Tk-friendly format).
from ..resources.pillow import Image, ImageDraw, ImageOps, ImageTk


# A Canvas is a drawing area. This class is a canvas that can show a room banner.
class RoomBanner(tk.Canvas):
    # Python would throw the picture away if nothing kept a reference to it, so we keep it here.
    """Canvas that keeps a reference to its image so Tk does not discard it."""
    # The type hint says the reference is either a Pillow photo or a basic Tk photo.
    image_ref: ImageTk.PhotoImage | tk.PhotoImage


# Draw 'image' onto 'canvas' so it fits a width x height box with rounded top corners.
def draw_room_image(canvas: RoomBanner, image: Image.Image | tk.PhotoImage | None,
                    width: int, height: int, corner_radius: int) -> None:
    """Fit a room image to the banner and round its top corners (basic scaling without Pillow)."""
    # Nothing to draw if there is no image or the box has no size.
    if image is None or width < 1 or height < 1:
        # Stop early in those cases.
        return
    # fallback when Pillow is not installed
    # Without Pillow we only have tkinter's own PhotoImage, which can only be scaled by whole numbers.
    if isinstance(image, tk.PhotoImage):
        # Tk supports integer scaling. Center the image and let the canvas crop it.
        # Work out the largest whole-number shrink factor that still makes the image fit the box.
        scale = max(1, min(image.width() // width, image.height() // height))
        # subsample() shrinks the picture by that factor. Keep a reference to it.
        canvas.image_ref = image.subsample(scale)
        # Clear the canvas before drawing the new picture.
        canvas.delete("all")
        # Draw the image centred in the canvas.
        canvas.create_image(width // 2, height // 2, image=canvas.image_ref)
        return
    # With Pillow we can do better: crop and scale the picture to fill the box exactly.
    # crop and scale to exactly fill the banner
    fitted_image = ImageOps.fit(
        # LANCZOS is a high-quality resize method, so the picture stays sharp.
        image, (width, height), method=Image.Resampling.LANCZOS)
    # Work out how big the rounded corners can be without going outside the box.
    radius = min(corner_radius, (width - 1) // 2, (height - 1) // 2)
    # an alpha mask rounds only the top corners
    # Only add corners if the radius is larger than zero.
    if radius > 0:
        # Make a black-and-white mask: white where the picture should show, black where it should not.
        mask = Image.new("L", (width, height), 0)
        # Prepare to draw shapes on the mask.
        mask_draw = ImageDraw.Draw(mask)
        # Draw a white rectangle with rounded corners on the mask.
        mask_draw.rounded_rectangle(
            (0, 0, width - 1, height - 1), radius=radius, fill=255)
        # Fill the bottom part with plain white, so only the top corners are rounded.
        mask_draw.rectangle((0, radius, width - 1, height - 1), fill=255)
        # Use the mask as the picture's transparency. Pixels that are black become see-through.
        fitted_image.putalpha(mask)
    # Convert the Pillow image into a Tk photo for the canvas. 'master' says which window owns it.
    photo = ImageTk.PhotoImage(fitted_image, master=canvas)
    # Clear the canvas, then draw the picture at its top-left corner.
    canvas.delete("all")
    canvas.create_image(0, 0, image=photo, anchor="nw")
    # Keep the reference so the picture is not thrown away.
    canvas.image_ref = photo
