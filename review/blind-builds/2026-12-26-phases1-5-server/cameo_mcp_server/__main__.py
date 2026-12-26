import os
import sys

from . import config


def run():
    try:
        settings = config.load(os.environ)
    except config.ConfigError as error:
        print("cameo_mcp_server: %s" % error, file=sys.stderr)
        return 2
    from .server import main
    return main(settings)


if __name__ == "__main__":
    sys.exit(run())
