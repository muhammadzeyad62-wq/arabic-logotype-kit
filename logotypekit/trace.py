"""Raster to vector: trace a flat mark into one clean SVG path.

The pipeline this module belongs to starts from a flat black-on-white mark
(a drawing, a rendered letterform, or an image-model render). Tracing gives a
usable outline, but raw traces are jagged: every pixel corner becomes a node.

So the trace runs in four steps:
  1. threshold the image into ink / paper,
  2. walk the pixel boundary (crack following) to get closed contours,
  3. simplify each contour (Douglas-Peucker), then detect corners,
  4. refit the smooth stretches between corners as cubic Bezier curves.

The result is one path with a handful of nodes per curve, not thousands of
polygon points, and it keeps genuine corners sharp.

Requires: numpy, Pillow.
"""

from __future__ import annotations

import math

import numpy as np

from .svgpath import Path

__all__ = ["trace_png", "load_mask", "otsu_threshold", "contours", "simplify"]


# --------------------------------------------------------------------------
# image -> mask
# --------------------------------------------------------------------------
def otsu_threshold(gray):
    """Otsu's method: the threshold that best separates ink from paper."""
    hist = np.bincount(np.asarray(gray, dtype=np.uint8).ravel(), minlength=256).astype(float)
    total = hist.sum()
    if total == 0:
        return 128
    omega = np.cumsum(hist) / total
    mu = np.cumsum(hist * np.arange(256)) / total
    mu_t = mu[-1]
    denom = omega * (1.0 - omega)
    with np.errstate(divide="ignore", invalid="ignore"):
        sigma_b = np.where(denom > 0, (mu_t * omega - mu) ** 2 / denom, 0.0)
    return int(np.argmax(sigma_b))


def load_mask(png_path, threshold=None, invert=False):
    """Load an image as a boolean ink mask (True = ink)."""
    from PIL import Image

    im = Image.open(png_path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    gray = np.asarray(im.convert("L"), dtype=np.uint8)
    if threshold is None:
        threshold = otsu_threshold(gray)
    mask = gray < threshold
    if invert:
        mask = ~mask
    return mask, threshold


def despeckle(mask, min_area):
    """Drop ink blobs smaller than min_area pixels (dust, stray dots)."""
    if min_area <= 0:
        return mask
    m = mask.copy()
    h, w = m.shape
    seen = np.zeros_like(m)
    keep = np.zeros_like(m)
    for y0, x0 in zip(*np.nonzero(m)):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        blob = []
        while stack:
            y, x = stack.pop()
            blob.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(blob) >= min_area:
            for y, x in blob:
                keep[y, x] = True
    return keep


# --------------------------------------------------------------------------
# mask -> contours
# --------------------------------------------------------------------------
def _pick_next(prev, v, candidates):
    """At a vertex where two boundary edges meet, take the sharpest right turn.

    This keeps a diagonal pixel join from splitting the outline in two.
    """
    if prev is None or len(candidates) == 1:
        return candidates[0]
    ix, iy = v[0] - prev[0], v[1] - prev[1]
    best, best_cross = candidates[0], -9.0
    for c in candidates:
        ox, oy = c[0] - v[0], c[1] - v[1]
        cross = ix * oy - iy * ox
        if cross > best_cross:
            best, best_cross = c, cross
    return best


def contours(mask):
    """Return closed contours of the ink as lists of integer (x, y) points.

    Boundary edges are walked with the ink on a consistent side, so outer
    contours and holes both come out as simple closed loops.
    """
    m = np.pad(mask, 1, constant_values=False)
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return []

    starts, ends = [], []

    sel = ~m[ys - 1, xs]  # top edge: walk left to right
    starts.append(np.stack([xs[sel], ys[sel]], 1))
    ends.append(np.stack([xs[sel] + 1, ys[sel]], 1))

    sel = ~m[ys, xs + 1]  # right edge: walk top to bottom
    starts.append(np.stack([xs[sel] + 1, ys[sel]], 1))
    ends.append(np.stack([xs[sel] + 1, ys[sel] + 1], 1))

    sel = ~m[ys + 1, xs]  # bottom edge: walk right to left
    starts.append(np.stack([xs[sel] + 1, ys[sel] + 1], 1))
    ends.append(np.stack([xs[sel], ys[sel] + 1], 1))

    sel = ~m[ys, xs - 1]  # left edge: walk bottom to top
    starts.append(np.stack([xs[sel], ys[sel] + 1], 1))
    ends.append(np.stack([xs[sel], ys[sel]], 1))

    starts = np.concatenate(starts)
    ends = np.concatenate(ends)

    edges = {}
    order = []
    for (sx, sy), (ex, ey) in zip(starts.tolist(), ends.tolist()):
        key = (sx - 1, sy - 1)
        if key not in edges:
            edges[key] = []
            order.append(key)
        edges[key].append((ex - 1, ey - 1))

    loops = []
    for start in order:
        while edges.get(start):
            loop = [start]
            prev = None
            v = start
            while True:
                outs = edges.get(v)
                if not outs:
                    break
                nxt = _pick_next(prev, v, outs)
                outs.remove(nxt)
                prev, v = v, nxt
                if v == start:
                    break
                loop.append(v)
            if len(loop) >= 4:
                loops.append(loop)
    return loops


# --------------------------------------------------------------------------
# contour -> curve
# --------------------------------------------------------------------------
def _seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def simplify(points, tolerance):
    """Douglas-Peucker on an open polyline."""
    pts = list(points)
    if len(pts) < 3 or tolerance <= 0:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        dmax, idx = -1.0, -1
        for k in range(i + 1, j):
            d = _seg_dist(pts[k], pts[i], pts[j])
            if d > dmax:
                dmax, idx = d, k
        if dmax > tolerance:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    return [p for p, k in zip(pts, keep) if k]


def _simplify_closed(loop, tolerance):
    """Simplify a closed loop: split at the two points furthest apart."""
    pts = loop[:-1] if loop[0] == loop[-1] else list(loop)
    if len(pts) < 4:
        return pts
    p0 = pts[0]
    far = max(range(len(pts)), key=lambda i: (pts[i][0] - p0[0]) ** 2 + (pts[i][1] - p0[1]) ** 2)
    a = simplify(pts[: far + 1], tolerance)
    b = simplify(pts[far:] + [pts[0]], tolerance)
    out = a[:-1] + b[:-1]
    return out if len(out) >= 3 else pts


def _corners(pts, corner_deg):
    n = len(pts)
    flags = []
    for i in range(n):
        p0, p1, p2 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        v1 = (p1[0] - p0[0], p1[1] - p0[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        a1, a2 = math.hypot(*v1), math.hypot(*v2)
        if a1 < 1e-9 or a2 < 1e-9:
            flags.append(False)
            continue
        c = (v1[0] * v2[0] + v1[1] * v2[1]) / (a1 * a2)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
        flags.append(ang > corner_deg)
    return flags


def _catmull_rom_segments(pts, closed, tension):
    """Cubic Bezier segments through pts (Catmull-Rom, tension 1.0 = standard)."""
    n = len(pts)
    segs = []
    count = n if closed else n - 1
    for i in range(count):
        p_im1 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p_i = pts[i % n]
        p_i1 = pts[(i + 1) % n]
        p_i2 = pts[(i + 2) % n] if closed else pts[min(i + 2, n - 1)]
        c1 = (
            p_i[0] + (p_i1[0] - p_im1[0]) / 6.0 * tension,
            p_i[1] + (p_i1[1] - p_im1[1]) / 6.0 * tension,
        )
        c2 = (
            p_i1[0] - (p_i2[0] - p_i[0]) / 6.0 * tension,
            p_i1[1] - (p_i2[1] - p_i[1]) / 6.0 * tension,
        )
        segs.append(("C", (c1[0], c1[1], c2[0], c2[1], p_i1[0], p_i1[1])))
    return segs


def curve_subpath(pts, corner_deg=62.0, tension=1.0, closed=True):
    """Turn a simplified polygon into a subpath of lines and cubics."""
    if len(pts) < 3:
        return None
    flags = _corners(pts, corner_deg)
    corner_idx = [i for i, f in enumerate(flags) if f]

    if not corner_idx:
        sub = [("M", tuple(pts[0]))]
        sub.extend(_catmull_rom_segments(pts, True, tension))
        sub.append(("Z", ()))
        return sub

    # start at the sharpest corner so spans never wrap awkwardly
    corner_idx = sorted(corner_idx)
    start = corner_idx[0]
    order = list(range(start, len(pts))) + list(range(0, start))
    rotated = [pts[i] for i in order]
    flags_r = [flags[i] for i in order]
    corners_r = [i for i, f in enumerate(flags_r) if f]

    sub = []
    bounds = corners_r + [len(rotated)]
    for bi in range(len(bounds) - 1):
        i0, i1 = bounds[bi], bounds[bi + 1]
        span = rotated[i0 : i1 + 1]
        if len(span) < 2:
            continue
        if not sub:
            sub.append(("M", tuple(span[0])))
        else:
            sub.append(("L", tuple(span[0])))
        if len(span) == 2:
            sub.append(("L", tuple(span[1])))
        else:
            sub.extend(_catmull_rom_segments(span, False, tension))
    # close back to the first corner
    sub.append(("L", tuple(rotated[0])))
    sub.append(("Z", ()))
    return sub


def trace_png(
    png_path,
    threshold=None,
    invert=False,
    min_area=40,
    tolerance=1.4,
    corner_deg=62.0,
    tension=1.0,
    report=None,
):
    """Trace a flat mark PNG into a Path (coordinates in image space, y down)."""
    mask, thr = load_mask(png_path, threshold=threshold, invert=invert)
    mask = despeckle(mask, min_area)
    loops = contours(mask)
    subpaths = []
    nodes = 0
    for loop in loops:
        simple = _simplify_closed(loop, tolerance)
        sub = curve_subpath(simple, corner_deg=corner_deg, tension=tension)
        if sub:
            subpaths.append(sub)
            nodes += len(simple)
    if report is not None:
        report.update(
            {
                "threshold": int(thr),
                "contours": len(loops),
                "subpaths": len(subpaths),
                "nodes": nodes,
            }
        )
    return Path(subpaths)
