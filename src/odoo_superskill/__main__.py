"""Allow ``python -m odoo_superskill``."""

import sys

from odoo_superskill.cli import main

if __name__ == "__main__":
    sys.exit(main())
