"""PyInstaller entry point for the standalone ``agy-notify`` binary."""

import sys

from agy_notify.cli import main

if __name__ == "__main__":
    sys.exit(main())
