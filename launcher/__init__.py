"""Apotheosis desktop launcher (PyQt6 + PyQt-Fluent-Widgets).

Run it with ``runtime\\python\\pythonw.exe -X utf8 -m launcher`` or simply
double-click ``launch-gui.cmd`` in the project root.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_LIBS = PROJECT_ROOT / "launcher_libs"


def bootstrap_fluent_widgets() -> None:
    """Make the project-local Qt/Fluent libraries importable.

    They live in ``launcher_libs`` (installed with ``--target``) so the
    bundled Python runtime stays managed and the whole folder remains
    portable.  ``pywin32`` also needs its two library directories on
    ``sys.path`` when installed this way.
    """

    candidates = [
        LAUNCHER_LIBS,
        LAUNCHER_LIBS / "win32",
        LAUNCHER_LIBS / "win32" / "lib",
    ]
    for candidate in reversed(candidates):
        if candidate.is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
    if os.name == "nt" and (LAUNCHER_LIBS / "win32" / "lib").is_dir():
        try:
            import pywin32_bootstrap  # noqa: F401
        except Exception:
            pass


bootstrap_fluent_widgets()
