"""Shared helpers of the experiments: paths, tools, result files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments" / "results"
BUILD = ROOT / "build" / "experiments"
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))


def args(doc: str, extra=None) -> argparse.Namespace:
    """--quick runs a short version and leaves the committed results alone."""
    ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="short run; nothing is written")
    ap.add_argument("--fresh", action="store_true", help="compute every row again (synthesis, place_route)")
    if extra:
        extra(ap)
    return ap.parse_args()


def need(*tools) -> None:
    """Exit with status 77 (skipped) when a tool is missing."""
    missing = [t for t in tools if shutil.which(str(t)) is None]
    if missing:
        print("skipped: not installed: " + ", ".join(missing))
        sys.exit(77)


def run(cmd, check=True, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if check and r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        raise SystemExit(f"failed: {' '.join(str(c) for c in cmd)[:300]}")
    return r


def rtl() -> list[Path]:
    return sorted((ROOT / "rtl").glob("*.v"))


def rtl_digest() -> str:
    """Digest of rtl/*.v: every result that depends on the RTL records it."""
    h = hashlib.sha256()
    for p in rtl():
        h.update(f"{p.name}:{hashlib.sha256(p.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()


def yosys_share() -> Path:
    """Directory with the cell models that come with Yosys."""
    exe = Path(shutil.which("yosys")).resolve()
    for p in (exe.parents[1] / "share" / "yosys", Path("/usr/share/yosys"), Path("/usr/local/share/yosys")):
        if (p / "xilinx" / "cells_sim.v").exists():
            return p
    raise SystemExit("cell models of Yosys not found")


def versions(*tools) -> dict:
    """Version strings of the tools that produced a result."""
    ask = {"yosys": ["yosys", "-V"], "verilator": ["verilator", "--version"], "iverilog": ["iverilog", "-V"],
           "nextpnr-himbaechel": ["nextpnr-himbaechel", "--version"]}
    out = {}
    for t in tools:
        exe = os.environ.get(t.upper().replace("-", "_"), ask[t][0])          # e.g. NEXTPNR_HIMBAECHEL
        r = subprocess.run([exe] + ask[t][1:], capture_output=True, text=True)
        line = (r.stdout + r.stderr).strip().splitlines()[0]
        out[t] = re.sub(r"\s+", " ", line)[:120]
    return out


class Rows(list):
    """Result rows that survive an interruption.  Rows of an earlier run are taken over when the RTL
    and the tools are the same, so a second run computes only what is missing (not with --fresh)."""

    def __init__(self, a, name: str, key: tuple, tools: dict):
        super().__init__()
        self.key, self.head = key, {"rtl_sha256": rtl_digest(), "tools": tools}
        self.part = None if a.quick else BUILD / f"{name}.part.json"
        self.old = {}
        for p in () if a.quick or a.fresh else (RESULTS / f"{name}.json", self.part):
            d = json.loads(p.read_text()) if p.exists() else {}
            if all(d.get(k) == v for k, v in self.head.items()):
                self.old.update({tuple(r.get(k) for k in key): r for r in d["rows"]})

    def known(self, *key) -> bool:
        """Takes the row over if an earlier run has it."""
        if key not in self.old:
            return False
        super().append(self.old[key])
        return True

    def append(self, row: dict) -> None:
        super().append(row)
        if self.part:
            self.part.parent.mkdir(parents=True, exist_ok=True)
            self.part.write_text(json.dumps({**self.head, "rows": [*self.old.values(), *self]}))


def write(a, name: str, data: dict, rtl_dependent: bool = True) -> None:
    """results/<name>.json (not in --quick runs)."""
    if a.quick:
        return
    head = {"experiment": name, "command": f"python3 experiments/{name}.py"}
    if rtl_dependent:
        head["rtl_sha256"] = rtl_digest()
    RESULTS.mkdir(parents=True, exist_ok=True)
    p = RESULTS / f"{name}.json"
    p.write_text(json.dumps({**head, **data}, indent=1) + "\n")
    (BUILD / f"{name}.part.json").unlink(missing_ok=True)
    print(f"wrote {p.relative_to(ROOT)}")


def verilate(top: str, sources, harness: str, params: dict, defines=(), build: Path = BUILD) -> Path:
    """Build a Verilator simulation of ``top`` with sim/verilator/<harness> and return the executable."""
    need("verilator", os.environ.get("CXX", "g++"))
    out = build / "_".join([top] + [f"{k}{v}" for k, v in params.items()])
    out.mkdir(parents=True, exist_ok=True)
    exe = out / "sim"
    run(["verilator", "--cc", "--exe", "--build", "-O3", "-Wno-fatal", "-Wno-WIDTH", "--x-assign", "fast", "--x-initial", "fast", "--noassert", "--top-module", top, "--Mdir", out,
         "-o", exe, "-CFLAGS", " ".join(["-O3", "-march=native"] + [f"-D{d}" for d in defines]), *[f"-G{k}={v}" for k, v in params.items()], f"-I{ROOT / 'rtl'}", *sources,
         ROOT / "sim" / "verilator" / harness])
    return exe
