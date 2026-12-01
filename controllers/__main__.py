"""``PYTHONPATH=control python3 -m controllers <command> [args]``."""

import sys

from controllers.router import main

if __name__ == "__main__":
    sys.exit(main())
