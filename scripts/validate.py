#!/usr/bin/env python3
"""Run the repository's stdlib-only syntax and unit-test validation."""

from __future__ import annotations

import compileall
import sys
import unittest
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    if not compileall.compile_dir(root / "scripts", quiet=1):
        return 1

    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
