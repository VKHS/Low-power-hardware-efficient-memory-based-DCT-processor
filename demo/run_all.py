#!/usr/bin/env python3
"""All demos one after the other; exit code 0 when no check fails (demos without their tools are skipped)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
bad = 0
for p in sorted(HERE.glob("0*.py")):
    print(f"\n=== {p.name}", flush=True)
    code = subprocess.run([sys.executable, str(p)]).returncode
    bad += code not in (0, 77)
print("\nall demos passed" if not bad else f"\n{bad} demos failed")
sys.exit(1 if bad else 0)
