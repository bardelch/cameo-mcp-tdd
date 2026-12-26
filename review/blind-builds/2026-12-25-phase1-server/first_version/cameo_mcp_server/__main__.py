"""Start the server: python3 -S -m cameo_mcp_server (Windows: py -S -m cameo_mcp_server)."""
import os
import sys

from . import config
from .plugin import Plugin
from .server import Server
from .tools import Bridge


def main():
    try:
        settings = config.load()
    except config.ConfigError as error:
        print(f"cameo_mcp_server: {error}", file=sys.stderr)
        return 2
    # Binary streams: Windows text mode would turn \n into \r\n and may not use UTF-8.
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    sys.stdout = sys.stderr  # a stray print can never corrupt the protocol
    Server(Bridge(Plugin(settings.port), settings), stdin, stdout).run()
    # A plugin request may still be running on the worker thread; do not wait for it.
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
