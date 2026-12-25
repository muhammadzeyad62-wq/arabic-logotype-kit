"""Write a mark out: SVG, PNG at any size, and print-ready PDF.

Everything is generated from the same path data, so the print file, the social
PNG and the SVG are literally the same outline at different resolutions.
The PNGs are rasterised from the vector with even-odd fill, so counters (the
inside of a bowl, a window) stay open instead of being filled in.
"""

from __future__ import annotations

import math

import numpy as np

from .svgpath import Path

__all__ = [
    "svg_text",
    "write_svg",
    "rasterize",
    "write_png",
    "write_pdf",
    "MM",
]

MM = 72.0 / 25.4  # points per millimetre


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------
def svg_text(
    path,
    width,
    height,
    fill="#000000",
    background=None,
    title=None,
    precision=3,
    extra_attrs="",
):
    """Return an SVG document string for one path."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" '
        'viewBox="0 0 %s %s" shape-rendering="geometricPrecision">'
        % (_num(width), _num(height), _num(width), _num(height))
    ]
    if title:
        parts.append("<title>%s</title>" % _esc(title))
    if background:
        parts.append(
            '<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
            % (_num(width), _num(height), background)
        )
    parts.append(
        '<path d="%s" fill="%s" fill-rule="evenodd" %s/>'
        % (path.to_d(precision), fill, extra_attrs)
    )
    parts.append("</svg>")
    return "\n".join(parts)


def write_svg(path, out_path, width, height, **kwargs):
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(svg_text(path, width, height, **kwargs))
    return out_path


# --------------------------------------------------------------------------
# PNG
# --------------------------------------------------------------------------
def _coverage(polygons, width, height, ss=4):
    """Even-odd scanline coverage mask at width*ss x height*ss."""
    W, H = int(width * ss), int(height * ss)
    cov = np.zeros((H, W), dtype=bool)
    rows, xs = [], []
    for poly in polygons:
        n = len(poly)
        if n < 3:
            continue
        P = np.asarray(poly, dtype=float) * ss
        for i in range(n):
            x1, y1 = P[i]
            x2, y2 = P[(i + 1) % n]
            if y1 == y2:
                continue
            if y1 < y2:
                ylo, yhi, xa, xb = y1, y2, x1, x2
            else:
                ylo, yhi, xa, xb = y2, y1, x2, x1
            r0 = int(math.ceil(ylo - 0.5))
            r1 = int(math.floor(yhi - 0.5))
            if r1 < r0:
                continue
            rr = np.arange(r0, r1 + 1)
            if rr[0] < 0 or rr[-1] >= H:
                rr = rr[(rr >= 0) & (rr < H)]
                if len(rr) == 0:
                    continue
            yc = rr + 0.5
            rows.append(rr)
            xs.append(xa + (yc - ylo) * (xb - xa) / (yhi - ylo))
    if not rows:
        return cov
    rows = np.concatenate(rows)
    xs = np.concatenate(xs)
    order = np.lexsort((xs, rows))
    rows, xs = rows[order], xs[order]
    uniq, starts = np.unique(rows, return_index=True)
    ends = np.append(starts[1:], len(rows))
    for k, r in enumerate(uniq):
        row_xs = xs[starts[k] : ends[k]]
        for j in range(0, len(row_xs) - 1, 2):
            a = int(math.ceil(row_xs[j] - 0.5))
            b = int(math.floor(row_xs[j + 1] - 0.5))
            a = max(a, 0)
            b = min(b, W - 1)
            if b >= a:
                cov[r, a : b + 1] ^= True
    return cov


def _hex_to_rgb(value):
    v = value.lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return tuple(int(v[i : i + 2], 16) for i in (0, 2, 4))


def rasterize(path, width, height, fill="#000000", background=None, ss=4):
    """Rasterise the path into a PIL image with proper antialiasing."""
    from PIL import Image

    cov = _coverage(path.polygons(24), width, height, ss)
    h, w = cov.shape
    alpha = cov.reshape(height, ss, width, ss).mean(axis=(1, 3))
    fg = _hex_to_rgb(fill)
    if background is None:
        arr = np.zeros((height, width, 4), dtype=np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = fg
        arr[..., 3] = (alpha * 255.0 + 0.5).astype(np.uint8)
        return Image.fromarray(arr, "RGBA")
    bg = _hex_to_rgb(background)
    a = alpha[..., None]
    rgb = (np.array(fg, dtype=float) * a + np.array(bg, dtype=float) * (1 - a)) / 255.0
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    arr[...] = np.clip(rgb, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def write_png(path, out_path, width, height=None, fill="#000000", background=None, ss=4):
    height = height or width
    im = rasterize(path, width, height, fill=fill, background=background, ss=ss)
    im.save(out_path)
    return out_path


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
def _rl_path(canvas, path, flip_height):
    p = canvas.beginPath()
    for sp in path.subpaths:
        started = False
        for op, args in sp:
            if op == "M":
                p.moveTo(args[0], flip_height - args[1])
                started = True
            elif op == "L":
                if not started:
                    p.moveTo(args[0], flip_height - args[1])
                    started = True
                else:
                    p.lineTo(args[0], flip_height - args[1])
            elif op == "C":
                p.curveTo(
                    args[0],
                    flip_height - args[1],
                    args[2],
                    flip_height - args[3],
                    args[4],
                    flip_height - args[5],
                )
            elif op == "Q":
                p.curveTo(
                    args[0],
                    flip_height - args[1],
                    args[0],
                    flip_height - args[1],
                    args[2],
                    flip_height - args[3],
                )
            elif op == "Z":
                p.close()
    return p


def write_pdf(
    path,
    out_path,
    width_pt,
    height_pt,
    fill="#000000",
    background=None,
    title="logotype",
):
    """One-page vector PDF (even-odd fill, so counters stay open)."""
    from reportlab.lib.colors import HexColor
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(out_path, pagesize=(width_pt, height_pt))
    c.setTitle(title)
    if background:
        c.setFillColor(HexColor(background))
        c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
    c.setFillColor(HexColor(fill))
    c.drawPath(_rl_path(c, path, height_pt), stroke=0, fill=1, fillMode=1)
    c.showPage()
    c.save()
    return out_path


def write_pdf_mm(path, out_path, width_mm, height_mm, **kwargs):
    return write_pdf(path, out_path, width_mm * MM, height_mm * MM, **kwargs)


def _num(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _esc(s):
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
