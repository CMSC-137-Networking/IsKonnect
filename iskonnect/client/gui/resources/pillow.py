# Pillow is optional: every name here is None when it is not installed.

try:
    from PIL import Image, ImageDraw, ImageOps, ImageTk
except ModuleNotFoundError as error:
    if error.name != "PIL":
        raise
    Image = ImageDraw = ImageOps = ImageTk = None
