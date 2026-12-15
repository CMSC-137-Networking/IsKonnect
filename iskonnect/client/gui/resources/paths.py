"""Where the image files live."""

# pathlib is the modern way to work with file paths. It works on Windows and macOS too.
from pathlib import Path

# __file__ is this file's path. resolve() makes it absolute; parents[4] walks up 4 folders
# (resources -> gui -> client -> iskonnect -> project root), then we add 'images'.
IMAGE_DIR = Path(__file__).resolve().parents[4] / "images"
# The logo is one file inside the images folder.
LOGO_PATH = IMAGE_DIR / "IsKonnect.png"
