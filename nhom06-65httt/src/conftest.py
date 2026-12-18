"""Dam bao thu muc goc nhom06-65httt va src nam trong sys.path khi chay pytest tu bat ky thu muc nao."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent

for path_str in (str(PROJECT_ROOT), str(SRC_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)
