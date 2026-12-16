"""Entry point for ``python3 -m openstudy``.

Python runs this file when the package itself is executed with ``-m``. All the
real work happens in ``cli.main``; this file only hands the process exit code
back to the operating system.
"""

import sys

from .cli import main

# ``main`` returns an integer (0 = success, 1 = could not complete, 2 = bad usage).
sys.exit(main())
