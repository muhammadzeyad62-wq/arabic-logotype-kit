"""SVG path geometry: parse, transform, fit, flatten and emit path data.

Only what a logotype pipeline needs: absolute and relative M L H V C S Q T Z.
Arcs are not produced by this pipeline, so they raise a clear error instead of
being silently mis-parsed.

Coordinates are kept in whatever space the path was written in; use
Path.fit() to place a mark inside a target box.
"""

from __future__ import annotations

import math
import re

__all__ = ["Path", "parse_path"]

_CMDS = "MmZzLlHhVvCcSsQqTt"
_num_re = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
_arity = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2}


def _tokenize(d):
    tokens = []
    i, n = 0, len(d)
    while i < n:
        ch = d[i]
        if ch in _CMDS:
            tokens.append(ch)
            i += 1
        elif ch in " ,\t\r\n":
            i += 1
        elif ch in "Aa":
            raise ValueError(
                "elliptical arcs (A/a) are not supported: convert the path to "
                "cubics first, e.g. with Inkscape's 'Object to Path' or cairosvg"
            )
        else:
            m = _num_re.match(d, i)
            if not m:
                raise ValueError("bad path data near %r" % d[i : i + 16])
            tokens.append(float(m.group(0)))
            i = m.end()
    return tokens


def parse_path(d):
    """Parse path data into a list of subpaths.

    A subpath is a list of segments, each one of:
      ("M", (x, y))  ("L", (x, y))
      ("C", (x1, y1, x2, y2, x, y))  ("Q", (x1, y1, x, y))
      ("Z", ())
    """
    tk = _tokenize(d)
    subpaths = []
    cur = None
    x = y = 0.0
    start = (0.0, 0.0)
    prev_c = None
    prev_q = None
    cmd = None
    i, n = 0, len(tk)

    def ensure():
        nonlocal cur
        if cur is None:
            cur = [("M", (x, y))]

    while i < n:
        t = tk[i]
        if isinstance(t, str):
            cmd = t
            i += 1
            if cmd in "Zz":
                ensure()
                cur.append(("Z", ()))
                subpaths.append(cur)
                cur = None
                x, y = start
                prev_c = prev_q = None
                continue
        if cmd is None:
            raise ValueError("path data must start with a command")
        c = cmd.upper()
        rel = cmd != c
        k = _arity[c]
        if i + k > n or any(isinstance(v, str) for v in tk[i : i + k]):
            raise ValueError("not enough numbers for %r" % cmd)
        a = tk[i : i + k]
        i += k
        dx = x if rel else 0.0
        dy = y if rel else 0.0

        if c == "M":
            nx, ny = a[0] + dx, a[1] + dy
            if cur:
                subpaths.append(cur)
            cur = [("M", (nx, ny))]
            x, y = nx, ny
            start = (nx, ny)
            cmd = "l" if rel else "L"
            prev_c = prev_q = None
        elif c == "L":
            ensure()
            nx, ny = a[0] + dx, a[1] + dy
            cur.append(("L", (nx, ny)))
            x, y = nx, ny
            prev_c = prev_q = None
        elif c == "H":
            ensure()
            x = a[0] + dx
            cur.append(("L", (x, y)))
            prev_c = prev_q = None
        elif c == "V":
            ensure()
            y = a[0] + dy
            cur.append(("L", (x, y)))
            prev_c = prev_q = None
        elif c == "C":
            ensure()
            x1, y1 = a[0] + dx, a[1] + dy
            x2, y2 = a[2] + dx, a[3] + dy
            nx, ny = a[4] + dx, a[5] + dy
            cur.append(("C", (x1, y1, x2, y2, nx, ny)))
            prev_c = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "S":
            ensure()
            if prev_c is not None:
                x1, y1 = 2 * x - prev_c[0], 2 * y - prev_c[1]
            else:
                x1, y1 = x, y
            x2, y2 = a[0] + dx, a[1] + dy
            nx, ny = a[2] + dx, a[3] + dy
            cur.append(("C", (x1, y1, x2, y2, nx, ny)))
            prev_c = (x2, y2)
            prev_q = None
            x, y = nx, ny
        elif c == "Q":
            ensure()
            x1, y1 = a[0] + dx, a[1] + dy
            nx, ny = a[2] + dx, a[3] + dy
            cur.append(("Q", (x1, y1, nx, ny)))
            prev_q = (x1, y1)
            prev_c = None
            x, y = nx, ny
        elif c == "T":
            ensure()
            if prev_q is not None:
                x1, y1 = 2 * x - prev_q[0], 2 * y - prev_q[1]
            else:
                x1, y1 = x, y
            nx, ny = a[0] + dx, a[1] + dy
            cur.append(("Q", (x1, y1, nx, ny)))
            prev_q = (x1, y1)
            prev_c = None
            x, y = nx, ny
    if cur:
        subpaths.append(cur)
    return subpaths


def _fmt(v, p):
    s = ("%." + str(p) + "f") % v
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    return s


class Path:
    """A set of closed/open subpaths, plus the operations a mark needs."""

    def __init__(self, subpaths=None):
        self.subpaths = subpaths or []

    # -- construction ----------------------------------------------------
    @classmethod
    def from_d(cls, d):
        return cls(parse_path(d))

    def copy(self):
        return Path([[(s[0], tuple(s[1])) for s in sp] for sp in self.subpaths])

    def __repr__(self):
        return "Path(%d subpaths)" % len(self.subpaths)

    # -- geometry --------------------------------------------------------
    def polygons(self, steps=16):
        """Flatten every subpath to a closed list of points."""
        out = []
        for sp in self.subpaths:
            pts = []
            cx = cy = 0.0
            for seg in sp:
                op = seg[0]
                if op == "M":
                    cx, cy = seg[1]
                    pts.append((cx, cy))
                elif op == "L":
                    cx, cy = seg[1]
                    pts.append((cx, cy))
                elif op == "C":
                    x1, y1, x2, y2, nx, ny = seg[1]
                    for i in range(1, steps + 1):
                        t = i / steps
                        mt = 1 - t
                        px = (
                            mt ** 3 * cx
                            + 3 * mt * mt * t * x1
                            + 3 * mt * t * t * x2
                            + t ** 3 * nx
                        )
                        py = (
                            mt ** 3 * cy
                            + 3 * mt * mt * t * y1
                            + 3 * mt * t * t * y2
                            + t ** 3 * ny
                        )
                        pts.append((px, py))
                    cx, cy = nx, ny
                elif op == "Q":
                    x1, y1, nx, ny = seg[1]
                    for i in range(1, steps + 1):
                        t = i / steps
                        mt = 1 - t
                        pts.append(
                            (
                                mt * mt * cx + 2 * mt * t * x1 + t * t * nx,
                                mt * mt * cy + 2 * mt * t * y1 + t * t * ny,
                            )
                        )
                    cx, cy = nx, ny
                elif op == "Z":
                    if pts and pts[0] != pts[-1]:
                        pts.append(pts[0])
            if len(pts) > 2:
                out.append(pts)
        return out

    def bbox(self):
        polys = self.polygons(24)
        xs = [p[0] for poly in polys for p in poly]
        ys = [p[1] for poly in polys for p in poly]
        if not xs:
            return (0.0, 0.0, 0.0, 0.0)
        return (min(xs), min(ys), max(xs), max(ys))

    def transform(self, a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0):
        """Apply the affine matrix (a b c d e f) in place, return self."""
        def pt(x, y):
            return (a * x + c * y + e, b * x + d * y + f)

        new = []
        for sp in self.subpaths:
            ns = []
            for op, args in sp:
                if op in ("M", "L"):
                    ns.append((op, pt(*args)))
                elif op == "C":
                    x1, y1 = pt(args[0], args[1])
                    x2, y2 = pt(args[2], args[3])
                    x, y = pt(args[4], args[5])
                    ns.append(("C", (x1, y1, x2, y2, x, y)))
                elif op == "Q":
                    x1, y1 = pt(args[0], args[1])
                    x, y = pt(args[2], args[3])
                    ns.append(("Q", (x1, y1, x, y)))
                else:
                    ns.append((op, ()))
            new.append(ns)
        self.subpaths = new
        return self

    def fit(self, width, height, margin=0.0, keep_aspect=True):
        """Scale and centre the mark inside a width x height box."""
        x0, y0, x1, y1 = self.bbox()
        w = max(x1 - x0, 1e-9)
        h = max(y1 - y0, 1e-9)
        avail_w = max(width - 2 * margin, 1e-9)
        avail_h = max(height - 2 * margin, 1e-9)
        if keep_aspect:
            s = min(avail_w / w, avail_h / h)
            sx = sy = s
        else:
            sx, sy = avail_w / w, avail_h / h
        tx = (width - w * sx) / 2 - x0 * sx
        ty = (height - h * sy) / 2 - y0 * sy
        return self.transform(sx, 0, 0, sy, tx, ty)

    def flip_y(self, height):
        """Turn a raster-space path (y down) into SVG space (y up)."""
        return self.transform(1, 0, 0, -1, 0, height)

    # -- output ----------------------------------------------------------
    def to_d(self, precision=3):
        out = []
        for sp in self.subpaths:
            for op, args in sp:
                if op == "M":
                    out.append("M%s %s" % (_fmt(args[0], precision), _fmt(args[1], precision)))
                elif op == "L":
                    out.append("L%s %s" % (_fmt(args[0], precision), _fmt(args[1], precision)))
                elif op == "C":
                    out.append(
                        "C%s %s %s %s %s %s"
                        % tuple(_fmt(v, precision) for v in args)
                    )
                elif op == "Q":
                    out.append("Q%s %s %s %s" % tuple(_fmt(v, precision) for v in args))
                elif op == "Z":
                    out.append("Z")
        return "".join(out)

    def subpath_count(self):
        return len(self.subpaths)
