"""Start the chat server."""

# A small wrapper so you can start the server with 'python server.py'.
# The real code lives in the iskonnect package; this file just calls its main() function.
from iskonnect.server.__main__ import main

# Run main() only when this file is executed directly, not when it is imported.
if __name__ == "__main__":
    main()
