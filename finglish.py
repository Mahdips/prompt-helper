#!/usr/bin/env python3
"""Backwards-compatible launcher — starts Prompt Helper (formerly Finglish Helper)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from prompt_helper import main  # noqa: E402
from promptly_core import *  # noqa: F401, F403


if __name__ == "__main__":
    raise SystemExit(main())
