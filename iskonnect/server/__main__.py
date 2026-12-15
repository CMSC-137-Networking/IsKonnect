"""Command line entry point: python -m iskonnect.server"""

from __future__ import annotations

# Standard library modules: argparse reads command-line options, logging prints messages,
# and sys lets us exit with an error code.
import argparse
import logging
import sys

# DEFAULT_PORT is the shared default port (5050), imported from the protocol module.
from ..protocol import DEFAULT_PORT
# ChatServer is the main server class (in core.py).
from .core import ChatServer
# lan_address() finds this computer's network address so we can show it.
from .utils import lan_address

# The same logger name used by the other server modules.
log = logging.getLogger("iskonnect")


# This is the function that runs when you start the server from the command line.
def main() -> None:
    """Parse --host and --port, set up logging and run the server until Ctrl+C."""
    # argparse builds the command-line options: python -m iskonnect.server --host ... --port ...
    parser = argparse.ArgumentParser(description="IsKonnect chat server")
    parser.add_argument("--host", default="0.0.0.0", help="address to bind (default: all)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    # Read the options the user typed. Anything missing gets its default value.
    args = parser.parse_args()

    # Print log messages with time, level and text, for example: 10:02:14 INFO Listening on ...
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")
    # Errors while starting (for example, the port is already in use) are handled below.
    try:
        server = ChatServer(args.host, args.port)
        # Show the address other people should use. 0.0.0.0 means 'all network interfaces', which
        # is not an address clients can type, so we show the LAN address instead.
        shown_host = lan_address() if args.host == "0.0.0.0" else args.host
        log.info("Clients connect to %s:%d", shown_host, server.port)
    # OSError covers failures such as 'port already in use' or 'permission denied'.
    except OSError as error:
        log.error("Cannot start server on %s:%d: %s", args.host, args.port, error)
        # Exit with status 1, which tells the operating system that the program failed.
        sys.exit(1)
    # Starting worked, so run the server. This only returns after shutdown.
    try:
        server.serve_forever()
    # Ctrl+C raises KeyboardInterrupt. We catch it so the program exits cleanly with a message.
    except KeyboardInterrupt:
        log.info("Shutting down")


# This check means: run main() only when this file is started directly, not when it is imported.
if __name__ == "__main__":
    main()
