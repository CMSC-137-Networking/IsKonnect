"""Server side of IsKonnect."""

# Importing ChatServer here lets other code write 'from iskonnect.server import ChatServer'.
from .core import ChatServer

# __all__ lists the names that 'from iskonnect.server import *' should provide.
__all__ = ["ChatServer"]
