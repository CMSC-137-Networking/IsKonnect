"""Pillow is optional: every name here is None when it is not installed."""

# Try to import Pillow (PIL). Pillow is an extra library, so the app must still run without it.
try:
    # Pillow gives: Image (open/convert pictures), ImageDraw (draw shapes), ImageOps (crop and fit),
    # and ImageTk (show pictures in Tk windows).
    from PIL import Image, ImageDraw, ImageOps, ImageTk
# If the import fails, the error is caught below.
except ModuleNotFoundError as error:
    # Only handle the error if it is 'PIL is missing'. Any other import problem should still crash,
    # so that real bugs are not hidden.
    if error.name != "PIL":
        raise
    # Pillow is missing. Set every name to None so other code can check 'if Image is None'.
    Image = ImageDraw = ImageOps = ImageTk = None
