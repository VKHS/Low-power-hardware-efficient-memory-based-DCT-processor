"""Moving pictures as plain SVG: a scene is a list of actors with key frames.

``Scene.animated()`` writes one SVG file with SMIL animation (it runs in every browser, also inside
an <img> of a README, needs no script and stays sharp at any size).  ``Scene.still(t)`` writes the
picture of one moment, computed by the same key frames; ``scripts/make_animations.py`` uses it for
previews and to film the scene.

Key frames are tuples ``(time, value)`` or ``(time, value, ease)``; ``ease`` shapes the way *to* that
key: "io" (slow, fast, slow), "o", "i", "lin", or "cut" for a jump.
"""
from __future__ import annotations

from dataclasses import dataclass

EASE = {"lin": (0.0, 0.0, 1.0, 1.0), "io": (0.60, 0.0, 0.30, 1.0), "o": (0.15, 0.70, 0.35, 1.0), "i": (0.60, 0.0, 0.90, 0.45)}


def _bezier(p, x: float) -> float:
    """y of the cubic Bezier curve (0,0) (x1,y1) (x2,y2) (1,1) at x: the timing function of SMIL and CSS."""
    x1, y1, x2, y2 = p
    if p == EASE["lin"] or x <= 0 or x >= 1:
        return min(max(x, 0.0), 1.0)
    lo, hi = 0.0, 1.0
    for _ in range(30):
        s = (lo + hi) / 2
        if 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3 < x:
            lo = s
        else:
            hi = s
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3


def _time(f: float) -> str:
    """Fraction of the duration for keyTimes."""
    return f"{min(max(f, 0), 1):.5f}".rstrip("0").rstrip(".") or "0"


def n(v: float) -> str:
    """Short number for an SVG attribute."""
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Track:
    """Values over time, interpolated between keys."""

    def __init__(self, keys):
        self.keys = []
        for k in sorted(keys, key=lambda k: k[0]):
            t, v = k[0], k[1] if isinstance(k[1], tuple) else (float(k[1]),)
            self.keys.append((float(t), tuple(float(x) for x in v), k[2] if len(k) > 2 else "io"))

    def at(self, t: float) -> tuple:
        ks = self.keys
        if t < ks[0][0]:
            return ks[0][1]
        for a, b in zip(ks, ks[1:]):
            if t < b[0]:
                if b[2] == "cut":
                    return a[1]
                f = _bezier(EASE[b[2]], (t - a[0]) / (b[0] - a[0]))
                return tuple(p + (q - p) * f for p, q in zip(a[1], b[1]))
        return ks[-1][1]

    @property
    def constant(self) -> bool:
        return all(k[1] == self.keys[0][1] for k in self.keys)

    def smil(self, dur: float, sep=" ") -> str:
        """The attributes values, keyTimes, calcMode and keySplines."""
        ks = list(self.keys)
        if ks[0][0] > 0:
            ks.insert(0, (0.0, ks[0][1], "lin"))
        if ks[-1][0] < dur:
            ks.append((dur, ks[-1][1], "lin"))
        ts, vs, sp = [], [], []
        for i, (t, v, e) in enumerate(ks):
            if i and e == "cut":
                ts.append(t)
                vs.append(ks[i - 1][1])
                sp.append(EASE["lin"])
            ts.append(t)
            vs.append(v)
            if i:
                sp.append(EASE["lin" if e == "cut" else e])
        times = ";".join(["0", *(_time(t / dur) for t in ts[1:-1]), "1"])
        vals = ";".join(sep.join(n(x) for x in v) for v in vs)
        if all(s == EASE["lin"] for s in sp):
            return f'values="{vals}" keyTimes="{times}"'
        return (f'values="{vals}" keyTimes="{times}" calcMode="spline" '
                f'keySplines="{";".join(" ".join(n(x) for x in s) for s in sp)}"')


@dataclass
class Actor:
    parts: list                                     # SVG text and further actors, drawn in this order
    pos: Track | None = None
    scale: Track | None = None
    rotate: Track | None = None
    opacity: Track | None = None
    life: tuple | None = None                       # (from, to): drawn only then
    fill: list | None = None                        # (time, #rrggbb) steps, inherited by parts without a fill
    attr: str = ""                                  # fixed attributes of the group, such as a clip path


def actor(*parts, pos=None, scale=None, rotate=None, opacity=None, life=None, fill=None, attr="") -> Actor:
    """Something that moves.  Every argument is a value or a list of key frames."""
    t = lambda k: None if k is None else Track(k if isinstance(k, list) else [(0, k)])         # noqa: E731
    return Actor(list(parts), t(pos), t(scale), t(rotate), t(opacity), life, fill, attr)


def _step(keys: list, t: float) -> str:
    v = keys[0][1]
    for k, c in keys:
        if k > t:
            break
        v = c
    return v


class Scene:
    def __init__(self, w: float, h: float, dur: float, title: str, desc: str, poster: float = 0.0):
        self.w, self.h, self.dur, self.title, self.desc, self.poster = w, h, dur, title, desc, poster
        self.head: list[str] = []
        self.items: list = []

    def defs(self, s: str) -> None:
        self.head.append(s)

    def static(self, *s: str) -> None:
        self.items.extend(s)

    def actor(self, *parts, **keys) -> Actor:
        a = actor(*parts, **keys)
        self.items.append(a)
        return a

    # ------------------------------------------------------------------ output
    def _wrap(self, body: str) -> str:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(self.w)} {n(self.h)}" width="{n(self.w)}" height="{n(self.h)}" '
                f'role="img" aria-label="{self.title}"><title>{self.title}</title><desc>{self.desc}</desc>'
                f'<defs>{"".join(self.head)}</defs>{body}</svg>\n')

    def still(self, t: float) -> str:
        """The picture at time t (seconds)."""
        return self._wrap("".join(self._still(a, t) for a in self.items))

    def _still(self, a, t: float) -> str:
        if isinstance(a, str):
            return a
        if a.life and not a.life[0] <= t < a.life[1]:
            return ""
        op = a.opacity.at(t)[0] if a.opacity else 1.0
        if op <= 0.003:
            return ""
        tr = ""
        if a.pos:
            tr += f"translate({' '.join(n(v) for v in a.pos.at(t))})"
        if a.rotate:
            tr += f"rotate({n(a.rotate.at(t)[0])})"
        if a.scale:
            tr += f"scale({' '.join(f'{v:.4f}' for v in a.scale.at(t))})"
        attr = (f' transform="{tr}"' if tr else "") + (f' opacity="{op:.3f}"' if op < 0.999 else "")
        if a.fill:
            attr += f' fill="{_step(a.fill, t)}"'
        if a.attr:
            attr += " " + a.attr
        body = "".join(self._still(p, t) for p in a.parts)
        return f"<g{attr}>{body}</g>" if attr else body

    def animated(self) -> str:
        """The whole scene; ``poster`` is the moment that a viewer without animation shows."""
        return self._wrap("".join(self._smil(a) for a in self.items))

    def _smil(self, a) -> str:
        if isinstance(a, str):
            return a
        d = f'dur="{n(self.dur)}s" repeatCount="indefinite"'
        s = "".join(self._smil(p) for p in a.parts)
        for tr, kind in ((a.scale, "scale"), (a.rotate, "rotate"), (a.pos, "translate")):
            if tr is None:
                continue
            base = " ".join(n(v) for v in tr.at(self.poster))
            anim = "" if tr.constant else f'<animateTransform attributeName="transform" type="{kind}" {tr.smil(self.dur)} {d}/>'
            s = f'<g transform="{kind}({base})">{anim}{s}</g>'
        attr, extra = (" " + a.attr if a.attr else ""), ""
        if a.opacity is not None:
            attr += f' opacity="{n(a.opacity.at(self.poster)[0])}"'
            if not a.opacity.constant:
                extra += f'<animate attributeName="opacity" {a.opacity.smil(self.dur)} {d}/>'
        if a.fill:
            keys = a.fill if a.fill[0][0] <= 0 else [(0.0, a.fill[0][1]), *a.fill]
            attr += f' fill="{_step(keys, self.poster)}"'
            if len(keys) > 1:
                extra += (f'<animate attributeName="fill" calcMode="discrete" values="{";".join(c for _, c in keys)}" '
                          f'keyTimes="{";".join(_time(k / self.dur) for k, _ in keys)}" {d}/>')
        if a.life:
            t0, t1 = max(a.life[0], 0.0), min(a.life[1], self.dur)
            attr += "" if t0 <= self.poster < t1 else ' display="none"'
            keys = ([(0.0, "none")] if t0 > 0 else []) + [(t0, "inline")] + ([(t1, "none")] if t1 < self.dur else [])
            if len(keys) > 1:
                kt = ";".join(_time(k / self.dur) for k, _ in keys)
                extra += (f'<animate attributeName="display" calcMode="discrete" values="{";".join(v for _, v in keys)}" keyTimes="{kt}" {d}/>')
        return f"<g{attr}>{extra}{s}</g>" if attr or extra else s
