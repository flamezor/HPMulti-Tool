"""Entry point for the PyInstaller build (the package's __main__ uses relative imports)."""

import sys

from hpmultitool.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
