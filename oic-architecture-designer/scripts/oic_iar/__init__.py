"""OIC IAR extraction engine (standard library only)."""
import sys as _sys

__version__ = "0.1.0-beta"
# Console robustness: when output is piped or redirected, always emit UTF-8 (so tools, tests and CI behave identically on
# every platform); on an interactive terminal keep its encoding but never crash on a character it cannot show.
for _s in (_sys.stdout, _sys.stderr):
    try:
        if _s.isatty():
            _s.reconfigure(errors="backslashreplace")
        else:
            _s.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
