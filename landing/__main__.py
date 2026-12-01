# SPDX-License-Identifier: Unlicense
"""Build the site: python -m landing --out _site."""

import sys

from landing.build import main

sys.exit(main())
