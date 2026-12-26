"""Follow every word through the memory-based processor: where it lies, what it is worth, what it is made of.

``follow(blocks)`` runs the cycle-accurate model :class:`dct8.machine.DCT8Machine` and moves one tag
per memory word beside it.  A tag names the word that the cell holds, with the names of the flow graph
(x0, L0, LL0, Sp, A3, Y0 ...).  A word knows its value, its cell, the clocks from which and up to which
it lies there, the operation that made it, and its *recipe*: the eight weights with which the samples
of the block enter it.  The recipe of a sample is a single one; the recipe of Y(k) is the cosine k of
the DCT, with the rotation constants of the processor.

In every clock each tag is compared with the register of the model, so pictures and tables drawn from
a trace show memory contents and not a sketch of them.

Clocks: x(n) of block 0 is at the input in clock n.  A cell holds a word from clock ``born`` up to and
including clock ``used``, in which it is read.  Y(k) leaves the output register in clock 16 + k.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import cordic2, flowgraph as fg, schedule
from .machine import DCT8Machine
from .processor import Config, align_input, dct8_fixed_nodes

P = schedule.PERIOD
LATENCY = 16                        # clock of Y0 at the output, counted from x0
#: every memory word of the processor in the order of the pictures
CELLS = tuple((b, i) for b, n in (("IB", 1), ("BM", 8), ("MM", 5), ("OB", 5)) for i in range(n))
UNITS = ("BF0", "BF1", "MR")


@dataclass(eq=False)
class Word:
    name: str
    block: int
    raw: int                        # register content, W bits
    recipe: np.ndarray              # weights of x0 ... x7
    op: str                         # operation that makes it, "" for a sample
    parents: tuple                  # names of its operands
    cell: tuple | None              # (memory, address); None for x1, x3, x5, x7, which go straight to BF0
    born: int                       # first clock in its cell (samples: the clock at the input)
    used: int                       # clock in which it is read
    reader: str                     # operation that reads it, "out" for a coefficient

    @property
    def key(self) -> tuple:
        return self.block, self.name


@dataclass(frozen=True)
class Job:
    """One operation of one block on one unit."""
    op: str
    block: int
    clock: int                      # operands are read in this clock
    unit: str                       # BF0, BF1 or MR (the CORDIC unit)
    ins: tuple
    outs: tuple
    stage: int                      # butterfly stage 1 ... 3
    k: int                          # rotation by k pi/16, 0 for a butterfly


@dataclass
class Trace:
    cfg: Config
    words: dict                     # (block, name) -> Word
    jobs: list                      # every Job in the order of the clocks
    cells: list                     # per clock: cell -> Word or None
    outputs: list                   # per clock: Word at the output register or None
    clocks: int

    def word(self, block: int, name: str) -> Word:
        return self.words[block, name]

    def real(self, w: Word) -> float:
        """Value in units of the input samples."""
        shift = self.cfg.f_in - sum(self.cfg.ss[:stage_of(w.name)])
        return w.raw / 2.0 ** shift


def stage_of(name: str) -> int:
    """Butterfly stages that a word has passed (0 for a sample, 3 from stage 3 on)."""
    if name.startswith("x"):
        return 0
    op = fg.OP_BY_NAME[fg.PRODUCER[name]]
    return op.param if op.unit == "BF" else 3


def recipes(cfg: Config = Config()) -> dict:
    """Name -> weights of the eight samples in units of the input, without rounding."""
    r = {f"x{n}": np.eye(8)[n] for n in range(8)}
    for op in fg.OPS:
        a, b = r[op.ins[0]], r[op.ins[1]]
        if op.unit == "BF":
            r[op.outs[0]], r[op.outs[1]] = a + b, a - b
        else:
            c = cordic2.coefficient(op.param, cfg.mr_mode)
            r[op.outs[0]], r[op.outs[1]] = c.real * a - c.imag * b, c.imag * a + c.real * b
    return r


def follow(blocks, cfg: Config = Config(), sch: schedule.Schedule | None = None) -> Trace:
    """Stream the blocks back to back, zeros follow; ends when the last coefficient has left."""
    sch = sch or schedule.build()
    n_blocks = len(blocks)
    clocks = LATENCY + P * n_blocks
    rec = recipes(cfg)
    words: dict = {}
    jobs: list = []
    for b, x in enumerate(blocks):
        node = dct8_fixed_nodes(x, cfg)
        t0 = P * b
        for n in range(8):
            name = f"x{n}"
            v = sch.values.get(name)
            words[b, name] = Word(name, b, align_input(int(x[n]), cfg), rec[name], "", (), (v.bank, v.reg) if v else None,
                                  t0 + n, t0 + sch.times[fg.CONSUMER[name]], fg.CONSUMER[name])
        for op in fg.OPS:
            t = t0 + sch.times[op.name]
            unit = f"BF{sch.units[op.name]}" if op.unit == "BF" else "MR"
            jobs.append(Job(op.name, b, t, unit, op.ins, op.outs, op.param if op.unit == "BF" else 0, op.param if op.unit == "MR" else 0))
            for name in op.outs:
                v = sch.values[name]
                words[b, name] = Word(name, b, int(node[name]), rec[name], op.name, op.ins, (v.bank, v.reg), t0 + v.avail, t0 + v.last,
                                      fg.CONSUMER.get(name, "out"))
    jobs.sort(key=lambda j: (j.clock, UNITS.index(j.unit)))

    held: list = [dict.fromkeys(CELLS) for _ in range(clocks + 1)]
    for w in words.values():
        if w.cell is None:
            continue
        for t in range(w.born + (w.op == ""), w.used + 1):      # a sample lies in its cell from the next clock on
            if t <= clocks:
                assert held[t][w.cell] is None, f"clock {t}: {w.cell} would hold two words"
                held[t][w.cell] = w

    m = DCT8Machine(cfg, sch)
    outs: list = []
    seq = [int(v) for x in blocks for v in x]
    for t in range(clocks + 1):
        for (bank, i), w in held[t].items():
            if w is not None and m.mem[bank][i] != w.raw:
                raise AssertionError(f"clock {t}: {bank}[{i}] holds {m.mem[bank][i]}, the trace says {w.name} = {w.raw}")
        w = None
        if m.dout_valid and t >= LATENCY:
            w = words[(t - LATENCY) // P, f"Y{m.dout_index}"]
            if m.dout != w.raw or m.dout_index != (t - LATENCY) % P:
                raise AssertionError(f"clock {t}: the output is Y{m.dout_index} = {m.dout}, the trace says {w.name} = {w.raw}")
        elif LATENCY <= t < clocks:
            raise AssertionError(f"clock {t}: no output")
        outs.append(w)
        m.step(int(t < P * n_blocks), seq[t] if t < len(seq) else 0)
    return Trace(cfg, words, jobs, held, outs, clocks)
