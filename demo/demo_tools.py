"""Shared by the demos: paths, checks, pictures."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo" / "out"
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]


def check(what: str, ok: bool) -> None:
    """Every demo ends with checks, so it is a test as well."""
    print(f"  {'ok  ' if ok else 'FAIL'}  {what}")
    if not ok:
        raise SystemExit(1)


def skip(why: str) -> None:
    print(f"skipped: {why}")
    raise SystemExit(77)


def save(name: str, image) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    image.save(OUT / name)
    print(f"wrote demo/out/{name}")
