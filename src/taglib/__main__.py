"""Allow running the tag printer with ``python -m taglib``."""

import sys

from taglib.cli import main

if __name__ == "__main__":
    sys.exit(main())
