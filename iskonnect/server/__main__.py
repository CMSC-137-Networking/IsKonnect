"""Command line entry point: python -m iskonnect.server"""

# Starts and configures the IsKonnect server.
# Processes command-line arguments, sets up logging,
# creates a server instance, and handles startup errors and interruptions.

from __future__ import annotations
import argparse
import logging
import sys

from ..protocol import DEFAULT_PORT
from .core import ChatServer
from .utils import lan_address


log = logging.getLogger("iskonnect")

def main() -> None:
    """Parse --host and --port, set up logging and run the server until Ctrl+C."""
    
    # argparse builds the command-line options: python -m iskonnect.server --host ... --port ...
    parser = argparse.ArgumentParser(description="IsKonnect chat server")
    parser.add_argument("--host", default="0.0.0.0", help="address to bind (default: all)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    
    # Read the options the user typed. Anything missing gets its default value.
    args = parser.parse_args()

    # Print log messages with time, level and text
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")

    # Initialize the server using the specified host and port.
    try:
        server = ChatServer(args.host, args.port)

        # Display the LAN IP address when bound to all network interfaces.
        shown_host = lan_address() if args.host == "0.0.0.0" else args.host
        log.info("Clients connect to %s:%d", shown_host, server.port)
   
    except OSError as error:
        # Handle startup failures such as an already occupied port.
        log.error("Cannot start server on %s:%d: %s", args.host, args.port, error)
        sys.exit(1)

    # Continuously accept and handle incoming client connections.
    try:
        server.serve_forever()
   
    except KeyboardInterrupt:
        # Handle server interruption through Ctrl+C.
        log.info("Shutting down")


# Run main() when this module is executed as the entry point.
if __name__ == "__main__":
    main()
