"""OpenStudy Planner: a small, open-source toolkit for high school study support.

The package currently contains two independent parts, both built only on the
Python standard library:

* ``linear_equations``: an exact solver for equations of the form ``a*x + b = 0``.
* ``study_sessions``, ``storage`` and ``cli``: study tasks that can be paused and
  resumed, saved to a local JSON file, and used from the terminal.

This file is intentionally almost empty. Submodules are NOT imported here so that
running one of them with ``python -m`` does not import it twice (Python warns
about that), and so that importing the package stays cheap.
"""

__version__ = "0.1.0"
